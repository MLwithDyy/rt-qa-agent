import operator
from pathlib import Path
import yaml

OPS = {
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}


def load_protocol(protocol_path: str | Path) -> dict:
    with open(protocol_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def evaluate_constraint(measured: float, op_str: str, threshold: float) -> bool:
    if op_str not in OPS:
        raise ValueError(f"Operator tidak didukung: {op_str}")
    return OPS[op_str](measured, threshold)
