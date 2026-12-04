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


# ---------------------------------------------------------------- 2. raccords des passages gardés
def _bips_et_eclairs(chemin):
    """Instants (s) des débuts de bip (1 ms près) et des éclairs (image exacte)."""
    import re
    import subprocess
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(chemin), "-filter_complex",
                        "[0:v:0]signalstats,metadata=print:key=lavfi.signalstats.YAVG[v];"
                        "[0:a:0]silencedetect=n=-30dB:d=0.2[a]", "-map", "[v]", "-map", "[a]",
                        "-f", "null", "-"], capture_output=True, text=True)
    eclairs, prec = [], False
    for t, y in re.findall(r"pts_time:([\d.]+)\s*\n[^\n]*?lavfi\.signalstats\.YAVG=([\d.]+)", r.stderr):
        clair = float(y) > 128
        if clair and not prec:
            eclairs.append(float(t))
        prec = clair
    return [float(t) for t in re.findall(r"silence_end: ([\d.]+)", r.stderr)], eclairs


@pytest.mark.parametrize("profil,preset", [("fidele", "ultrafast"), ("equilibre", "medium")])
def test_douze_coupes_le_dernier_bip_reste_a_l_heure(profil, preset, tools, tmp_path):
    """26 s, un éclair et un bip (30 ms) à chaque seconde + 0,2 s. On garde [0,1], [2,3]… [24,25] :
    13 passages, 12 coupes, 13 s. Le bip du passage k doit tomber à k + 0,2 s.
    Avant (n°20) : environ 3 ms de retard par raccord, dernier bip 54 ms trop tard. Mesuré en n°22
    sur la base : +32 ms en « ultrafast » (sans images B) ; avec les images B du réglage par
    défaut (« medium »), +24 ms PAR raccord (+310 ms au dernier bip) et l'image 21 ms en retard."""
    import dataclasses
    from conftest import ff
    src = tmp_path / "reperes.mp4"
    ff("-f", "lavfi", "-i",
       "color=c=0x202020:s=320x240:r=25:d=26,"
       "drawbox=x=0:y=0:w=iw:h=ih:c=white:t=fill:enable='between(mod(t\\,1)\\,0.19\\,0.21)'",
       "-f", "lavfi", "-i",
       "aevalsrc='0.7*sin(2*PI*2000*t)*gte(mod(t\\,1)\\,0.2)*lt(mod(t\\,1)\\,0.23)':s=48000:d=26",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(src))
    info = dataclasses.replace(analyze(src, tools), scan="progressive")
    s = pipeline.Settings(PROFILES[profil], preset=preset, crf=30, scan="progressive")
    passages = [(2.0 * k, 2.0 * k + 1) for k in range(13)]
    out = pipeline.export(info, s, tmp_path / "coupes.mp4", tools, passages=passages)
    # Le son compté en ÉCHANTILLONS décodés (comme un lecteur le joue), pas en horodatages :
    # silencedetect suit les horodatages du conteneur et ne voyait aucun retard.
    from test_bugs_n20_a import _bips
    bips = _bips(tools.ffmpeg.path, out, ecart_min=0.5)
    _, eclairs = _bips_et_eclairs(out)
    assert len(bips) == 13 and len(eclairs) == 13, (len(bips), len(eclairs), bips[-3:], eclairs[-3:])
    son = [(b - (k + 0.2)) * 1000 for k, b in enumerate(bips)]
    image = [(e - (k + 0.2)) * 1000 for k, e in enumerate(eclairs)]
    print(f"\n[mesure raccords {profil}, {preset}] bip − attendu : premier {son[0]:+.1f} ms, dernier {son[-1]:+.1f} ms "
          f"(pire {max(son, key=abs):+.1f}) ; éclairs de {min(image):+.0f} à {max(image):+.0f} ms")
    assert max(abs(e) for e in image) <= 20, image             # l'image reste à sa place (± ½ image)
    assert abs(son[-1]) <= 10, son
    assert max(abs(e) for e in son) <= 10, son


# ---------------------------------------------------------------- 3. « Arrêter » pendant la séparation
def _cassette(tmp_path):
    from conftest import ff
    src = tmp_path / "cassette.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=14,noise=alls=10:allf=t",
       "-f", "lavfi", "-i", "sine=f=330:d=14",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(src))
    return src


def _separer_puis_arreter(tools, src, dossier, films, noms, au_film):
    import threading
    from vhs_restore import partage
    from vhs_restore.tools import Cancelled
    cancel = threading.Event()

    def progres(_f, message):
        if f"Film {au_film}" in message:
            cancel.set()

    with pytest.raises(Cancelled) as arret:
        partage.separer(tools.ffmpeg.path, src, films, noms, True, dossier=dossier, cancel=cancel,
                        progress=progres, duree=14.0)
    return str(arret.value)


