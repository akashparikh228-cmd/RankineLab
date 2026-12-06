"""RankineLab — Dark Laboratory Edition
Sequential engineering missions with always-visible mission controls.
USC AME 310 | Steam Power Laboratory
"""

import io
import random
import tempfile
from pathlib import Path
from dataclasses import asdict, replace
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components

from rankine_model import (
    Settings,
    solve,
    state_rows,
    sweep,
    saturation_dome,
    cycle_paths,
    required_flow,
    if97_reference_checks,
)

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power Laboratory",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PAGES = (
    "Laboratory",
    "Build",
    "Missions",
    "Learn",
    "Compare",
    "Experiments",
    "Validation",
)

PARTS = ("Pump", "Boiler", "Turbine", "Condenser")

COPPER = "#E8A06C"
TEXT = "#EFF4F8"
PANEL = "#151F2D"

COLORS = {
    "Pump": "#78A8CF",
    "Boiler": "#F6AF76",
    "Turbine": "#73C4B4",
    "Condenser": "#93B7D5",
}

STUDIES = {
    "Boiler pressure": ("boiler_kpa", 3000., 15000., "kPa"),
    "Condenser pressure": ("condenser_kpa", 5., 50., "kPa"),
    "Turbine inlet temperature": ("inlet_c", 360., 600., "°C"),
    "Turbine efficiency": ("turbine_eff", .60, 1., "fraction"),
    "Mass flow": ("flow_kg_s", 10., 100., "kg/s"),
}

MISSIONS = (
    "Power dispatch",
    "Efficiency challenge",
    "Balanced optimization",
    "Build the cycle",
    "Fault detective",
    "Operator shift",
)

MISSION_DESCRIPTIONS = (
    "Meet electrical demand without exceeding the steam-flow limit.",
    "Increase efficiency while maintaining acceptable turbine exhaust.",
    "Balance power, efficiency, flow and exhaust moisture.",
    "Assemble the four-machine steam power cycle.",
    "Diagnose a plant fault using measured operating conditions.",
    "Complete three consecutive plant-operator checkpoints.",
)

LESSONS = {
    "Pump": (
        "1 → 2",
        r"w_p=h_2-h_1",
        "The pump raises the pressure of liquid water while "
        "consuming shaft work.",
    ),
    "Boiler": (
        "2 → 3",
        r"q_{in}=h_3-h_2",
        "The boiler adds heat at high pressure, producing "
        "superheated steam.",
    ),
    "Turbine": (
        "3 → 4",
        r"w_t=h_3-h_4",
        "Steam expands and produces useful shaft work. "
        "Efficiency and exhaust moisture are important.",
    ),
    "Condenser": (
        "4 → 1",
        r"q_{out}=h_4-h_1",
        "The condenser rejects heat and returns the working "
        "fluid to saturated liquid.",
    ),
}

# ============================================================
# VISUAL DESIGN
# ============================================================

st.html("""
<style>
.stApp {
    background:
        radial-gradient(
            ellipse at 85% -12%,
            #1a2b3c,
            #0a1018 55%
        );
    color: #edf3f8;
}

[data-testid="stSidebar"] {
    display: none;
}

.block-container {
    max-width: 1290px;
    padding-top: 1.1rem;
    padding-bottom: 3rem;
}

header[data-testid="stHeader"] {
    background: transparent;
}

h1, h2, h3, h4 {
    color: #f0f4f8;
    letter-spacing: -.035em;
}

[data-testid="stMetric"] {
    background: #151f2d;
    border: 1px solid #304255;
    border-radius: 13px;
    padding: 15px 17px;
}

[data-testid="stMetricLabel"] p {
    color: #9daebe;
    font-weight: 650;
    font-size: 12px;
}

[data-testid="stMetricValue"] {
    color: #f1f6fa;
    letter-spacing: -.04em;
}

.stButton button {
    background: #1b2b3e;
    border: 1px solid #3a4c5e;
    color: #f3f6fa;
    border-radius: 10px;
    font-weight: 650;
    min-height: 2.65rem;
}

.stButton button:hover {
    background: #27384c;
    color: white;
    border-color: #e8a06c;
}

.stButton button[kind="primary"] {
    background: #e8a06c;
    color: #15202b;
    border-color: #e8a06c;
}

.stButton button[kind="primary"]:hover {
    background: #f4b88c;
    color: #15202b;
}

[data-testid="stExpander"] {
    background: #151f2d;
    border: 1px solid #344354;
    border-radius: 12px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #344354;
    border-radius: 12px;
    overflow: hidden;
}

div[data-testid="stRadio"]
div[role="radiogroup"] {
    gap: 7px;
    flex-wrap: wrap;
}

div[data-testid="stRadio"]
div[role="radiogroup"] label {
    background: #172434;
    border: 1px solid #34475b;
    border-radius: 9px;
    padding: 8px 12px;
}

.lab-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #344354;
    padding: 8px 0 16px;
    margin-bottom: 12px;
}

.lab-mark {
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -.045em;
    color: #f1f6fa;
}

.lab-mark em {
    color: #e8a06c;
    font-style: normal;
}

.lab-head-sub {
    color: #a5b7c7;
    font-size: 12px;
}

.lab-intro {
    padding: 24px 0 20px;
}

.lab-intro h1 {
    margin: 6px 0 7px;
    font-size: clamp(30px, 3vw, 44px);
}

.lab-intro p {
    color: #a6b5c5;
    font-size: 15px;
    margin: 0;
}

.lab-eyebrow {
    color: #e8a06c;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .16em;
}

.lab-card {
    background: #151f2d;
    border: 1px solid #334455;
    border-radius: 15px;
    padding: 22px;
}

.lab-card h3 {
    color: #f1f6fa;
    font-size: 18px;
    margin: 3px 0 10px;
}

.lab-note {
    color: #a6b5c5;
    font-size: 13px;
    line-height: 1.6;
}

.lab-mini {
    color: #e8a06c;
    font-size: 11px;
    font-weight: 780;
    letter-spacing: .1em;
}

.lab-rail {
    color: #e8a06c;
    text-align: center;
    font-size: 35px;
    padding: 20px 0;
}

.lab-hub {
    background: #1a293a;
    border: 1px solid #34495a;
    border-radius: 12px;
    padding: 28px 10px;
    text-align: center;
}

/* Mission progress cards */

.mission-stage {
    background: #151f2d;
    border: 1px solid #34475a;
    border-radius: 13px;
    padding: 15px;
    min-height: 115px;
}

.mission-stage.current {
    background: #292322;
    border: 1px solid #e8a06c;
}

.mission-stage.complete {
    background: #152b29;
    border-color: #4a8b75;
}

.mission-stage.locked {
    opacity: .45;
}

.stage-number {
    color: #e8a06c;
    font-weight: 800;
    font-size: 11px;
    letter-spacing: .1em;
}

.stage-name {
    color: #eff4f8;
    font-size: 14px;
    font-weight: 750;
    margin-top: 8px;
}

.stage-status {
    color: #a4b6c5;
    font-size: 11px;
    margin-top: 8px;
}

/* Mission focus panel */

.mission-focus {
    background: #141f2d;
    border: 1px solid #35485b;
    border-radius: 17px;
    padding: 23px;
    margin-top: 19px;
}

.mission-focus h2 {
    font-size: 29px;
    margin: 8px 0;
}

/* Mission-specific operating panel */

.mission-controls {
    background: linear-gradient(
        145deg,
        #1c2938,
        #141e2b
    );
    border: 1px solid #9b6c4b;
    border-radius: 15px;
    padding: 18px 20px 8px;
    margin: 20px 0 17px;
}

.control-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid #344657;
    padding-bottom: 11px;
    margin-bottom: 14px;
}

.control-title {
    font-size: 13px;
    font-weight: 800;
    color: #e8a06c;
    letter-spacing: .1em;
}

.control-description {
    color: #9dafc1;
    font-size: 12px;
}

.target-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 13px 15px;
    border-bottom: 1px solid #2a3d4e;
    font-size: 14px;
    color: #e9f0f5;
}

.target-pass {
    color: #77d8ad;
    font-weight: 800;
}

.target-fail {
    color: #e8a06c;
    font-weight: 800;
}

@media(max-width:720px) {
    .block-container {
        padding-left: 12px;
        padding-right: 12px;
    }

    .lab-head-sub,
    .control-description {
        display: none;
    }

    .mission-stage {
        min-height: 110px;
        padding: 9px;
    }

    .stage-name {
        font-size: 12px;
    }
}
</style>
""")

