"""Cassette pâlie : l'analyse propose d'elle-même des couleurs ravivées.

Scènes réalistes de test_couleur_film (pièce, jardin, grain et mollesse de VHS).
Jamais une mire seule pour juger la couleur.
"""
import sys
from pathlib import Path

from vhs_restore.probe import analyze, saturations_des_moments

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_couleur_film import PIECE, _film  # noqa: E402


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


def test_film_d_une_minute_ou_moins_garde_le_seul_moment(tools, tmp_path):
    """Pas de moments à répartir : la mesure actuelle d'un seul moment, rien de plus."""
    info = analyze(_film(tmp_path / "court.mkv", [(PIECE, 30)]), tools)
    assert info.sathigh_moments == () and info.saturation_moments == ()
    assert info.saturation is not None and info.saturation_high is not None
    assert 20 <= info.saturation_high <= 30, info.saturation_high
