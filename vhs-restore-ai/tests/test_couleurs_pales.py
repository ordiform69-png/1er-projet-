"""Cassette pâlie : l'analyse propose d'elle-même des couleurs ravivées.

Scènes réalistes de test_couleur_film (pièce, jardin, grain et mollesse de VHS).
Jamais une mire seule pour juger la couleur.
"""
import dataclasses
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from conftest import ff
from vhs_restore.probe import (MediaInfo, analyze, cassette_palie, crans_couleurs_palies,
                               majorite_palie, saturations_des_moments)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_couleur_film import JARDIN, PIECE, _film, _scene  # noqa: E402

# Neige et ciel gris, avec un vêtement coloré assez grand pour le 90e centile.
NEIGE = _scene("0xb8bcc2", [
    (0, 0, 320, 90, "0xc5c8cc"),
    (0, 150, 320, 90, "0xf0f1f3"),
    (110, 40, 90, 36, "0xd2a082"),
    (100, 74, 110, 90, "0xa02830"),
    (108, 160, 40, 70, "0x2a3048"),
    (160, 160, 40, 70, "0x2a3048"),
])
CIEL = _scene("0xb0b4b8", [
    (0, 100, 320, 140, "0xc8ccd0"),
    (30, 40, 70, 120, "0x8c3038"),
    (180, 50, 50, 40, "0xd2a082"),
    (200, 90, 80, 100, "0x3a4a38"),
])


