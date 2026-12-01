"""N°22 A : des couleurs vives, sans visages orangés.

Avant : un cran « Plus vives » (ou le conseil ``couleurs_auto``) multipliait toute la saturation
par 1,12, peau et couleurs déjà vives comprises (+12 % pour toutes, à trois crans les visages
viraient à l'orange). Maintenant les crans passent par vibrance (les couleurs ternes surtout),
avec la peau protégée. La saturation du profil (×1,04 / ×1,08 / ×1,12) ne change pas.

Couleur jugée sur une scène de tests/test_couleur_film.py (fond et couleurs de la pièce, grain et
mollesse de VHS), jamais sur une mire seule.
"""
import dataclasses
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from conftest import FF, ff
from test_couleur_film import _scene
from vhs_restore import lumiere, pipeline
from vhs_restore.probe import MediaInfo
from vhs_restore.profiles import profile_for

FOND, TERNE, VIF, PEAU = "0xb4b0aa", "0x6e5a46", "0x1e50c8", "0xd2a082"   # mur, sol, bleu vif, peau
W, H = 320, 240
BOITES = [(10, 70, 90, 100), (115, 70, 90, 100), (220, 70, 90, 100)]       # x, y, largeur, hauteur
MARGE = 22                                    # bords flous et couleur 4:2:0 laissés de côté
SCENE = _scene(FOND, [(x, y, w, h, c) for (x, y, w, h), c in zip(BOITES, (TERNE, VIF, PEAU))])


def reglages(profil="equilibre", **valeurs):
    return pipeline.Settings(profile_for(profil, "video"), source="video", scan="progressive", **valeurs)


def info_vhs(**autres):
    return MediaInfo(**{**dict(path=Path("x.mkv"), width=W, height=H, fps=Fraction(25), duration=2.0,
                               dar=Fraction(4, 3), sar=Fraction(1), pix_fmt="yuv420p", color_space="bt470bg",
                               scan="progressive", standard="625/25"), **autres})


# --- la chaîne -----------------------------------------------------------------------------------

def test_plus_vives_passe_par_vibrance_et_garde_la_base_du_profil():
    f = pipeline.pre_filters(info_vhs(), reglages(couleurs=2))
    lut = next(x for x in f if x.startswith("lutyuv="))
    assert "u='val*(4423/4096)" in lut, lut              # ×1,08 du profil, pas ×1,08 × 1,24
    # n°22 A+B : chaîne combinée, la couleur nette de B (guided, un seul maillon) juste après le
    # débruitage, puis lutyuv (base du profil), puis le bloc vibrance de A en dernier.
    assert [x.split("=")[0].split("[")[0] for x in f] == ["removegrain", "format", "hqdn3d", "split",
                                                           "lutyuv", "split"], f
    assert "guided=" in f[3] and f[3].endswith("maskedmerge=planes=6"), f
    bloc = f[-1]
    assert bloc == ("split[n22viby][n22vibc];[n22vibc]scale=iw/2:ih/2:flags=area+full_chroma_int,format=rgb48le,"
                    "huesaturation=saturation=-0.14:colors=r:strength=4.8:rw=0.299:gw=0.587:bw=0.114,"
                    "vibrance=intensity=0.36:alternate=1:rlum=0.299:glum=0.587:blum=0.114,"
                    "scale=iw*2:ih*2:flags=bilinear[n22vibv];[n22viby][n22vibv]" + pipeline._GARDE_Y), f
    assert "c0_opacity=1" in bloc and "c1_opacity=0" in bloc   # luminance d'origine, couleur avivée


def test_le_conseil_passe_aussi_par_vibrance_plafond_trois_crans():
    def intensite(**v):
        chaine = ",".join(pipeline.pre_filters(info_vhs(), reglages(**v)))
        m = re.search(r"vibrance=intensity=([\d.]+)", chaine)
        return float(m.group(1)) if m else 0.0
    assert intensite(couleurs_auto=1) == pytest.approx(pipeline.VIBRANCE_CRAN)
    assert intensite(couleurs=2, couleurs_auto=2) == pytest.approx(3 * pipeline.VIBRANCE_CRAN)
    assert intensite(couleurs=3, couleurs_auto=2) == pytest.approx(3 * pipeline.VIBRANCE_CRAN)
    assert intensite(couleurs=-2, couleurs_auto=2) == 0.0


