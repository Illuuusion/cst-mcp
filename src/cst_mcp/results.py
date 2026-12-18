from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class CSTResultError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTComplexSample:
    x: float
    real: float
    imag: float

    @property
    def magnitude(self) -> float:
        return math.hypot(self.real, self.imag)

    @property
    def magnitude_db(self) -> float:
        mag = self.magnitude
        return float("-inf") if mag <= 0 else 20.0 * math.log10(mag)

    @property
    def phase_deg(self) -> float:
        return math.degrees(math.atan2(self.imag, self.real))

    def to_dict(self) -> dict[str, float]:
        return {
            **asdict(self),
            "magnitude": self.magnitude,
            "magnitude_db": self.magnitude_db,
            "phase_deg": self.phase_deg,
        }


@dataclass(frozen=True, slots=True)
class CSTComplexResult:
    tree_path: str
    result_id: str
    x_unit: str | None
    y_unit: str | None
    samples: list[CSTComplexSample]

    def to_dict(self, max_points: int | None = None) -> dict[str, Any]:
        selected = self._select_samples(max_points)
        return {
            "tree_path": self.tree_path,
            "result_id": self.result_id,
            "x_unit": self.x_unit,
            "y_unit": self.y_unit,
            "count": len(self.samples),
            "returned_count": len(selected),
            "downsampled": len(selected) != len(self.samples),
            "samples": [s.to_dict() for s in selected],
        }

    def _select_samples(self, max_points: int | None) -> list[CSTComplexSample]:
        if max_points is None or len(self.samples) <= max_points:
            return self.samples
        if max_points <= 0:
            raise CSTResultError("max_points must be greater than zero.")
        if max_points == 1:
            return [self.samples[0]]
        last = len(self.samples) - 1
        indices = [round(i * last / (max_points - 1)) for i in range(max_points)]
        return [self.samples[i] for i in dict.fromkeys(indices)]