def _mediane(vals):
    v = sorted(vals)
    return v[len(v) // 2]


def test_les_moments_portent_la_saturation_deja_lue():
    """Pas de nouvelle lecture : SATAVG et SATHIGH voyagent avec le moment."""
    moments = [
        (b"img", 10.0, 200.0, 12.5, 28.0),
        (b"img", 40.0, 180.0, None, 4.0),   # mesure incomplète : ignorée
        (b"img", 8.0, 190.0, 6.0, 13.0),
    ]
    moy, haut = saturations_des_moments(moments)
    assert moy == (12.5, 6.0) and haut == (28.0, 13.0)


def test_film_long_mesure_la_saturation_sur_tout_le_film(tools, tmp_path):
    info = analyze(_film(tmp_path / "piece.mkv", [(PIECE, 90)]), tools)
    assert len(info.sathigh_moments) >= 20
    assert len(info.saturation_moments) == len(info.sathigh_moments)
    # Pièce non délavée, mesurée : SATHIGH autour de 25, SATAVG autour de 11.
    assert 20 <= _mediane(info.sathigh_moments) <= 30, info.sathigh_moments
    assert 8 <= _mediane(info.saturation_moments) <= 14, info.saturation_moments


def test_majorite_des_moments_pas_la_moitie():
    assert majorite_palie(()) is False
    assert majorite_palie((13.0,) * 12 + (25.0,) * 12) is False
    assert majorite_palie((13.0,) * 13 + (40.0,) * 11) is True
    assert majorite_palie((51.0,) * 24) is False
    assert cassette_palie(MediaInfo(Path("neige.mkv"), sathigh_moments=(51.0,) * 24)) is False
    assert cassette_palie(MediaInfo(Path("delave.mkv"), sathigh_moments=(13.0,) * 24)) is True


def test_neige_ciel_et_moitie_ne_sont_pas_une_cassette_palie(tools, tmp_path):
    neige = analyze(_film(tmp_path / "neige.mkv", [(NEIGE, 90)]), tools)
    ciel = analyze(_film(tmp_path / "ciel.mkv", [(CIEL, 90)]), tools)
    moitie = analyze(_film(tmp_path / "moitie.mkv",
                           [(PIECE + ",eq=saturation=0.55", 45), (PIECE, 45)]), tools)
    piece = analyze(_film(tmp_path / "piece_ok.mkv", [(PIECE, 90)]), tools)
    delave = analyze(_film(tmp_path / "piece055.mkv", [(PIECE + ",eq=saturation=0.55", 90)]), tools)
    assert _mediane(neige.sathigh_moments) >= 40, neige.sathigh_moments
    assert _mediane(ciel.sathigh_moments) >= 30, ciel.sathigh_moments
    assert not cassette_palie(neige) and not cassette_palie(ciel)
    assert not cassette_palie(piece) and not cassette_palie(moitie)
    assert cassette_palie(delave)
    assert _mediane(delave.sathigh_moments) <= 16, delave.sathigh_moments


def test_le_conseil_s_ajoute_aux_clics_sans_les_remplacer():
    """Un conseil ``{"couleurs": 2}`` effacerait les clics « Plus vives ». Le cran auto est à part,
    et le total ne dépasse pas +3."""
    import dataclasses

    from vhs_restore import pipeline
    from vhs_restore.advice import Advice, apply
    from vhs_restore.profiles import profile_for

    base = pipeline.Settings(profile_for("fidele", "video"), couleurs=2)
    s = apply(base, [Advice("couleurs",
                            "Les couleurs de la cassette ont pâli : elles seront ravivées.",
                            {"couleurs_auto": 2})])
    assert s.couleurs == 2 and s.couleurs_auto == 2          # les deux clics sont toujours là
    assert pipeline.crans_couleurs(s) == 3
    _, sat, _ = pipeline.reglages_image(s)
    assert abs(sat - (1 + pipeline.PAS_COULEURS * 3)) < 1e-9
    assert pipeline.crans_couleurs(dataclasses.replace(s, couleurs=3, couleurs_auto=2)) == 3
    assert pipeline.crans_couleurs(dataclasses.replace(s, couleurs=-2, couleurs_auto=2)) == 0
    assert pipeline.crans_couleurs(base) == 2                # sans conseil : seulement les clics


def _teinte(rgb):
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d < 1e-6:
        return 0.0
    if mx == r:
        return 60 * (((g - b) / d) % 6)
    if mx == g:
        return 60 * (((b - r) / d) + 2)
    return 60 * (((r - g) / d) + 4)


def _rgb_moyen(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path),
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    data = r.stdout
    n = len(data) // 3
    assert n > 0, r.stderr[-200:]
    return (sum(data[0::3]) / n, sum(data[1::3]) / n, sum(data[2::3]) / n)


def test_au_plus_deux_crans_rien_en_noir_et_blanc_ni_en_photo():
    from vhs_restore import pipeline
    from vhs_restore.profiles import profile_for

    assert crans_couleurs_palies(MediaInfo(Path("photo.jpg"), container="image",
                                           saturation_high=10, sathigh_moments=(10.0,) * 24)) == 0
    assert crans_couleurs_palies(MediaInfo(Path("nb.mkv"), saturation_high=2,
                                           sathigh_moments=(2.0,) * 24)) == 0
    # nettement pâle, une minute ou moins : un cran, pas deux
    assert crans_couleurs_palies(MediaInfo(Path("court.mkv"), duration=30, saturation_high=13)) == 1
    # un peu pâle sur un seul moment : trop incertain, rien
    assert crans_couleurs_palies(MediaInfo(Path("court.mkv"), duration=30, saturation_high=17)) == 0
    info = MediaInfo(Path("delave.mkv"), saturation_high=13, sathigh_moments=(13.0,) * 24)
    assert crans_couleurs_palies(info) == 2
    s = pipeline.Settings(profile_for("fidele", "video"), couleurs=2,
                          couleurs_auto=crans_couleurs_palies(info))
    assert s.couleurs == 2 and pipeline.crans_couleurs(s) == 3


def test_crans_des_scenes_realistes(tools, tmp_path):
    """Pièce ×0,55 → +2, pièce ×0,70 → +1. Le jardin délavé reste au niveau d'une pièce saine :
    rien. Neige, ciel gris, moitié délavée, noir et blanc : rien."""
    cas = {
        "piece": ([(PIECE, 90)], 0),
        "jardin": ([(JARDIN, 90)], 0),
        "piece055": ([(PIECE + ",eq=saturation=0.55", 90)], 2),
        "piece070": ([(PIECE + ",eq=saturation=0.70", 90)], 1),
        "jardin055": ([(JARDIN + ",eq=saturation=0.55", 90)], 0),
        "jardin070": ([(JARDIN + ",eq=saturation=0.70", 90)], 0),
        "neige": ([(NEIGE, 90)], 0),
        "ciel": ([(CIEL, 90)], 0),
        "moitie": ([(PIECE + ",eq=saturation=0.55", 45), (PIECE, 45)], 0),
        "nb": ([(PIECE + ",hue=s=0", 90)], 0),
        "court055": ([(PIECE + ",eq=saturation=0.55", 20)], 1),
        "court070": ([(PIECE + ",eq=saturation=0.70", 20)], 0),
    }
    for nom, (parties, crans) in cas.items():
        info = analyze(_film(tmp_path / f"{nom}.mkv", parties), tools)
        haut = info.sathigh_moments or (info.saturation_high,)
        assert crans_couleurs_palies(info) == crans, (nom, _mediane(haut), info.saturation_high)


def test_aplat_peau_ne_vire_pas_a_l_orange(tools, tmp_path):
    """Aplat 0xd2a082, avant et après deux crans. La teinte reste celle de la peau."""
    from vhs_restore import pipeline
    from vhs_restore.profiles import profile_for

    src = tmp_path / "peau.mkv"
    ff("-f", "lavfi", "-i", "color=c=0xd2a082:size=320x240:rate=25", "-t", "1",
       "-c:v", "ffv1", str(src))
    info = MediaInfo(src, width=320, height=240, fps=Fraction(25), duration=1,
                     dar=Fraction(4, 3), sar=Fraction(1), pix_fmt="yuv420p", scan="progressive")
    profil = dataclasses.replace(profile_for("fidele", "video"), denoise=None, despeckle=False,
                                 contrast=1.0, saturation=1.0, sharpen=0.0)
    avant_s = pipeline.Settings(profil, source="video", scan="progressive", restore_audio=False)
    apres_s = dataclasses.replace(avant_s, couleurs_auto=2)
    avant, apres = tmp_path / "avant.png", tmp_path / "apres.png"
    for reg, dest in ((avant_s, avant), (apres_s, apres)):
        ff("-i", str(src), "-vf", pipeline.filter_chain(info, reg), "-frames:v", "1",
           "-update", "1", str(dest))
    t0, t1 = _teinte(_rgb_moyen(tools.ffmpeg.path, avant)), _teinte(_rgb_moyen(tools.ffmpeg.path, apres))
    assert abs(t1 - t0) < 5, (t0, t1)


def _satavg(ffmpeg, path, debut=0.0, vf_avant=""):
    vf = "signalstats,metadata=print:key=lavfi.signalstats.SATAVG"
    if vf_avant:
        vf = vf_avant + "," + vf
    cmd = [ffmpeg, "-hide_banner", "-ss", f"{debut:.3f}", "-i", str(path), "-vf", vf,
           "-frames:v", "8", "-an", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    vals = sorted(float(x) for x in re.findall(r"SATAVG=([\d.]+)", r.stderr))
    assert vals, r.stderr[-400:]
    return vals[len(vals) // 2]


def test_image_avant_apres_et_film_meme_saturation(tools, tmp_path):
    """« Lumière et couleurs », l'avant / après et le film : écart de SATAVG ≤ 3.

    Jardin (saturation moyenne haute) avec 2 clics « Plus vives » et 2 crans de conseil :
    le total affiché est 3. Un cran oublié sur un seul des trois chemins dépasse 3 niveaux.
    """
    from vhs_restore import lumiere, pipeline
    from vhs_restore.profiles import profile_for

    src = _film(tmp_path / "jardin.mkv", [(JARDIN, 4)])
    info = analyze(src, tools)
    profil = profile_for("equilibre", "video")
    s = pipeline.Settings(profil, source="video", scan="progressive", restore_audio=False,
                          preset="ultrafast", couleurs=2, couleurs_auto=2)
    assert pipeline.crans_couleurs(s) == 3
    original, base = lumiere.faire_base(info, s, tools.ffmpeg.path, tmp_path / "base", 1.0, False)
    image = lumiere.composer(tools.ffmpeg.path, original, base, lumiere.valeurs_affichees(s),
                             tmp_path / "image.png")
    w, h = lumiere.taille(info, False)
    droite = tmp_path / "droite.png"
    ff("-i", str(image), "-vf", f"crop={w}:{h}:{w}:0", "-frames:v", "1", "-update", "1", str(droite))
    film = tmp_path / "film.mp4"
    pipeline.export(info, s, film, tools, start=1.0, duration=1.0)
    apercu = pipeline.make_preview(info, s, tools, tmp_path / "apercu", 1.0, duration=1.0)
    sat_image = _satavg(tools.ffmpeg.path, droite)
    sat_film = _satavg(tools.ffmpeg.path, film, vf_avant=f"scale={w}:{h}")
    sat_apercu = _satavg(tools.ffmpeg.path, apercu.restored, vf_avant=f"scale={w}:{h}")
    assert abs(sat_image - sat_film) <= 3, (sat_image, sat_film, sat_apercu)
    assert abs(sat_apercu - sat_film) <= 3, (sat_image, sat_film, sat_apercu)
    assert abs(sat_image - sat_apercu) <= 3, (sat_image, sat_film, sat_apercu)


def test_le_conseil_est_dit_et_la_case_decochée_ne_fait_rien(tools):
    """La phrase exacte, sans pourcentage. « Corriger aussi ces défauts, avec prudence » décochée :
    aucun cran en plus."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QScrollArea

    from vhs_restore.advice import PHRASE_COULEURS_PALIES, advise
    from vhs_restore.gui import MainWindow

    app = QApplication.instance() or QApplication([])
    win = MainWindow(tools)
    try:
        win.resize(1280, 641)
        win.show()
        info = MediaInfo(Path("cassette.mkv"), duration=90, width=320, height=240,
                         saturation_high=13, sathigh_moments=(13.0,) * 24)
        sain = MediaInfo(Path("piece.mkv"), duration=90, saturation_high=25, sathigh_moments=(25.0,) * 24)
        assert advise(sain) == [] or all(a.key != "couleurs" for a in advise(sain))
        tips = [a for a in advise(info) if a.key == "couleurs"]
        assert len(tips) == 1 and tips[0].text == PHRASE_COULEURS_PALIES
        assert "%" not in tips[0].text and tips[0].fix == {"couleurs_auto": 2}
        win.info = info
        win.advice = advise(info)
        win.s_advice.setChecked(True)
        assert win.s_advice.text() == "Corriger aussi ces défauts, avec prudence"
        assert any(PHRASE_COULEURS_PALIES in ligne for ligne in win._lignes_conseils())
        assert win.settings().couleurs_auto == 2
        win.assistant._ecrire_resume()
        assert PHRASE_COULEURS_PALIES in win.assistant.resume.text()
        win.s_advice.setChecked(False)
        assert win.settings().couleurs_auto == 0
        assert any("case décochée" in ligne and "pâli" in ligne for ligne in win._lignes_conseils())
        win.assistant._ecrire_resume()
        assert PHRASE_COULEURS_PALIES not in win.assistant.resume.text()
        app.processEvents()
        assert (win.width(), win.height()) == (1280, 641)
        for zone in win.findChildren(QScrollArea):
            if zone.isVisible():
                assert zone.horizontalScrollBar().maximum() == 0
    finally:
        win.close()


def test_film_d_une_minute_ou_moins_garde_le_seul_moment(tools, tmp_path):
    """Pas de moments à répartir : la mesure actuelle d'un seul moment, rien de plus."""
    info = analyze(_film(tmp_path / "court.mkv", [(PIECE, 30)]), tools)
    assert info.sathigh_moments == () and info.saturation_moments == ()
    assert info.saturation is not None and info.saturation_high is not None
    assert 20 <= info.saturation_high <= 30, info.saturation_high


def test_details_du_fichier_donnent_l_indice_de_couleur():
    """« Détails du fichier » montre l'indice (SATHIGH médian) : l'utilisateur le lit sur ses vraies
    cassettes et dit combien de clics « Plus vives » lui paraissent justes, pour régler les seuils."""
    from pathlib import Path as _P
    from vhs_restore.probe import MediaInfo

    def ligne(**kw):
        return MediaInfo(_P("cassette.avi"), **kw).summary()["Couleur"]

    assert ligne(saturation=10, saturation_high=25, sathigh_moments=(13.0,) * 24) == \
        "Couleurs pâlies — indice 13 : ravivées de 2 crans"
    assert ligne(saturation=10, saturation_high=25, sathigh_moments=(17.0,) * 24) == \
        "Couleurs pâlies — indice 17 : ravivées d'un cran"
    assert ligne(saturation=10, saturation_high=25, sathigh_moments=(25.0,) * 24) == "Couleur — indice 25"
    # moitié pâle seulement : rien de proposé, l'indice (médiane) est donné quand même
    assert ligne(saturation=10, saturation_high=25,
                 sathigh_moments=(13.0,) * 12 + (25.0,) * 12).startswith("Couleur — indice ")
    assert ligne(saturation=1, saturation_high=3) == "Noir et blanc probable"
    assert ligne(saturation=10, saturation_high=30) == "Couleur — indice 30"     # film court
    assert ligne(saturation=10) == "Couleur"
    assert ligne() == "Inconnue"