def test_arreter_au_troisieme_film_efface_les_deux_premiers(tools, tmp_path):
    """Avant : les films terminés restaient, l'écran disait « Votre film n'a pas été modifié »."""
    src = _cassette(tmp_path)
    dossier = tmp_path / "sorties"
    dossier.mkdir()
    (dossier / "Anniversaire.mp4").write_bytes(b"film d'avant")   # pas de cette séparation : gardé
    message = _separer_puis_arreter(tools, src, dossier, [(0.0, 2.0), (2.0, 4.0), (4.0, 14.0)],
                                    ["Noël 1988", "Vacances", "Mariage"], 3)
    assert sorted(f.name for f in dossier.iterdir()) == ["Anniversaire.mp4"]
    assert message == "Arrêté. Votre film n'a pas été modifié, et aucun film séparé n'a été gardé."
    assert src.is_file()


def test_arreter_pendant_le_dernier_film_meme_si_ffmpeg_a_fini(tools, tmp_path, monkeypatch):
    """PC rapide : FFmpeg termine le dernier film avant d'avoir vu « Arrêter ». La séparation doit
    quand même s'arrêter et tout effacer (avant : elle rendait les films, une fois sur deux ici,
    toujours sur le PC de l'utilisateur)."""
    from vhs_restore import partage
    vrai_run = partage.run
    # FFmpeg ne voit jamais l'arrêt : c'est exactement ce qui arrive quand il a déjà fini
    monkeypatch.setattr(partage, "run", lambda cmd, cancel=None, **k: vrai_run(cmd, cancel=None, **k))
    src = _cassette(tmp_path)
    dossier = tmp_path / "sorties"
    dossier.mkdir()
    message = _separer_puis_arreter(tools, src, dossier, [(0.0, 2.0), (2.0, 14.0)], ["Noël 1988", "Vacances"], 2)
    assert list(dossier.iterdir()) == []
    assert message == "Arrêté. Votre film n'a pas été modifié, et aucun film séparé n'a été gardé."


def test_arreter_dit_exactement_le_film_qui_reste(tools, tmp_path, monkeypatch):
    """Un film séparé ouvert dans un lecteur ne peut pas être effacé (Windows) : la phrase le nomme."""
    from vhs_restore import partage
    src = _cassette(tmp_path)
    dossier = tmp_path / "sorties"
    dossier.mkdir()
    vrai = partage.effacer
    monkeypatch.setattr(partage, "effacer",
                        lambda p: None if str(p).endswith("Noël 1988.mp4") else vrai(p))
    message = _separer_puis_arreter(tools, src, dossier, [(0.0, 2.0), (2.0, 4.0), (4.0, 14.0)],
                                    ["Noël 1988", "Vacances", "Mariage"], 3)
    assert sorted(f.name for f in dossier.iterdir()) == ["Noël 1988.mp4"]
    assert message == ("Arrêté. Votre film n'a pas été modifié. Ce film séparé n'a pas pu être effacé "
                       f"(ouvert dans un autre programme ?) : « Noël 1988.mp4 », dans le dossier {dossier}.")


# ---------------------------------------------------------------- 4. disque de format inconnu, film > 4 Go
@pytest.mark.parametrize("heures", [3, 10])
def test_disque_inconnu_avertit_sans_jamais_refuser(heures, monkeypatch, tmp_path):
    """Lecteur réseau (format illisible) : avertissement, jamais un refus. FAT32 lu : refus, comme avant."""
    from fractions import Fraction
    from vhs_restore.probe import MediaInfo
    from vhs_restore.tools import ToolError
    info = MediaInfo(path=tmp_path / "cassette.mpg", has_audio=True, duration=heures * 3600,
                     fps=Fraction(25), width=720, height=576)
    s = pipeline.Settings(PROFILES["equilibre"])
    monkeypatch.setattr(pipeline, "systeme_de_fichiers", lambda _p: "")
    avertissement = pipeline.check_fat32(info, s, tmp_path)
    assert avertissement.startswith("Le film restauré devrait faire environ "), avertissement
    assert "n'a pas pu être lu (lecteur réseau ?)" in avertissement
    assert "Sur un disque réseau ou NTFS, il n'y a rien à faire." in avertissement
    court = pipeline.check_fat32(dataclasses_replace(info, duration=1800), s, tmp_path)
    assert court is None                                        # 30 min : moins de 4 Go, rien à dire
    monkeypatch.setattr(pipeline, "systeme_de_fichiers", lambda _p: "NTFS")
    assert pipeline.check_fat32(info, s, tmp_path) is None
    monkeypatch.setattr(pipeline, "systeme_de_fichiers", lambda _p: "FAT32")
    with pytest.raises(ToolError, match="FAT32"):
        pipeline.check_fat32(info, s, tmp_path)


def dataclasses_replace(obj, **kw):
    import dataclasses
    return dataclasses.replace(obj, **kw)


