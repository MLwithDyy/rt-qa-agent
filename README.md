# RT-QA Agent: Deterministic Radiotherapy Plan QA Audit Agent

An AI-assisted Quality Assurance (QA) agent for radiation therapy treatment plans (`RTPLAN`, `RTSTRUCT`, `RTDOSE`), built on top of [`rt-imaging-mcp`](https://pypi.org/project/rt-imaging-mcp/).

## Architecture

1. **Deterministic Data & Physics Layer (`rt-imaging-mcp`):** Local, read-only, PHI-safe MCP server that parses DICOM objects, enforces AAPM TG-263 structure naming, sandboxes root paths, and computes exact DVH metrics ($D_{95}$, $D_{0.03\text{cc}}$, $V_{20\text{Gy}}$).
2. **Protocol & Constraint Engine (`protocols/` + `validator.py`):** YAML-defined clinical protocols (`RTOG_0813_Lung_SBRT`, `EMBRACE_II_Cervix_EBRT`, `RTOG_1016_HeadNeck_IMRT`) evaluated via deterministic Python operators—zero LLM arithmetic.
3. **Agent Orchestration (`Pydantic AI` + `FallbackModel`):** Extracts beam parameters and DVH metrics via MCP tools, invokes `check_dose_constraint` for every rule, and emits a validated `QAAuditReport` schema.
4. **Interactive Web UI (`app.py`):** Streamlit dashboard supporting synthetic demo cases, ZIP DICOM uploads, and JSON report exports.

## Quickstart

```bash
# 1. Install dependencies
uv sync

# 2. Configure API key (Gemini or Groq)
cp .env.example .env

# 3. Generate synthetic DICOM test set (< 50 KB)
uv run python scripts/make_dummy_rt.py

# 4. Run CLI audit or launch Streamlit UI
uv run python src/rt_qa_agent/agent.py
uv run streamlit run app.py