"""Un gris neutre reste neutre : ni jaune ni vert, quels que soient le profil et les crans.

Défaut d'origine (rapport du propriétaire : « les images tirent beaucoup trop sur le jaune-vert ») :
la saturation de lutyuv pivotait sur la droite de la luminance, qui décale le gris neutre d'environ
−1,5 niveau sur U et sur V. Ici, une rampe de gris (clair) et un film sombre à faible contraste, tous
deux sans aucune couleur, passent par la vraie chaîne du logiciel (pipeline.filter_chain), et l'on
mesure ce qu'il reste de couleur : écart de U et de V à 128, et écart du vert à la moyenne du rouge
et du bleu (G − (R + B) / 2). Tolérance : 0,6 niveau (sur 255).
"""
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from vhs_restore import pipeline
from vhs_restore.probe import MediaInfo
from vhs_restore.profiles import PROFILES, profile_for

W, H = 720, 576
TOLERANCE = 0.6          # niveaux (sur 255) d'écart au gris neutre

# nom affiché → clé du profil (« Nettoyage léger », « Bien nettoyé, naturel », « Nettoyage au plus fort »)
PROFILS = {PROFILES[k].name: k for k in ("fidele", "equilibre", "maximum")}
CLIPS = {
    "rampe": "16+219*X/719",                 # gris de 16 à 235 (gamme TV)
    "sombre": "30+70*(0.5+0.5*sin(X/40))",   # film sombre à faible contraste : 30 à 100
}


def _info():
    return MediaInfo(path=Path("neutre.mp4"), width=W, height=H, fps=Fraction(25), duration=0.2,
                     dar=Fraction(4, 3), sar=Fraction(16, 15), scan="progressive",
                     pix_fmt="yuv420p", standard="625/25", color_space="bt470bg", color_range="tv")


def _mesure(clip: str, **reglages) -> dict:
    """Écarts au neutre après la chaîne : U, V (8 bits, neutre 128) et G − (R + B) / 2."""
    key = reglages.pop("profil")
    s = pipeline.Settings(profile=profile_for(key, "video"), scan="progressive", resolution="source",
                          restore_audio=False, **reglages)
    chaine = pipeline.filter_chain(_info(), s)
    src = (f"nullsrc=s={W}x{H}:r=25:d=0.2,format=yuv420p,"
           f"geq=lum='{CLIPS[clip]}':cb=128:cr=128,setsar=16/15")

    def lire(pix: str) -> np.ndarray:
        p = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", src, "-vf",
             chaine + ",scale=in_color_matrix=bt601:out_color_matrix=bt601", "-frames:v", "3",
             "-f", "rawvideo", "-pix_fmt", pix, "-"], capture_output=True)
        assert p.returncode == 0, p.stderr.decode()[-500:]
        return np.frombuffer(p.stdout, np.uint8)

    yuv = lire("yuv420p")
    n = W * H * 3 // 2
    image = yuv[-n:]                                    # dernière image (filtres temporels établis)
    u = image[W * H:W * H + W * H // 4].reshape(H // 2, W // 2)[10:-10, 20:-20].astype(float)
    v = image[W * H + W * H // 4:].reshape(H // 2, W // 2)[10:-10, 20:-20].astype(float)
    rvb = lire("rgb24")[-W * H * 3:].reshape(H, W, 3)[20:-20, 40:-40].reshape(-1, 3).astype(float).mean(0)
    return {"u": u.mean() - 128, "v": v.mean() - 128, "vert": rvb[1] - (rvb[0] + rvb[2]) / 2}


def _verifie(mesure: dict, quoi: str) -> None:
    assert abs(mesure["u"]) <= TOLERANCE, (quoi, mesure)
    assert abs(mesure["v"]) <= TOLERANCE, (quoi, mesure)
    assert abs(mesure["vert"]) <= TOLERANCE, (quoi, mesure)


@pytest.mark.parametrize("clip", sorted(CLIPS))
@pytest.mark.parametrize("nom,cle", sorted(PROFILS.items()))
def test_un_gris_reste_neutre_avec_chaque_profil(clip, nom, cle):
    _verifie(_mesure(clip, profil=cle), (nom, clip))


@pytest.mark.parametrize("clip", sorted(CLIPS))
@pytest.mark.parametrize("crans", [1, 2, 3])
@pytest.mark.parametrize("nom,cle", sorted(PROFILS.items()))
def test_un_gris_reste_neutre_avec_plus_vives(clip, crans, nom, cle):
    _verifie(_mesure(clip, profil=cle, couleurs=crans), (nom, f"Plus vives {crans}", clip))


@pytest.mark.parametrize("clip", sorted(CLIPS))
@pytest.mark.parametrize("crans", [-1, -2, -3])
@pytest.mark.parametrize("nom,cle", sorted(PROFILS.items()))
def test_un_gris_reste_neutre_avec_plus_pales(clip, crans, nom, cle):
    _verifie(_mesure(clip, profil=cle, couleurs=crans), (nom, f"Plus pâles {-crans}", clip))


def test_le_conseil_de_couleur_garde_aussi_un_gris_neutre():
    """Le conseil « pâlie » (couleurs_auto, jusqu'à 2 crans « Plus vives ») s'ajoute sans décaler le gris."""
    for cle in PROFILS.values():
        _verifie(_mesure("sombre", profil=cle, couleurs_auto=2), (cle, "conseil"))