# ---------------------------------------------------------------- 5. Job Object (Windows)
class _Kernel32Factice:
    """kernel32 remplacé : on note ce que le chemin Windows demande au système."""

    def __init__(self):
        self.jobs, self.limites, self.rattaches = 0, [], []

    def CreateJobObjectW(self, _securite, _nom):
        self.jobs += 1
        return 4242

    def SetInformationJobObject(self, job, classe, limites, taille):
        self.limites.append((job, classe, limites._obj.BasicLimitInformation.LimitFlags, taille))
        return 1

    def AssignProcessToJobObject(self, job, poignee):
        self.rattaches.append((job, poignee))
        return 1


def test_chemin_windows_rattache_chaque_ffmpeg_au_job(tools, monkeypatch):
    """Sous Windows, chaque FFmpeg lancé par tools (run, son fournisseur, les lectures courtes)
    est rattaché à UN job marqué KILL_ON_JOB_CLOSE. Vérifié ici avec kernel32 remplacé."""
    import ctypes
    import subprocess
    import threading
    from vhs_restore import tools as outils

    k = _Kernel32Factice()
    poignees = []
    vrai_popen = subprocess.Popen

    class PopenWindows(vrai_popen):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self._poignee_reelle = getattr(self, "_handle", None)
            self._handle = 9000 + len(poignees)        # la poignée vue par le job
            poignees.append(self._handle)

        def _reprendre(self):
            # wait/communicate sur le vrai Windows refusent une poignée inventée
            if self._handle != self._poignee_reelle:
                self._handle = self._poignee_reelle

        def wait(self, timeout=None):
            self._reprendre()
            return super().wait(timeout)

        def communicate(self, *a, **kw):
            self._reprendre()
            return super().communicate(*a, **kw)

        def poll(self):
            self._reprendre()
            return super().poll()

    monkeypatch.setattr(outils, "IS_WIN", True)
    monkeypatch.setattr(outils, "_job", None)
    monkeypatch.setattr(outils, "_kernel32", lambda: k)
    monkeypatch.setattr(outils.subprocess, "Popen", PopenWindows)
    ff = tools.ffmpeg.path
    court = [ff, "-hide_banner", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
             "nullsrc=s=16x16:d=0.2", "-f", "null", "-"]
    outils.run(court, what="FFmpeg (essai)")
    outils.run(court[:5] + ["-f", "rawvideo", "-pix_fmt", "gray", "-s", "16x16", "-i", "-",
                            "-f", "null", "-"], what="FFmpeg (essai)",
               feeder=[ff, "-v", "error", "-f", "lavfi", "-i", "nullsrc=s=16x16:d=0.2",
                       "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    outils.run_capture(court)                                  # lecture courte, sans « Arrêter »
    with outils.sondages_annulables(threading.Event()):
        outils.run_capture(court)                              # lecture courte annulable
    assert len(poignees) == 5, poignees
    assert k.rattaches == [(4242, p) for p in poignees], k.rattaches
    assert k.jobs == 1                                          # un seul job pour tout le logiciel
    (job, classe, drapeaux, taille), = k.limites
    assert (job, classe) == (4242, 9) and drapeaux & 0x2000     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        assert taille == 144                                    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, x64


def test_hors_windows_aucun_job(tools, monkeypatch):
    """Linux, macOS : rien ne change, kernel32 n'est jamais appelé."""
    from vhs_restore import tools as outils
    monkeypatch.setattr(outils, "_kernel32", lambda: pytest.fail("kernel32 appelé hors Windows"))
    if outils.IS_WIN:
        pytest.skip("Windows")
    outils.run([tools.ffmpeg.path, "-hide_banner", "-nostdin", "-loglevel", "error", "-f", "lavfi",
                "-i", "nullsrc=s=16x16:d=0.1", "-f", "null", "-"], what="FFmpeg (essai)")


@pytest.mark.skipif(__import__("os").name != "nt", reason="non lancé (Windows) : Job Object")
def test_windows_ffmpeg_meurt_avec_le_logiciel(tools):
    """Le vrai système : le processus père lance FFmpeg par tools, puis meurt (os._exit, comme
    « Fin de tâche »). FFmpeg ne doit plus être vivant. Même FFmpeg borné que le test D1 (-re, d=30)."""
    import subprocess
    import sys
    import time
    from pathlib import Path
    from test_bugs_n20_d import _tuer, _vivant
    code = r"""
import os, subprocess, sys
sys.path.insert(0, sys.argv[2])
from vhs_restore import tools
proc = tools._lancer(
    [sys.argv[1], "-hide_banner", "-nostdin", "-loglevel", "error",
     "-re", "-f", "lavfi", "-i", "nullsrc=s=64x64:r=1:d=30", "-f", "null", "-"],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=tools._NO_WINDOW)
os.write(1, str(proc.pid).encode("ascii"))
os._exit(0)
"""
    racine = str(Path(__file__).resolve().parents[1])
    aide = subprocess.run([sys.executable, "-c", code, tools.ffmpeg.path, racine],
                          capture_output=True, timeout=20, check=True)
    pid = int(aide.stdout.decode().strip())
    try:
        time.sleep(0.4)
        assert _vivant(pid) is False
    finally:
        _tuer(pid)
