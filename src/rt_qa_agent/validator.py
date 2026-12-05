import operator
import zipfile
from pathlib import Path
import yaml

OPS = {
    '<': operator.lt,
    '<=': operator.le,
    '>': operator.gt,
    '>=': operator.ge,
}


def load_protocol(protocol_path: str | Path) -> dict:
    with open(protocol_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def evaluate_constraint(measured: float, op_str: str, threshold: float) -> bool:
    if op_str not in OPS:
        raise ValueError(f'Operator tidak didukung: {op_str}')
    return OPS[op_str](measured, threshold)


def safe_extract_zip(
    zf: zipfile.ZipFile, dest_dir: str | Path, max_bytes: int = 200 * 1024 * 1024
) -> None:
    root = Path(dest_dir).resolve()
    total_size = 0
    for member in zf.infolist():
        if member.is_dir():
            continue
        total_size += member.file_size
        if total_size > max_bytes:
            raise ValueError('Ukuran total arsip ZIP melebihi batas 200 MB.')
        target = (root / member.filename).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f'Path tidak valid di dalam arsip ZIP: {member.filename}')
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(member) as src, open(target, 'wb') as dst:
            dst.write(src.read())
