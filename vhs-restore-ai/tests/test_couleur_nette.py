"""Couleurs qui ne bavent plus (n°22 B) : U et V recalés sur les contours de la luminance (guided).

Scènes réalistes de test_couleur_film et test_couleurs_pales (pièce, jardin, neige, grain et
mollesse de VHS), mises en 720 × 576, dont la couleur est floutée comme sur une VHS : U et V
réduits ×4 en largeur puis remis à la taille, plus un léger flou. Jamais une mire seule.

Mesure : profil horizontal moyen (lignes de l'objet, 10 images) à travers des bords verticaux
nets ; paliers pris de 12 à 20 px du bord (au-delà du flou VHS) ; largeur 10 % → 90 %, position à
50 % (interpolation linéaire, précision ≈ 0,1 px). Couleur 4:2:0 : l'échantillon k est au centre
2k + 0,5 (comme le 4:4:4 → 4:2:0 de FFmpeg qui a fabriqué la scène).
"""
import dataclasses
import statistics
import subprocess
from pathlib import Path

import pytest

from conftest import FF, ff
from vhs_restore import lumiere, pipeline
from vhs_restore.probe import analyze
from vhs_restore.profiles import PROFILES, profile_for

W, H = 720, 576


def _scene(fond, boites, gris=False):
    s = f"color=c={fond}:size={W}x{H}:rate=25"
    for x, y, w, h, c in boites:            # coordonnées des scènes 320 × 240 d'origine
        s += (f",drawbox=x={round(x * 2.25)}:y={round(y * 2.4)}:w={round(w * 2.25)}"
              f":h={round(h * 2.4)}:color={c}:t=fill")
    return s + (",hue=s=0" if gris else "") + ",noise=alls=10:allf=t,gblur=sigma=1.2"


_PIECE = [(0, 170, 320, 70, "0x6e5a46"), (20, 110, 120, 70, "0x3c5078"), (180, 60, 50, 60, "0xd2a082"),
          (170, 120, 70, 80, "0xe6e6e6"), (260, 90, 40, 90, "0x3c7832"), (40, 20, 70, 50, "0x8c8c96")]
SCENES = {
    "piece": _scene("0xb4b0aa", _PIECE),
    "jardin": _scene("0x4a8a2a", [(0, 0, 320, 80, "0x8cb4e6"), (180, 50, 110, 90, "0xd2d2c8"),
                                  (180, 30, 110, 22, "0x8c3c32"), (60, 90, 30, 70, "0xd2a082"),
                                  (55, 120, 40, 60, "0x283c64")]),
    "neige": _scene("0xb8bcc2", [(0, 0, 320, 90, "0xc5c8cc"), (0, 150, 320, 90, "0xf0f1f3"),
                                 (110, 40, 90, 36, "0xd2a082"), (100, 74, 110, 90, "0xa02830"),
                                 (108, 160, 40, 70, "0x2a3048"), (160, 160, 40, 70, "0x2a3048")]),
    "piece_grise": _scene("0xb4b0aa", _PIECE, gris=True),
}
# bords verticaux nets : (nom, x image, lignes y0..y1)
BORDS = {
    "piece": [("bleu gauche", 45, 280, 400), ("bleu droit", 315, 280, 400),
              ("plante gauche", 585, 230, 400), ("plante droit", 675, 230, 400)],
    "jardin": [("maison gauche", 405, 200, 320), ("maison droit", 652, 200, 320)],
    "neige": [("anorak gauche", 225, 222, 355), ("anorak droit", 472, 222, 355)],
}
PEAU = ("piece", 405, 150, 280)      # visage sur le mur : presque la même luminance (5 niveaux)

VHS = ("[0:v]format=yuv444p,extractplanes=y+u+v[y][u][v];"
       "[u]scale=180:576:flags=area,scale=720:576:flags=bicubic,gblur=sigma=1[u2];"
       "[v]scale=180:576:flags=area,scale=720:576:flags=bicubic,gblur=sigma=1[v2];"
       "[y][u2][v2]mergeplanes=map1s=1:map2s=2:format=yuv444p,format=yuv420p,setsar=1[o]")