# ============================================================
# SESSION STATE
# ============================================================

if "settings" not in st.session_state:
    st.session_state.settings = Settings()

defaults = {
    "nav": "Laboratory",
    "completed": set(),
    "mission_stage": 1,
    "mission_insight": "",
    "board": [None] * 4,
    "chosen": None,
    "tour": 0,
    "fault": 0,
    "shift": 0,
    "case_a": Settings(),
    "case_b": replace(Settings(), inlet_c=550),
    "wheel_seen": None,
    "control_error": "",
    "pending_nav": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def load_controls(settings):
    for key, value in asdict(settings).items():
        st.session_state["ctl_" + key] = float(value)


if "ctl_boiler_kpa" not in st.session_state:
    load_controls(st.session_state.settings)


def apply_controls():
    try:
        trial = Settings(
            **{
                key: st.session_state["ctl_" + key]
                for key in Settings.__dataclass_fields__
            }
        )

        solve(trial)

        st.session_state.settings = trial
        st.session_state.control_error = ""

    except (ValueError, RuntimeError) as exc:
        st.session_state.control_error = str(exc)


def reset_controls():
    settings = Settings()
    load_controls(settings)

    st.session_state.settings = settings
    st.session_state.control_error = ""


# Apply any wheel input before creating Streamlit widgets.

if "pending_wheel_flow" in st.session_state:
    candidate = float(
        st.session_state.pop("pending_wheel_flow")
    )

    candidate = round(
        max(1., min(200., candidate)),
        1,
    )

    st.session_state["ctl_flow_kg_s"] = candidate

    st.session_state.settings = replace(
        st.session_state.settings,
        flow_kg_s=candidate,
    )

# ============================================================
# HELPER FUNCTIONS
# ============================================================

@st.dialog("Engineering insight", width="large")
def lesson(part):
    path, formula, description = LESSONS[part]

    st.caption(f"{part.upper()} · STATES {path}")
    st.header(part)
    st.write(description)
    st.latex(formula)

    st.info(
        "**What you learned:** " + description
    )

    if st.button(
        "Continue",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


def complete(number, insight):
    st.session_state.completed.add(number)
    st.session_state.mission_insight = insight

    if number == 4:
        st.session_state.pending_nav = "Missions"

    st.rerun()


def plot_style(fig, height=375):
    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=TEXT, size=12),
        margin=dict(l=45, r=20, t=30, b=45),
        legend=dict(
            orientation="h",
            y=-.25,
        ),
        xaxis=dict(
            gridcolor="#344657",
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor="#344657",
            zeroline=False,
        ),
    )

    return fig


@st.cache_data(show_spinner=False)
def dome():
    return saturation_dome(110)


def ts_chart(settings, result):
    fig = go.Figure()
    saturation = dome()

    for index, label in (
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ):
        fig.add_trace(
            go.Scatter(
                x=[p[index] for p in saturation],
                y=[p[2] for p in saturation],
                mode="lines",
                name=label,
                line=dict(
                    color="#A5C1D2",
                    width=2,
                ),
            )
        )

    for part, path in cycle_paths(settings).items():
        fig.add_trace(
            go.Scatter(
                x=[p[0] for p in path],
                y=[p[1] for p in path],
                mode="lines",
                name=part + " guide",
                line=dict(
                    color=COLORS[part],
                    width=2,
                    dash="dot",
                ),
            )
        )

    fig.add_trace(
        go.Scatter(
            x=[
                s.entropy_kj_kgk
                for s in result.states
            ],
            y=[
                s.temperature_c
                for s in result.states
            ],
            text=["1", "2", "3", "4"],
            mode="markers+text",
            textposition="top right",
            name="Calculated states",
            marker=dict(
                size=9,
                color=COPPER,
            ),
        )
    )

    fig.update_xaxes(
        title="Specific entropy (kJ/kg·K)"
    )

    fig.update_yaxes(
        title="Temperature (°C)"
    )

    return plot_style(fig, 390)


def plant_chart(result, focus=None):
    fig = go.Figure()

    positions = [
        (1, 1),
        (1, 5),
        (9, 5),
        (9, 1),
    ]

    for i in range(4):
        a = positions[i]
        b = positions[(i + 1) % 4]

        fig.add_trace(
            go.Scatter(
                x=[a[0], b[0]],
                y=[a[1], b[1]],
                mode="lines",
                showlegend=False,
                hoverinfo="skip",
                line=dict(
                    color="#3D596D",
                    width=13,
                ),
            )
        )

        fig.add_annotation(
            x=(a[0] + b[0]) / 2,
            y=(a[1] + b[1]) / 2,
            text=["▲", "▶", "▼", "◀"][i],
            showarrow=False,
            font=dict(
                color=COPPER,
                size=23,
            ),
        )

    for i, (px, py) in enumerate(positions):
        part = PARTS[i]
        active = focus is None or focus == i

        fig.add_shape(
            type="rect",
            x0=px - 1.32,
            y0=py - .65,
            x1=px + 1.32,
            y1=py + .65,
            fillcolor=(
                COLORS[part]
                if active
                else "#243345"
            ),
            line=dict(
                color="#718A9D",
                width=1,
            ),
        )

        text_color = (
            "#183244" if active else TEXT
        )

        fig.add_annotation(
            x=px,
            y=py + .1,
            text=f"<b>{part.upper()}</b>",
            showarrow=False,
            font=dict(
                color=text_color,
                size=15,
            ),
        )

        fig.add_annotation(
            x=px,
            y=py - .32,
            text=[
                "1 → 2",
                "2 → 3",
                "3 → 4",
                "4 → 1",
            ][i],
            showarrow=False,
            font=dict(
                color=text_color,
                size=11,
            ),
        )

    fig.add_annotation(
        x=5,
        y=3.35,
        text="<b>RANKINE CYCLE</b>",
        showarrow=False,
        font=dict(
            color=TEXT,
            size=19,
        ),
    )

    fig.add_annotation(
        x=5,
        y=2.85,
        text=(
            f"{result.net_power_mw:.2f} MW · "
            f"{result.efficiency*100:.2f}%"
        ),
        showarrow=False,
        font=dict(
            color=COPPER,
            size=14,
        ),
    )

    fig.update_layout(
        height=380,
        plot_bgcolor=PANEL,
        paper_bgcolor=PANEL,
        showlegend=False,
        dragmode=False,
        margin=dict(l=5, r=5, t=5, b=5),
        xaxis=dict(
            visible=False,
            range=[-1, 11],
            fixedrange=True,
        ),
        yaxis=dict(
            visible=False,
            range=[-.5, 6.5],
            fixedrange=True,
        ),
    )

    return fig


