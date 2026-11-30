import asyncio
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from fastmcp.client.transports import StdioTransport
from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models import infer_model
from pydantic_ai.models.fallback import FallbackModel
from rt_qa_agent.schemas import QAAuditReport
from rt_qa_agent.validator import evaluate_constraint, load_protocol

load_dotenv()


def _resolve_models() -> list:
    candidates = [
        "google-gla:gemini-2.5-flash",
        "google:gemini-2.5-flash",
        "google-gla:gemini-2.0-flash",
        "google:gemini-2.0-flash",
    ]
    if os.getenv("GROQ_API_KEY"):
        candidates.append("groq:llama-3.3-70b-versatile")

    resolved = []
    errors = []
    for name in candidates:
        try:
            resolved.append(infer_model(name))
        except Exception as exc:
            errors.append(f"{name} -> {exc}")

    if not resolved:
        raise RuntimeError("Tidak ada model LLM yang valid: " + " | ".join(errors))
    return resolved


def _mcp_command_and_args(dicom_root_dir: str, allowed_rois: list[str]) -> tuple[str, list[str]]:
    abs_root = str(Path(dicom_root_dir).resolve())
    roi_args: list[str] = []
    for roi in allowed_rois:
        roi_args.extend(["--enable-roi-name", roi])

    cli_args = [
        "--root", abs_root,
        "--enable-tag", "StudyDescription",
        "--enable-tag", "SeriesDescription",
        *roi_args,
    ]

    mcp_bin = shutil.which("rt-imaging-mcp")
    if mcp_bin:
        cmd, full_args, probe_cmd = mcp_bin, cli_args, [mcp_bin, "--help"]
    else:
        cmd, full_args, probe_cmd = (
            sys.executable,
            ["-m", "rt_imaging_mcp", *cli_args],
            [sys.executable, "-m", "rt_imaging_mcp", "--help"],
        )

    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    if probe.returncode != 0:
        raise RuntimeError(
            f"Gagal menjalankan MCP server ({' '.join(probe_cmd)}):\n{probe.stderr.strip() or probe.stdout.strip()}"
        )

    return cmd, full_args


def build_qa_agent(dicom_root_dir: str, allowed_rois: list[str]) -> Agent:
    cmd, full_args = _mcp_command_and_args(dicom_root_dir, allowed_rois)
    rt_mcp_server = MCPToolset(StdioTransport(command=cmd, args=full_args))

    resolved_models = _resolve_models()
    model = FallbackModel(*resolved_models) if len(resolved_models) > 1 else resolved_models[0]

    system_prompt = (
        "Anda adalah asisten fisikawan medis untuk audit QA rencana radioterapi. "
        "Gunakan perkakas dari rt-imaging-mcp untuk memeriksa RTSTRUCT, RTPLAN, dan RTDOSE. "
        "Jangan pernah menebak angka dosis atau menghitung perbandingan sendiri: "
        "ambil seluruh parameter berkas (fraksi, jenis radiasi, teknik) dan metrik DVH dari perkakas MCP, "
        "lalu wajib panggil perkakas `check_dose_constraint` untuk setiap batasan protokol guna mendapatkan status PASS/FAIL. "
        "Laporkan ketidaksesuaian TG-263 secara eksplisit."
    )

    agent = Agent(
        model=model,
        toolsets=[rt_mcp_server],
        output_type=QAAuditReport,
        system_prompt=system_prompt,
    )

    @agent.tool_plain
    def check_dose_constraint(
        measured_value: float,
        operator_str: Literal["<", "<=", ">", ">="],
        threshold: float,
    ) -> str:
        """Evaluasi deterministik batasan dosis protokol klinis. Mengembalikan 'PASS' atau 'FAIL'."""
        passed = evaluate_constraint(measured_value, operator_str, threshold)
        return "PASS" if passed else "FAIL"

    return agent


async def run_audit(dicom_dir: str, protocol_file: str) -> QAAuditReport:
    protocol = load_protocol(protocol_file)
    allowed_rois = protocol.get("mandatory_structures", [])
    agent = build_qa_agent(dicom_root_dir=dicom_dir, allowed_rois=allowed_rois)

    prompt = (
        f"Lakukan audit QA lengkap pada direktori DICOM pasien terhadap protokol berikut:\n"
        f"{protocol}\n\n"
        f"Langkah wajib:\n"
        f"1. Periksa RTPLAN (jumlah fraksi, jenis radiasi, teknik berkas) dan bandingkan dengan protokol.\n"
        f"2. Periksa kepatuhan penamaan struktur TG-263.\n"
        f"3. Ekstrak metrik DVH untuk setiap struktur yang tercantum di protokol.\n"
        f"4. Panggil `check_dose_constraint` untuk setiap batasan dosis yang memiliki struktur.\n"
        f"5. Susun laporan QAAuditReport."
    )

    result = await agent.run(prompt)
    return result.output


if __name__ == "__main__":
    sample_dir = "./data/sample_patient"
    sample_protocol = "./protocols/lung_sbrt_rtog0813.yaml"
    if os.path.exists(sample_dir):
        report = asyncio.run(run_audit(sample_dir, sample_protocol))
        print(report.model_dump_json(indent=2))
