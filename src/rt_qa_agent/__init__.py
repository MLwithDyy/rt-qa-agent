import argparse
import asyncio
import sys
from pathlib import Path
from rt_qa_agent.agent import run_audit


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog='rt-qa-agent',
        description='Deterministic AI-assisted QA audit agent for radiotherapy treatment plans.',
    )
    parser.add_argument(
        '--dicom-dir',
        default='./data/sample_patient',
        help='Direktori berisi berkas DICOM RT (RTSTRUCT, RTPLAN, RTDOSE, dan opsional CT/NIfTI).',
    )
    parser.add_argument(
        '--protocol',
        default='./protocols/lung_sbrt_rtog0813.yaml',
        help='Path menuju berkas protokol klinis YAML.',
    )
    parser.add_argument(
        '-o',
        '--output',
        default=None,
        help='Path opsional untuk menyimpan hasil laporan JSON.',
    )
    parser.add_argument(
        '--timeout',
        type=float,
        default=90.0,
        help='Batas waktu eksekusi audit dalam detik (default: 90).',
    )
    args = parser.parse_args(argv)

    dicom_path = Path(args.dicom_dir)
    if not dicom_path.exists():
        raise FileNotFoundError(f'Direktori DICOM tidak ditemukan: {dicom_path}')

    protocol_path = Path(args.protocol)
    if not protocol_path.exists():
        raise FileNotFoundError(f'Berkas protokol tidak ditemukan: {protocol_path}')

    report = asyncio.run(
        run_audit(str(dicom_path), str(protocol_path), timeout_sec=args.timeout)
    )
    output_json = report.model_dump_json(indent=2)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output_json, encoding='utf-8')
        print(f'Laporan QA disimpan ke: {out_path}', file=sys.stderr)

    print(output_json)
