"""n°22 (E) : ce que le bot ne pouvait pas faire à l'écran (`gui.py`, hors de son périmètre).

- « Arrêter » pendant la séparation : l'écran dit ce qui a été effacé, ou ce qui reste (E3) ;
- disque dont le format est illisible et film de plus de 4 Go : un avertissement avant de
  lancer, jamais un refus (E4) ;
- « Dérive » : la bulle ne promet plus que la hauteur des voix est conservée (le son est
  rééchantillonné, E1 : elle bouge d'un cheveu, inaudible).
"""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from vhs_restore import pipeline  # noqa: E402
from vhs_restore.gui import MainWindow  # noqa: E402
from vhs_restore.tools import Cancelled  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def attendre(app, win):
    while win.worker is not None and win.worker.isRunning():
        app.processEvents()
        win.worker.wait(20)
    for _ in range(5):
        app.processEvents()


def test_arret_de_la_separation_dit_ce_qui_reste(app, tools, monkeypatch):
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    win = MainWindow(tools)
    try:
        phrase = "Arrêté. Votre film n'a pas été modifié, et aucun film séparé n'a été gardé."

        def separer(_cancel, _progress):
            raise Cancelled(phrase)

        win._launch(separer, lambda _r: None, job="separation")
        attendre(app, win)
        assert win.status.text().replace(" ", " ") == phrase
        # un autre travail arrêté garde son message habituel
        win._launch(lambda c, p: (_ for _ in ()).throw(Cancelled()), lambda _r: None, job="vides")
        attendre(app, win)
        assert win.status.text() == "Arrêté. Votre film n'a pas été modifié."
    finally:
        win.close()


def test_disque_illisible_avertit_avant_de_lancer(app, tools, samples, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    vus = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: vus.append(a[2]) or 0)
    avertissement = ("Le film restauré devrait faire environ 5,2 Go. Le format du disque de sortie "
                     "n'a pas pu être lu (lecteur réseau ?).")
    monkeypatch.setattr(pipeline, "check_fat32", lambda *a, **k: avertissement)
    win = MainWindow(tools)
    try:
        win.load_file(str(samples["pal_tff"]))
        attendre(app, win)
        win.out_edit.setText(str(tmp_path))
        lances = []
        monkeypatch.setattr(win, "_launch", lambda fn, done, job="": lances.append(job))
        win.start_export()
        assert vus and vus[-1].replace(" ", " ") == avertissement
        assert lances == ["export"]                 # prévenu, jamais refusé : le travail part
    finally:
        win.close()


def test_bulle_de_derive_ne_promet_plus_la_hauteur(app, tools):
    win = MainWindow(tools)
    try:
        bulle = win.drift_spin.toolTip()
        assert "hauteur des voix est conservée" not in bulle
        assert "très légèrement accéléré" in bulle
    finally:
        win.close()
