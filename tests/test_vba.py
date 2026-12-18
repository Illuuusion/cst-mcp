import math
import pytest

from cst_mcp.vba import CSTVBAError, expr, vb_bool, vb_flag, vb_number, vb_string


def test_vb_string_escapes_quotes():
    assert vb_string('Rogers "X"') == '"Rogers ""X"""'


def test_expr_preserves_parameter_expression():
    assert expr('-board_w/2') == '-board_w/2'


def test_expr_rejects_newline():
    with pytest.raises(CSTVBAError):
        expr('x\ny')


def test_number_and_flags():
    assert vb_number(50) == '50'
    assert vb_bool(True) == 'True'
    assert vb_flag(False) == '"False"'
    with pytest.raises(CSTVBAError):
        vb_number(math.inf)