def test_plus_pales_et_zero_cran_inchanges():
    zero = pipeline.pre_filters(info_vhs(), reglages())
    # n°22 A+B : à 0 cran, A ne change rien ; le maillon couleur nette de B (Bien nettoyé) suit
    # le débruitage (320 × 240 : couleur 4:2:0 en 160 × 120).
    assert zero == ["removegrain=m0=1:m1=1:m2=1", "format=yuv420p10le", "hqdn3d=3:5:4.5:7",
                    "split=3[cnA][cnB][cnC];[cnC]extractplanes=y[cnY];[cnY]split=3[cnY0][cnY1][cnY2];"
                    "[cnY1]scale=160:120:flags=area[cnGs];[cnGs]setsar=1[cnG];[cnG]split=3[cnGu][cnGv][cnGm];"
                    "[cnY0]setsar=1[cnY0s];[cnY0s][cnGu][cnGv]mergeplanes=map1s=1:map2s=2:format=yuv420p10le[cnI];"
                    "[cnI][cnB]guided=radius=12:eps=0.0003:mode=fast:sub=3:guidance=on:planes=6[cnF];"
                    "[cnGm]scale=iw/4:ih/4:flags=area[cnMq];[cnMq]sobel=scale=4:delta=-600[cnD0];"
                    "[cnD0]dilation[cnD1];[cnD1]dilation[cnD2];[cnD2]scale=160:120:flags=bilinear[cnMs];[cnMs]setsar=1[cnM];"
                    "[cnM]split[cnMu][cnMv];[cnY2]setsar=1[cnY2s];[cnY2s][cnMu][cnMv]mergeplanes=map1s=1:map2s=2:format=yuv420p10le[cnK];"
                    "[cnA][cnF][cnK]maskedmerge=planes=6",
                    "lutyuv=y='val*(4259/4096)+(-6.5)*(1023/255)'"
                    ":u='val*(4423/4096)+(-11.5)*(1023/255)':v='val*(4423/4096)+(-11.5)*(1023/255)'"]
    pales = ",".join(pipeline.pre_filters(info_vhs(), reglages(couleurs=-2)))
    assert "u='val*(3361/4096)" in pales and "vibrance" not in pales     # 1,08 × 0,76, comme avant
    # Nettoyage léger (saturation 1) : un cran fait quand même son effet
    leger = pipeline.pre_filters(info_vhs(), reglages("fidele", couleurs=1))
    assert "vibrance=intensity=0.18" in ",".join(leger), leger


@pytest.mark.parametrize("pix_fmt", ["yuv420p", "yuv422p10le"])
def test_jamais_de_8_bits_dans_la_chaine_10_bits(pix_fmt):
    f = pipeline.pre_filters(info_vhs(pix_fmt=pix_fmt), reglages(couleurs=3))
    i = next(k for k, x in enumerate(f) if x.startswith("format=yuv42") and "10le" in x)
    formats = re.findall(r"format=(\w+)", ",".join(f[i:]))
    assert "rgb48le" in formats and all(x.endswith(("10le", "48le")) for x in formats), f
    # aucun format imposé au retour : blend reprend celui de la chaîne (4:2:2 gardé)
    assert not re.search(r"\[n22vibv\].*format=", ",".join(f))


def test_apercu_instantane_par_vibrance():
    f = lumiere.filtres_utilisateur({"couleurs": 2})
    assert f == ["format=rgb48le", *pipeline.filtres_vibrance(2)], f
    assert "saturation=0.76" in ",".join(lumiere.filtres_utilisateur({"couleurs": -2}))


# --- mesures sur la scène ------------------------------------------------------------------------

