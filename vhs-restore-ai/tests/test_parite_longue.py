"""Recette longue sur la mire Jarvis. Activer avec VHS_PARITE_LONGUE=1."""
import json
import os
import subprocess
from fractions import Fraction

import pytest

from test_calage_apercu_export import _ecarts
from test_ia_apercu import outils_ia
from vhs_restore import pipeline as p, reprise
from vhs_restore.probe import analyze
from vhs_restore.profiles import PROFILES

pytestmark = pytest.mark.skipif(os.getenv("VHS_PARITE_LONGUE") != "1", reason="recette longue")


@pytest.fixture(scope="module", params=[190, -190])
def mire(request, tmp_path_factory):
    d = request.param
    src = tmp_path_factory.mktemp("mire") / "film.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=c=0x202020:s=128x96:r=25:d=780,drawbox=c=white:t=fill:"
                    "enable='between(mod(t,10),1.039,1.041)'", "-f", "lavfi", "-i",
                    f"aevalsrc='0.7*sin(2*PI*2000*t)*between(mod(t*(1-({d})/60000)-0.04,10),1.04,1.07)':s=48000:d=780",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s16le", str(src)], check=True)
    return src, d


@pytest.mark.parametrize("voie", ["film", "continu", "raccord", "reprise", "ia"])
def test_long(mire, voie, tmp_path, tools, monkeypatch, request):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    src, d = mire
    ia = voie == "ia"
    if ia:
        tools = request.getfixturevalue("outils_ia")
    info = analyze(src, tools)
    s = p.Settings(PROFILES["fidele"], audio_offset_ms=-40, audio_drift_ms_per_min=d,
                   scan="progressive", preset="ultrafast", use_ai=ia, resolution="96" if ia else "source")
    if voie == "film":
        s.source, s.playback_fps = "film", Fraction(24)
    ratio = p.time_ratio(info, s)
    cuts = [(200, 220)] if voie == "raccord" else []
    # IA de substitution : trois fenêtres réparties sur les 13 minutes.
    def produire(a, b):
        gardes, start, duration = p.bornes_a_exporter(info.duration, a, b, cuts)
        options = dict(start=start, duration=duration, passages=gardes if cuts else None)
        out = tmp_path / f"{a}.mp4"
        messages = []
        if voie == "reprise":
            monkeypatch.setattr(reprise, "SEUIL", 100)
            vrai = p._export
            parties = []
            def stop(*args, **kw):
                if kw.get("_partie"):
                    parties.append(kw.get("start"))
                    if len(parties) == 2:
                        raise p.Cancelled()
                return vrai(*args, **kw)
            monkeypatch.setattr(p, "_export", stop)
            with pytest.raises(p.Cancelled):
                p.export(info, s, out, tools, **options)
            assert not out.exists()
            monkeypatch.setattr(p, "_export", vrai)
        out = p.export(info, s, out, tools, progress=lambda f, m: messages.append(m), **options)
        if voie == "reprise":
            assert any("déjà faite" in m for m in messages), messages[-5:]
        subprocess.run(["ffmpeg", "-xerror", "-v", "error", "-i", str(out), "-f", "null", "-"], check=True)
        v, audio = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                       "-of", "json", str(out)]))["streams"][:2]
        n = b - a - (20 if cuts else 0)
        data = _ecarts(out)
        print(voie, d, a, len(data), v["nb_frames"], v["duration"], audio["duration"], flush=True)
        assert int(v["nb_frames"]) == n * 25
        assert abs(float(v["duration"]) - float(audio["duration"])) <= 1 / float(p.output_fps(info, s))
        assert len(data) == n // 10
        return data

    film = None if ia else produire(10, 780)
    erreurs = []
    for t in (10, 390, 770):
        data = produire(t, t+10) if ia else film
        ap = p.make_preview(info, s, tools, tmp_path / str(t), start=t, duration=8)
        x, = _ecarts(ap.restored).values()
        k = (1.04 + (0 if ia else t-10-(20 if cuts and t >= 220 else 0))) * ratio
        y, = [val for key, val in data.items() if abs(key-k) < .1]
        print(t, x, y, x-y, flush=True)
        erreurs.append(abs(x-y))
    assert max(erreurs) <= 10