class CSTResultService:
    S_PARAMETER_PREFIX = "1D Results\\S-Parameters\\"

    def __init__(self, model3d: Any):
        self._model3d = model3d

    def _result_tree(self):
        tree = self._model3d.ResultTree
        return tree() if callable(tree) else tree

    def list_tree_items(self, prefix: str | None = None, max_items: int = 5000) -> list[str]:
        if max_items < 1:
            raise CSTResultError("max_items must be >= 1.")
        items = [str(x) for x in self._model3d.get_tree_items()]
        if prefix:
            items = [x for x in items if x.startswith(prefix)]
        return items[:max_items]

    def list_sparameters(self) -> list[str]:
        results: list[str] = []
        for path in self.list_tree_items():
            if not path.startswith(self.S_PARAMETER_PREFIX):
                continue
            name = path[len(self.S_PARAMETER_PREFIX):]
            if "\\" in name or not name.startswith("S"):
                continue
            results.append(name)
        return sorted(set(results), key=self._sparam_sort_key)

    def get_result_ids(self, tree_path: str) -> list[str]:
        tree = self._result_tree()
        if not tree.DoesTreeItemExist(tree_path):
            raise CSTResultError(f"CST result does not exist: {tree_path}")
        ids = tree.GetResultIDsFromTreeItem(tree_path)
        return [] if ids is None else [str(x) for x in list(ids)]

    def get_complex_result(self, tree_path: str, result_id: str | None = None) -> CSTComplexResult:
        tree = self._result_tree()
        ids = self.get_result_ids(tree_path)
        if not ids:
            raise CSTResultError(f"No result data available for: {tree_path}")
        selected_id = ids[-1] if result_id is None else str(result_id)
        if selected_id not in ids:
            raise CSTResultError(
                f"Result id {selected_id!r} is not available for {tree_path}. Available ids: {ids}"
            )
        result = tree.GetResultFromTreeItem(tree_path, selected_id)
        count = int(result.GetN())
        samples = [
            CSTComplexSample(
                x=float(result.GetX(i)),
                real=float(result.GetYRe(i)),
                imag=float(result.GetYIm(i)),
            )
            for i in range(count)
        ]
        return CSTComplexResult(
            tree_path=tree_path,
            result_id=selected_id,
            x_unit=self._safe_string_call(result.GetXUnit),
            y_unit=self._safe_string_call(result.GetYUnit),
            samples=samples,
        )

    def get_latest_complex_result(self, tree_path: str) -> CSTComplexResult:
        return self.get_complex_result(tree_path, None)

    def get_sparameter(
        self,
        port_out: int,
        port_in: int,
        result_id: str | None = None,
    ) -> CSTComplexResult:
        if port_out < 1 or port_in < 1:
            raise CSTResultError("Port numbers must be >= 1.")
        return self.get_complex_result(
            f"{self.S_PARAMETER_PREFIX}S{port_out},{port_in}",
            result_id,
        )

    def get_sparameter_run_ids(self, port_out: int = 2, port_in: int = 1) -> list[str]:
        if port_out < 1 or port_in < 1:
            raise CSTResultError("Port numbers must be >= 1.")
        return self.get_result_ids(f"{self.S_PARAMETER_PREFIX}S{port_out},{port_in}")

    def infer_port_count(self) -> int:
        ports: set[int] = set()
        for name in self.list_sparameters():
            try:
                left, right = name[1:].split(",", 1)
                ports.update((int(left), int(right)))
            except Exception:
                continue
        if not ports:
            raise CSTResultError("No S-parameters are available to infer port count.")
        return max(ports)

    def export_touchstone(
        self,
        path: str,
        *,
        z0: float = 50.0,
        data_format: str = "RI",
        result_id: str | None = None,
    ) -> dict[str, Any]:
        n = self.infer_port_count()
        if n > 16:
            raise CSTResultError("Refusing to export more than 16 ports in one tool call.")
        fmt = data_format.upper().strip()
        if fmt not in {"RI", "MA", "DB"}:
            raise CSTResultError("data_format must be RI, MA, or DB.")
        target = Path(path).expanduser()
        expected_suffix = f".s{n}p"
        if target.suffix.lower() != expected_suffix:
            target = target.with_suffix(expected_suffix)
        target.parent.mkdir(parents=True, exist_ok=True)

        matrix: dict[tuple[int, int], CSTComplexResult] = {}
        for port_in in range(1, n + 1):
            for port_out in range(1, n + 1):
                matrix[(port_out, port_in)] = self.get_sparameter(port_out, port_in, result_id=result_id)
        reference = matrix[(1, 1)]
        self._validate_common_grid(reference, matrix.values())
        unit = self._touchstone_unit(reference.x_unit)

        lines = [f"# {unit} S {fmt} R {z0:g}"]
        for idx, sample in enumerate(reference.samples):
            row = [self._fmt(sample.x)]
            for port_in in range(1, n + 1):
                for port_out in range(1, n + 1):
                    s = matrix[(port_out, port_in)].samples[idx]
                    if fmt == "RI":
                        row.extend((self._fmt(s.real), self._fmt(s.imag)))
                    elif fmt == "MA":
                        row.extend((self._fmt(s.magnitude), self._fmt(s.phase_deg)))
                    else:
                        row.extend((self._fmt(s.magnitude_db), self._fmt(s.phase_deg)))
            lines.append(" ".join(row))
        target.write_text("\n".join(lines) + "\n", encoding="ascii")
        return {
            "path": str(target),
            "ports": n,
            "points": len(reference.samples),
            "format": fmt,
            "frequency_unit": unit,
            "z0": z0,
            "result_id": reference.result_id,
        }

    @staticmethod
    def _validate_common_grid(reference: CSTComplexResult, results) -> None:
        xs = [s.x for s in reference.samples]
        for result in results:
            if len(result.samples) != len(xs):
                raise CSTResultError("S-parameters do not share the same frequency grid.")
            for a, b in zip(xs, (s.x for s in result.samples)):
                if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12):
                    raise CSTResultError("S-parameters do not share the same frequency grid.")

    @staticmethod
    def _touchstone_unit(unit: str | None) -> str:
        value = (unit or "GHz").upper()
        return value if value in {"HZ", "KHZ", "MHZ", "GHZ"} else "GHZ"

    @staticmethod
    def _fmt(value: float) -> str:
        return f"{value:.12g}"

    @staticmethod
    def _sparam_sort_key(name: str):
        try:
            a, b = name[1:].split(",")
            return int(b), int(a)
        except Exception:
            return (9999, 9999)

    @staticmethod
    def _safe_string_call(function) -> str | None:
        try:
            value = function()
        except Exception:
            return None
        return None if value is None else str(value)