# ============================================================
# OPERATING CONDITIONS COMPONENT
# ============================================================

def operating_controls():
    """
    Draws the same controls wherever needed.
    Always visible in Missions.
    Collapsible on other pages.
    """

    a, b, c = st.columns(3, gap="large")

    with a:
        st.number_input(
            "Boiler pressure · kPa",
            min_value=3000.,
            max_value=15000.,
            step=100.,
            key="ctl_boiler_kpa",
            on_change=apply_controls,
        )

        st.number_input(
            "Condenser pressure · kPa",
            min_value=5.,
            max_value=50.,
            step=.5,
            key="ctl_condenser_kpa",
            on_change=apply_controls,
        )

    with b:
        st.number_input(
            "Turbine inlet · °C",
            min_value=360.,
            max_value=600.,
            step=5.,
            key="ctl_inlet_c",
            on_change=apply_controls,
        )

        st.slider(
            "Turbine efficiency",
            min_value=.60,
            max_value=1.,
            step=.01,
            key="ctl_turbine_eff",
            on_change=apply_controls,
        )

    with c:
        st.number_input(
            "Steam flow · kg/s",
            min_value=1.,
            max_value=200.,
            step=.5,
            key="ctl_flow_kg_s",
            on_change=apply_controls,
        )

        st.slider(
            "Pump efficiency",
            min_value=.60,
            max_value=1.,
            step=.01,
            key="ctl_pump_eff",
            on_change=apply_controls,
        )

    reset_col, help_col = st.columns([1, 3])

    reset_col.button(
        "↺ Reset to baseline",
        on_click=reset_controls,
        use_container_width=True,
    )

    help_col.caption(
        "Changes recalculate the power plant using "
        "the same thermodynamic engine."
    )

    if st.session_state.control_error:
        st.error(
            "The previous valid operating point "
            "was retained: "
            + st.session_state.control_error
        )


# ============================================================
# DIRECTLY DRAGGABLE HANDWHEEL
# ============================================================

WHEEL_HTML = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">

<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: system-ui, Arial, sans-serif;
    background: #151f2d;
    color: #edf4f9;
}

.frame {
    height: 355px;
    border-radius: 15px;
    border: 1px solid #344657;
    overflow: hidden;
    text-align: center;
    background: radial-gradient(
        circle at center,
        #25384b,
        #151f2d 75%
    );
}

.kicker {
    padding-top: 14px;
    color: #e8a06c;
    font-weight: 800;
    letter-spacing: 1.7px;
    font-size: 10px;
}

.subtitle {
    margin-top: 5px;
    color: #9bafbf;
    font-size: 12px;
}

svg {
    width: 100%;
    height: 250px;
    display: block;
    touch-action: none;
    cursor: grab;
    outline: none;
}

svg.dragging {
    cursor: grabbing;
}

svg:focus-visible {
    outline: 2px solid #e8a06c;
}

.bottom {
    display: flex;
    justify-content: space-around;
    align-items: center;
    color: #98acbb;
    font-size: 13px;
}

.bottom b {
    font-size: 21px;
    color: #f1f5f8;
}

.hint {
    color: #91a5b7;
    font-size: 11px;
    margin-top: 7px;
}
</style>
</head>

<body>
<div class="frame">

<div class="kicker">
    CONTROL 01 / STEAM FLOW
</div>

<div class="subtitle">
    Grab the copper wheel and turn it
</div>

<svg
    id="dial"
    viewBox="0 0 420 245"
    tabindex="0"
    role="slider"
    aria-label="Steam flow handwheel"
    aria-valuemin="1"
    aria-valuemax="200"
    aria-valuenow="35"
>

<defs>
    <linearGradient id="rim">
        <stop stop-color="#ffcb98"/>
        <stop offset=".55" stop-color="#ed9759"/>
        <stop offset="1" stop-color="#ca743d"/>
    </linearGradient>
</defs>

<circle
    cx="210" cy="122" r="107"
    fill="#101a27"
    stroke="#3e586d"
    stroke-width="2"
/>

<circle
    cx="210" cy="122" r="94"
    fill="#1d2e41"
    stroke="#466275"
    stroke-width="2"
/>

<g id="wheel">

    <circle
        cx="210" cy="122" r="72"
        fill="none"
        stroke="#d67d45"
        stroke-width="20"
    />

    <circle
        cx="210" cy="122" r="72"
        fill="none"
        stroke="url(#rim)"
        stroke-width="13"
    />

    <g
        stroke="#e9a06a"
        stroke-width="15"
        stroke-linecap="round"
    >
        <line x1="210" y1="58" x2="210" y2="186"/>
        <line x1="154" y1="90" x2="266" y2="154"/>
        <line x1="154" y1="154" x2="266" y2="90"/>
    </g>

    <circle
        cx="210" cy="122" r="25"
        fill="#364b60"
        stroke="#b4c6d0"
        stroke-width="4"
    />

    <circle
        cx="210" cy="122" r="9"
        fill="#dce8ef"
    />

    <rect
        x="200" y="33"
        width="20" height="26"
        rx="5"
        fill="#f8c99f"
    />
</g>

<text
    x="51" y="119"
    text-anchor="middle"
    font-size="23"
    font-weight="800"
    fill="#eff3f7"
    id="flow"
>35.0</text>

<text
    x="51" y="137"
    text-anchor="middle"
    font-size="11"
    fill="#9cabbc"
>kg/s</text>

<text
    x="366" y="119"
    text-anchor="middle"
    font-size="22"
    font-weight="800"
    fill="#eff3f7"
    id="power"
>--</text>

<text
    x="366" y="137"
    text-anchor="middle"
    font-size="11"
    fill="#9cabbc"
>net MW</text>

</svg>

<div class="bottom">
    <span>MIN 1 kg/s</span>
    <b id="percent">17%</b>
    <span>MAX 200 kg/s</span>
</div>

<div class="hint" id="status">
    Turn and release to apply · arrow keys supported
</div>

</div>

<script>
const dial = document.getElementById("dial");
const wheel = document.getElementById("wheel");
const flowText = document.getElementById("flow");
const powerText = document.getElementById("power");
const percent = document.getElementById("percent");
const status = document.getElementById("status");

