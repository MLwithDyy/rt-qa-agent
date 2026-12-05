import asyncio
import io
import sys
import zipfile
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from rt_qa_agent import main as cli_main
from rt_qa_agent.agent import _mcp_command_and_args
from rt_qa_agent.schemas import ConstraintResult, PlanCheckResult, QAAuditReport
from rt_qa_agent.validator import safe_extract_zip


def _make_report(
    fractions_planned: int = 5,
    fractions_expected: int = 5,
    constraint_statuses: list[str] | None = None,
    non_standard: list[str] | None = None,
    claimed_overall: str = 'PASS',
) -> QAAuditReport:
    statuses = constraint_statuses or ['PASS']
    constraints = [
        ConstraintResult(
            structure=f'ROI_{i}',
            metric='D95',
            measured_value=50.0,
            threshold='>= 50.0 Gy',
            status=st,
        )
        for i, st in enumerate(statuses, start=1)
    ]
    return QAAuditReport(
        patient_id_hash='ANON_TEST',
        protocol_name='RTOG_0813_Lung_SBRT',
        plan_check=PlanCheckResult(
            fractions_planned=fractions_planned,
            fractions_expected=fractions_expected,
            fractions_match=True,
            radiation_type='PHOTON',
            beam_technique='DYNAMIC',
        ),
        tg263_compliance=True,
        non_standard_structures=non_standard or [],
        constraint_results=constraints,
        overall_status=claimed_overall,
        clinical_summary='Ringkasan uji.',
    )


def test_deterministic_report_validator():
    r_fail = _make_report(constraint_statuses=['PASS', 'FAIL'], claimed_overall='PASS')
    assert r_fail.overall_status == 'FAIL'

    r_frac = _make_report(fractions_planned=5, fractions_expected=25, claimed_overall='PASS')
    assert r_frac.plan_check.fractions_match is False
    assert r_frac.overall_status == 'FAIL'

    r_warn = _make_report(non_standard=['ROI_4'], claimed_overall='PASS')
    assert r_warn.tg263_compliance is False
    assert r_warn.overall_status == 'WARNING'

    r_pass = _make_report()
    assert r_pass.overall_status == 'PASS'


def test_safe_extract_zip_security(tmp_path: Path):
    buf_slip = io.BytesIO()
    with zipfile.ZipFile(buf_slip, 'w') as zf:
        zf.writestr('../escape.txt', 'malicious')
    buf_slip.seek(0)
    with zipfile.ZipFile(buf_slip, 'r') as zf:
        with pytest.raises(ValueError, match='Path tidak valid'):
            safe_extract_zip(zf, tmp_path)

    buf_big = io.BytesIO()
    with zipfile.ZipFile(buf_big, 'w') as zf:
        zf.writestr('large.dcm', b'0' * 1024)
    buf_big.seek(0)
    with zipfile.ZipFile(buf_big, 'r') as zf:
        with pytest.raises(ValueError, match='melebihi batas'):
            safe_extract_zip(zf, tmp_path, max_bytes=512)


def test_cli_entrypoint_help_and_validation():
    with pytest.raises(SystemExit) as exc_info:
        cli_main(['--help'])
    assert exc_info.value.code == 0

    with pytest.raises(FileNotFoundError):
        cli_main(['--dicom-dir', 'folder_tidak_ada_12345'])


def test_mcp_server_reads_synthetic_dicom(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sys.path.insert(0, str(Path('scripts').resolve()))
    import make_dummy_rt

    monkeypatch.setattr(make_dummy_rt, 'OUT_DIR', tmp_path)
    make_dummy_rt.create_rtstruct()
    make_dummy_rt.create_rtplan()
    make_dummy_rt.create_rtdose()

    cmd, full_args = _mcp_command_and_args(
        str(tmp_path), ['PTV', 'SpinalCord', 'Lung_Total', 'Esophagus']
    )

    async def _probe_mcp() -> set[str]:
        async with Client(StdioTransport(command=cmd, args=full_args)) as client:
            tools = await client.list_tools()
            await client.call_tool('dicom_scan_directory', {})
            return {t.name for t in tools}

    tool_names = asyncio.run(_probe_mcp())
    assert 'dicom_scan_directory' in tool_names