def _moyennes(src, chaine, images=6):
    """U et V moyens (8 bits) au centre de chaque aplat."""
    brut = subprocess.run([FF, "-v", "error", "-i", str(src), "-vf", f"{chaine},scale={W}:{H}:flags=area,format=yuv444p",
                           "-frames:v", str(images), "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    n = W * H
    assert len(brut) == 3 * n * images
    res = []
    for x, y, w, h in BOITES:
        uv = []
        for p in (1, 2):
            tot = cnt = 0
            for k in range(images):
                plan = (3 * k + p) * n
                for yy in range(y + MARGE, y + h - MARGE):
                    debut = plan + yy * W + x + MARGE
                    tot += sum(brut[debut:debut + w - 2 * MARGE])
                    cnt += w - 2 * MARGE
            uv.append(tot / cnt - 128)
        res.append((math.hypot(*uv), math.degrees(math.atan2(uv[1], uv[0]))))
    return res


@pytest.fixture(scope="module")
def scene_vhs(tmp_path_factory):
    f = tmp_path_factory.mktemp("vibrance") / "piece.mkv"
    ff("-f", "lavfi", "-t", "0.5", "-i", SCENE, "-pix_fmt", "yuv420p", "-colorspace", "bt470bg",
       "-c:v", "ffv1", str(f))
    return f


def _hausses(src, info, profil="equilibre", **autres):
    """Pour 0 à 3 crans : (saturation, teinte) des trois aplats."""
    return [_moyennes(src, pipeline.filter_chain(info, reglages(profil, couleurs=n, **autres)))
            for n in range(4)]


def test_ternes_avivees_vives_et_peau_menagees(scene_vhs):
    """Par cran : terne +10 à +14 % ; vif et peau au plus la moitié ; peau à 2° près à 3 crans.
    Avant : +12 % pour les trois, la peau autant que le reste."""
    m = _hausses(scene_vhs, info_vhs())
    for n in (1, 2, 3):
        terne, vif, peau = ((m[n][k][0] / m[0][k][0] - 1) / n for k in range(3))
        assert 0.10 <= terne <= 0.14, (n, terne)
        assert vif <= terne / 2, (n, vif, terne)
        assert peau <= terne / 2, (n, peau, terne)
    assert abs(m[3][2][1] - m[0][2][1]) <= 2.0, (m[0][2], m[3][2])


def test_full_hd_et_source_bt709_gardent_les_couleurs(tmp_path):
    """vibrance travaille en RVB : l'aller et le retour gardent la matrice. Source HD BT.709 et
    VHS BT.601 passée en Full HD (BT.709) : à 3 crans, les trois aplats gardent leur teinte à 2°
    près (une matrice fausse à l'aller ou au retour les ferait tourner)."""
    hd = tmp_path / "hd.mkv"
    ff("-f", "lavfi", "-t", "0.3", "-i", SCENE.replace("0xb4b0aa", "0x969696"), "-pix_fmt", "yuv420p",
       "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "ffv1", str(hd))
    vhs = tmp_path / "vhs.mkv"
    ff("-f", "lavfi", "-t", "0.3", "-i", SCENE.replace("0xb4b0aa", "0x969696"), "-pix_fmt", "yuv420p",
       "-colorspace", "bt470bg", "-c:v", "ffv1", str(vhs))
    for src, matrice in ((hd, "bt709"), (vhs, "bt470bg")):
        info = info_vhs(color_space=matrice)
        for s0, s3 in ((reglages("maximum", resolution="1080"), reglages("maximum", resolution="1080", couleurs=3)),
                       (reglages(), reglages(couleurs=3))):
            zero, trois = (_moyennes(src, pipeline.filter_chain(info, s)) for s in (s0, s3))
            for k in range(3):
                assert abs(trois[k][1] - zero[k][1]) <= 2.0, (matrice, k, zero[k], trois[k])
            assert trois[0][0] > 1.2 * zero[0][0]         # la couleur terne est bien avivée


def _satavg(chemin, filtre=""):
    t = subprocess.run([FF, "-v", "error", "-i", str(chemin), "-vf",
                        f"{filtre}format=yuv444p,signalstats,metadata=print:file=-", "-frames:v", "1", "-f", "null", "-"],
                       capture_output=True, text=True, check=True).stdout
    return float(re.search(r"SATAVG=([\d.]+)", t).group(1))


def test_l_apercu_instantane_a_la_saturation_du_film(tools, tmp_path):
    """« Lumière et couleurs » : l'image instantanée et le film ont la même saturation moyenne, à
    3 niveaux près, quel que soit le nombre de crans (le conseil compris)."""
    film = tmp_path / "piece.mkv"
    ff("-f", "lavfi", "-t", "2", "-i", SCENE, "-pix_fmt", "yuv420p", "-colorspace", "bt470bg", "-c:v", "ffv1", str(film))
    from vhs_restore.probe import analyze
    info = analyze(film, tools)
    base_s = reglages()
    original, base = lumiere.faire_base(info, base_s, tools.ffmpeg.path, tmp_path / "base", 1.0, False)
    w, h = lumiere.taille(info, False)
    for couleurs, auto in ((1, 0), (3, 0), (1, 2), (-2, 0)):
        s = dataclasses.replace(base_s, couleurs=couleurs, couleurs_auto=auto)
        apercu = lumiere.composer(tools.ffmpeg.path, original, base, lumiere.valeurs_affichees(s),
                                  tmp_path / f"image{couleurs}{auto}.png")
        vrai = tmp_path / f"vrai{couleurs}{auto}.png"
        ff(*pipeline._seek(1.0, None), "-i", str(film), "-vf",
           f"{pipeline.filter_chain(info, s)},scale={w}:{h},setsar=1,format=rgb24",
           "-frames:v", "13", "-update", "1", str(vrai))
        rapide, juste = _satavg(apercu, f"crop={w}:{h}:{w}:0,"), _satavg(vrai)
        assert abs(rapide - juste) <= 3.0, (couleurs, auto, rapide, juste)


def _bord(src, chaine):
    """Largeur 10 %-90 % et milieu (pixels) de la transition de U sur un bord vertical."""
    brut = subprocess.run([FF, "-v", "error", "-i", str(src), "-vf", f"{chaine},format=yuv444p", "-frames:v", "1",
                           "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    u = brut[W * H:2 * W * H]
    prof = [sum(u[y * W + x] for y in range(40, 200)) / 160 for x in range(100, 220)]
    a, b = sum(prof[:15]) / 15, sum(prof[-15:]) / 15

    def pos(f):
        i = next(i for i, v in enumerate(prof) if (v - a) / (b - a) >= f)
        v0, v1 = (prof[i - 1] - a) / (b - a), (prof[i] - a) / (b - a)
        return 100 + i - 1 + (f - v0) / (v1 - v0)
    return pos(0.9) - pos(0.1), pos(0.5)


def test_le_bord_d_une_couleur_reste_net_et_a_sa_place(tmp_path):
    """La couleur est avivée sur une copie à la moitié de la taille : chaque échantillon de couleur
    doit y rester à sa place (full_chroma_int). Sans cela : bord 1,5 → 4,9 pixels, décalé de 1,2."""
    src = tmp_path / "bord.mkv"
    ff("-f", "lavfi", "-i", f"color=c={TERNE}:size={W}x{H}:rate=25:d=0.12,drawbox=x=163:y=0:w=157:h={H}:color={VIF}"
       ":t=fill", "-pix_fmt", "yuv420p", "-colorspace", "bt470bg", "-c:v", "ffv1", str(src))
    largeur0, milieu0 = _bord(src, pipeline.filter_chain(info_vhs(), reglages()))
    for n in (1, 3):
        largeur, milieu = _bord(src, pipeline.filter_chain(info_vhs(), reglages(couleurs=n)))
        assert largeur <= largeur0 + 0.3 and abs(milieu - milieu0) < 0.5, (n, largeur0, milieu0, largeur, milieu)
