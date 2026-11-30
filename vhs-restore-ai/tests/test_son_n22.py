"""Demande n°22, agent E : les derniers défauts du son et des arrêts.

Film à repères repris de `test_calage_apercu_export.py` : un éclair d'une image et un bip toutes
les 2 s. L'écart « bip − éclair » est relevé dans chaque fichier (1 ms près pour le son, image
exacte pour l'éclair), puis comparé au même film exporté sans réglage : l'arrondi de l'image à
40 ms s'annule. Les mesures sont imprimées (`pytest -s`) pour le rapport.
"""
import pytest

from test_calage_apercu_export import _ecarts, reperes  # noqa: F401  (le film à repères, fixture)
from vhs_restore import pipeline
from vhs_restore.probe import analyze
from vhs_restore.profiles import PROFILES


# ---------------------------------------------------------------- 1. avance d'atempo
@pytest.fixture(scope="module")
def reference_reperes(reperes, tools, tmp_path_factory):  # noqa: F811
    info = analyze(reperes, tools)
    film = pipeline.export(info, pipeline.Settings(PROFILES["equilibre"]),
                           tmp_path_factory.mktemp("reference") / "sans_reglage.mp4", tools)
    return info, _ecarts(film)


@pytest.mark.parametrize("derive", [92.0, -92.0, 400.0, -400.0])
def test_atempo_n_avance_plus_le_son(reference_reperes, derive, tools, tmp_path):
    """Avant (n°21) : avec une dérive réglée, le son arrivait 15 à 20 ms trop tôt (atempo avance
    son signal d'une demi-fenêtre : 1 024 échantillons, 21 ms à 48 000 Hz). Objectif : 5 ms au
    plus dans le film, et l'aperçu égal au film à 5 ms près."""
    info, reference = reference_reperes
    s = pipeline.Settings(PROFILES["equilibre"], audio_drift_ms_per_min=derive)
    film = _ecarts(pipeline.export(info, s, tmp_path / "film.mp4", tools))
    erreurs = {t: film[t] - (reference[t] - derive * t / 60) for t in sorted(set(film) & set(reference))}
    assert len(erreurs) >= 25, sorted(film)
    pire = max(erreurs.values(), key=abs)
    apercu = pipeline.make_preview(info, s, tools, tmp_path / "apercu", start=40.0, duration=6)
    dans_apercu = _ecarts(apercu.restored, decalage=apercu.start)
    communs = sorted(set(dans_apercu) & set(film))
    assert len(communs) >= 2, (sorted(dans_apercu), sorted(film)[:5])
    apercu_film = max((dans_apercu[t] - film[t] for t in communs), key=abs)
    print(f"\n[mesure atempo] dérive {derive:+.0f} ms/min : film, pire écart {pire:+.1f} ms "
          f"(moyenne {sum(erreurs.values()) / len(erreurs):+.1f} ms, {len(erreurs)} repères) ; "
          f"aperçu − film {apercu_film:+.1f} ms ({len(communs)} repères)")
    assert abs(pire) <= 5, erreurs
    assert abs(apercu_film) <= 5, [(t, dans_apercu[t], film[t]) for t in communs]


def test_derive_reechantillonnee_au_millionieme_pres():
    """asetrate ne prend qu'un entier : à 48 000 Hz seuls, une dérive tombait à 1e-5 près
    (110 ms sur 3 h). À 48 000 × M, l'erreur reste sous le millionième (moins de 11 ms sur 3 h)."""
    from fractions import Fraction
    from pathlib import Path
    from vhs_restore.probe import MediaInfo
    for frequence in (48000, 44100, 32000):
        info = MediaInfo(path=Path("f.mpg"), duration=3 * 3600, fps=Fraction(25), has_audio=True,
                         audio_rate=frequence)
        for derive in (5.0, 92.0, -92.0, 400.0, -400.0, 2000.0):
            s = pipeline.Settings(PROFILES["equilibre"], audio_drift_ms_per_min=derive)
            chaine = pipeline._atempo_filters(info, s)
            assert chaine[0] == chaine[-1] == f"aresample={frequence}", chaine
            assert not any(f.startswith(("atempo", "adelay")) for f in chaine), chaine
            haute = int(chaine[1].split("=")[1])
            cadence = int(chaine[2].split("=")[1])
            voulu = pipeline._tempo_factor(info, s, drift=True)
            assert abs(cadence / haute - voulu) / voulu < 1e-6, (frequence, derive, chaine)


def test_atempo_de_pellicule_compense_la_demi_fenetre():
    """Cadence de pellicule (atempo gardé, il garde la hauteur) : chaque étage est précédé d'un
    retard d'une demi-fenêtre (1 024 échantillons), en échantillons, sans adelay."""
    chaine = pipeline._atempo_chain(2.5, 48000)
    assert [f.split("=")[0] for f in chaine] == ["aecho", "atempo", "aecho", "atempo"], chaine
    assert "delays=21.343750" in chaine[0] and "in_gain=0" in chaine[0], chaine
    assert "delays=23.231293" in pipeline._atempo_chain(1.389, 44100)[0]
    assert pipeline._atempo_chain(1.389) == ["atempo=1.389000"]          # sans fréquence : comme avant


def test_atempo_de_pellicule_n_avance_plus_le_bip(tools):
    """Mesure directe (FFmpeg seul) : pellicule 18 → 25 i/s (×1,389), bip toutes les 2 s.
    Avant : bips environ 13 ms trop tôt ; la fenêtre d'atempo laisse ensuite ±6 ms de flottement."""
    import array
    import subprocess
    frequence, f = 48000, 25 / 18

    def ecarts(chaine):
        brut = subprocess.check_output(
            [tools.ffmpeg.path, "-v", "error", "-f", "lavfi", "-i",
             "aevalsrc='if(gte(t,1.06)*lt(mod(t-1.06,2),0.03),0.7*sin(2*PI*2000*t),0)':s=48000:d=40",
             "-af", ",".join(chaine), "-ac", "1", "-f", "s16le", "pipe:"])
        v = array.array("h")
        v.frombytes(brut[:len(brut) // 2 * 2])
        instants, dernier = [], -10 ** 9
        for i, x in enumerate(v):
            if abs(x) > 3000 and i - dernier > frequence // 2:
                instants.append(i / frequence)
                dernier = i
        return [(t - (1.06 + 2 * k) / f) * 1000 for k, t in enumerate(instants)]

    avant = ecarts(pipeline._atempo_chain(f))
    apres = ecarts(pipeline._atempo_chain(f, frequence))
    print(f"\n[mesure atempo pellicule ×1,389] avant : moyenne {sum(avant) / len(avant):+.1f} ms ; "
          f"après : moyenne {sum(apres) / len(apres):+.1f} ms, de {min(apres):+.1f} à {max(apres):+.1f}")
    assert abs(sum(apres) / len(apres)) <= 3, apres
    assert max(abs(e) for e in apres) <= 8, apres