let flow = 35;
let specific = 1000;
let dragging = false;
let last = 0;

const clamp = v => Math.min(200, Math.max(1, v));
const perDegree = 199 / 1080;

function emit(type, extra = {}) {
    window.parent.postMessage(
        {
            isStreamlitMessage: true,
            type,
            ...extra
        },
        "*"
    );
}

function draw() {
    wheel.setAttribute(
        "transform",
        `rotate(${(flow - 1) / perDegree} 210 122)`
    );

    flowText.textContent = flow.toFixed(1);
    powerText.textContent = (
        flow * specific / 1000
    ).toFixed(1);

    percent.textContent = (
        Math.round(100 * (flow - 1) / 199) + "%"
    );

    dial.setAttribute(
        "aria-valuenow",
        flow.toFixed(1)
    );
}

function angle(event) {
    const point = dial.createSVGPoint();

    point.x = event.clientX;
    point.y = event.clientY;

    const matrix = dial.getScreenCTM();

    if (!matrix) return 0;

    const transformed = point.matrixTransform(
        matrix.inverse()
    );

    return Math.atan2(
        transformed.y - 122,
        transformed.x - 210
    ) * 180 / Math.PI;
}

function sendValue() {
    emit(
        "streamlit:setComponentValue",
        {
            value: {
                flow: flow,
                event_id: Date.now() + Math.random()
            },
            dataType: "json"
        }
    );
}

function finish() {
    if (!dragging) return;

    dragging = false;
    dial.classList.remove("dragging");

    flow = Math.round(flow * 2) / 2;

    draw();

    status.textContent = "Applied to Rankine cycle";

    sendValue();
}

dial.addEventListener("pointerdown", event => {
    if (
        event.pointerType === "mouse"
        && event.button !== 0
    ) return;

    dragging = true;

    last = angle(event);

    dial.setPointerCapture(event.pointerId);
    dial.classList.add("dragging");

    status.textContent = "Turning… release to update";

    event.preventDefault();
});

dial.addEventListener("pointermove", event => {
    if (!dragging) return;

    const current = angle(event);

    let delta = current - last;

    if (delta > 180) delta -= 360;
    if (delta < -180) delta += 360;

    last = current;

    flow = clamp(flow + delta * perDegree);

    draw();
});

dial.addEventListener("pointerup", finish);
dial.addEventListener("pointercancel", finish);
dial.addEventListener("lostpointercapture", finish);

dial.addEventListener("keydown", event => {
    let delta = 0;

    if (
        event.key === "ArrowUp"
        || event.key === "ArrowRight"
    ) delta = 1;

    if (
        event.key === "ArrowDown"
        || event.key === "ArrowLeft"
    ) delta = -1;

    if (!delta) return;

    event.preventDefault();

    flow = clamp(flow + delta);
    draw();
    sendValue();
});

window.addEventListener("message", event => {
    if (event.data?.type !== "streamlit:render") {
        return;
    }

    const args = event.data.args || {};

    specific = Number(args.specific_work) || 0;

    if (!dragging) {
        const incoming = Number(args.flow);

        if (Number.isFinite(incoming)) {
            flow = clamp(incoming);
        }

        draw();
    }

    emit(
        "streamlit:setFrameHeight",
        {height: 357}
    );
});

emit(
    "streamlit:componentReady",
    {apiVersion: 1}
);

emit(
    "streamlit:setFrameHeight",
    {height: 357}
);
</script>

</body>
</html>
"""

wheel_path = (
    Path(tempfile.gettempdir())
    / "rankinelab_mission_controls_wheel_v2"
)

wheel_path.mkdir(
    parents=True,
    exist_ok=True,
)

wheel_file = wheel_path / "index.html"

if (
    not wheel_file.exists()
    or wheel_file.read_text(encoding="utf-8") != WHEEL_HTML
):
    wheel_file.write_text(
        WHEEL_HTML,
        encoding="utf-8",
    )

wheel_component = components.declare_component(
    "rankinelab_mission_controls_wheel_v2",
    path=str(wheel_path),
)

# ============================================================
# HEADER / TOP NAVIGATION
# ============================================================

st.html("""
<div class="lab-head">

    <div class="lab-mark">
        <em>◉</em> RankineLab

        <span style="color:#9cabb4;font-weight:500">
            / Steam Power
        </span>
    </div>

    <div class="lab-head-sub">
        USC · AME 310
        &nbsp; | &nbsp;
        INTERACTIVE ENGINEERING LAB
    </div>

