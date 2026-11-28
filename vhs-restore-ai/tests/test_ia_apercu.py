"""Vérifications des traitements IA réellement effectués."""

import dataclasses
import pytest

from test_calage_apercu_export import _ecarts, reperes
from vhs_restore import pipeline
from vhs_restore.probe import analyze
from vhs_restore.profiles import PROFILES


def test_deepfilter_conserve_les_reperes(reperes, tools, tmp_path):
    if not tools.deepfilter.ok:
        pytest.skip("DeepFilterNet absent")
    info = analyze(reperes, tools)
    s = pipeline.Settings(PROFILES["maximum"])
    wav = pipeline._try_deepfilter(info, s, tools, tmp_path, 0, 8, None)
    assert wav is not None
    import subprocess
    film = tmp_path / "repere.mkv"
    subprocess.run([tools.ffmpeg.path, "-v", "error", "-i", str(reperes), "-i", str(wav),
                    "-map", "0:v", "-map", "1:a", "-c:v", "ffv1", "-c:a", "copy", "-t", "8", str(film)], check=True)
    # Même conteneur et horloge vidéo pour les deux pistes.
    avant = tmp_path / "source.mkv"
    subprocess.run([tools.ffmpeg.path, "-v", "error", "-i", str(reperes), "-i",
                    str(tmp_path / "son_source.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "ffv1", "-c:a", "copy", "-t", "8", str(avant)], check=True)
    ref, traite = _ecarts(avant), _ecarts(film)
    communs = ref.keys() & traite.keys()
    assert len(communs) >= 2
    assert max(abs(traite[t] - ref[t]) for t in communs) <= 5


@pytest.mark.parametrize("etat", ["absent", "refuse", "en-erreur"])
def test_repli_visible_dans_apercu_et_bilan(etat, tools, samples, tmp_path, monkeypatch):
    from dataclasses import replace
    import sys
    from test_apercu_perime import wait
    from PySide6.QtWidgets import QApplication, QMessageBox
    from vhs_restore.gui import MainWindow
    from vhs_restore.tools import Tool

    app = QApplication.instance() or QApplication([])
    # Python quitte en erreur sur les options du binaire DeepFilterNet.
    outil = Tool("DeepFilterNet", None if etat == "absent" else sys.executable,
                 problem="Accès refusé" if etat == "refuse" else "")
    outils = replace(tools, deepfilter=outil)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    win = MainWindow(outils)
    try:
        win.load_file(str(samples["pal_tff"]))
        wait(app, win)
        win.profile_buttons["maximum"].setChecked(True)
        win.ai_check.setChecked(False)
        win.audio_check.setChecked(True)
        win.out_edit.setText(str(tmp_path))
        win.start_preview()
        wait(app, win)
        message = "DeepFilterNet indisponible. Le nettoyage habituel a été utilisé."
        assert win.preview is not None
        statut = win.status.text().replace("\u00a0", " ")
        assert (message in statut) == (etat != "absent")
        assert statut.startswith("Aperçu prêt (extrait de ")
        assert "Comparez avec les boutons « Avant » et « Après »." in statut
        assert "Durée estimée" in statut
        win.start_export()
        wait(app, win)
        assert win._fini_fichier.is_file()
        assert (message in win.s_fini_texte.text()) == (etat != "absent")
    finally:
        win.close()


def test_apercu_sans_ia_annonce_le_choix(tools, samples, monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace
    import time
    from test_apercu_perime import wait
    from PySide6.QtWidgets import QApplication, QMessageBox
    from vhs_restore.gui import MainWindow, Worker
    from vhs_restore.tools import Tool

    app = QApplication.instance() or QApplication([])
    win = MainWindow(replace(tools, realesrgan=Tool("Real-ESRGAN", tools.ffmpeg.path),
                             deepfilter=Tool("DeepFilterNet", "refuse", problem="Accès refusé")))
    secondes = [0]
    demandes = []

    def mesure(moteur, src, dst, cancel=None):
        secondes[0] += 9 * len(list(src.glob("*.png")))

    def sans(worker, estimation, *args):
        demandes.append(estimation)
        return "sans"

    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(Worker, "demander_ia", sans)
    monkeypatch.setattr(pipeline.RealEsrganUpscaler, "upscale_dir", mesure)
    monkeypatch.setattr(pipeline, "time", SimpleNamespace(monotonic=lambda: time.monotonic() + secondes[0]))
    try:
        win.resize(1280, 641)
        win.show()
        win.set_taille_texte(150, annoncer=False)
        win.load_file(str(samples["pal_tff"]))
        wait(app, win)
        win.profile_buttons["maximum"].setChecked(True)
        win.audio_check.setChecked(True)
        win.ai_check.setChecked(True)
        win.start_preview()
        wait(app, win)
        assert demandes and demandes[0] > 120
        assert win.ai_check.isChecked()
        assert win.compare.after_label == "APRÈS (sans IA)"
        statut = win.status.text().replace("\u00a0", " ")
        assert statut.startswith("Aperçu prêt (extrait de ")
        assert "Comparez avec les boutons « Avant » et « Après »." in statut
        assert "Durée estimée" in statut
        assert "Aperçu sans agrandissement IA." in statut
        assert "DeepFilterNet indisponible." in statut
        assert win.status.height() >= win.status.heightForWidth(win.status.width())
        assert (win.width(), win.height()) == (1280, 641)
    finally:
        win.close()


@pytest.fixture
def outils_ia(tmp_path, monkeypatch):
    """Même contrat que l'exécutable portable : dossier de PNG en entrée et en sortie."""
    import os
    import sys
    from vhs_restore.tools import detect_tools

    script = tmp_path / "agrandir.py"
    script.write_text("""import subprocess, sys
from pathlib import Path
src = Path(sys.argv[sys.argv.index('-i') + 1])
dst = Path(sys.argv[sys.argv.index('-o') + 1])
subprocess.run(['ffmpeg', '-v', 'error', '-i', str(src / '%08d.png'),
                '-vf', 'scale=iw*4:ih*4', '-threads', '1', '-start_number', '0',
                str(dst / '%08d.png')], check=True)
""", encoding="utf-8")
    if os.name == "nt":
        exe = tmp_path / "agrandir.cmd"
        exe.write_text(f'@"{sys.executable}" "{script}" %*\n')
    else:
        exe = script
        exe.write_text(f"#!{sys.executable}\n" + script.read_text())
        exe.chmod(0o755)
    model = tmp_path / "models" / "realesrgan-x4plus.param"
    model.parent.mkdir()
    model.touch()
    monkeypatch.setenv("VHSRA_REALESRGAN", str(exe))
    outils = detect_tools()
    assert outils.ai_available
    return outils


def test_ia_garde_chaque_image_des_paquets(outils_ia, tmp_path, monkeypatch):
    import subprocess
    from conftest import ff

    # Huit bandes codent en binaire le numéro de chaque image.
    src = tmp_path / "numeros.avi"
    ff("-f", "lavfi", "-i", "nullsrc=s=64x48:r=25,geq=lum='32+180*mod(trunc(N/pow(2,trunc(X/8))),2)':cb=128:cr=128",
       "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "5.24",
       "-c:v", "mpeg2video", "-c:a", "pcm_s16le", str(src))
    def numeros(film):
        donnees = subprocess.check_output([outils_ia.ffmpeg.path, "-v", "error", "-i", str(film),
                                          "-an", "-vf", "scale=64:48", "-fps_mode", "passthrough",
                                          "-pix_fmt", "gray", "-f", "rawvideo", "-"])
        return [sum((donnees[i + 24*64 + 8*b + 4] > 128) << b for b in range(8))
                for i in range(0, len(donnees), 64*48)]

    reference, tailles = [], []
    agrandir = pipeline.RealEsrganUpscaler.upscale_dir
    def compter(moteur, entree, sortie, **kwargs):
        if not reference:
            reference.extend(numeros(entree.parent / "inter.mkv"))
        tailles.append(len(list(entree.glob("*.png"))))
        return agrandir(moteur, entree, sortie, **kwargs)

    monkeypatch.setattr(pipeline.RealEsrganUpscaler, "upscale_dir", compter)
    info = analyze(src, outils_ia)
    s = pipeline.Settings(PROFILES["equilibre"], resolution="96", use_ai=True)
    film = pipeline.export(info, s, tmp_path / "film.mp4", outils_ia)
    assert reference == list(range(131))
    assert tailles == [60, 60, 11]
    # Référence : l'export normal, image par image. FFmpeg 6.1 y ajoute une première image en
    # double pour combler 0 → 0,04 s (la source décodée commence à 0,04 s), FFmpeg 7.1 non :
    # le chemin de l'IA doit faire exactement pareil, quelle que soit la version.
    normal = pipeline.export(info, dataclasses.replace(s, use_ai=False), tmp_path / "normal.mp4", outils_ia)
    avec_ia = numeros(film)
    assert avec_ia == numeros(normal)
    sans_doublons = [n for i, n in enumerate(avec_ia) if i == 0 or n != avec_ia[i - 1]]
    assert sans_doublons == reference                    # aucune image perdue ni décalée


@pytest.fixture(scope="module", params=["avi", "mkv"])
def court_a_reperes(request, reperes, tmp_path_factory):
    from conftest import ff

    ext = request.param
    film = tmp_path_factory.mktemp(ext) / ("court." + ext)
    ff("-i", str(reperes), "-t", "8", "-vf", "scale=64:48",
       "-c:v", "mpeg2video" if ext == "avi" else "ffv1", "-c:a", "pcm_s16le", str(film))
    return film


@pytest.mark.parametrize("derive,retard", [(0, 0), (400, 0), (-400, 0), (0, 80)])
def test_calage_ia_comme_export_normal(court_a_reperes, derive, retard, outils_ia, tmp_path):
    from dataclasses import replace

    info = analyze(court_a_reperes, outils_ia)
    s = pipeline.Settings(PROFILES["equilibre"], resolution="96", audio_drift_ms_per_min=derive,
                          audio_offset_ms=retard)
    mesures = {}
    for ia in (False, True):
        choix = replace(s, use_ai=ia)
        cible = tmp_path / f"film-{ia}.mp4"
        pipeline.export(info, choix, cible, outils_ia)
        mesures[ia, "film"] = _ecarts(cible)
        for debut in (0, 4):
            extrait = pipeline.make_preview(info, choix, outils_ia, tmp_path / f"ap-{ia}-{debut}", debut, 2)
            mesures[ia, debut] = _ecarts(extrait.restored, debut)
    for passage in ("film", 0, 4):
        avant, apres = mesures[False, passage], mesures[True, passage]
        assert avant and avant.keys() == apres.keys()
        erreurs = [abs(avant[t] - apres[t]) for t in avant]
        print(court_a_reperes.suffix, derive, retard, passage, "écart maximal", max(erreurs))
        assert max(erreurs) <= 5
        if passage != "film":
            film_normal = mesures[False, "film"]
            assert all(abs(valeur - film_normal[t]) <= 5 for t, valeur in apres.items()), (apres, film_normal)


@pytest.mark.parametrize("profil", ["maximum", "equilibre"])
@pytest.mark.parametrize("ia", [False, True])
def test_volume_maximum_semblable_apres_chauffe(ia, profil, outils_ia, tmp_path):
    """Les différences de gain au début et à la fin du passage doivent rester sous 1 dB."""
    import math
    import subprocess
    from array import array
    from conftest import ff

    tools = outils_ia
    src = tmp_path / "parole.mkv"
    # Bouffées harmoniques et pauses, d'abord faibles, puis fortes, sur un souffle stable.
    ff("-f", "lavfi", "-i", "color=s=96x72:r=25", "-f", "lavfi", "-i",
       "aevalsrc='if(lt(mod(t,0.5),0.3),if(lt(mod(t,4),2),0.04,0.4)"
       "*(sin(2*PI*180*t)+0.4*sin(2*PI*360*t)),0)':s=48000",
       "-f", "lavfi", "-i", "anoisesrc=a=0.025:r=48000:seed=83",
       "-filter_complex", "[1:a][2:a]amix=inputs=2[a]", "-map", "0:v", "-map", "[a]",
       "-t", "16", "-c:v", "ffv1", "-c:a", "pcm_s16le", str(src))
    info = analyze(src, tools)
    # « equilibre » (le profil conseillé) a aussi le gain dynamique : sans contexte, l'aperçu
    # sortait environ 10 dB plus faible que le film (mesuré par Claude).
    s = pipeline.Settings(PROFILES[profil], resolution="96", use_ai=ia)
    apercu = pipeline.make_preview(info, s, tools, tmp_path / "aperçu", 4, 6)
    film = pipeline.export(info, s, tmp_path / "film.mp4", tools)

    def echantillons(fichier):
        son = subprocess.check_output([tools.ffmpeg.path, "-v", "error", "-i", str(fichier),
                                      "-map", "0:a", "-ar", "48000", "-ac", "1", "-f", "f32le", "-"])
        return array("f", son)

    a, b = echantillons(apercu.restored), echantillons(film)
    for instant in (0.5, 2, 5):
        for debut, fin in ((0.05, 0.25), (0.38, 0.48)):
            m, n = round((instant + debut)*48000), round((instant + fin)*48000)
            x, y = a[m:n], b[4*48000+m:4*48000+n]
            assert len(x) == len(y) == n-m
            ecart = 10 * math.log10(sum(v*v for v in x) / sum(v*v for v in y))
            assert abs(ecart) < 1, (instant, debut, ecart)
