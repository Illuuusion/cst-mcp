import cmath
import math

import pytest

from cst_mcp.analysis import CSTAnalysisError, CSTAnalysisService
from cst_mcp.results import CSTComplexResult, CSTComplexSample


def result_from_db(points):
    samples = []
    for f, db in points:
        mag = 10 ** (db / 20)
        samples.append(CSTComplexSample(f, mag, 0.0))
    return CSTComplexResult('test', 'run', 'GHz', '1', samples)


def test_threshold_crossings_and_bands():
    r = result_from_db([(1.0, -5), (2.0, -15), (3.0, -5)])
    xs = CSTAnalysisService.threshold_crossings(r, -10)
    assert xs == pytest.approx([1.5, 2.5])
    bands = CSTAnalysisService.bands(r, -10, relation='below')
    assert bands == pytest.approx([{'start': 1.5, 'stop': 2.5, 'bandwidth': 1.0}])


def test_value_interpolates_complex_values():
    r = CSTComplexResult('test', 'run', 'GHz', '1', [
        CSTComplexSample(1.0, 0.0, 0.0),
        CSTComplexSample(2.0, 1.0, 1.0),
    ])
    v = CSTAnalysisService.value_at_frequency(r, 1.5)
    assert v['real'] == pytest.approx(0.5)
    assert v['imag'] == pytest.approx(0.5)


def test_reflection_metrics_for_matched_load():
    r = CSTComplexResult('S11', 'run', 'GHz', '1', [
        CSTComplexSample(1.0, 0.0, 0.0),
        CSTComplexSample(2.0, 0.0, 0.0),
    ])
    m = CSTAnalysisService.reflection_metrics(r, 1.5, 50.0)
    assert math.isinf(m['return_loss_db'])
    assert m['vswr'] == pytest.approx(1.0)
    assert m['impedance_real_ohm'] == pytest.approx(50.0)
    assert m['impedance_imag_ohm'] == pytest.approx(0.0)


def test_group_delay_known_linear_phase():
    tau = 2e-9
    freqs_ghz = [1.0, 1.1, 1.2, 1.3, 1.4]
    samples = []
    for f_ghz in freqs_ghz:
        phase = -2 * math.pi * (f_ghz * 1e9) * tau
        z = cmath.exp(1j * phase)
        samples.append(CSTComplexSample(f_ghz, z.real, z.imag))
    r = CSTComplexResult('S21', 'run', 'GHz', '1', samples)
    gd = CSTAnalysisService.group_delay(r)
    for sample in gd['samples']:
        assert sample['group_delay_s'] == pytest.approx(tau, rel=1e-6)


def test_group_delay_max_points_one_and_validation():
    r = CSTComplexResult('S21', 'run', 'GHz', '1', [
        CSTComplexSample(1.0, 1, 0),
        CSTComplexSample(2.0, 1, 0),
        CSTComplexSample(3.0, 1, 0),
        CSTComplexSample(4.0, 1, 0),
    ])
    assert len(CSTAnalysisService.group_delay(r, max_points=1)['samples']) == 1
    with pytest.raises(CSTAnalysisError):
        CSTAnalysisService.group_delay(r, max_points=0)
