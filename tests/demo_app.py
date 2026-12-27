"""Demo mode without a key: PYTHONPATH=. uv run streamlit run tests/demo_app.py"""

import runpy
import tempfile
from pathlib import Path

import streamlit as st

from kb.config import PROJECT
from tests.offline import CODE, build_offline_service


@st.cache_resource
def demo_service():
    return build_offline_service(Path(tempfile.mkdtemp()))


st.session_state.setdefault("service", demo_service())
st.session_state.setdefault("demo_code", CODE)
runpy.run_path(str(PROJECT / "streamlit_app.py"))
