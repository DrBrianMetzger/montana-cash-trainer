"""Dedicated Streamlit entry point for isolated MCT staging."""

import os
import runpy

import streamlit as st

from mct_staging import ROOT, StagingError, activate, configure


def has_legacy_secrets():
    try:
        return 'SUPABASE_URL' in st.secrets or 'SUPABASE_KEY' in st.secrets
    except FileNotFoundError:
        return False


try:
    config = configure(
        os.environ,
        lambda: st.secrets.get('MCT_HANDLOGGER_STAGING_KEY'),
        has_legacy_secrets,
    )
except StagingError as exc:
    st.error(str(exc))
    st.stop()
else:
    activate(config)
    runpy.run_path(str(ROOT / 'app.py'), run_name='__main__')
