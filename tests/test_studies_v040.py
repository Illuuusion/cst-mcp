from dataclasses import dataclass

from cst_mcp.studies import CSTStudyService


@dataclass
class P:
    expression: str


class FakeParams:
    def __init__(self):
        self.values = {"x": "1"}
        self.rebuilds = 0
    def exists(self, name): return name in self.values
    def get_parameter(self, name): return P(self.values[name])
    def set_parameters(self, values): self.values.update(values)
    def delete(self, name): self.values.pop(name, None)
    def rebuild(self): self.rebuilds += 1


class FakeSolver:
    def __init__(self, backend): self.backend = backend
    def run_blocking(self): self.backend.runs += 1


class FakeSpecs:
    def __init__(self, backend): self.backend = backend
    def evaluate_bandpass(self, **kwargs):
        x = float(self.backend.params.values.get("x", "1"))
        # best at x=2
        il = 0.7 if x == 2 else 2.5
        center_error = 0.0 if x == 2 else 0.003
        bw_error = 0.0 if x == 2 else 0.010
        return {
            "passed": x == 2,
            "result_id": f"run-{self.backend.runs}",
            "target": {"bandwidth": 0.005, "max_insertion_loss_db": 1.2},
            "measured": {
                "worst_passband_insertion_loss_db": il,
                "passband_ripple_db": 0.1,
                "center_frequency_error": center_error,
                "bandwidth_error": bw_error,
            },
        }
    def optimization_score(self, evaluation):
        return {"score": evaluation["measured"]["worst_passband_insertion_loss_db"]}


class FakeProject:
    def save_as(self, path, overwrite=False): return {"filename": path}


class FakeResults:
    def export_touchstone(self, path, z0=50, data_format="RI", result_id=None):
        return {"path": path, "result_id": result_id}


class FakeMaterials:
    def __init__(self): self.changes = []
    def change_solid_material(self, solid, material): self.changes.append((solid, material))


class FakeBackend:
    def __init__(self):
        self.params = FakeParams(); self.runs = 0
        self._solver = FakeSolver(self); self._specs = FakeSpecs(self)
        self._project = FakeProject(); self._results = FakeResults(); self._materials = FakeMaterials()
    def parameters(self): return self.params
    def solver(self): return self._solver
    def specs(self): return self._specs
    def project(self): return self._project
    def results(self): return self._results
    def materials(self): return self._materials


def test_parameter_study_confirm_best_leaves_confirmed_state():
    b = FakeBackend(); svc = CSTStudyService(b)
    out = svc.run_bandpass_cases(
        cases=[{"x":"1"},{"x":"2"},{"x":"3"}],
        center_frequency=1.0,
        bandwidth=0.005,
        max_insertion_loss_db=1.2,
        keep_best=True,
        confirm_best=True,
        restore_parameters=False,
    )
    assert b.params.values["x"] == "2"
    assert out["confirmed_best"] is not None
    assert out["results_match_active_parameters"] is True
    assert out["solver_run_count"] == 4


def test_finalize_saves_and_exports_same_result_id():
    b = FakeBackend(); svc = CSTStudyService(b)
    b.params.values["x"] = "2"
    out = svc.finalize_bandpass_design(
        parameters={"x":"2"},
        center_frequency=1.0,
        bandwidth=0.005,
        max_insertion_loss_db=1.2,
        project_path="final.cst",
        touchstone_path="final.s2p",
    )
    assert out["finalized"] is True
    assert out["project"]["filename"] == "final.cst"
    assert out["touchstone"]["result_id"] == out["result_id"]
    assert out["provenance"]["project_and_touchstone_use_same_confirmed_result_id"] is True
