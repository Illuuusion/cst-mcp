from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .history import CSTHistoryService
from .vba import expr, vb_flag, vb_string


class CSTSolverError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CSTSolverStatus:
    solver_name: str | None
    running: bool
    run_info: dict[str, Any] | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSTSolverService:
    def __init__(self, model3d: Any, history: CSTHistoryService | None = None):
        self._model3d = model3d
        self._history = history

    def active_solver_name(self) -> str | None:
        value = self._model3d.get_active_solver_name()
        return None if value is None else str(value)

    def is_running(self) -> bool:
        return bool(self._model3d.is_solver_running())

    def run_info(self) -> dict[str, Any] | None:
        value = self._model3d.get_solver_run_info()
        if value is None:
            return None
        if isinstance(value, dict):
            return {str(k): self._serial(v) for k, v in value.items()}
        return {"raw": self._serial(value)}

    def status(self) -> CSTSolverStatus:
        return CSTSolverStatus(self.active_solver_name(), self.is_running(), self.run_info())

    def set_frequency_range(self, f_min: object, f_max: object) -> dict[str, str]:
        history = self._require_history()
        lo, hi = expr(f_min, "f_min"), expr(f_max, "f_max")
        history.add("Set solver frequency range", f"Solver.FrequencyRange {vb_string(lo)}, {vb_string(hi)}")
        return {"f_min": lo, "f_max": hi}

    def change_solver_type(self, solver_type: str) -> str:
        history = self._require_history()
        solver_type = solver_type.strip()
        if not solver_type:
            raise CSTSolverError("solver_type cannot be empty.")
        history.add(f"Change solver type: {solver_type}", f"ChangeSolverType {vb_string(solver_type)}")
        return solver_type

    def configure_frequency_domain(
        self,
        *,
        norm_impedance: object = "50",
        accuracy_tet: object = "1e-5",
        adaptive_mesh: bool = True,
        result_samples: int = 5001,
        calculate_power_loss: bool = True,
        shield_all_ports: bool = True,
    ) -> dict[str, Any]:
        history = self._require_history()
        if result_samples < 2:
            raise CSTSolverError("result_samples must be >= 2.")
        z0 = expr(norm_impedance, "norm_impedance")
        acc = expr(accuracy_tet, "accuracy_tet")
        code = f'''Mesh.SetCreator "High Frequency"
With FDSolver
    .Reset
    .SetMethod "Tetrahedral", "General purpose"
    .OrderTet "Second"
    .OrderSrf "First"
    .Stimulation "All", "All"
    .ResetExcitationList
    .AutoNormImpedance "False"
    .NormingImpedance {vb_string(z0)}
    .ModesOnly "False"
    .ConsiderPortLossesTet "True"
    .SetShieldAllPorts {vb_flag(shield_all_ports)}
    .AccuracyTet {vb_string(acc)}
    .Type "Direct"
    .MeshAdaptionHex "False"
    .MeshAdaptionTet {vb_flag(adaptive_mesh)}
    .CalcPowerLoss {vb_flag(calculate_power_loss)}
    .SetNumberOfResultDataSamples {vb_string(result_samples)}
    .SetResultDataSamplingMode "Automatic"
End With'''
        history.add("Configure frequency-domain solver", code)
        return {
            "solver_type": "HF Frequency Domain",
            "norm_impedance": z0,
            "accuracy_tet": acc,
            "adaptive_mesh": adaptive_mesh,
            "result_samples": result_samples,
            "calculate_power_loss": calculate_power_loss,
            "shield_all_ports": shield_all_ports,
        }

    def configure_time_domain(
        self,
        *,
        steady_state_limit_db: object = "-40",
        mesh_adaption: bool = False,
        stimulation_port: int = 1,
        stimulation_mode: int = 1,
        use_arfilter: bool = True,
    ) -> dict[str, Any]:
        history = self._require_history()
        if stimulation_port < 1 or stimulation_mode < 1:
            raise CSTSolverError("stimulation_port and stimulation_mode must be >= 1.")
        limit = expr(steady_state_limit_db, "steady_state_limit_db")
        code = f'''ChangeSolverType "HF Time Domain"
With Solver
    .CalculationType "TD-S"
    .StimulationPort {vb_string(stimulation_port)}
    .StimulationMode {vb_string(stimulation_mode)}
    .SteadyStateLimit {vb_string(limit)}
    .MeshAdaption {vb_flag(mesh_adaption)}
    .CalculateModesOnly "False"
    .SParaSymmetry "False"
    .StoreTDResultsInCache "False"
    .FullDeembedding "False"
    .UseDistributedComputing "False"
    .UseArfilter {vb_flag(use_arfilter)}
End With'''
        history.add("Configure time-domain solver", code)
        return {
            "solver_type": "HF Time Domain",
            "steady_state_limit_db": limit,
            "mesh_adaption": mesh_adaption,
            "stimulation_port": stimulation_port,
            "stimulation_mode": stimulation_mode,
            "use_arfilter": use_arfilter,
        }

    def start(self) -> None:
        if self.is_running():
            raise CSTSolverError("A CST solver is already running.")
        self._model3d.start_solver()

    def run_blocking(self) -> None:
        if self.is_running():
            raise CSTSolverError("A CST solver is already running.")
        self._model3d.run_solver()

    def abort(self) -> None:
        if not self.is_running():
            raise CSTSolverError("No CST solver is currently running.")
        self._model3d.abort_solver()

    def pause(self) -> None:
        if not self.is_running():
            raise CSTSolverError("No CST solver is currently running.")
        self._model3d.pause_solver()

    def resume(self) -> None:
        self._model3d.resume_solver()

    def _require_history(self) -> CSTHistoryService:
        if self._history is None:
            raise CSTSolverError("History service is required for solver configuration.")
        return self._history

    @classmethod
    def _serial(cls, value: Any) -> Any:
        if isinstance(value, (str, int, float, bool, type(None))):
            return value
        if isinstance(value, dict):
            return {str(k): cls._serial(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._serial(v) for v in value]
        return str(value)
