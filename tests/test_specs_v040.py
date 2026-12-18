import pytest

from cst_mcp.results import CSTComplexResult, CSTComplexSample
from cst_mcp.specs import CSTSpecService


def from_db(path, result_id, points):
    return CSTComplexResult(
        path, result_id, "GHz", "1",
        [CSTComplexSample(f, 10 ** (db / 20), 0.0) for f, db in points],
    )


class MultiRunResults:
    def __init__(self, runs):
        self.runs = runs

    def get_sparameter(self, a, b, result_id=None):
        rid = result_id or list(self.runs)[-1]
        return self.runs[rid][(a, b)]


def make_run(result_id, peak_f=1.246, peak_db=-0.5, edge_db=-1.2, s11_db=-15):
    s21_points = [
        (1.238, -12),
        (1.24315625, edge_db),
        (peak_f, peak_db),
        (1.24884375, edge_db),
        (1.255, -12),
    ]
    s11_points = [(f, s11_db) for f, _ in s21_points]
    return {
        (2, 1): from_db("S21", result_id, s21_points),
        (1, 1): from_db("S11", result_id, s11_points),
    }


def test_characterize_bandpass_reports_peak_and_edges():
    svc = CSTSpecService(MultiRunResults({"run1": make_run("run1")}))
    out = svc.characterize_bandpass(
        center_frequency=1246,
        bandwidth=5.6875,
        frequency_unit="MHz",
        result_id="run1",
    )
    m = out["measured"]
    assert m["peak_frequency"] == pytest.approx(1.246)
    assert m["lower_edge_insertion_loss_db"] == pytest.approx(1.2)
    assert m["upper_edge_insertion_loss_db"] == pytest.approx(1.2)
    assert m["center_frequency_abs_error"] == pytest.approx(0.0)


def test_optional_center_and_bandwidth_checks_can_fail():
    run = make_run("run1", peak_f=1.24275, peak_db=-0.5, edge_db=-2.7)
    svc = CSTSpecService(MultiRunResults({"run1": run}))
    out = svc.evaluate_bandpass(
        center_frequency=1246,
        bandwidth=5.6875,
        frequency_unit="MHz",
        max_insertion_loss_db=1.2,
        max_center_error=1.0,
        max_bandwidth_error=1.0,
        bandwidth_measurement="relative_3db",
        result_id="run1",
    )
    assert out["passed"] is False
    assert out["checks"]["center_frequency"] is False
    assert out["checks"]["insertion_loss"] is False


def test_compare_runs_reports_loss_delta():
    runs = {
        "lossy": make_run("lossy", peak_db=-2.0, edge_db=-2.7, s11_db=-10),
        "ideal": make_run("ideal", peak_db=-0.2, edge_db=-0.5, s11_db=-18),
    }
    svc = CSTSpecService(MultiRunResults(runs))
    out = svc.compare_bandpass_runs(
        run_a_id="lossy",
        run_b_id="ideal",
        center_frequency=1246,
        bandwidth=5.6875,
        frequency_unit="MHz",
    )
    delta = out["delta_b_minus_a"]
    assert delta["center_insertion_loss_db"] < 0
    assert delta["worst_passband_insertion_loss_db"] < 0
    assert delta["minimum_passband_return_loss_db"] > 0


def test_optimization_score_penalizes_detuned_wide_lossy_candidate():
    svc = CSTSpecService(MultiRunResults({"run1": make_run("run1")}))
    good = svc.evaluate_bandpass(
        center_frequency=1246,
        bandwidth=5.6875,
        frequency_unit="MHz",
        max_insertion_loss_db=1.2,
        result_id="run1",
    )
    bad_run = make_run("bad", peak_f=1.24275, peak_db=-2.3, edge_db=-2.7)
    svc2 = CSTSpecService(MultiRunResults({"bad": bad_run}))
    bad = svc2.evaluate_bandpass(
        center_frequency=1246,
        bandwidth=5.6875,
        frequency_unit="MHz",
        max_insertion_loss_db=1.2,
        result_id="bad",
    )
    assert svc.optimization_score(good)["score"] < svc2.optimization_score(bad)["score"]
