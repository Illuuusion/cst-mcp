from __future__ import annotations

import math
from typing import Any

from .analysis import CSTAnalysisService
from .results import CSTComplexResult, CSTComplexSample


class CSTSpecError(RuntimeError):
    pass


class CSTSpecService:
    def __init__(self, results_service: Any):
        self._results = results_service

    def characterize_bandpass(
        self,
        *,
        center_frequency: float,
        bandwidth: float,
        frequency_unit: str = "GHz",
        input_port: int = 1,
        output_port: int = 2,
        result_id: str | None = None,
        search_span_factor: float = 3.0,
    ) -> dict[str, Any]:
        if bandwidth <= 0:
            raise CSTSpecError("bandwidth must be > 0.")
        if search_span_factor <= 0:
            raise CSTSpecError("search_span_factor must be > 0.")

        s21 = self._get_sparameter(output_port, input_port, result_id)
        s11 = self._get_sparameter(input_port, input_port, result_id)
        center = self._convert_frequency(center_frequency, frequency_unit, s21.x_unit)
        bw = self._convert_frequency(bandwidth, frequency_unit, s21.x_unit)
        f_lo = center - bw / 2.0
        f_hi = center + bw / 2.0
        if f_lo <= 0:
            raise CSTSpecError("Passband lower edge must be positive.")

        target_tx = self._band_samples(s21, f_lo, f_hi)
        target_rx = self._band_samples(s11, f_lo, f_hi)
        worst_tx = min(target_tx, key=lambda s: s.magnitude_db)
        best_tx = max(target_tx, key=lambda s: s.magnitude_db)
        worst_rl_sample = max(target_rx, key=lambda s: s.magnitude_db)

        search_half_span = max(bw * search_span_factor, bw)
        search_lo = max(s21.samples[0].x, center - search_half_span)
        search_hi = min(s21.samples[-1].x, center + search_half_span)
        local_tx = self._band_samples(s21, search_lo, search_hi)
        peak = max(local_tx, key=lambda s: s.magnitude_db)

        relative_threshold = peak.magnitude_db - 3.0
        relative_bands = CSTAnalysisService.bands(s21, relative_threshold, relation="above")
        relative_band = self._band_containing(relative_bands, peak.x)

        absolute_bands = CSTAnalysisService.bands(s21, -3.0, relation="above")
        absolute_band = self._band_containing(absolute_bands, peak.x)

        center_value = CSTAnalysisService.value_at_frequency(s21, center)
        lower_value = CSTAnalysisService.value_at_frequency(s21, f_lo)
        upper_value = CSTAnalysisService.value_at_frequency(s21, f_hi)

        return {
            "result_id": s21.result_id,
            "result_frequency_unit": s21.x_unit,
            "target": {
                "center_frequency": center,
                "bandwidth": bw,
                "lower_edge": f_lo,
                "upper_edge": f_hi,
            },
            "measured": {
                "peak_frequency": peak.x,
                "peak_s21_db": peak.magnitude_db,
                "peak_insertion_loss_db": -peak.magnitude_db,
                "center_frequency_error": peak.x - center,
                "center_frequency_abs_error": abs(peak.x - center),
                "center_insertion_loss_db": -float(center_value["magnitude_db"]),
                "lower_edge_insertion_loss_db": -float(lower_value["magnitude_db"]),
                "upper_edge_insertion_loss_db": -float(upper_value["magnitude_db"]),
                "worst_passband_insertion_loss_db": -worst_tx.magnitude_db,
                "worst_passband_insertion_loss_frequency": worst_tx.x,
                "best_passband_insertion_loss_db": -best_tx.magnitude_db,
                "passband_ripple_db": best_tx.magnitude_db - worst_tx.magnitude_db,
                "minimum_passband_return_loss_db": -worst_rl_sample.magnitude_db,
                "minimum_passband_return_loss_frequency": worst_rl_sample.x,
                "relative_3db_band": relative_band,
                "relative_3db_bandwidth": 0.0 if relative_band is None else float(relative_band["bandwidth"]),
                "absolute_minus_3db_band": absolute_band,
                "absolute_minus_3db_bandwidth": 0.0 if absolute_band is None else float(absolute_band["bandwidth"]),
            },
        }

    def evaluate_bandpass(
        self,
        *,
        center_frequency: float,
        bandwidth: float,
        frequency_unit: str = "GHz",
        max_insertion_loss_db: float = 1.2,
        input_port: int = 1,
        output_port: int = 2,
        min_return_loss_db: float | None = None,
        max_passband_ripple_db: float | None = None,
        stopbands: list[dict[str, float]] | None = None,
        result_id: str | None = None,
        max_center_error: float | None = None,
        max_bandwidth_error: float | None = None,
        bandwidth_measurement: str = "relative_3db",
    ) -> dict[str, Any]:
        if bandwidth <= 0:
            raise CSTSpecError("bandwidth must be > 0.")
        if max_insertion_loss_db < 0:
            raise CSTSpecError("max_insertion_loss_db cannot be negative.")
        if max_center_error is not None and max_center_error < 0:
            raise CSTSpecError("max_center_error cannot be negative.")
        if max_bandwidth_error is not None and max_bandwidth_error < 0:
            raise CSTSpecError("max_bandwidth_error cannot be negative.")

        characterization = self.characterize_bandpass(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
            result_id=result_id,
        )
        target = characterization["target"]
        measured = characterization["measured"]
        center = float(target["center_frequency"])
        bw = float(target["bandwidth"])
        f_lo = float(target["lower_edge"])
        f_hi = float(target["upper_edge"])

        s21 = self._get_sparameter(output_port, input_port, result_id)
        threshold = -max_insertion_loss_db
        qualifying = CSTAnalysisService.bands(s21, threshold, relation="above")
        containing = next((b for b in qualifying if b["start"] <= center <= b["stop"]), None)
        achieved_bw = 0.0 if containing is None else float(containing["bandwidth"])
        measured["achieved_bandwidth_at_loss_limit"] = achieved_bw
        measured["achieved_band_at_loss_limit"] = containing

        pass_il = measured["worst_passband_insertion_loss_db"] <= max_insertion_loss_db + 1e-9
        pass_rl = True if min_return_loss_db is None else measured["minimum_passband_return_loss_db"] >= min_return_loss_db - 1e-9
        pass_ripple = True if max_passband_ripple_db is None else measured["passband_ripple_db"] <= max_passband_ripple_db + 1e-9

        center_tolerance = None
        pass_center = True
        if max_center_error is not None:
            center_tolerance = self._convert_frequency(max_center_error, frequency_unit, s21.x_unit)
            pass_center = measured["center_frequency_abs_error"] <= center_tolerance + 1e-12

        bandwidth_measurement = bandwidth_measurement.strip().lower()
        bandwidth_map = {
            "relative_3db": "relative_3db_bandwidth",
            "absolute_minus_3db": "absolute_minus_3db_bandwidth",
            "loss_limit": "achieved_bandwidth_at_loss_limit",
        }
        if bandwidth_measurement not in bandwidth_map:
            raise CSTSpecError(
                "bandwidth_measurement must be relative_3db, absolute_minus_3db, or loss_limit."
            )
        measured_bw = float(measured[bandwidth_map[bandwidth_measurement]])
        bandwidth_error = measured_bw - bw
        measured["selected_bandwidth_measurement"] = bandwidth_measurement
        measured["selected_bandwidth"] = measured_bw
        measured["bandwidth_error"] = bandwidth_error
        measured["bandwidth_abs_error"] = abs(bandwidth_error)

        bandwidth_tolerance = None
        pass_bandwidth = True
        if max_bandwidth_error is not None:
            bandwidth_tolerance = self._convert_frequency(max_bandwidth_error, frequency_unit, s21.x_unit)
            pass_bandwidth = abs(bandwidth_error) <= bandwidth_tolerance + 1e-12

        stopband_results: list[dict[str, Any]] = []
        pass_stopbands = True
        for item in stopbands or []:
            try:
                sb_start = self._convert_frequency(float(item["start"]), frequency_unit, s21.x_unit)
                sb_stop = self._convert_frequency(float(item["stop"]), frequency_unit, s21.x_unit)
                required = float(item["min_attenuation_db"])
            except Exception as exc:
                raise CSTSpecError(
                    "Each stopband requires numeric start, stop and min_attenuation_db."
                ) from exc
            if sb_stop <= sb_start:
                raise CSTSpecError("stopband stop must be greater than start.")
            sb_samples = self._band_samples(s21, sb_start, sb_stop)
            worst_transmission_db = max(sample.magnitude_db for sample in sb_samples)
            minimum_attenuation_db = -worst_transmission_db
            passed = minimum_attenuation_db >= required - 1e-9
            pass_stopbands = pass_stopbands and passed
            stopband_results.append({
                "start": sb_start,
                "stop": sb_stop,
                "required_min_attenuation_db": required,
                "measured_min_attenuation_db": minimum_attenuation_db,
                "passed": passed,
            })
        measured["stopbands"] = stopband_results

        passed = bool(pass_il and pass_rl and pass_ripple and pass_stopbands and pass_center and pass_bandwidth)
        return {
            "passed": passed,
            "result_id": characterization["result_id"],
            "ports": {"input": input_port, "output": output_port},
            "result_frequency_unit": characterization["result_frequency_unit"],
            "target": {
                **target,
                "max_insertion_loss_db": max_insertion_loss_db,
                "min_return_loss_db": min_return_loss_db,
                "max_passband_ripple_db": max_passband_ripple_db,
                "stopbands": stopbands or [],
                "max_center_error": center_tolerance,
                "max_bandwidth_error": bandwidth_tolerance,
                "bandwidth_measurement": bandwidth_measurement,
            },
            "measured": measured,
            "checks": {
                "insertion_loss": pass_il,
                "return_loss": pass_rl,
                "passband_ripple": pass_ripple,
                "stopbands": pass_stopbands,
                "center_frequency": pass_center,
                "bandwidth": pass_bandwidth,
            },
        }

    def compare_bandpass_runs(
        self,
        *,
        run_a_id: str,
        run_b_id: str,
        center_frequency: float,
        bandwidth: float,
        frequency_unit: str = "GHz",
        input_port: int = 1,
        output_port: int = 2,
    ) -> dict[str, Any]:
        a = self.characterize_bandpass(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
            result_id=run_a_id,
        )
        b = self.characterize_bandpass(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            input_port=input_port,
            output_port=output_port,
            result_id=run_b_id,
        )
        ma, mb = a["measured"], b["measured"]
        keys = (
            "peak_frequency",
            "peak_insertion_loss_db",
            "center_insertion_loss_db",
            "worst_passband_insertion_loss_db",
            "minimum_passband_return_loss_db",
            "relative_3db_bandwidth",
            "absolute_minus_3db_bandwidth",
        )
        delta = {key: float(mb[key]) - float(ma[key]) for key in keys}
        return {"run_a": a, "run_b": b, "delta_b_minus_a": delta}

    @staticmethod
    def optimization_score(evaluation: dict[str, Any]) -> dict[str, float]:
        target = evaluation["target"]
        measured = evaluation["measured"]
        bw = max(float(target["bandwidth"]), 1e-30)
        max_il = max(float(target["max_insertion_loss_db"]), 1e-12)
        center_norm = abs(float(measured["center_frequency_error"])) / max(bw / 2.0, 1e-30)
        bandwidth_norm = abs(float(measured["bandwidth_error"])) / bw
        il_excess = max(0.0, float(measured["worst_passband_insertion_loss_db"]) - max_il) / max_il
        il_level = max(0.0, float(measured["worst_passband_insertion_loss_db"])) / max_il
        score = 3.0 * center_norm + 3.0 * bandwidth_norm + 6.0 * il_excess + 0.1 * il_level
        return {
            "score": score,
            "center_error_normalized": center_norm,
            "bandwidth_error_normalized": bandwidth_norm,
            "insertion_loss_excess_normalized": il_excess,
        }

    def _get_sparameter(self, port_out: int, port_in: int, result_id: str | None) -> CSTComplexResult:
        try:
            return self._results.get_sparameter(port_out, port_in, result_id=result_id)
        except TypeError:
            if result_id is not None:
                raise
            return self._results.get_sparameter(port_out, port_in)

    @staticmethod
    def _band_containing(bands: list[dict[str, float]], frequency: float) -> dict[str, float] | None:
        return next((b for b in bands if b["start"] <= frequency <= b["stop"]), None)

    @staticmethod
    def _band_samples(result: CSTComplexResult, start: float, stop: float) -> list[CSTComplexSample]:
        if not result.samples:
            raise CSTSpecError("Result contains no samples.")
        if start < result.samples[0].x or stop > result.samples[-1].x:
            raise CSTSpecError(
                f"Requested band {start}..{stop} lies outside result range "
                f"{result.samples[0].x}..{result.samples[-1].x} {result.x_unit or ''}."
            )
        values: list[CSTComplexSample] = []
        v = CSTAnalysisService.value_at_frequency(result, start)
        values.append(CSTComplexSample(start, float(v["real"]), float(v["imag"])))
        values.extend(s for s in result.samples if start < s.x < stop)
        v = CSTAnalysisService.value_at_frequency(result, stop)
        values.append(CSTComplexSample(stop, float(v["real"]), float(v["imag"])))
        return values

    @staticmethod
    def _convert_frequency(value: float, source_unit: str, target_unit: str | None) -> float:
        scales = {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9, "thz": 1e12}
        src = source_unit.strip().lower()
        dst = (target_unit or source_unit).strip().lower()
        if src not in scales or dst not in scales:
            raise CSTSpecError(f"Unsupported frequency conversion: {source_unit} -> {target_unit}")
        if not math.isfinite(value):
            raise CSTSpecError("Frequency values must be finite.")
        return value * scales[src] / scales[dst]
