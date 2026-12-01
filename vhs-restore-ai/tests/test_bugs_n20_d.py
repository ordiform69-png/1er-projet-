"""Bugs n°20, agent D (Windows, fichiers, disque). Disque de format inconnu : corrigé en n°22 (E4).

Chaque test décrit le comportement attendu après correction. Aujourd'hui le défaut
existe encore : le test échoue, d'où xfail(strict=True).
"""
from __future__ import annotations

import inspect
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from vhs_restore import ergonomie, gui, installer, tools as tools_mod
from vhs_restore.pipeline import check_fat32, systeme_de_fichiers
from vhs_restore.probe import MediaInfo
from vhs_restore.profiles import profile_for
from vhs_restore.pipeline import Settings


def test_verrou_reserve_orphelin_ne_bloque_pas_le_nom(tmp_path):
    """Un arrêt brutal laisse « .noel.mp4.reserve ». Le film n'existe pas, le nom doit rester disponible."""
    dest = tmp_path / "noel.mp4"
    (tmp_path / ".noel.mp4.reserve").touch()
    with tools_mod.reserver_sorties(dest, lambda _c: []) as choisi:
        assert choisi == dest


def test_verifier_chemin_annonce_la_longueur_reelle(tmp_path, monkeypatch):
    """Windows : on refuse dès 250 caractères. Le nombre annoncé doit être celui du chemin résolu."""
    monkeypatch.setattr(tools_mod, "IS_WIN", True)
    # Un dossier de 243 caractères, donc un film de 254 : dans la zone où le logiciel refuse déjà
    # (250) et où Windows sait encore créer le dossier. Sans les chemins longs (réglage par défaut
    # d'un PC, pas des machines de GitHub), Windows ne crée aucun dossier de plus de 247 caractères.
    cible = 243
    long = tmp_path
    while len(str(long)) < cible:
        long = long / ("d" * min(max(cible - len(str(long)) - 1, 1), 50))
    long.mkdir(parents=True)
    monkeypatch.chdir(long)
    rel = Path("sortie.mp4")
    assert len(str(rel)) < 20
    assert len(str(rel.resolve())) >= 250
    with pytest.raises(tools_mod.ToolError) as exc:
        tools_mod.verifier_chemin(rel)
    n = len(str(rel.resolve()))
    assert f"{n} caractères" in str(exc.value)


def test_disque_plein_ffmpeg_explique_la_place():
    """FFmpeg, en cours de route, dit « No space left on device ». Le père doit lire que le disque est plein."""
    clair, _ = ergonomie.expliquer(
        "FFmpeg (export) a échoué (code 1).\n"
        "Error while writing video frame: No space left on device"
    )
    bas = clair.lower()
    assert "place" in bas or "disque" in bas
    assert "n'est plus là" not in bas


def _vivant(pid: int) -> bool:
    """Le processus tourne-t-il encore ? Sans le tuer (sous Windows, os.kill(pid, 0) le tue)."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            k.GetExitCodeProcess(h, ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:  # un zombie (fini, pas encore ramassé) ne compte pas
        etat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        return etat != "Z"
    except (OSError, IndexError):
        return True


def _tuer(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
        return
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


@pytest.mark.xfail(strict=True, reason=(
    "FFmpeg lancé par un Popen nu survit à la mort du processus père. n°22 (E5) : tools rattache chaque FFmpeg à un Job Object sous Windows ; ce test-ci, non lancé (Windows), garde son xfail. Voir test_son_n22.py : chemin Windows vérifié avec kernel32 remplacé, et test réel Windows."))
def test_ffmpeg_meurt_avec_le_processus_qui_l_a_lance(tools):
    """Même Popen que tools.run (CREATE_NO_WINDOW, pas d'objet Job, pas de PDEATHSIG).

    Sous Windows, « Fin de tâche » sur l'exe laisse FFmpeg écrire et verrouiller le résultat.
    Ici : le père fait os._exit sans terminate() ; FFmpeg ne doit plus être vivant.

    Le FFmpeg du test s'arrête de lui-même après 30 s (-re, d=30) et il est tué à la fin quoi qu'il
    arrive : l'ancienne version (os.fsync sur un tube) plantait avant de donner le numéro, et
    laissait à chaque lancement un FFmpeg sans fin qui ralentissait toute la machine.
    """
    ffmpeg = tools.ffmpeg.path
    code = r"""
import os, sys, subprocess
flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
proc = subprocess.Popen(
    [sys.argv[1], "-hide_banner", "-nostdin", "-loglevel", "error",
     "-re", "-f", "lavfi", "-i", "nullsrc=s=64x64:r=1:d=30", "-f", "null", "-"],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=flags,
)
os.write(1, str(proc.pid).encode("ascii"))
os._exit(0)
"""
    aide = subprocess.run(
        [sys.executable, "-c", code, ffmpeg],
        capture_output=True, timeout=10, check=True,
    )
    pid = int(aide.stdout.decode().strip())
    try:
        time.sleep(0.4)
        assert _vivant(pid) is False
    finally:
        _tuer(pid)


def test_atexit_efface_les_dossiers_temporaires_de_la_fenetre(tools):
    """Fermeture par interruption (Ctrl+C, fin du processus) : closeEvent peut ne pas passer.

    Les dossiers vhsrestore_apercu_* et vhsrestore_lumiere_* doivent partir avec atexit.
    """
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    if getattr(gui._eteindre_a_la_sortie, "_fait", False):
        del gui._eteindre_a_la_sortie._fait
    win = gui.MainWindow(tools)
    apercu = Path(win.preview_dir)
    lum = Path(win.lumiere.dossier)
    assert apercu.is_dir() and lum.is_dir()
    try:
        gui._eteindre_a_la_sortie()
        assert not apercu.exists()
        assert not lum.exists()
    finally:
        if hasattr(gui._eteindre_a_la_sortie, "_fait"):
            del gui._eteindre_a_la_sortie._fait
        try:
            win.lumiere.fermer()
        except Exception:
            pass
        shutil.rmtree(apercu, ignore_errors=True)
        shutil.rmtree(lum, ignore_errors=True)
        try:
            win.close()
        except Exception:
            pass


def test_extraction_7z_demande_l_utf8_comme_la_liste():
    """Un dossier d'installation avec accent (C:\\Users\\Gérard\\…) : 7-Zip sous Windows
    interprète -o… selon la page de code s'il n'a pas -sccUTF-8."""
    source = inspect.getsource(installer._extraire_7z)
    # La commande « l » l'a déjà ; la commande « x » doit l'avoir aussi.
    assert source.count("-sccUTF-8") >= 2


def test_fat32_reseau_inconnu_est_traite_comme_un_risque(monkeypatch, tmp_path):
    """systeme_de_fichiers renvoie "" si GetVolumeInformationW échoue (lecteur réseau).

    Un film de 3 h peut alors dépasser 4 Go sur un partage FAT32, sans avertissement.
    n°22 (E4) : on prévient, sans jamais refuser (un disque réseau NTFS est courant).
    """
    info = MediaInfo(path=tmp_path / "cassette.mpg", has_audio=True, duration=3 * 3600,
                     width=720, height=576)
    s = Settings(profile_for("equilibre"))
    monkeypatch.setattr("vhs_restore.pipeline.systeme_de_fichiers", lambda _p: "")
    avertissement = check_fat32(info, s, tmp_path)          # aucun refus
    assert avertissement and "4 Go" in avertissement and "FAT32" in avertissement
    assert "réseau" in avertissement
