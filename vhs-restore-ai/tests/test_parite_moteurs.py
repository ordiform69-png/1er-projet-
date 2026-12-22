"""Contrat de validation vidéo, sans prétendre exécuter un réseau neuronal."""
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace
import threading

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from vhs_restore import pipeline as p
from vhs_restore.gui import MainWindow
from vhs_restore.probe import MediaInfo
from vhs_restore.profiles import PROFILES
from vhs_restore.tools import Tool, Toolset, ToolError


@pytest.fixture
def cas(tmp_path):
    source = tmp_path / "source.mkv"
    source.touch()
    info = MediaInfo(path=source, has_audio=True, width=128, height=96, fps=Fraction(25),
                     duration=10, audio_rate=48000)
    outil = Tool("test", str(source))
    tools = Toolset(outil, outil, outil, deepfilter=outil, audio_filters=frozenset({"afftdn", "arnndn"}))
    return info, p.Settings(PROFILES["maximum"]), tools


@pytest.mark.parametrize("etat", ["absent", "refusé", "échec", "vide", "succès"])
def test_moteur(cas, tmp_path, monkeypatch, etat):
    info, s, tools = cas
    c = threading.Event()
    if etat in ("absent", "refusé"):
        tools.deepfilter = Tool("DF", None, problem=etat)
    def simuler(cmd, **kwargs):
        if kwargs["what"] == "DeepFilterNet":
            if etat == "échec":
                raise ToolError("erreur")
            (tmp_path / "son_df" / "son.wav").write_bytes(b"x" * (100 if etat == "succès" else 0))
    monkeypatch.setattr(p, "run", simuler)
    resultat = p._try_deepfilter(info, s, tools, tmp_path, None, None, c)
    assert bool(resultat) == (etat == "succès")
    vu = p.traitements(info, s, tools, motif_son=getattr(c, "repli_deepfilter", ""))
    assert vu.son == ("DeepFilterNet" if resultat else "afftdn")
    assert bool(vu.motif_son) == (not resultat)
    choix, outils = p.conserver(s, tools, vu)
    assert p.traitements(info, choix, outils).identite() == vu.identite()


@pytest.mark.parametrize("audio,silence,actif", [(False, False, True), (True, True, True), (True, False, False)])
def test_sans_alerte(cas, audio, silence, actif):
    info, s, tools = cas
    tools.deepfilter = Tool("DF")
    vu = p.traitements(replace(info, has_audio=audio, audio_silent=silence), replace(s, restore_audio=actif), tools)
    assert not vu.motif_son


def test_repli_rnnoise(cas):
    info, s, tools = cas
    tools.rnnoise_model = "test.rnnn"
    tools.deepfilter = Tool("DF")
    assert p.traitements(info, replace(s, use_rnnoise=True), tools).son == "RNNoise"
    tools.audio_filters = frozenset()
    assert p.traitements(info, s, tools).son == "sans débruitage"


def test_ia_declinee_pas_de_dialogue(cas, monkeypatch):
    info, s, tools = cas
    demande = replace(s, use_ai=True, resolution="2160")
    vu = p.traitements(info, replace(s, resolution="1080"), tools, demande=demande, motif_image="IA déclinée")
    win = SimpleNamespace(tools=tools, preview=SimpleNamespace(traitements=vu))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: pytest.fail("dialogue inutile"))
    choix, _, _ = MainWindow._valider_traitements(win, info, demande)
    assert not choix.use_ai and choix.resolution == "1080"
    assert demande.use_ai and demande.resolution == "2160"


@pytest.mark.parametrize("action", ["Annuler", "Conserver", "Nouvel"])
def test_choix_ecart(cas, action, monkeypatch):
    app = QApplication.instance() or QApplication([])
    info, s, tools = cas
    win = MainWindow.__new__(MainWindow)
    from PySide6.QtWidgets import QMainWindow
    QMainWindow.__init__(win)
    win.tools = tools
    win.preview = SimpleNamespace(traitements=p.traitements(info, s, tools))
    faits = []
    win.start_preview = lambda: faits.append("nouveau")
    def cliquer(box):
        next(b for b in box.buttons() if b.text().startswith(action)).click()
    monkeypatch.setattr(QMessageBox, "exec", cliquer)
    resultat = win._valider_traitements(info, replace(s, audio_offset_ms=50))
    assert faits == (["nouveau"] if action == "Nouvel" else [])
    if action == "Conserver":
        assert resultat[0].audio_offset_ms == 0
    else:
        assert resultat is None
    win.deleteLater()


def test_perte_moteur_et_changement_source(cas):
    info, s, tools = cas
    vu = p.traitements(info, s, tools)
    absent = replace(tools, deepfilter=Tool("DF"))
    assert p.traitements(info, s, absent).identite() != vu.identite()
    info.path.write_bytes(b"remplacement")
    assert p.traitements(info, s, tools).identite() != vu.identite()


def test_echec_pendant_export(cas, tmp_path, monkeypatch):
    info, s, tools = cas
    c = threading.Event()
    c.attendu = p.traitements(info, s, tools)
    monkeypatch.setattr(p, "_try_deepfilter", lambda *args: None)
    cible = tmp_path / "final.mp4"
    with pytest.raises(ToolError, match="DeepFilterNet"):
        p.export(info, s, cible, tools, cancel=c)
    assert not cible.exists()


@pytest.mark.parametrize("voie", ["ia", "film", "poussieres", "bande"])
def test_coupe_interne_incompatible(cas, tmp_path, voie):
    info, s, tools = cas
    s = replace(s, use_ai=voie == "ia", dust=voie == "poussieres", tape_noise=voie == "bande",
                source="film" if voie == "film" else "video", playback_fps=Fraction(24))
    with pytest.raises(ToolError, match="milieu"):
        p.export(info, s, tmp_path / "sortie.mp4", tools, passages=[(0, 3), (6, 10)])
    assert not list(tmp_path.glob("*.mp4"))


def test_reprise_isole_les_moteurs(cas):
    from vhs_restore import reprise
    info, s, tools = cas
    a = p.traitements(info, s, tools)
    b = p.traitements(info, s, tools, motif_son="échec")
    assert reprise.calculer_cle(info, a.pour_reprise(s), [(0, 10)]) != reprise.calculer_cle(
        info, b.pour_reprise(s), [(0, 10)])


def test_absence_ia_et_retour(cas):
    info, s, tools = cas
    demande = replace(s, use_ai=True, resolution="2160")
    c = threading.Event()
    absent = replace(tools, realesrgan=Tool("Real-ESRGAN"))
    choix = p.essayer_ia(info, demande, absent, 10, None, c, None, apercu=True)
    vu = p.traitements(info, choix, absent, demande=c.demande, motif_image=c.motif_image)
    assert vu.image == "FFmpeg" and vu.taille[1] == 1080 and vu.demande.use_ai
    assert not p.conserver(demande, tools, vu)[0].use_ai
    assert p.traitements(info, demande, tools).identite() != p.traitements(info, demande, absent).identite()


def test_controle_final(cas):
    info, s, tools = cas
    c = threading.Event()
    vu = p.traitements(info, s, tools)
    c.controle_export = (info, s, tools, vu)
    p._verifier_avant_livraison(c)
    tools.deepfilter = Tool("DeepFilterNet")
    with pytest.raises(ToolError, match="moteur"):
        p._verifier_avant_livraison(c)
