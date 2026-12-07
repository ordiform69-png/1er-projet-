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


def _ecart_filtres(filtres: list[str]) -> dict:
    """Écarts au neutre d'une chaîne 8 bits (aperçu ou photo), sur une rampe de gris."""

    w, h = 320, 180
    src = (f"nullsrc=s={w}x{h}:r=1:d=1,format=yuv444p,"
           f"geq=lum='16+200*X/{w - 1}':cb=128:cr=128")
    # scale final : « Nettoyage au plus fort » agrandit la photo (iw*2).
    chaine = ",".join(x for x in filtres if not x.startswith("format=rgb") and not x.startswith("format=gray"))
    chaine = (chaine + f",scale={w}:{h}:flags=bilinear") if chaine else f"scale={w}:{h}:flags=bilinear"

    def lire(pix: str) -> np.ndarray:
        p = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", src,
             "-vf", chaine, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", pix, "-"],
            capture_output=True)
        assert p.returncode == 0, p.stderr.decode()[-400:]
        return np.frombuffer(p.stdout, np.uint8)

    yuv = lire("yuv444p")
    u = yuv[w * h:2 * w * h].reshape(h, w)[8:-8, 8:-8].astype(float)
    v = yuv[2 * w * h:].reshape(h, w)[8:-8, 8:-8].astype(float)
    rvb = lire("rgb24").reshape(h, w, 3)[8:-8, 8:-8].reshape(-1, 3).astype(float).mean(0)
    return {"u": float(u.mean() - 128), "v": float(v.mean() - 128),
            "vert": float(rvb[1] - (rvb[0] + rvb[2]) / 2)}


@pytest.mark.parametrize("crans", [-3, -2, -1, 1, 2, 3])
def test_apercu_instantane_garde_un_gris_neutre(crans):
    """eq (aperçu « Plus pâles ») envoyait U = V = 128 vers 127. Plus maintenant.

    L'aperçu instantané n'applique que les crans de l'utilisateur (pas la saturation du profil).
    « Plus vives » passait déjà par vibrance, qui ne décale pas un gris."""
    from vhs_restore import lumiere
    _verifie(_ecart_filtres(lumiere.filtres_utilisateur({"couleurs": crans, "lumiere": 1, "contraste": -1})),
             ("aperçu", crans))
    _verifie(_ecart_filtres(lumiere.filtres_utilisateur({"couleurs": crans})),
             ("aperçu sans lumière", crans))


@pytest.mark.parametrize("nom,cle", sorted(PROFILS.items()))
@pytest.mark.parametrize("crans", [-3, -2, -1, 1, 2, 3])
def test_photo_garde_un_gris_neutre(nom, cle, crans):
    """eq (photo) envoyait U = V = 128 vers 127 dès que la saturation n'était pas 1, y compris « Plus vives »."""
    import dataclasses

    from vhs_restore import photo

    info = MediaInfo(path=Path("p.jpg"), width=640, height=480, fps=Fraction(1),
                     dar=Fraction(4, 3), sar=Fraction(1), scan="progressive")
    s = dataclasses.replace(pipeline.Settings(profile_for(cle, "photo"), source="photo"),
                            couleurs=crans, lumiere=1)
    _verifie(_ecart_filtres(photo.photo_chain(info, s)), (nom, crans))