</div>
""")

if st.session_state.pending_nav is not None:
    st.session_state.nav = st.session_state.pending_nav
    st.session_state.pending_nav = None

page = st.radio(
    "Navigate",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="nav",
)

# ============================================================
# COLLAPSIBLE CONTROLS ON NON-MISSION PAGES ONLY
# ============================================================

if page != "Missions":
    with st.expander(
        "⚙ OPERATING CONDITIONS / Adjust the plant",
        expanded=False,
    ):
        operating_controls()

# We calculate once here for all non-mission pages.
# On Missions, the controls appear first, inside the page,
# and the result is calculated afterwards.

if page != "Missions":
    settings = st.session_state.settings

    try:
        result = solve(settings)
    except (ValueError, RuntimeError) as exc:
        st.error(
            "Unable to solve the selected cycle: "
            + str(exc)
        )
        st.stop()

# ============================================================
# LABORATORY
# ============================================================

if page == "Laboratory":

    st.html("""
    <div class="lab-intro">

        <span class="lab-eyebrow">
            EXPERIMENT 01 / STEAM POWER
        </span>

        <h1>Turn steam into power.</h1>

        <p>
            Operate a four-state steam power plant.
            Turn the physical handwheel and
            watch the thermodynamic system respond.
        </p>

    </div>
    """)

    quality = result.states[3].quality

    metrics = [
        (
            "NET POWER",
            f"{result.net_power_mw:.2f} MW",
        ),
        (
            "THERMAL EFFICIENCY",
            f"{result.efficiency*100:.2f}%",
        ),
        (
            "STEAM FLOW",
            f"{settings.flow_kg_s:.1f} kg/s",
        ),
        (
            "EXHAUST",
            (
                f"x = {quality:.3f}"
                if quality is not None
                else "Superheated"
            ),
        ),
    ]

    for col, (label, value) in zip(
        st.columns(4),
        metrics,
    ):
        col.metric(label, value)

    for warning in result.warnings:
        st.warning(warning)

    st.subheader("The experiment")

    left, right = st.columns(
        [1.02, 1],
        gap="large",
    )

    with left:
        event = wheel_component(
            flow=settings.flow_kg_s,
            specific_work=result.net_work,
            key="rankinelab_drag_wheel",
            default=None,
        )

        if (
            isinstance(event, dict)
            and event.get("event_id")
            != st.session_state.wheel_seen
        ):

            st.session_state.wheel_seen = (
                event.get("event_id")
            )

            try:
                candidate = round(
                    max(
                        1.,
                        min(
                            200.,
                            float(event["flow"]),
                        ),
                    ),
                    1,
                )

                if abs(
                    candidate - settings.flow_kg_s
                ) > .01:
                    st.session_state.pending_wheel_flow = (
                        candidate
                    )

                    st.rerun()

            except (
                ValueError,
                TypeError,
                KeyError,
            ):
                st.warning(
                    "Invalid wheel input was ignored."
                )

        st.caption(
            "Grab the wheel, rotate, and release. "
            "The plant recalculates automatically."
        )

    with right:
        st.html("""
        <div class="lab-card">

            <span class="lab-mini">
                LIVE ENGINEERING RESPONSE
            </span>

            <h3>Turn the wheel. Change the power.</h3>

            <p class="lab-note">
                Increasing steam mass flow means
                more working fluid passes through
                the turbine each second.
            </p>

            <p class="lab-note">
                Total power increases, while thermal
                efficiency stays constant when the
                four thermodynamic states remain fixed.
            </p>

            <p class="lab-note">
                The handwheel controls prescribed flow,
                not an actual throttling valve.
            </p>

        </div>
        """)

        a, b = st.columns(2)

        a.metric(
            "Turbine output",
            f"{result.turbine_power_mw:.2f} MW",
        )

        b.metric(
            "Boiler heat input",
            f"{result.heat_in_mw:.2f} MW",
        )

        with st.expander("What did I learn?"):
            st.latex(
                r"\dot W_{net}="
                r"\dot m[(h_3-h_4)-(h_2-h_1)]"
            )

            st.write(
                "Power scales with mass flow when "
                "the specific net work stays fixed."
            )

    st.subheader("Inside the power plant")

    a, b = st.columns(2, gap="large")

    with a:
        st.plotly_chart(
            plant_chart(result),
            use_container_width=True,
        )

    with b:
        st.plotly_chart(
            ts_chart(settings, result),
            use_container_width=True,
        )

    st.caption(
        "The dotted T–s process segments are "
        "schematic guides between calculated states."
    )

    st.subheader("Learn the components")

    for col, part in zip(
        st.columns(4),
        PARTS,
    ):
        if col.button(
            part + " ↗",
            key="study_" + part,
            use_container_width=True,
        ):
            lesson(part)

    st.subheader("Thermodynamic state properties")

    table = pd.DataFrame(
        state_rows(result)
    )

    st.dataframe(
        table.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Export state data",
        table.to_csv(index=False),
        "rankinelab_states.csv",
        "text/csv",
    )

    with st.expander(
        "Calculate mass flow for a target net power"
    ):
        target = st.number_input(
            "Desired net power · MW",
            1.,
            250.,
            45.,
            step=1.,
        )

        st.metric(
            "Required steam flow",
            f"{required_flow(target, settings):.2f} kg/s",
        )

# ============================================================
# BUILD LAB
# ============================================================

elif page == "Build":

    st.caption("MISSION 04 / CYCLE BUILDER")
    st.title("Build the power plant.")

    st.write(
        "Select equipment from the tray and place "
        "it into the connected four-machine circuit."
    )

    st.subheader("Equipment tray")

    for col, part in zip(
        st.columns(4),
        PARTS,
    ):
        used = (
            part in st.session_state.board
        )

        if col.button(
            ("✓ " if used else "+ ") + part,
            key="tray_" + part,
            disabled=used,
            type=(
                "primary"
                if st.session_state.chosen == part
                else "secondary"
            ),
            use_container_width=True,
        ):
            st.session_state.chosen = part
            st.rerun()

    if st.session_state.chosen:
        st.info(
            "Selected: **"
            + st.session_state.chosen
            + "**. Click a location below."
        )

    def installation_slot(index):
        part = st.session_state.board[index]

        locations = (
            "LOWER LEFT",
            "UPPER LEFT",
            "UPPER RIGHT",
            "LOWER RIGHT",
        )

        st.caption(
            f"SLOT {index+1:02d} · {locations[index]}"
        )

        if st.button(
            (
                part.upper()
                if part
                else "+ INSTALL"
            ),
            key="build_" + str(index),
            type=(
                "primary"
                if part
                else "secondary"
            ),
            use_container_width=True,
        ):
            selected = st.session_state.chosen

            if selected:
                st.session_state.board = [
                    None if item == selected else item
                    for item in st.session_state.board
                ]

                st.session_state.board[index] = selected
                st.session_state.chosen = None
                st.rerun()

            if part:
                st.session_state.board[index] = None
                st.rerun()

            st.toast("Select a part first.")

    # Upper-left boiler / upper-right turbine

    top = st.columns([1, 1, 1])

    with top[0]:
        installation_slot(1)

    with top[1]:
        st.html(
            '<div class="lab-rail">━━ →</div>'
        )

    with top[2]:
        installation_slot(2)

    # Vertical paths and central plant marker

    middle = st.columns([1, 2, 1])

    with middle[0]:
        st.html(
            '<div class="lab-rail">↑</div>'
        )

    with middle[1]:
        count = sum(
            part is not None
            for part in st.session_state.board
        )

        st.html(f"""
        <div class="lab-hub">

            <span class="lab-mini">
                CLOSED STEAM CYCLE
            </span>

            <h3>{count} / 4 installed</h3>

            <span class="lab-note">
                Pressure · Heat · Work · Condensation
            </span>

        </div>
        """)

    with middle[2]:
        st.html(
            '<div class="lab-rail">↓</div>'
        )

    # Lower-left pump / lower-right condenser

    bottom = st.columns([1, 1, 1])

    with bottom[0]:
        installation_slot(0)

    with bottom[1]:
        st.html(
            '<div class="lab-rail">← ━━</div>'
        )

    with bottom[2]:
        installation_slot(3)

    st.caption(
        "Click an installed component without a "
        "tray selection to remove it."
    )

    verify, reset = st.columns([3, 1])

    if verify.button(
        "VERIFY CYCLE",
        type="primary",
        use_container_width=True,
    ):
        board = st.session_state.board

        if any(part is None for part in board):
            st.error(
                "Install all four components first."
            )

        elif board == list(PARTS):

            if st.session_state.mission_stage == 4:
                complete(
                    4,
                    "The pump raises pressure, the boiler "
                    "adds heat, the turbine produces work, "
                    "and the condenser rejects heat.",
                )

            else:
                st.success(
                    "Correct assembly! You can earn "
                    "Mission 4 credit once you complete "
                    "the first three missions."
                )

        else:
            correct = sum(
                a == b
                for a, b in zip(board, PARTS)
            )

            st.warning(
                f"{correct}/4 positions correct. "
                "Start from the condenser outlet: "
                "the working fluid enters the pump."
            )

    if reset.button(
        "Reset assembly",
        use_container_width=True,
    ):
        st.session_state.board = [None] * 4
        st.session_state.chosen = None
        st.rerun()

# ============================================================
# SEQUENTIAL MISSION ACADEMY
# ============================================================

elif page == "Missions":

    st.html("""
    <div class="lab-intro">

        <span class="lab-eyebrow">
            ENGINEERING ACADEMY / SIX STAGES
        </span>

        <h1>Your power-plant journey.</h1>

        <p>
            Complete each mission to unlock the next.
            Operate the plant directly from this page.
        </p>

    </div>
    """)

    current = st.session_state.mission_stage

    st.progress(
        len(st.session_state.completed) / 6,
        text=(
            "ACADEMY PROGRESS · "
            f"{len(st.session_state.completed)} "
            "OF 6 COMPLETE"
        ),
    )

    # Sequential stage cards

    for start in (1, 4):

        columns = st.columns(3)

        for col, number in zip(
            columns,
            range(start, start + 3),
        ):

            if number in st.session_state.completed:
                status = "complete"
                label = "✓ COMPLETED"

            elif number == current:
                status = "current"
                label = "● CURRENT MISSION"

            else:
                status = "locked"
                label = "🔒 LOCKED"

            col.html(f"""
            <div class="mission-stage {status}">

                <div class="stage-number">
                    STAGE {number:02d}
                </div>

                <div class="stage-name">
                    {MISSIONS[number-1]}
                </div>

                <div class="stage-status">
                    {label}
                </div>

            </div>
            """)

    # Current mission description

    st.html(f"""
    <div class="mission-focus">

        <span class="lab-eyebrow">
            MISSION {current:02d} / 06
        </span>

        <h2>{MISSIONS[current-1]}</h2>

        <p class="lab-note">
            {MISSION_DESCRIPTIONS[current-1]}
        </p>

    </div>
    """)

    # ========================================================
    # ALWAYS-VISIBLE CONTROLS — MISSIONS ONLY
    # ========================================================

    if current not in st.session_state.completed:

        st.html("""
        <div class="control-heading" style="margin-top:22px">

            <div class="control-title">
                ⚙ OPERATING CONDITIONS / MISSION CONTROL
            </div>

            <div class="control-description">
                Live settings · Adjust the plant below
            </div>

        </div>
        """)

        # NO EXPANDER HERE.
        # These inputs always display in the Missions page.

        with st.container(border=True):
            operating_controls()

    # Calculate after the mission controls have been drawn.

    settings = st.session_state.settings

    try:
        result = solve(settings)

    except (ValueError, RuntimeError) as exc:
        st.error(
            "Unable to solve operating point: "
            + str(exc)
        )
        st.stop()

    # ========================================================
    # COMPLETED MISSION SCREEN
    # ========================================================

    if current in st.session_state.completed:

        st.success(
            f"MISSION {current:02d} COMPLETE"
        )

        if st.session_state.mission_insight:
            st.info(
                "**What you learned:** "
                + st.session_state.mission_insight
            )

        if current < 6:

            if st.button(
                (
                    f"CONTINUE TO MISSION "
                    f"{current+1:02d} →"
                ),
                type="primary",
                use_container_width=True,
            ):
                st.session_state.mission_stage += 1
                st.session_state.mission_insight = ""
                st.rerun()

        else:
            st.header(
                "Academy completed 🏆"
            )

            st.write(
                "You completed all six engineering "
                "missions, including cycle assembly, "
                "performance optimization and fault diagnosis."
            )

    else:

        quality = result.states[3].quality

        dry = (
            quality is None
            or quality >= .85
        )

        # ====================================================
        # MISSIONS 1–3 — LIVE NUMERICAL TARGETS
        # ====================================================

        if current in (1, 2, 3):

            requirements = {
                1: [
                    (
                        "Net power ≥45 MW",
                        result.net_power_mw >= 45,
                    ),
                    (
                        "Mass flow ≤55 kg/s",
                        settings.flow_kg_s <= 55,
                    ),
                ],
                2: [
                    (
                        "Efficiency ≥36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Exit quality ≥0.85 or superheated",
                        dry,
                    ),
                ],
                3: [
                    (
                        "Net power ≥45 MW",
                        result.net_power_mw >= 45,
                    ),
                    (
                        "Efficiency ≥36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Acceptable turbine exhaust",
                        dry,
                    ),
                    (
                        "Flow ≤60 kg/s",
                        settings.flow_kg_s <= 60,
                    ),
                ],
            }[current]

            st.subheader(
                "Live mission targets"
            )

            # Goal status indicators

            for label, passed in requirements:

                color = (
                    "target-pass"
                    if passed
                    else "target-fail"
                )

                status = (
                    "PASS ✓"
                    if passed
                    else "NOT YET"
                )

                st.html(f"""
                <div class="target-row">

                    <span>{label}</span>

                    <span class="{color}">
                        {status}
                    </span>

                </div>
                """)

            st.write("")

            # Live performance metrics

            a, b, c = st.columns(3)

            a.metric(
                "NET OUTPUT",
                f"{result.net_power_mw:.2f} MW",
            )

            b.metric(
                "THERMAL EFFICIENCY",
                f"{result.efficiency*100:.2f}%",
            )

            c.metric(
                "STEAM FLOW",
                f"{settings.flow_kg_s:.1f} kg/s",
            )

            st.caption(
                "Adjust the operating controls above. "
                "Target statuses and performance "
                "update with the current solved cycle."
            )

            if st.button(
                "CHECK MY DESIGN →",
                type="primary",
                use_container_width=True,
            ):

                if all(
                    passed
                    for _, passed in requirements
                ):

                    insights = {
                        1: (
                            "At fixed cycle states, "
                            "net power increases with "
                            "steam mass flow."
                        ),
                        2: (
                            "Efficiency must be "
                            "balanced with turbine "
                            "exhaust moisture."
                        ),
                        3: (
                            "Real optimization means "
                            "meeting multiple competing "
                            "engineering requirements."
                        ),
                    }

                    complete(
                        current,
                        insights[current],
                    )

                else:
                    st.error(
                        "Not all mission targets are "
                        "satisfied. Adjust the controls "
                        "and try again."
                    )

        # ====================================================
        # MISSION 4 — CYCLE ASSEMBLY
        # ====================================================

        elif current == 4:

            st.write(
                "You have reached the cycle-assembly "
                "challenge. Install all four machines "
                "in the correct locations."
            )

            if st.button(
                "OPEN THE CYCLE BUILDER →",
                type="primary",
                use_container_width=True,
            ):
                st.session_state.pending_nav = "Build"
                st.rerun()

        # ====================================================
        # MISSION 5 — FAULT DETECTIVE
        # ====================================================

        elif current == 5:

            cases = [
                (
                    replace(
                        Settings(),
                        turbine_eff=.65,
                    ),
                    "Turbine efficiency decreased",
                ),
                (
                    replace(
                        Settings(),
                        condenser_kpa=40,
                    ),
                    "Condenser pressure increased",
                ),
                (
                    replace(
                        Settings(),
                        inlet_c=390,
                    ),
                    "Turbine inlet temperature decreased",
                ),
            ]

            if st.button(
                "Generate another fault"
            ):
                st.session_state.fault = (
                    random.randrange(3)
                )
                st.rerun()

            faulty, correct_answer = cases[
                st.session_state.fault
            ]

            normal = solve(Settings())
            damaged = solve(faulty)

            readings = pd.DataFrame({
                "Reading": [
                    "Condenser pressure (kPa)",
                    "Inlet temperature (°C)",
                    "Turbine efficiency (%)",
                    "Net output (MW)",
                ],
                "Reference": [
                    10,
                    480,
                    85,
                    normal.net_power_mw,
                ],
                "Faulty plant": [
                    faulty.condenser_kpa,
                    faulty.inlet_c,
                    faulty.turbine_eff * 100,
                    damaged.net_power_mw,
                ],
            })

            st.dataframe(
                readings.round(3),
                hide_index=True,
                use_container_width=True,
            )

            guess = st.radio(
                "Identify the fault",
                [
                    case[1]
                    for case in cases
                ],
            )

            if st.button(
                "SUBMIT DIAGNOSIS →",
                type="primary",
                use_container_width=True,
            ):

                if guess == correct_answer:

                    complete(
                        5,
                        "Comparing sensor measurements "
                        "with a healthy reference "
                        "helps diagnose performance loss.",
                    )

                else:
                    st.error(
                        "Check which measurement "
                        "differs from the reference."
                    )

        # ====================================================
        # MISSION 6 — THREE-STEP OPERATOR SHIFT
        # ====================================================

        else:

            stages = [
                (
                    "Morning demand",
                    40,
                    45,
                    None,
                ),
                (
                    "Peak demand",
                    55,
                    60,
                    None,
                ),
                (
                    "Efficiency shift",
                    None,
                    70,
                    .36,
                ),
            ]

            checkpoint = st.session_state.shift

            if checkpoint >= 3:
                complete(
                    6,
                    "Operators respond to changing "
                    "power, flow and efficiency "
                    "requirements.",
                )

            name, min_power, max_flow, min_eff = (
                stages[checkpoint]
            )

            st.progress(
                checkpoint / 3,
                text=(
                    f"OPERATOR CHECKPOINT "
                    f"{checkpoint+1}/3"
                ),
            )

            st.subheader(name)

            if min_power is not None:

                st.write(
                    f"Flow ≤{max_flow} kg/s "
                    f"and net output ≥{min_power} MW."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.net_power_mw >= min_power
                )

            else:

                st.write(
                    "Efficiency ≥36%, "
                    f"flow ≤{max_flow} kg/s, "
                    "acceptable exhaust moisture."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.efficiency >= min_eff
                    and dry
                )

            a, b, c = st.columns(3)

            a.metric(
                "NET OUTPUT",
                f"{result.net_power_mw:.2f} MW",
            )

            b.metric(
                "EFFICIENCY",
                f"{result.efficiency*100:.2f}%",
            )

            c.metric(
                "FLOW",
                f"{settings.flow_kg_s:.1f} kg/s",
            )

            if st.button(
                "APPROVE CHECKPOINT →",
                type="primary",
                use_container_width=True,
            ):

                if passed:
                    st.session_state.shift += 1

                    if st.session_state.shift >= 3:
                        complete(
                            6,
                            "Successful plant operation "
                            "requires adapting to changing "
                            "power and efficiency demands.",
                        )

                    else:
                        st.rerun()

                else:
                    st.error(
                        "The current settings do not "
                        "meet this checkpoint."
                    )

# ============================================================
# GUIDED TOUR
# ============================================================

elif page == "Learn":

    st.caption("GUIDED TOUR")
    st.title("Follow the water.")

    index = st.session_state.tour
    part = PARTS[index]

    path, equation, description = LESSONS[part]

    st.progress(
        (index + 1) / 4,
        text=f"STEP {index+1}/4 · {part}",
    )

    a, b = st.columns(2)

    with a:
        st.plotly_chart(
            plant_chart(result, focus=index),
            use_container_width=True,
        )

    with b:
        st.subheader(
            f"{part} · States {path}"
        )

        st.write(description)
        st.latex(equation)

        st.info(
            "**What you learned:** "
            + description
        )

        if st.button(
            "Open lesson"
        ):
            lesson(part)

    previous, next_step = st.columns(2)

    if previous.button(
        "← Back",
        disabled=index == 0,
        use_container_width=True,
    ):
        st.session_state.tour -= 1
        st.rerun()

    if next_step.button(
        "Next →",
        disabled=index == 3,
        use_container_width=True,
    ):
        st.session_state.tour += 1
        st.rerun()

# ============================================================
# COMPARE
# ============================================================

elif page == "Compare":

    st.caption("OPERATING STRATEGY STUDIO")
    st.title("Compare operating conditions.")

    a, b = st.columns(2)

    if a.button(
        "Save current as A",
        use_container_width=True,
    ):
        st.session_state.case_a = settings
        st.rerun()

    if b.button(
        "Save current as B",
        use_container_width=True,
    ):
        st.session_state.case_b = settings
        st.rerun()

    presets = {
        "Saved A": st.session_state.case_a,
        "Saved B": st.session_state.case_b,
        "Baseline": Settings(),
        "Hotter inlet": replace(
            Settings(),
            inlet_c=550,
        ),
        "Lower condenser pressure": replace(
            Settings(),
            condenser_kpa=5,
        ),
        "Ideal components": replace(
            Settings(),
            turbine_eff=1.,
            pump_eff=1.,
        ),
        "High-performance scenario": Settings(
            12000,
            5,
            600,
            50,
            .85,
            .85,
        ),
    }

    sa = presets[
        a.selectbox(
            "Scenario A",
            list(presets),
            index=0,
        )
    ]

    sb = presets[
        b.selectbox(
            "Scenario B",
            list(presets),
            index=1,
        )
    ]

    ra = solve(sa)
    rb = solve(sb)

    rows = [
        (
            "Efficiency (%)",
            ra.efficiency * 100,
            rb.efficiency * 100,
        ),
        (
            "Net power (MW)",
            ra.net_power_mw,
            rb.net_power_mw,
        ),
        (
            "Net specific work (kJ/kg)",
            ra.net_work,
            rb.net_work,
        ),
        (
            "Heat input (MW)",
            ra.heat_in_mw,
            rb.heat_in_mw,
        ),
        (
            "Mass flow (kg/s)",
            sa.flow_kg_s,
            sb.flow_kg_s,
        ),
    ]

    comparison = pd.DataFrame([
        {
            "Metric": name,
            "A": first,
            "B": second,
            "Change (%)": (
                100 * (second - first) / first
                if first
                else None
            ),
        }
        for name, first, second in rows
    ])

    st.dataframe(
        comparison.round(3),
        hide_index=True,
        use_container_width=True,
    )

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[
            "Efficiency (%)",
            "Net power (MW)",
        ],
    )

    datasets = [
        [
            ra.efficiency * 100,
            rb.efficiency * 100,
        ],
        [
            ra.net_power_mw,
            rb.net_power_mw,
        ],
    ]

    for i, values in enumerate(datasets, 1):

        fig.add_trace(
            go.Bar(
                x=["A", "B"],
                y=values,
                marker_color=[
                    "#78A8CF",
                    COPPER,
                ],
                showlegend=False,
            ),
            row=1,
            col=i,
        )

    st.plotly_chart(
        plot_style(fig, 340),
        use_container_width=True,
    )

    st.info(
        "Higher net power does not necessarily "
        "mean higher thermal efficiency. "
        "Compare mass flow and specific work."
    )

# ============================================================
# EXPERIMENTS
# ============================================================

elif page == "Experiments":

    st.caption("PARAMETRIC INVESTIGATIONS")
    st.title("Explore the thermodynamics.")

    reference = st.radio(
        "Reference",
        [
            "Baseline",
            "Current plant",
        ],
        horizontal=True,
    )

    base = (
        Settings()
        if reference == "Baseline"
        else settings
    )

    name = st.selectbox(
        "Investigation",
        list(STUDIES),
    )

    field, low, high, unit = (
        STUDIES[name]
    )

    df = pd.DataFrame(
        sweep(
            base,
            field,
            low,
            high,
            25,
        )
    )

    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=[
            "Efficiency (%)",
            "Net power (MW)",
            "Exhaust quality",
        ],
    )

    variables = [
        ("efficiency_pct", COPPER),
        ("net_power_mw", "#6FA9C1"),
        ("exit_quality", "#6CB7A0"),
    ]

    for i, (column, color) in enumerate(
        variables,
        1,
    ):

        fig.add_trace(
            go.Scatter(
                x=df["input"],
                y=df[column],
                mode="lines+markers",
                showlegend=False,
                line=dict(
                    color=color,
                    width=3,
                ),
                marker=dict(size=4),
            ),
            row=1,
            col=i,
        )

        fig.update_xaxes(
            title_text=f"{name} ({unit})",
            row=1,
            col=i,
        )

    fig.add_hline(
        y=.85,
        line_dash="dot",
        line_color="#CE695C",
        row=1,
        col=3,
    )

    st.plotly_chart(
        plot_style(fig, 395),
        use_container_width=True,
    )

    st.caption(
        f"{(df['status']=='OK').sum()}/25 "
        "valid operating points. "
        "Check Status for unsuccessful cases."
    )

    st.dataframe(
        df.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Download experiment CSV",
        df.to_csv(index=False),
        field + ".csv",
        "text/csv",
    )

    interpretations = {
        "boiler_kpa": (
            "Boiler pressure influences the heat-addition "
            "conditions and turbine exhaust moisture."
        ),
        "condenser_kpa": (
            "Higher condenser pressure generally "
            "reduces turbine expansion work."
        ),
        "inlet_c": (
            "Superheat affects turbine work "
            "and exhaust dryness."
        ),
        "turbine_eff": (
            "Turbine irreversibility reduces "
            "useful shaft work."
        ),
        "flow_kg_s": (
            "At fixed thermodynamic states, "
            "total power scales with mass flow."
        ),
    }

    st.info(
        "**What you learned:** "
        + interpretations[field]
    )

    archive_data = io.BytesIO()

    with ZipFile(
        archive_data,
        "w",
        ZIP_DEFLATED,
    ) as archive:

        for _, (
            variable,
            sweep_low,
            sweep_high,
            _,
        ) in STUDIES.items():

            study = pd.DataFrame(
                sweep(
                    base,
                    variable,
                    sweep_low,
                    sweep_high,
                    25,
                )
            )

            archive.writestr(
                variable + ".csv",
                study.to_csv(index=False),
            )

    st.download_button(
        "Export all five investigations",
        archive_data.getvalue(),
        "rankinelab_investigations.zip",
        "application/zip",
    )

# ============================================================
# VALIDATION
# ============================================================

else:

    st.caption("ENGINEERING VERIFICATION")
    st.title("Can we trust the results?")

    ideal = solve(
        replace(
            settings,
            turbine_eff=1.,
            pump_eff=1.,
        )
    )

    h = [
        state.enthalpy_kj_kg
        for state in result.states
    ]

    eta_t = (
        (h[2] - h[3])
        / (h[2] - result.turbine_isentropic_h)
    )

    eta_p = (
        (result.pump_isentropic_h - h[0])
        / (h[1] - h[0])
    )

    tests = [
        (
            "First-law energy closure",
            abs(result.energy_residual) < 1e-7,
            result.energy_residual,
            "kJ/kg",
        ),
        (
            "Turbine efficiency recovery",
            abs(eta_t - settings.turbine_eff) < 1e-7,
            eta_t * 100,
            "%",
        ),
        (
            "Pump efficiency recovery",
            abs(eta_p - settings.pump_eff) < 1e-7,
            eta_p * 100,
            "%",
        ),
        (
            "Below loose Carnot bound",
            result.efficiency < result.carnot_limit,
            result.carnot_limit * 100,
            "%",
        ),
        (
            "Ideal efficiency not lower",
            ideal.efficiency + 1e-8
            >= result.efficiency,
            ideal.efficiency * 100,
            "%",
        ),
    ]

    st.subheader(
        "01 / Internal consistency"
    )

    test_table = pd.DataFrame([
        {
            "Check": name,
            "Status": (
                "PASS" if passed else "REVIEW"
            ),
            "Value": value,
            "Unit": unit,
        }
        for name, passed, value, unit in tests
    ])

    st.dataframe(
        test_table.round(8),
        hide_index=True,
        use_container_width=True,
    )

    if all(
        passed
        for _, passed, _, _ in tests
    ):
        st.success(
            "All internal checks passed for "
            "this operating point."
        )
    else:
        st.error(
            "At least one consistency check "
            "needs investigation."
        )

    st.subheader(
        "02 / Published IF97 property points"
    )

    try:
        references = pd.DataFrame(
            if97_reference_checks()
        )

        st.dataframe(
            references.round(7),
            hide_index=True,
            use_container_width=True,
        )

        if references["PASS"].all():
            st.success(
                "Property calculations agree "
                "with reference values."
            )
        else:
            st.error(
                "A property-reference check failed."
            )

    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))

    st.subheader(
        "03 / Baseline reference"
    )

    baseline = solve(Settings())

    a, b, c = st.columns(3)

    a.metric(
        "Net power",
        f"{baseline.net_power_mw:.3f} MW",
    )

    b.metric(
        "Thermal efficiency",
        f"{baseline.efficiency:.3%}",
    )

    c.metric(
        "Energy residual",
        f"{baseline.energy_residual:.2e} kJ/kg",
    )

    st.warning(
        "Internal conservation and property-reference "
        "checks do not replace independent textbook "
        "Rankine-cycle validation."
    )

    st.latex(
        r"\eta_{th}="
        r"\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    with st.expander(
        "Model assumptions and limitations"
    ):
        st.write(
            "Steady-state, steady-flow Rankine cycle "
            "with IF97 water properties, a saturated-"
            "liquid condenser outlet, superheated "
            "turbine inlet, adiabatic pump and turbine, "
            "specified isentropic efficiencies, "
            "negligible kinetic/potential energy "
            "changes, and no boiler/condenser pressure "
            "drop. The wheel changes prescribed flow, "
            "not throttling losses. T–s paths between "
            "calculated states are schematic."
        )

# ============================================================
# FOOTER
# ============================================================

st.html("""
<div style="
    border-top:1px solid #344354;
    margin-top:35px;
    padding-top:15px;
    font-size:12px;
    color:#93a7b8;
">
    RANKINELAB / AME 310 /
    FOUR-STATE STEAM POWER LABORATORY /
    IAPWS-IF97
</div>
""")
