from __future__ import annotations

from typing import Any


class CSTStudyError(RuntimeError):
    pass


class CSTStudyService:
    """Bounded engineering studies and finalization using the ordinary CST solve/result path."""

    def __init__(self, backend: Any):
        self._backend = backend

    def run_bandpass_cases(
        self,
        *,
        cases: list[dict[str, str]],
        center_frequency: float,
        bandwidth: float,
        frequency_unit: str = "GHz",
        max_insertion_loss_db: float = 1.2,
        input_port: int = 1,
        output_port: int = 2,
        min_return_loss_db: float | None = None,
        max_passband_ripple_db: float | None = None,
        stopbands: list[dict[str, float]] | None = None,
        max_center_error: float | None = None,
        max_bandwidth_error: float | None = None,
        bandwidth_measurement: str = "relative_3db",
        restore_parameters: bool = True,
        stop_on_pass: bool = False,
        keep_best: bool = False,
        confirm_best: bool = False,
    ) -> dict[str, Any]:
        if not cases:
            raise CSTStudyError("At least one parameter case is required.")
        if len(cases) > 25:
            raise CSTStudyError("A single MCP parameter study is limited to 25 cases.")
        if any(not isinstance(case, dict) or not case for case in cases):
            raise CSTStudyError("Every case must be a non-empty parameter mapping.")
        if restore_parameters and keep_best:
            raise CSTStudyError("restore_parameters and keep_best cannot both be true.")
        if confirm_best:
            keep_best = True
            restore_parameters = False

        names = sorted({name for case in cases for name in case})
        params = self._backend.parameters()
        original, created = self._capture_parameters(params, names)

        results: list[dict[str, Any]] = []
        active_case: dict[str, str] | None = None
        confirmed: dict[str, Any] | None = None
        try:
            for index, case in enumerate(cases):
                params.set_parameters(case)
                params.rebuild()
                self._backend.solver().run_blocking()
                evaluation = self._evaluate(
                    center_frequency=center_frequency,
                    bandwidth=bandwidth,
                    frequency_unit=frequency_unit,
                    max_insertion_loss_db=max_insertion_loss_db,
                    input_port=input_port,
                    output_port=output_port,
                    min_return_loss_db=min_return_loss_db,
                    max_passband_ripple_db=max_passband_ripple_db,
                    stopbands=stopbands,
                    max_center_error=max_center_error,
                    max_bandwidth_error=max_bandwidth_error,
                    bandwidth_measurement=bandwidth_measurement,
                )
                score = self._backend.specs().optimization_score(evaluation)
                row = {
                    "case_index": index,
                    "parameters": dict(case),
                    "evaluation": evaluation,
                    "ranking": score,
                }
                results.append(row)
                active_case = dict(case)
                if stop_on_pass and evaluation.get("passed"):
                    break

            ranked = sorted(
                results,
                key=lambda row: (
                    not row["evaluation"].get("passed", False),
                    float(row["ranking"]["score"]),
                    float(row["evaluation"]["measured"]["worst_passband_insertion_loss_db"]),
                ),
            )
            best = ranked[0] if ranked else None

            if keep_best and best is not None:
                best_case = dict(best["parameters"])
                if active_case != best_case:
                    params.set_parameters(best_case)
                    params.rebuild()
                    active_case = best_case
                if confirm_best:
                    self._backend.solver().run_blocking()
                    evaluation = self._evaluate(
                        center_frequency=center_frequency,
                        bandwidth=bandwidth,
                        frequency_unit=frequency_unit,
                        max_insertion_loss_db=max_insertion_loss_db,
                        input_port=input_port,
                        output_port=output_port,
                        min_return_loss_db=min_return_loss_db,
                        max_passband_ripple_db=max_passband_ripple_db,
                        stopbands=stopbands,
                        max_center_error=max_center_error,
                        max_bandwidth_error=max_bandwidth_error,
                        bandwidth_measurement=bandwidth_measurement,
                    )
                    confirmed = {
                        "parameters": best_case,
                        "evaluation": evaluation,
                        "ranking": self._backend.specs().optimization_score(evaluation),
                    }
        finally:
            if restore_parameters:
                self._restore_parameters(params, original, created)

        passed = [row for row in results if row["evaluation"].get("passed")]
        ranked = sorted(
            results,
            key=lambda row: (
                not row["evaluation"].get("passed", False),
                float(row["ranking"]["score"]),
                float(row["evaluation"]["measured"]["worst_passband_insertion_loss_db"]),
            ),
        )
        best = ranked[0] if ranked else None
        return {
            "case_count": len(results),
            "solver_run_count": len(results) + (1 if confirmed is not None else 0),
            "passed_count": len(passed),
            "restored_parameters": bool(restore_parameters),
            "kept_best_parameters": bool(keep_best and best is not None),
            "results_match_active_parameters": bool(confirm_best or (not restore_parameters and best is not None and active_case == best["parameters"])),
            "best_case": best,
            "confirmed_best": confirmed,
            "cases": results,
        }

    def run_bandpass_scenarios(
        self,
        *,
        scenarios: list[dict[str, Any]],
        center_frequency: float,
        bandwidth: float,
        frequency_unit: str = "GHz",
        max_insertion_loss_db: float = 1.2,
        input_port: int = 1,
        output_port: int = 2,
        restore_parameters: bool = True,
        restore_solid_materials: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run up to four explicit A/B engineering scenarios (parameters and/or material assignments)."""
        if not scenarios or len(scenarios) > 4:
            raise CSTStudyError("scenarios must contain 1..4 entries.")
        parameter_names = sorted({
            name
            for scenario in scenarios
            for name in (scenario.get("parameters") or {})
        })
        params = self._backend.parameters()
        original, created = self._capture_parameters(params, parameter_names)
        rows: list[dict[str, Any]] = []
        try:
            for index, scenario in enumerate(scenarios):
                name = str(scenario.get("name") or f"scenario-{index + 1}")
                overrides = scenario.get("parameters") or {}
                materials = scenario.get("solid_materials") or {}
                if not isinstance(overrides, dict) or not isinstance(materials, dict):
                    raise CSTStudyError("scenario parameters and solid_materials must be mappings.")
                if overrides:
                    params.set_parameters({str(k): str(v) for k, v in overrides.items()})
                for solid, material in materials.items():
                    self._backend.materials().change_solid_material(str(solid), str(material))
                params.rebuild()
                self._backend.solver().run_blocking()
                evaluation = self._evaluate(
                    center_frequency=center_frequency,
                    bandwidth=bandwidth,
                    frequency_unit=frequency_unit,
                    max_insertion_loss_db=max_insertion_loss_db,
                    input_port=input_port,
                    output_port=output_port,
                    min_return_loss_db=None,
                    max_passband_ripple_db=None,
                    stopbands=None,
                    max_center_error=None,
                    max_bandwidth_error=None,
                    bandwidth_measurement="relative_3db",
                )
                rows.append({
                    "scenario_index": index,
                    "name": name,
                    "parameters": dict(overrides),
                    "solid_materials": dict(materials),
                    "evaluation": evaluation,
                })
        finally:
            if restore_parameters:
                self._restore_parameters(params, original, created)
            if restore_solid_materials:
                for solid, material in restore_solid_materials.items():
                    self._backend.materials().change_solid_material(str(solid), str(material))
                params.rebuild()

        comparison = None
        if len(rows) == 2:
            a, b = rows[0]["evaluation"]["measured"], rows[1]["evaluation"]["measured"]
            comparison = {
                "scenario_b_minus_a": {
                    "center_insertion_loss_db": b["center_insertion_loss_db"] - a["center_insertion_loss_db"],
                    "worst_passband_insertion_loss_db": b["worst_passband_insertion_loss_db"] - a["worst_passband_insertion_loss_db"],
                    "minimum_passband_return_loss_db": b["minimum_passband_return_loss_db"] - a["minimum_passband_return_loss_db"],
                    "peak_frequency": b["peak_frequency"] - a["peak_frequency"],
                    "relative_3db_bandwidth": b["relative_3db_bandwidth"] - a["relative_3db_bandwidth"],
                }
            }
        return {
            "scenario_count": len(rows),
            "solver_run_count": len(rows),
            "restored_parameters": restore_parameters,
            "restored_solid_materials": bool(restore_solid_materials),
            "scenarios": rows,
            "comparison": comparison,
        }

    def finalize_bandpass_design(
        self,
        *,
        parameters: dict[str, str] | None,
        center_frequency: float,
        bandwidth: float,
        max_insertion_loss_db: float,
        project_path: str,
        touchstone_path: str,
        frequency_unit: str = "GHz",
        input_port: int = 1,
        output_port: int = 2,
        min_return_loss_db: float | None = None,
        max_passband_ripple_db: float | None = None,
        stopbands: list[dict[str, float]] | None = None,
        max_center_error: float | None = None,
        max_bandwidth_error: float | None = None,
        bandwidth_measurement: str = "relative_3db",
        require_pass: bool = False,
        overwrite_project: bool = False,
        touchstone_format: str = "RI",
        z0: float = 50.0,
    ) -> dict[str, Any]:
        """Restore final parameters, run once, evaluate, then save CST and Touchstone from that exact run."""
        params = self._backend.parameters()
        if parameters:
            params.set_parameters(parameters)
        params.rebuild()
        self._backend.solver().run_blocking()
        evaluation = self._evaluate(
            center_frequency=center_frequency,
            bandwidth=bandwidth,
            frequency_unit=frequency_unit,
            max_insertion_loss_db=max_insertion_loss_db,
            input_port=input_port,
            output_port=output_port,
            min_return_loss_db=min_return_loss_db,
            max_passband_ripple_db=max_passband_ripple_db,
            stopbands=stopbands,
            max_center_error=max_center_error,
            max_bandwidth_error=max_bandwidth_error,
            bandwidth_measurement=bandwidth_measurement,
        )
        run_id = str(evaluation["result_id"])
        if require_pass and not evaluation.get("passed"):
            return {
                "finalized": False,
                "saved": False,
                "exported": False,
                "reason": "Specification did not pass; require_pass=True.",
                "parameters": dict(parameters or {}),
                "result_id": run_id,
                "evaluation": evaluation,
            }

        project = self._backend.project().save_as(project_path, overwrite=overwrite_project)
        export = self._backend.results().export_touchstone(
            touchstone_path,
            z0=z0,
            data_format=touchstone_format,
            result_id=run_id,
        )
        return {
            "finalized": True,
            "saved": True,
            "exported": True,
            "parameters": dict(parameters or {}),
            "result_id": run_id,
            "project": project,
            "touchstone": export,
            "evaluation": evaluation,
            "provenance": {
                "project_and_touchstone_use_same_confirmed_result_id": export.get("result_id") == run_id,
                "final_solver_run_completed_before_save": True,
            },
        }

    def _evaluate(self, **kwargs: Any) -> dict[str, Any]:
        return self._backend.specs().evaluate_bandpass(**kwargs)

    @staticmethod
    def _capture_parameters(params: Any, names: list[str]) -> tuple[dict[str, str], list[str]]:
        original: dict[str, str] = {}
        created: list[str] = []
        for name in names:
            if params.exists(name):
                p = params.get_parameter(name)
                if p.expression is not None:
                    original[name] = p.expression
            else:
                created.append(name)
        return original, created

    @staticmethod
    def _restore_parameters(params: Any, original: dict[str, str], created: list[str]) -> None:
        if original:
            params.set_parameters(original)
        for name in created:
            try:
                if params.exists(name):
                    params.delete(name)
            except Exception:
                pass
        if original or created:
            params.rebuild()