@pytest.fixture(scope="module")
def films(tmp_path_factory):
    d = tmp_path_factory.mktemp("couleur nette")
    out = {}
    for nom, src in SCENES.items():
        out[nom] = d / f"{nom}.mkv"
        ff("-f", "lavfi", "-t", "2", "-i", src, "-filter_complex", VHS, "-map", "[o]",
           "-c:v", "ffv1", str(out[nom]))
    return out


def _reglages(cle, nette=None):
    p = PROFILES[cle]
    if nette is not None:
        p = dataclasses.replace(p, couleur_nette=nette)
    return pipeline.Settings(p, scan="progressive", restore_audio=False, preset="ultrafast")


def _images(src, vf, n=10, saut=5):
    r = subprocess.run([FF, "-v", "error", "-i", str(src), "-vf", vf, "-frames:v", str(n + saut),
                        "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], capture_output=True)
    assert r.returncode == 0, r.stderr.decode()[-1500:]
    t = W * H * 3 // 2
    return [r.stdout[i * t:(i + 1) * t] for i in range(saut, n + saut)]


def _profil(images, k, x, y0, y1, demi=28):
    sub = 2 if k else 1
    lw = W // sub
    debut = 0 if not k else W * H + (k - 1) * (W // 2) * (H // 2)
    xs = list(range((x - demi) // sub, (x + demi) // sub))
    acc, n = [0.0] * len(xs), 0
    for im in images:
        for yy in range(y0 // sub, y1 // sub):
            ligne = im[debut + yy * lw: debut + (yy + 1) * lw]
            for i, xx in enumerate(xs):
                acc[i] += ligne[xx]
            n += 1
    return [xx * sub + (0.5 if k else 0) for xx in xs], [a / n for a in acc]


def _croise(xs, v, niveau):
    for i in range(len(v) - 1):
        a, b = v[i], v[i + 1]
        if (a - niveau) * (b - niveau) <= 0 and a != b:
            return xs[i] + (niveau - a) / (b - a) * (xs[i + 1] - xs[i])
    return float("inf")


def _bord(xs, v, x):
    a = statistics.mean(vv for xx, vv in zip(xs, v) if x - 20 <= xx < x - 12)
    b = statistics.mean(vv for xx, vv in zip(xs, v) if x + 12 <= xx < x + 20)
    zx = [xx for xx in xs if x - 12 <= xx < x + 12]
    zv = [vv for xx, vv in zip(xs, v) if x - 12 <= xx < x + 12]
    x10, x50, x90 = (_croise(zx, zv, a + f * (b - a)) for f in (0.1, 0.5, 0.9))
    halo = max(max(zv) - max(a, b), min(a, b) - min(zv), 0.0)
    return {"largeur": abs(x90 - x10), "x50": x50, "halo": halo}


def _mesures(films, cle, nette):
    res = {}
    for nom, bords in BORDS.items():
        info = analyze(films[nom], _tools())
        ims = _images(films[nom], pipeline.filter_chain(info, _reglages(cle, nette)))
        for lab, x, y0, y1 in bords:
            luma = _bord(*_profil(ims, 0, x, y0, y1), x)
            for k, plan in ((1, "U"), (2, "V")):
                m = _bord(*_profil(ims, k, x, y0, y1), x)
                m["ecart_luma"] = m["x50"] - luma["x50"]
                res[f"{nom}/{lab}/{plan}"] = m
    return res


_T = []


def _tools():
    if not _T:
        from vhs_restore.tools import detect_tools
        _T.append(detect_tools())
    return _T[0]


def test_actif_dans_bien_nettoye_et_au_plus_fort_seulement():
    assert PROFILES["equilibre"].couleur_nette and PROFILES["maximum"].couleur_nette
    assert not PROFILES["fidele"].couleur_nette
    for source in ("video", "film", "transfer"):
        assert profile_for("equilibre", source).couleur_nette
        assert not profile_for("fidele", source).couleur_nette


def test_un_seul_maillon_apres_le_debruitage(films):
    info = analyze(films["piece"], _tools())
    chaine = pipeline.filter_chain(info, _reglages("equilibre"))
    noms = [e.split("=")[0] for e in chaine.split(",")]
    i = noms.index("split")
    assert noms[i - 1] == "hqdn3d" and noms[i + 1] == "lutyuv", noms     # après le débruitage
    maillon = chaine.split(",")[i]
    assert "guided=" in maillon and "guidance=on" in maillon and "planes=6" in maillon
    assert "extractplanes=y" in maillon and maillon.count("mergeplanes=") == 2
    assert "guided" not in pipeline.filter_chain(info, _reglages("fidele"))


@pytest.fixture(scope="module")
def mesures(films):
    return {"avant": _mesures(films, "equilibre", False), "apres": _mesures(films, "equilibre", True)}


def test_transition_de_couleur_reduite_d_au_moins_40_pourcent(mesures):
    av, ap = mesures["avant"], mesures["apres"]
    red = {k: 1 - ap[k]["largeur"] / av[k]["largeur"] for k in av}
    # Mesuré : avant 6,9 px de moyenne, après 4,0 px (−42 %), chaque bord −32 % au moins.
    assert statistics.mean(red.values()) >= 0.40, red
    assert min(red.values()) >= 0.25, red


def test_bord_de_couleur_a_sa_place_et_sans_halo(mesures):
    ap = mesures["apres"]
    # Mesuré : bord de couleur à 0,42 px au plus du bord de l'objet (avant : 1,48 px) ; halo 1 niveau.
    assert max(abs(m["ecart_luma"]) for m in ap.values()) < 1.0, ap
    assert max(m["halo"] for m in ap.values()) <= 3.0, ap


def test_gris_sur_gris_reste_neutre(films):
    info = analyze(films["piece_grise"], _tools())
    av = _images(films["piece_grise"], pipeline.filter_chain(info, _reglages("equilibre", False)))
    ap = _images(films["piece_grise"], pipeline.filter_chain(info, _reglages("equilibre", True)))
    for _, x, y0, y1 in BORDS["piece"]:
        for k in (1, 2):
            _, pa = _profil(av, k, x, y0, y1)
            _, pb = _profil(ap, k, x, y0, y1)
            assert max(pb) - min(pb) <= 1.0, (x, k, pb)                  # le bord ne crée aucune couleur
            assert max(abs(a - b) for a, b in zip(pa, pb)) <= 1.0, (x, k)


def test_visage_sur_un_mur_de_meme_clarte_ne_bave_pas_plus(films):
    """Sans contour de luminance, guided seul étalait la couleur (mesuré : 7 px → 18 à 28 px)."""
    nom, x, y0, y1 = PEAU
    info = analyze(films[nom], _tools())
    av = _images(films[nom], pipeline.filter_chain(info, _reglages("equilibre", False)))
    ap = _images(films[nom], pipeline.filter_chain(info, _reglages("equilibre", True)))
    for k in (1, 2):
        la = _bord(*_profil(av, k, x, y0, y1), x)["largeur"]
        lb = _bord(*_profil(ap, k, x, y0, y1), x)["largeur"]
        assert lb <= la + 1.5, (k, la, lb)


def test_avant_apres_et_film_meme_couleur(films, tmp_path):
    tools = _tools()
    src = tmp_path / "jardin 3 s.mkv"
    ff("-f", "lavfi", "-t", "3", "-i", SCENES["jardin"], "-filter_complex", VHS, "-map", "[o]",
       "-c:v", "ffv1", str(src))
    info = analyze(src, tools)
    s = _reglages("equilibre")
    assert "guided=" in pipeline.filter_chain(info, s)
    film = pipeline.export(info, s, tmp_path / "film.mp4", tools)
    apercu = pipeline.make_preview(info, s, tools, tmp_path / "apercu", 0.0, 3.0).restored
    _, x, y0, y1 = BORDS["jardin"][0]
    a, b = _images(film, "null"), _images(apercu, "null")
    for k in (1, 2):
        _, pa = _profil(a, k, x, y0, y1)
        _, pb = _profil(b, k, x, y0, y1)
        assert max(abs(u - v) for u, v in zip(pa, pb)) <= 3.0, (k, pa, pb)
    # l'image « Lumière et couleurs » (graphe complexe, étiquettes a, b, o, r) passe aussi
    o, r = lumiere.faire_base(info, s, tools.ffmpeg.path, tmp_path / "lumiere", 1.0, False)
    assert Path(o).stat().st_size and Path(r).stat().st_size
