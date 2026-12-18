from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from .results import CSTComplexResult, CSTComplexSample


class CSTAnalysisError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SParameterExtremum:
    frequency: float
    magnitude_db: float
    magnitude: float
    phase_deg: float

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SParameterSummary:
    parameter: str
    x_unit: str | None
    point_count: int
    minimum: SParameterExtremum
    maximum: SParameterExtremum
    frequency_start: float
    frequency_stop: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "parameter": self.parameter,
            "x_unit": self.x_unit,
            "point_count": self.point_count,
            "frequency_start": self.frequency_start,
            "frequency_stop": self.frequency_stop,
            "minimum": self.minimum.to_dict(),
            "maximum": self.maximum.to_dict(),
        }


class CSTAnalysisService:
    @staticmethod
    def summarize_sparameter(name: str, result: CSTComplexResult) -> SParameterSummary:
        samples = CSTAnalysisService._samples(result)
        mn = min(samples, key=lambda s: s.magnitude_db)
        mx = max(samples, key=lambda s: s.magnitude_db)
        return SParameterSummary(
            parameter=name,
            x_unit=result.x_unit,
            point_count=len(samples),
            frequency_start=samples[0].x,
            frequency_stop=samples[-1].x,
            minimum=CSTAnalysisService._extremum(mn),
            maximum=CSTAnalysisService._extremum(mx),
        )

    @staticmethod
    def value_at_frequency(result: CSTComplexResult, frequency: float) -> dict[str, float]:
        samples = CSTAnalysisService._samples(result)
        if frequency < samples[0].x or frequency > samples[-1].x:
            raise CSTAnalysisError(
                f"frequency {frequency} is outside result range {samples[0].x}..{samples[-1].x} {result.x_unit or ''}".strip()
            )
        # Binary search would be faster, but result sizes are typically modest and
        # this keeps the implementation dependency-free and deterministic.
        for left, right in zip(samples, samples[1:]):
            if math.isclose(frequency, left.x, rel_tol=0, abs_tol=1e-15):
                return left.to_dict()
            if left.x <= frequency <= right.x:
                if right.x == left.x:
                    return left.to_dict()
                t = (frequency - left.x) / (right.x - left.x)
                sample = CSTComplexSample(
                    x=frequency,
                    real=left.real + t * (right.real - left.real),
                    imag=left.imag + t * (right.imag - left.imag),
                )
                return sample.to_dict()
        return samples[-1].to_dict()

    @staticmethod
    def threshold_crossings(result: CSTComplexResult, threshold_db: float) -> list[float]:
        samples = CSTAnalysisService._samples(result)
        crossings: list[float] = []
        for a, b in zip(samples, samples[1:]):
            ya = a.magnitude_db - threshold_db
            yb = b.magnitude_db - threshold_db
            if ya == 0:
                crossings.append(a.x)
            if ya == 0 and yb == 0:
                continue
            if ya * yb < 0 or yb == 0:
                denom = b.magnitude_db - a.magnitude_db
                if denom == 0:
                    x = a.x
                else:
                    x = a.x + (threshold_db - a.magnitude_db) * (b.x - a.x) / denom
                if not crossings or not math.isclose(crossings[-1], x, rel_tol=0, abs_tol=1e-12):
                    crossings.append(x)
        return crossings

    @staticmethod
    def bands(result: CSTComplexResult, threshold_db: float, relation: str = "below") -> list[dict[str, float]]:
        relation = relation.strip().lower()
        if relation not in {"below", "above"}:
            raise CSTAnalysisError("relation must be 'below' or 'above'.")
        samples = CSTAnalysisService._samples(result)
        crossings = CSTAnalysisService.threshold_crossings(result, threshold_db)
        breakpoints = [samples[0].x, *crossings, samples[-1].x]
        out: list[dict[str, float]] = []
        for lo, hi in zip(breakpoints, breakpoints[1:]):
            mid = (lo + hi) / 2
            value = CSTAnalysisService.value_at_frequency(result, mid)["magnitude_db"]
            ok = value <= threshold_db if relation == "below" else value >= threshold_db
            if ok and hi > lo:
                if out and math.isclose(out[-1]["stop"], lo, rel_tol=0, abs_tol=1e-12):
                    out[-1]["stop"] = hi
                    out[-1]["bandwidth"] = hi - out[-1]["start"]
                else:
                    out.append({"start": lo, "stop": hi, "bandwidth": hi - lo})
        return out

    @staticmethod
    def resonances(result: CSTComplexResult, max_count: int = 10, min_prominence_db: float = 0.0) -> list[dict[str, float]]:
        samples = CSTAnalysisService._samples(result)
        if max_count < 1:
            raise CSTAnalysisError("max_count must be >= 1.")
        candidates: list[tuple[float, CSTComplexSample, float]] = []
        for i in range(1, len(samples) - 1):
            prev_, cur, next_ = samples[i - 1], samples[i], samples[i + 1]
            if cur.magnitude_db <= prev_.magnitude_db and cur.magnitude_db <= next_.magnitude_db:
                prominence = min(prev_.magnitude_db, next_.magnitude_db) - cur.magnitude_db
                if prominence >= min_prominence_db:
                    candidates.append((cur.magnitude_db, cur, prominence))
        candidates.sort(key=lambda item: item[0])
        return [
            {
                "frequency": sample.x,
                "magnitude_db": sample.magnitude_db,
                "phase_deg": sample.phase_deg,
                "local_prominence_db": prominence,
            }
            for _, sample, prominence in candidates[:max_count]
        ]

    @staticmethod
    def group_delay(result: CSTComplexResult, max_points: int = 500) -> dict[str, Any]:
        if max_points < 1:
            raise CSTAnalysisError("max_points must be >= 1.")
        samples = CSTAnalysisService._samples(result)
        if len(samples) < 3:
            raise CSTAnalysisError("At least 3 samples are required for group delay.")
        scale = CSTAnalysisService._frequency_scale(result.x_unit)
        phases = [math.atan2(s.imag, s.real) for s in samples]
        unwrapped = [phases[0]]
        for phase in phases[1:]:
            delta = phase - unwrapped[-1]
            while delta > math.pi:
                phase -= 2 * math.pi
                delta = phase - unwrapped[-1]
            while delta < -math.pi:
                phase += 2 * math.pi
                delta = phase - unwrapped[-1]
            unwrapped.append(phase)
        delays: list[dict[str, float]] = []
        for i in range(1, len(samples) - 1):
            f0 = samples[i - 1].x * scale
            f1 = samples[i + 1].x * scale
            dphi = unwrapped[i + 1] - unwrapped[i - 1]
            tau_s = -dphi / (2 * math.pi * (f1 - f0))
            delays.append({"frequency": samples[i].x, "group_delay_s": tau_s, "group_delay_ns": tau_s * 1e9})
        if len(delays) > max_points:
            if max_points == 1:
                delays = [delays[len(delays) // 2]]
            else:
                last = len(delays) - 1
                ids = list(dict.fromkeys(round(i * last / (max_points - 1)) for i in range(max_points)))
                delays = [delays[i] for i in ids]
        return {"x_unit": result.x_unit, "count": len(samples) - 2, "returned_count": len(delays), "samples": delays}

    @staticmethod
    def reflection_metrics(result: CSTComplexResult, frequency: float, z0: float = 50.0) -> dict[str, float]:
        value = CSTAnalysisService.value_at_frequency(result, frequency)
        gamma_mag = float(value["magnitude"])
        return_loss = -float(value["magnitude_db"])
        vswr = float("inf") if gamma_mag >= 1 else (1 + gamma_mag) / (1 - gamma_mag)
        re, im = float(value["real"]), float(value["imag"])
        denom_re, denom_im = 1 - re, -im
        denom = denom_re * denom_re + denom_im * denom_im
        if denom == 0:
            z_re = z_im = float("inf")
        else:
            # z = z0 * (1 + gamma)/(1 - gamma)
            num_re, num_im = 1 + re, im
            z_re = z0 * (num_re * denom_re + num_im * denom_im) / denom
            z_im = z0 * (num_im * denom_re - num_re * denom_im) / denom
        return {
            "frequency": frequency,
            "s_db": float(value["magnitude_db"]),
            "return_loss_db": return_loss,
            "vswr": vswr,
            "impedance_real_ohm": z_re,
            "impedance_imag_ohm": z_im,
            "phase_deg": float(value["phase_deg"]),
        }

    @staticmethod
    def two_port_metrics(s11: CSTComplexResult, s21: CSTComplexResult, frequency: float, z0: float = 50.0) -> dict[str, float]:
        refl = CSTAnalysisService.reflection_metrics(s11, frequency, z0)
        trans = CSTAnalysisService.value_at_frequency(s21, frequency)
        return {
            **refl,
            "s21_db": float(trans["magnitude_db"]),
            "insertion_loss_db": -float(trans["magnitude_db"]),
            "s21_phase_deg": float(trans["phase_deg"]),
        }

    @staticmethod
    def _samples(result: CSTComplexResult) -> list[CSTComplexSample]:
        if not result.samples:
            raise CSTAnalysisError(f"No samples available for {result.tree_path}")
        return result.samples

    @staticmethod
    def _extremum(sample: CSTComplexSample) -> SParameterExtremum:
        return SParameterExtremum(sample.x, sample.magnitude_db, sample.magnitude, sample.phase_deg)

    @staticmethod
    def _frequency_scale(unit: str | None) -> float:
        mapping = {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9, "thz": 1e12}
        key = (unit or "Hz").lower()
        if key not in mapping:
            raise CSTAnalysisError(f"Unsupported frequency unit for group delay: {unit}")
        return mapping[key]
