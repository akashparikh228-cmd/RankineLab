"""RankineLab 5 — immersive AME 310 steam power engineering laboratory.
Replace ONLY app.py; leave rankine_model.py and requirements.txt intact.
Three.js requires an internet connection in the browser.
"""
import io
import math
import random
import tempfile
from dataclasses import asdict, replace
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from rankine_model import Settings, solve, sweep, state_rows, prop, saturation_dome, if97_reference_checks

st.set_page_config(page_title="RankineLab | AME 310", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")
PARTS = ("Pump", "Boiler", "Turbine", "Condenser")
PAGES = ("Plant Simulator", "Assembly Hangar", "Operator Console", "Mission Academy", "Investigations", "Engineering Lessons", "Scenario Lab", "History: Steam Age", "Verification")
COLORS = {"Pump":"#56bffd", "Boiler":"#ff9b57", "Turbine":"#69efd1", "Condenser":"#96aaff"}
STUDIES = {
    "Boiler pressure": ("boiler_kpa",3000.,15000.,"kPa"),
    "Condenser pressure": ("condenser_kpa",5.,50.,"kPa"),
    "Turbine inlet temperature": ("inlet_c",360.,600.,"°C"),
    "Turbine efficiency": ("turbine_eff",.60,1.,"fraction"),
    "Steam mass flow": ("flow_kg_s",10.,100.,"kg/s"),
}
MISSIONS = ("Power Dispatch", "Efficiency Challenge", "Balanced Optimization", "Build the Cycle", "Fault Detective", "Operator Shift", "Condenser Rescue", "Superheat Safeguard", "Turbine Rehabilitation", "Chief Engineer Certification")
LESSONS = {
    "Pump": ("1 → 2",r"w_p=h_2-h_1", "The pump raises water pressure. Because water is a liquid, its required shaft work is comparatively small."),
    "Boiler": ("2 → 3",r"q_{in}=h_3-h_2", "The boiler adds heat at high pressure to produce superheated steam."),
    "Turbine": ("3 → 4",r"w_t=h_3-h_4", "Steam expands through the turbine and supplies shaft work. Exhaust wetness matters."),
    "Condenser": ("4 → 1",r"q_{out}=h_4-h_1", "The condenser rejects heat and returns the working fluid to saturated liquid."),
}

st.html('''<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');
.stApp{background:radial-gradient(ellipse at 65% -10%,#16324c,#070e19 66%);color:#edf8ff;font-family:Inter,sans-serif}
[data-testid="stSidebar"]{background:#0a1827;border-right:1px solid #2a5364}
.block-container{max-width:1740px;padding-top:1.2rem;padding-bottom:4rem}
h1,h2,h3{font-family:'Barlow Condensed',sans-serif;letter-spacing:.005em;color:#f0faff}
h1{font-size:clamp(36px,4vw,60px);font-weight:800}
.stButton button{background:#162d41;color:#e4f7ff;border:1px solid #365c71;border-radius:8px;font-weight:700}
.stButton button:hover{background:#21465c;color:#fff;border-color:#63eed5}
.stButton button[kind="primary"]{background:#54dfc7;color:#07252e;border-color:#54dfc7}
[data-testid="stMetric"]{background:#102739;border:1px solid #2d5669;border-radius:10px;padding:14px}
[data-testid="stMetricLabel"] p{font-size:11px;font-weight:800;letter-spacing:.08em;color:#a4c3d1}
[data-testid="stMetricValue"]{color:#eefcff}
[data-testid="stExpander"]{background:#102234;border:1px solid #345267}
.kicker{color:#76efdb;letter-spacing:.22em;font-weight:800;font-size:11px}
.hero{border:1px solid #32627b;background:linear-gradient(110deg,#153d4a,#101b30);border-radius:13px;padding:18px 23px;margin-bottom:15px}
.hero h1{margin:4px 0;line-height:1.05}.hero p{color:#afcbd8;font-size:13px;margin:0}
.section{font-size:11px;letter-spacing:.19em;color:#87c4d6;font-weight:800;margin:18px 0 9px}
.tile{border:1px solid #35566b;background:#12273b;border-radius:10px;padding:12px;min-height:91px}
.tile b{color:#f0fbff}.tile small{color:#7fe6d0;letter-spacing:.12em}
.tile.done{border-color:#55a789;background:#133229}.tile.current{border-color:#ffae76;background:#332a26}.tile.locked{opacity:.45}
.rule{display:flex;justify-content:space-between;gap:15px;border-bottom:1px solid #2b4d61;padding:11px 13px;font-size:13px}
.ok{color:#76edc0;font-weight:800}.no{color:#ffb87c;font-weight:800}
.info-card{background:#102537;border:1px solid #35566b;border-radius:11px;padding:18px;margin:8px 0;color:#b9d5e0}
.info-card strong{color:#fff}
@media(max-width:800px){.block-container{padding-left:10px;padding-right:10px}}
</style>''')

if "settings" not in st.session_state: st.session_state.settings=Settings()
for k,v in {"page":PAGES[0],"selected":"Boiler","last_3d":None,"board":[],"stage":1,"completed":set(),"shift":0,"fault":0,"message":"","story_step":0,"case_a":Settings(),"case_b":Settings(12000,5,600,50,.85,.85),"control_error":"","next_page":None}.items():
    if k not in st.session_state: st.session_state[k]=v

def sync_controls(x):
    for k,v in asdict(x).items(): st.session_state["v_"+k]=float(v)
if "v_boiler_kpa" not in st.session_state: sync_controls(st.session_state.settings)

def update_controls():
    try:
        x=Settings(**{k:st.session_state["v_"+k] for k in Settings.__dataclass_fields__})
        solve(x)
        st.session_state.settings=x
        st.session_state.control_error=""
    except (ValueError,RuntimeError) as e: st.session_state.control_error=str(e)

def preset(high=False):
    x=Settings(12000,5,600,50,.85,.85) if high else Settings()
    st.session_state.settings=x
    sync_controls(x)
    st.session_state.control_error=""

def replay():
    st.session_state.completed=set()
    st.session_state.stage=1
    st.session_state.board=[]
    st.session_state.shift=0
    st.session_state.fault=0
    st.session_state.message=""
    preset(False)
    st.session_state.page="Mission Academy"
