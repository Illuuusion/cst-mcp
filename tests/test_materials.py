from cst_mcp.materials import CSTMaterialService


def test_material_library_cst_2026_comma_format():
    raw = 'Rogers RO4003C (loss free),Rogers RO4003C (lossy),Rogers RO4350B (lossy)'
    assert CSTMaterialService._normalize_library_result(raw) == [
        'Rogers RO4003C (loss free)',
        'Rogers RO4003C (lossy)',
        'Rogers RO4350B (lossy)',
    ]


def test_material_library_sequence_format():
    assert CSTMaterialService._normalize_library_result(['PEC', 'Vacuum']) == ['PEC', 'Vacuum']
