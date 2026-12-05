# RT-QA Agent

[![CI](https://github.com/MLwithDyy/rt-qa-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/MLwithDyy/rt-qa-agent/actions/workflows/ci.yml)

Deterministic AI-assisted Quality Assurance (QA) audit agent for radiation therapy treatment plans (`RTPLAN`, `RTSTRUCT`, `RTDOSE`, and optional 3D `CT`/`NIfTI` volumes), built on top of [`rt-imaging-mcp`](https://pypi.org/project/rt-imaging-mcp/).

> **Disclaimer:** Research and educational use only. Not a medical device and not cleared for clinical decision-making. Never use unredacted patient data (PHI).

## Overview

Auditing radiotherapy treatment plans requires verifying beam parameters, AAPM TG-263 structure naming compliance, organ-at-risk (OAR) dose-volume histogram (DVH) constraints against clinical protocols, and—when volumetric imaging is available—tissue intensity and texture sanity checks. `RT-QA Agent` pairs a structured LLM orchestrator (`Pydantic AI`) with deterministic physics and rule engines so the language model never performs dose or radiomics arithmetic or fabricates clinical metrics.

## Architecture

```text
+-------------------+         MCP (stdio)         +-----------------------+
|   Pydantic AI     | --------------------------> |    rt-imaging-mcp     |
|  (FallbackModel)  | <-------------------------- |  (Read-only DICOM/RT) |
+-------------------+  RTPLAN/STRUCT/DVH/Radiomics+-----------------------+
         |
         | invokes @agent.tool_plain
         v
+-------------------+         YAML Rules          +-----------------------+
|  check_dose_      | <-------------------------- |   protocols/*.yaml    |
|  constraint()     |                             | (RTOG / EMBRACE-II)   |
+-------------------+                             +-----------------------+
         |
         v
  QAAuditReport (JSON / Streamlit UI)
```

### Design Safeguards
- **Zero LLM Arithmetic:** DVH metrics ($D_{95}$, $D_{0.03\text{cc}}$, $V_{20\text{Gy}}$) and IBSI Phase 1 3D radiomics features (First-Order, 3D GLCM, and 3D GLRLM) are computed deterministically by `rt-imaging-mcp`. Threshold comparisons (`<`, `<=`, `>`, `>=`) are executed exclusively in Python (`validator.py`) via the `check_dose_constraint` tool.
- **Conditional 3D Tissue & Texture Sanity Check:** When a 3D CT DICOM series or NIfTI volume is included alongside `RTSTRUCT`, the agent automatically invokes `radiomics_extract_features` (`bin_width=25.0`) on mandatory structures to verify Hounsfield Unit (HU) plausibility and tissue heterogeneity. If only RT objects are provided, radiomics extraction is skipped cleanly.
- **PHI-Safe Sandboxing:** `rt-imaging-mcp` restricts disk reads to a single root directory, enforces `FrameOfReferenceUID` matching, never returns raw pixel arrays, and dynamically allowlists only the ROI names defined in the active YAML protocol (`--enable-roi-name`).
- **Schema-Enforced Output:** Every run emits a validated `QAAuditReport` (`PASS`, `WARNING`, or `FAIL`) with explicit `MISSING_STRUCTURE` flags when required contours are absent.
- **Resilient Model Routing:** Uses `FallbackModel` across Gemini models (with optional Groq support) to recover from rate limits (`429`) and transient server spikes (`503`).

## Supported Clinical Protocols

| Protocol File | Clinical Site | Fractions | Key Constraints Audited |
|---|---|---|---|
| `protocols/lung_sbrt_rtog0813.yaml` | Lung SBRT (RTOG 0813) | 5 | `PTV` $D_{95} \ge 50.0\text{ Gy}$, `SpinalCord` $D_{0.03\text{cc}} < 30.0\text{ Gy}$, `Lung_Total` $V_{20\text{Gy}} < 10.0\%$ |
| `protocols/cervix_ebrt_embrace2.yaml` | Cervix EBRT (EMBRACE-II) | 25 | `PTV` $D_{95} \ge 42.75\text{ Gy}$, `Bladder` $V_{40\text{Gy}} < 60.0\%$, `Rectum` $V_{40\text{Gy}} < 50.0\%$ |
| `protocols/head_neck_rtog1016.yaml` | Head & Neck IMRT (RTOG 1016) | 35 | `PTV` $D_{95} \ge 66.5\text{ Gy}$, `SpinalCord` $D_{0.03\text{cc}} < 45.0\text{ Gy}$, `Brainstem` $D_{0.03\text{cc}} < 54.0\text{ Gy}$ |

## Project Structure

```text
rt-qa-agent/
├── .github/workflows/ci.yml   # Automated pytest CI pipeline
├── protocols/                 # YAML clinical protocol definitions
├── scripts/
│   └── make_dummy_rt.py       # Synthetic DICOM generator (< 50 KB)
├── src/rt_qa_agent/
│   ├── agent.py               # MCP client & Pydantic AI orchestration
│   ├── schemas.py             # Pydantic structured output models
│   └── validator.py           # Deterministic constraint evaluation engine
├── tests/
│   └── test_validator.py      # Unit tests for operators & YAML schemas
└── app.py                     # Interactive Streamlit dashboard
```

## Quickstart

### 1. Install Dependencies
Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/MLwithDyy/rt-qa-agent.git
cd rt-qa-agent
uv sync --dev
```

### 2. Configure API Key
Copy `.env.example` to `.env` and add a free API key from Google AI Studio (or Groq):

```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=...
```

### 3. Generate Synthetic DICOM Test Data
Generate a lightweight (< 50 KB), de-identified `RTSTRUCT`, `RTPLAN`, and `RTDOSE` dataset in `data/sample_patient/`:

```bash
uv run python scripts/make_dummy_rt.py
```

### 4. Run Audit (CLI or Web UI)

**CLI Mode:**
```bash
uv run rt-qa-agent --dicom-dir data/sample_patient --protocol protocols/lung_sbrt_rtog0813.yaml
```

**Streamlit Dashboard:**
```bash
uv run streamlit run app.py
```
*(In the Streamlit UI, you can either run the synthetic demo or upload a `.zip` archive containing `RTSTRUCT`, `RTPLAN`, `RTDOSE`, and optionally a 3D CT series or NIfTI volume.)*

## Example Audit Output

> **Note:** The sample output below includes `radiomics_results` from a dataset containing a 3D CT series; running the RT-only synthetic quickstart returns `"radiomics_results": []`.

```json
{
  "patient_id_hash": "PHI_REDACTED_SAFE",
  "protocol_name": "RTOG_0813_Lung_SBRT",
  "plan_check": {
    "fractions_planned": 5,
    "fractions_expected": 5,
    "fractions_match": true,
    "radiation_type": "PHOTON",
    "beam_technique": "DYNAMIC"
  },
  "tg263_compliance": false,
  "non_standard_structures": [
    "ROI_4 (name_redacted: true - non-TG-263; missing mandatory structure 'Esophagus')"
  ],
  "constraint_results": [
    {
      "structure": "PTV",
      "metric": "D95",
      "measured_value": 52.0,
      "threshold": ">= 50.0 Gy",
      "status": "PASS"
    },
    {
      "structure": "SpinalCord",
      "metric": "D0.03cc",
      "measured_value": 5.0,
      "threshold": "< 30.0 Gy",
      "status": "PASS"
    },
    {
      "structure": "Lung_Total",
      "metric": "V20Gy",
      "measured_value": 14.0625,
      "threshold": "< 10.0 %",
      "status": "FAIL"
    }
  ],
  "radiomics_results": [
    {
      "structure": "Lung_Total",
      "voxel_count": 399068,
      "volume_cm3": 1381.509,
      "mean_hu": -694.78,
      "entropy": 4.14,
      "glcm_contrast": 32.6,
      "glrlm_short_runs_emphasis": 0.84,
      "tissue_sanity_note": "Mean HU and texture profile are consistent with aerated lung parenchyma."
    }
  ],
  "overall_status": "FAIL",
  "clinical_summary": "Beam parameters match RTOG 0813 (5 fractions), but Lung_Total V20Gy (14.06%) exceeds the < 10.0% limit and Esophagus is missing."
}
```

## Testing

```bash
uv run pytest
```

## Related Projects

- [`rt-imaging-mcp`](https://github.com/MLwithDyy/rt-imaging-mcp): Local, read-only MCP server providing DICOM/NIfTI inspection, DVH computation, and IBSI Phase 1 3D radiomics extraction.

## License

Apache-2.0