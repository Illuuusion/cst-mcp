import pytest

from cst_mcp.rf_math import guided_wavelength, microstrip_impedance, synthesize_microstrip_width


def test_microstrip_width_round_trip_for_50_ohm():
    estimate = synthesize_microstrip_width(3.55, 0.813e-3, 50.0)
    assert estimate.strip_width > 0
    assert estimate.impedance_ohm == pytest.approx(50.0, rel=1e-7)
    check = microstrip_impedance(3.55, estimate.strip_width, 0.813e-3)
    assert check.impedance_ohm == pytest.approx(50.0, rel=1e-7)


def test_guided_wavelength_decreases_with_epsilon():
    a = guided_wavelength(1.246e9, 1.0)
    b = guided_wavelength(1.246e9, 3.0)
    assert b < a
