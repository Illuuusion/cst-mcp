import math
import pytest

from cst_mcp.results import CSTComplexResult, CSTComplexSample
from cst_mcp.specs import CSTSpecService


def from_db(path, points):
    return CSTComplexResult(
        path, "run", "GHz", "1",
        [CSTComplexSample(f, 10 ** (db / 20), 0.0) for f, db in points],
    )


class FakeResults:
    def __init__(self, s11, s21):
        self._items = {(1, 1): s11, (2, 1): s21}

    def get_sparameter(self, a, b):
        return self._items[(a, b)]


def test_bandpass_spec_passes_known_curve():
    points_s21 = [
        (1.240, -10.0),
        (1.24315625, -1.2),
        (1.246, -0.7),
        (1.24884375, -1.2),
        (1.252, -10.0),
    ]
    points_s11 = [(f, -15.0) for f, _ in points_s21]
    svc = CSTSpecService(FakeResults(from_db("S11", points_s11), from_db("S21", points_s21)))
    result = svc.evaluate_bandpass(
        center_frequency=1246.0,
        bandwidth=5.6875,
        frequency_unit="MHz",
        max_insertion_loss_db=1.2,
    )
    assert result["passed"] is True
    assert result["target"]["center_frequency"] == pytest.approx(1.246)
    assert result["target"]["lower_edge"] == pytest.approx(1.24315625)
    assert result["target"]["upper_edge"] == pytest.approx(1.24884375)
    assert result["measured"]["worst_passband_insertion_loss_db"] == pytest.approx(1.2)


def test_bandpass_spec_fails_excess_loss():
    s21 = from_db("S21", [(1.24, -3), (1.246, -2), (1.252, -3)])
    s11 = from_db("S11", [(1.24, -15), (1.246, -15), (1.252, -15)])
    svc = CSTSpecService(FakeResults(s11, s21))
    result = svc.evaluate_bandpass(
        center_frequency=1.246,
        bandwidth=0.0056875,
        max_insertion_loss_db=1.2,
    )
    assert result["passed"] is False
