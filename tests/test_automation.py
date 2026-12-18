import pytest

from cst_mcp.automation import CSTAutomationError, CSTAutomationService
from cst_mcp.history import CSTHistoryService


class FakeQueryObject:
    def GetName(self, index):
        return f"item-{index}"

    def Create(self):
        return "mutated"


class FakeModel:
    def __init__(self):
        self.calls = []
        self.Material = FakeQueryObject()

    def add_to_history(self, title, code):
        self.calls.append((title, code))


def service():
    model = FakeModel()
    return model, CSTAutomationService(model, CSTHistoryService(model))


def test_structured_with_block_is_history_safe():
    model, automation = service()
    result = automation.add_with_block(
        "Create custom object",
        "Brick",
        [
            {"method": "Reset"},
            {"method": "Name", "args": ["box"]},
            {"method": "Xrange", "args": ["-w/2", "w/2"]},
            {"method": "Create"},
        ],
    )
    assert model.calls
    code = result["vba_code"]
    assert "With Brick" in code
    assert '.Name "box"' in code
    assert '.Xrange "-w/2", "w/2"' in code
    assert "End With" in code


def test_readonly_call_allows_getter_and_rejects_mutator():
    _, automation = service()
    out = automation.readonly_call("Material", "GetName", [2])
    assert out["result"] == "item-2"
    with pytest.raises(CSTAutomationError):
        automation.readonly_call("Material", "Create", [])


def test_invalid_identifiers_are_rejected():
    _, automation = service()
    with pytest.raises(CSTAutomationError):
        automation.preview_with_block("Brick\nMsgBox", [{"method": "Create"}])
