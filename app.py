import asyncio
import os
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

try:
    for k, v in st.secrets.items():
        if isinstance(v, str) and k not in os.environ:
            os.environ[k] = v
except Exception:
    pass

if 'GEMINI_API_KEY' in os.environ and 'GOOGLE_API_KEY' not in os.environ:
    os.environ['GOOGLE_API_KEY'] = os.environ['GEMINI_API_KEY']
elif 'GOOGLE_API_KEY' in os.environ and 'GEMINI_API_KEY' not in os.environ:
    os.environ['GEMINI_API_KEY'] = os.environ['GOOGLE_API_KEY']

from rt_qa_agent.agent import run_audit
from rt_qa_agent.schemas import QAAuditReport
from rt_qa_agent.validator import safe_extract_zip

st.set_page_config(page_title='RT-QA Agent', layout='wide')
st.title('Radiotherapy Plan QA Audit Agent')
st.caption('Powered by rt-imaging-mcp (PyPI) & Deterministic Protocol Engine')

if not os.getenv('GEMINI_API_KEY') and not os.getenv('GROQ_API_KEY'):
    st.error('API Key belum ditemukan. Tambahkan GEMINI_API_KEY di Streamlit Cloud -> Settings -> Secrets.')
    st.stop()

protocol_files = sorted(Path('protocols').glob('*.yaml'))
if not protocol_files:
    st.error('Tidak ada berkas protokol YAML di folder protocols/.')
    st.stop()


def ensure_sample_data(target_dir: Path) -> None:
    if not target_dir.exists() or not any(target_dir.glob('*.dcm')):
        subprocess.run([sys.executable, 'scripts/make_dummy_rt.py'], check=True)


with st.sidebar:
    st.header('Konfigurasi Audit')
    selected_protocol = st.selectbox(
        'Protokol Klinis',
        protocol_files,
        format_func=lambda p: p.stem,
    )
    data_source = st.radio(
        'Sumber Data DICOM',
        ['Synthetic Demo (data/sample_patient)', 'Unggah Arsip ZIP DICOM'],
    )
    uploaded_zip = None
    if data_source == 'Unggah Arsip ZIP DICOM':
        uploaded_zip = st.file_uploader(
            'Unggah berkas .zip (RTSTRUCT, RTPLAN, RTDOSE, + opsional seri CT)',
            type=['zip'],
        )

    run_btn = st.button('Jalankan Audit QA', type='primary', use_container_width=True)


def render_report(report: QAAuditReport) -> None:
    st.divider()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric('Status Akhir', report.overall_status)
    col2.metric('Protokol', report.protocol_name)
    col3.metric('Kepatuhan TG-263', 'PASS' if report.tg263_compliance else 'FAIL')
    col4.metric(
        'Fraksi (Terencana / Target)',
        f'{report.plan_check.fractions_planned} / {report.plan_check.fractions_expected}',
    )

    st.subheader('1. Parameter Berkas (RTPLAN)')
    st.table(pd.DataFrame([report.plan_check.model_dump()]))

    st.subheader('2. Kepatuhan Struktur (RTSTRUCT / TG-263)')
    if report.non_standard_structures:
        for item in report.non_standard_structures:
            st.warning(item)
    else:
        st.success('Semua struktur sesuai standar penamaan AAPM TG-263.')

    st.subheader('3. Evaluasi Batasan Dosis (RTDOSE / DVH)')
    df = pd.DataFrame([c.model_dump() for c in report.constraint_results])

    def _color_status(val: str) -> str:
        if val == 'PASS':
            return 'background-color: #1e4620; color: #a3e635; font-weight: bold'
        if val == 'FAIL':
            return 'background-color: #4c1d1d; color: #fca5a5; font-weight: bold'
        return 'background-color: #423315; color: #fcd34d; font-weight: bold'

    st.dataframe(df.style.map(_color_status, subset=['status']), use_container_width=True, hide_index=True)

    st.subheader('4. Karakterisasi Jaringan & Tekstur 3D (Radiomics IBSI)')
    if report.radiomics_results:
        rad_df = pd.DataFrame([r.model_dump() for r in report.radiomics_results])
        st.dataframe(rad_df, use_container_width=True, hide_index=True)
    else:
        st.info('Seri citra 3D (CT/NIfTI) tidak disertakan; ekstraksi radiomics dilewati.')

    st.subheader('5. Ringkasan Klinis')
    st.info(report.clinical_summary)

    st.download_button(
        label='Unduh Laporan JSON',
        data=report.model_dump_json(indent=2),
        file_name=f'qa_report_{report.protocol_name}.json',
        mime='application/json',
    )


if run_btn:
    with st.spinner('Mengaudit berkas DICOM melalui rt-imaging-mcp...'):
        try:
            if data_source.startswith('Synthetic Demo'):
                target_dir = Path('data/sample_patient')
                ensure_sample_data(target_dir)
                report = asyncio.run(run_audit(str(target_dir), str(selected_protocol)))
                render_report(report)
            else:
                if uploaded_zip is None:
                    st.warning('Unggah arsip ZIP berisi berkas DICOM terlebih dahulu.')
                    st.stop()
                with tempfile.TemporaryDirectory() as tmpdir:
                    with zipfile.ZipFile(uploaded_zip, 'r') as zf:
                        safe_extract_zip(zf, tmpdir)
                    report = asyncio.run(run_audit(tmpdir, str(selected_protocol)))
                    render_report(report)
        except Exception as exc:
            st.error(f'Audit gagal dijalankan: {exc}')
            st.code(traceback.format_exc())
