import pytest
from pathlib import Path
from rt_qa_agent.validator import evaluate_constraint, load_protocol


def test_evaluate_constraint_operators():
    assert evaluate_constraint(52.0, ">=", 50.0) is True
    assert evaluate_constraint(49.9, ">=", 50.0) is False
    assert evaluate_constraint(5.0, "<", 30.0) is True
    assert evaluate_constraint(14.06, "<", 10.0) is False


def test_invalid_operator():
    with pytest.raises(ValueError):
        evaluate_constraint(10.0, "==", 10.0)


def test_load_all_protocols():
    protocol_files = list(Path("protocols").glob("*.yaml"))
    assert len(protocol_files) >= 3
    for pf in protocol_files:
        data = load_protocol(pf)
        assert "protocol_name" in data
        assert "dose_constraints" in data
