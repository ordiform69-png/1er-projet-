"""Cassette pâlie : l'analyse propose d'elle-même des couleurs ravivées.

Scènes réalistes de test_couleur_film (pièce, jardin, grain et mollesse de VHS).
Jamais une mire seule pour juger la couleur.
"""
import sys
from pathlib import Path

from vhs_restore.probe import MediaInfo, analyze, cassette_palie, majorite_palie, saturations_des_moments

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_couleur_film import PIECE, _film, _scene  # noqa: E402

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


def test_film_d_une_minute_ou_moins_garde_le_seul_moment(tools, tmp_path):
    """Pas de moments à répartir : la mesure actuelle d'un seul moment, rien de plus."""
    info = analyze(_film(tmp_path / "court.mkv", [(PIECE, 30)]), tools)
    assert info.sathigh_moments == () and info.saturation_moments == ()
    assert info.saturation is not None and info.saturation_high is not None
    assert 20 <= info.saturation_high <= 30, info.saturation_high
