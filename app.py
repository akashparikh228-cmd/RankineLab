"""RankineLab | Dark Laboratory + Sequential Mission Academy."""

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
    Settings, solve, state_rows, sweep,
    saturation_dome, cycle_paths, required_flow,
    if97_reference_checks,
)

st.set_page_config(
    page_title="RankineLab | Steam Power Laboratory",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PAGES = (
    "Laboratory", "Build", "Missions", "Learn",
    "Compare", "Experiments", "Validation",
)

PARTS = ("Pump", "Boiler", "Turbine", "Condenser")

COPPER = "#e8a06c"
TEXT = "#eff4f8"
PANEL = "#151f2d"

COLORS = {
    "Pump": "#78a8cf",
    "Boiler": "#f6af76",
    "Turbine": "#73c4b4",
    "Condenser": "#93b7d5",
}

STUDIES = {
    "Boiler pressure": ("boiler_kpa", 3000., 15000., "kPa"),
    "Condenser pressure": ("condenser_kpa", 5., 50., "kPa"),
    "Turbine inlet temperature": ("inlet_c", 360., 600., "°C"),
    "Turbine efficiency": ("turbine_eff", .60, 1., "fraction"),
    "Mass flow": ("flow_kg_s", 10., 100., "kg/s"),
}

LESSONS = {
    "Pump": (
        "1 → 2", r"w_p=h_2-h_1",
        "Liquid is pressurized, consuming a relatively "
        "small amount of shaft work.",
    ),
    "Boiler": (
        "2 → 3", r"q_{in}=h_3-h_2",
        "Heat is supplied at high pressure, producing "
        "superheated steam.",
    ),
    "Turbine": (
        "3 → 4", r"w_t=h_3-h_4",
        "Steam expands and produces shaft work. "
        "Exhaust moisture matters.",
    ),
    "Condenser": (
        "4 → 1", r"q_{out}=h_4-h_1",
        "Heat is rejected, returning the fluid "
        "to saturated liquid.",
    ),
}

# ==========================================================
# DESIGN SYSTEM
# ==========================================================

st.html("""
<style>
.stApp {
    background: radial-gradient(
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

h1 {
    font-size: clamp(30px, 3vw, 44px);
}

[data-testid="stMetric"] {
    background: #151f2d;
    border: 1px solid #2e4052;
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
    color: #fff;
    border-color: #e8a06c;
}

.stButton button[kind="primary"] {
    background: #e8a06c;
    color: #15202b;
    border-color: #e8a06c;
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
    padding: 25px 0 22px;
}

.lab-intro h1 {
    margin: 6px 0 7px;
    font-weight: 780;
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

.lab-section {
    color: #f1f6fa;
    font-size: 19px;
    font-weight: 750;
    margin: 18px 0 10px;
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

.lab-mini {
    color: #e8a06c;
    font-size: 11px;
    font-weight: 780;
    letter-spacing: .1em;
}

/* Sequential mission academy */

.lab-step {
    background: #151f2d;
    border: 1px solid #34475a;
    border-radius: 14px;
    padding: 15px;
    min-height: 112px;
}

.lab-step.live {
    background: #241f22;
    border-color: #e8a06c;
}

.lab-step.done {
    background: #142b2a;
    border-color: #4c8b76;
}

.lab-step.locked {
    opacity: .48;
}

.lab-step-number {
    color: #e8a06c;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .1em;
}

.lab-step-title {
    color: #f0f4f8;
    font-size: 14px;
    font-weight: 750;
    margin-top: 8px;
}

.lab-step-status {
    color: #9bafbf;
    font-size: 11px;
    margin-top: 8px;
}

.lab-mission-focus {
    background: #141f2d;
    border: 1px solid #35485b;
    border-radius: 18px;
    padding: 24px;
    margin: 18px 0;
}

.lab-mission-focus h2 {
    font-size: 29px;
    margin: 10px 0;
}

@media(max-width:720px) {
    .block-container {
        padding-left: 12px;
        padding-right: 12px;
    }

    .lab-head-sub {
        display: none;
    }

    .lab-intro {
        padding-top: 15px;
    }

    .lab-step {
        padding: 9px;
        min-height: 108px;
    }

    .lab-step-title {
        font-size: 12px;
    }
}
</style>
""")

# ==========================================================
# SESSION STATE
# ==========================================================

if "settings" not in st.session_state:
    st.session_state.settings = Settings()

defaults = {
    "nav": "Laboratory",
    "completed": set(),
    "board": [None] * 4,
    "chosen": None,
    "tour": 0,
    "fault": 0,
    "shift": 0,
    "case_a": Settings(),
    "case_b": replace(Settings(), inlet_c=550),
    "wheel_seen": None,
    "control_error": "",
    "mission_stage": 1,
    "mission_insight": "",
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
        values = {
            key: st.session_state["ctl_" + key]
            for key in Settings.__dataclass_fields__
        }

        trial = Settings(**values)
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


# Apply wheel events before input widgets are created.

if "pending_wheel_flow" in st.session_state:
    candidate = float(
        st.session_state.pop("pending_wheel_flow")
    )

    candidate = round(
        min(200., max(1., candidate)),
        1,
    )

    st.session_state["ctl_flow_kg_s"] = candidate

    st.session_state.settings = replace(
        st.session_state.settings,
        flow_kg_s=candidate,
    )

# ==========================================================
# LEARNING POPUPS AND COMPLETION
# ==========================================================

@st.dialog("Engineering insight", width="large")
def lesson(part):
    path, equation, body = LESSONS[part]

    st.caption(f"{part.upper()} · STATES {path}")
    st.title(part)
    st.write(body)
    st.latex(equation)
    st.info("**What you learned:** " + body)

    if st.button(
        "Return to the lab",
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


def plot_style(fig, height=360):
    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=TEXT, size=12),
        margin=dict(l=45, r=15, t=27, b=42),
        legend=dict(orientation="h", y=-.25),
        xaxis=dict(
            gridcolor="#334556",
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor="#334556",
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
                line=dict(color="#a5c1d2", width=2),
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
                state.entropy_kj_kgk
                for state in result.states
            ],
            y=[
                state.temperature_c
                for state in result.states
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

    return plot_style(fig, 385)


def power_plant_chart(result, focus=None):
    positions = [(1, 1), (1, 5), (9, 5), (9, 1)]
    fig = go.Figure()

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
                    color="#3d596d",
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

    for i, (xx, yy) in enumerate(positions):
        part = PARTS[i]
        active = focus is None or focus == i

        fig.add_shape(
            type="rect",
            x0=xx - 1.32,
            y0=yy - .65,
            x1=xx + 1.32,
            y1=yy + .65,
            fillcolor=(
                COLORS[part]
                if active
                else "#243345"
            ),
            line=dict(
                color="#718a9d",
                width=1,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy + .1,
            text=f"<b>{part.upper()}</b>",
            showarrow=False,
            font=dict(
                color=(
                    "#183244" if active else TEXT
                ),
                size=15,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy - .32,
            text=["1 → 2", "2 → 3", "3 → 4", "4 → 1"][i],
            showarrow=False,
            font=dict(
                color=(
                    "#3d596a" if active else TEXT
                ),
                size=11,
            ),
        )

    fig.add_annotation(
        x=5,
        y=3.35,
        text="<b>RANKINE CYCLE</b>",
        showarrow=False,
        font=dict(color=TEXT, size=19),
    )

    fig.add_annotation(
        x=5,
        y=2.85,
        text=(
            f"{result.net_power_mw:.2f} MW · "
            f"{result.efficiency*100:.2f}%"
        ),
        showarrow=False,
        font=dict(color=COPPER, size=14),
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

# ==========================================================
# DRAGGABLE HANDWHEEL
# ==========================================================

WHEEL_HTML = r"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
* { box-sizing: border-box; }
body {
    margin: 0;
    font-family: system-ui, Arial, sans-serif;
    background: #151f2d;
    color: #edf4f9;
}
.frame {
    border: 1px solid #344657;
    border-radius: 15px;
    height: 355px;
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
svg.dragging { cursor: grabbing; }
svg:focus-visible { outline: 2px solid #e8a06c; }
.bottom {
    font-size: 13px;
    color: #98acbb;
    display: flex;
    justify-content: space-around;
    align-items: center;
}
.bottom b { font-size: 21px; color: #f1f5f8; }
.hint {
    font-size: 11px;
    color: #91a5b7;
    margin-top: 7px;
}
</style>
</head>
<body>
<div class="frame">

<div class="kicker">CONTROL 01 / STEAM FLOW</div>
<div class="subtitle">Grab the copper wheel and turn it</div>

<svg
    id="dial"
    viewBox="0 0 420 245"
    role="slider"
    tabindex="0"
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

<circle cx="210" cy="122" r="107"
    fill="#101a27" stroke="#3e586d" stroke-width="2"/>

<circle cx="210" cy="122" r="94"
    fill="#1d2e41" stroke="#466275" stroke-width="2"/>

<g id="wheel">
    <circle cx="210" cy="122" r="72"
        fill="none" stroke="#d67d45" stroke-width="20"/>

    <circle cx="210" cy="122" r="72"
        fill="none" stroke="url(#rim)" stroke-width="13"/>

    <g stroke="#e9a06a" stroke-width="15" stroke-linecap="round">
        <line x1="210" y1="58" x2="210" y2="186"/>
        <line x1="154" y1="90" x2="266" y2="154"/>
        <line x1="154" y1="154" x2="266" y2="90"/>
    </g>

    <circle cx="210" cy="122" r="25"
        fill="#364b60" stroke="#b4c6d0" stroke-width="4"/>

    <circle cx="210" cy="122" r="9" fill="#dce8ef"/>

    <rect x="200" y="33" width="20" height="26"
        rx="5" fill="#f8c99f"/>
</g>

<text x="51" y="119" text-anchor="middle"
    font-size="23" font-weight="800"
    fill="#eff3f7" id="flow">35.0</text>

<text x="51" y="137" text-anchor="middle"
    font-size="11" fill="#9cabbc">kg/s</text>

<text x="366" y="119" text-anchor="middle"
    font-size="22" font-weight="800"
    fill="#eff3f7" id="power">--</text>

<text x="366" y="137" text-anchor="middle"
    font-size="11" fill="#9cabbc">net MW</text>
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
const textFlow = document.getElementById("flow");
const textPower = document.getElementById("power");
const percent = document.getElementById("percent");
const status = document.getElementById("status");

let flow = 35;
let specific = 1000;
let dragging = false;
let last = 0;

const clamp = v => Math.min(200, Math.max(1, v));
const perDegree = 199 / 1080;

function emit(type, more = {}) {
    window.parent.postMessage(
        {isStreamlitMessage: true, type, ...more},
        "*"
    );
}

function render() {
    wheel.setAttribute(
        "transform",
        `rotate(${(flow-1)/perDegree} 210 122)`
    );

    textFlow.textContent = flow.toFixed(1);
    textPower.textContent = (
        flow * specific / 1000
    ).toFixed(1);

    percent.textContent = (
        Math.round(100*(flow-1)/199) + "%"
    );

    dial.setAttribute(
        "aria-valuenow",
        flow.toFixed(1)
    );
}

function pointerAngle(ev) {
    const p = dial.createSVGPoint();
    p.x = ev.clientX;
    p.y = ev.clientY;

    const ctm = dial.getScreenCTM();
    if (!ctm) return 0;

    const q = p.matrixTransform(ctm.inverse());

    return Math.atan2(
        q.y - 122, q.x - 210
    ) * 180 / Math.PI;
}

function commit() {
    if (!dragging) return;

    dragging = false;
    dial.classList.remove("dragging");

    flow = Math.round(flow*2)/2;
    render();

    status.textContent = "Applied to Rankine cycle";

    emit("streamlit:setComponentValue", {
        value: {
            flow: flow,
            event_id: Date.now() + Math.random()
        },
        dataType: "json"
    });
}

dial.addEventListener("pointerdown", ev => {
    if (ev.pointerType === "mouse" && ev.button !== 0) return;

    dragging = true;
    last = pointerAngle(ev);

    dial.setPointerCapture(ev.pointerId);
    dial.classList.add("dragging");

    status.textContent = "Turning… release to update";
    ev.preventDefault();
});

dial.addEventListener("pointermove", ev => {
    if (!dragging) return;

    const current = pointerAngle(ev);
    let delta = current - last;

    if (delta > 180) delta -= 360;
    if (delta < -180) delta += 360;

    last = current;
    flow = clamp(flow + delta*perDegree);

    render();
});

dial.addEventListener("pointerup", commit);
dial.addEventListener("pointercancel", commit);
dial.addEventListener("lostpointercapture", commit);

dial.addEventListener("keydown", ev => {
    let change = 0;

    if (["ArrowRight","ArrowUp"].includes(ev.key)) change = 1;
    if (["ArrowLeft","ArrowDown"].includes(ev.key)) change = -1;
    if (!change) return;

    ev.preventDefault();
    flow = clamp(flow + change);
    render();

    emit("streamlit:setComponentValue", {
        value: {
            flow: flow,
            event_id: Date.now() + Math.random()
        },
        dataType: "json"
    });
});

window.addEventListener("message", ev => {
    if (ev.data?.type !== "streamlit:render") return;

    const args = ev.data.args || {};
    specific = Number(args.specific_work) || 0;

    if (!dragging) {
        const incoming = Number(args.flow);

        if (Number.isFinite(incoming)) {
            flow = clamp(incoming);
        }
        render();
    }

    emit("streamlit:setFrameHeight", {height: 357});
});

emit("streamlit:componentReady", {apiVersion: 1});
emit("streamlit:setFrameHeight", {height: 357});
</script>
</body>
</html>
"""

wheel_path = (
    Path(tempfile.gettempdir())
    / "rankinelab_dark_mission_wheel_v1"
)
wheel_path.mkdir(parents=True, exist_ok=True)

wheel_file = wheel_path / "index.html"

if (
    not wheel_file.exists()
    or wheel_file.read_text(encoding="utf-8") != WHEEL_HTML
):
    wheel_file.write_text(WHEEL_HTML, encoding="utf-8")

wheel_component = components.declare_component(
    "rankinelab_dark_mission_handwheel",
    path=str(wheel_path),
)

# ==========================================================
# TOP BAR / NAVIGATION
# ==========================================================

st.html("""
<div class="lab-head">
    <div class="lab-mark">
        <em>◉</em> RankineLab
        <span style="color:#9cabb4;font-weight:500">
            / Steam Power
        </span>
    </div>
    <div class="lab-head-sub">
        USC · AME 310 &nbsp; | &nbsp;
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

with st.expander(
    "OPERATING CONDITIONS / Pressure, temperature, efficiency and flow",
    expanded=False,
):
    a, b, c = st.columns(3)

    with a:
        st.number_input(
            "Boiler pressure · kPa",
            3000., 15000.,
            step=100.,
            key="ctl_boiler_kpa",
            on_change=apply_controls,
        )

        st.number_input(
            "Condenser pressure · kPa",
            5., 50.,
            step=.5,
            key="ctl_condenser_kpa",
            on_change=apply_controls,
        )

    with b:
        st.number_input(
            "Turbine inlet · °C",
            360., 600.,
            step=5.,
            key="ctl_inlet_c",
            on_change=apply_controls,
        )

        st.slider(
            "Turbine efficiency",
            .60, 1.,
            step=.01,
            key="ctl_turbine_eff",
            on_change=apply_controls,
        )

    with c:
        st.slider(
            "Pump efficiency",
            .60, 1.,
            step=.01,
            key="ctl_pump_eff",
            on_change=apply_controls,
        )

        st.number_input(
            "Steam flow · kg/s",
            1., 200.,
            step=1.,
            key="ctl_flow_kg_s",
            on_change=apply_controls,
        )

    st.button(
        "Reset reference cycle",
        on_click=reset_controls,
    )

    if st.session_state.control_error:
        st.error(
            "Previous operating point retained: "
            + st.session_state.control_error
        )

settings = st.session_state.settings

try:
    result = solve(settings)
except (ValueError, RuntimeError) as exc:
    st.error("Model could not solve: " + str(exc))
    st.stop()

# ==========================================================
# LABORATORY
# ==========================================================

if page == "Laboratory":
    st.html("""
    <div class="lab-intro">
        <span class="lab-eyebrow">
            EXPERIMENT 01 / STEAM POWER
        </span>
        <h1>Turn steam into power.</h1>
        <p>
            Operate a four-state steam power plant.
            Turn the handwheel and watch the system respond.
        </p>
    </div>
    """)

    quality = result.states[3].quality

    metric_values = [
        ("NET POWER", f"{result.net_power_mw:.2f} MW"),
        (
            "THERMAL EFFICIENCY",
            f"{result.efficiency*100:.2f}%"
        ),
        ("STEAM FLOW", f"{settings.flow_kg_s:.1f} kg/s"),
        (
            "EXHAUST QUALITY",
            f"{quality:.3f}" if quality is not None else "Vapor"
        ),
    ]

    for col, (label, value) in zip(
        st.columns(4), metric_values
    ):
        col.metric(label, value)

    for note in result.warnings:
        st.warning(note)

    st.html('<div class="lab-section">The experiment</div>')

    left, right = st.columns([1.02, 1], gap="large")

    with left:
        event = wheel_component(
            flow=settings.flow_kg_s,
            specific_work=result.net_work,
            key="rankinelab_drag_wheel",
            default=None,
        )

        if (
            isinstance(event, dict)
            and event.get("event_id") != st.session_state.wheel_seen
        ):
            st.session_state.wheel_seen = event.get("event_id")

            try:
                candidate = round(
                    max(1., min(200., float(event["flow"]))),
                    1,
                )

                if abs(candidate - settings.flow_kg_s) > .01:
                    st.session_state.pending_wheel_flow = candidate
                    st.rerun()

            except (ValueError, TypeError, KeyError):
                st.warning("Invalid wheel input was ignored.")

        st.caption(
            "Direct rotation works with a mouse, trackpad "
            "or touchscreen. Release to recalculate."
        )

    with right:
        st.html("""
        <div class="lab-card">
            <span class="lab-mini">LIVE RESPONSE</span>
            <h3>What happens when you turn it?</h3>
            <p class="lab-note">
                The handwheel controls prescribed steam
                mass flow. More steam passing through the
                turbine each second means more total shaft
                work and heat transfer.
            </p>
            <p class="lab-note">
                This is a steady-state educational control.
                It does not simulate physical valve throttling
                or startup dynamics.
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
                r"\dot W_{net}=\dot m[(h_3-h_4)-(h_2-h_1)]"
            )
            st.write(
                "With fixed pressure, temperature and machine "
                "efficiencies, net power scales with mass flow "
                "while thermal efficiency remains constant."
            )

    st.html('<div class="lab-section">Inside the power plant</div>')

    a, b = st.columns(2, gap="large")

    with a:
        st.plotly_chart(
            power_plant_chart(result),
            use_container_width=True,
        )
        st.caption(
            "Pump → Boiler → Turbine → Condenser → Pump"
        )

    with b:
        st.plotly_chart(
            ts_chart(settings, result),
            use_container_width=True,
        )
        st.caption(
            "Dotted links are schematic guides; "
            "state points come from IF97 calculations."
        )

    st.html('<div class="lab-section">Component lessons</div>')

    for col, part in zip(st.columns(4), PARTS):
        if col.button(
            part + " ↗",
            key="study_" + part,
            use_container_width=True,
        ):
            lesson(part)

    st.html('<div class="lab-section">State-property ledger</div>')

    table = pd.DataFrame(state_rows(result))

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

    with st.expander("Calculate flow for target output"):
        target = st.number_input(
            "Desired net power · MW",
            1., 250., 45.,
            step=1.,
        )

        st.metric(
            "Required flow",
            f"{required_flow(target, settings):.2f} kg/s",
        )

# ==========================================================
# BUILD LAB
# ==========================================================

elif page == "Build":
    st.html("""
    <div class="lab-intro">
        <span class="lab-eyebrow">MISSION 04 / CYCLE BUILDER</span>
        <h1>Build the power plant.</h1>
        <p>
            Select a part and install it in the connected
            four-device diagram.
        </p>
    </div>
    """)

    for col, part in zip(st.columns(4), PARTS):
        in_use = part in st.session_state.board

        if col.button(
            ("✓ " if in_use else "+ ") + part,
            key="tray_" + part,
            disabled=in_use,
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
            "Selected: **" + st.session_state.chosen
            + "**. Click a slot in the diagram."
        )

    def slot(index):
        placed = st.session_state.board[index]

        locations = [
            "LOWER LEFT", "UPPER LEFT",
            "UPPER RIGHT", "LOWER RIGHT",
        ]

        st.caption(
            f"SLOT {index+1:02d} · {locations[index]}"
        )

        if st.button(
            placed.upper() if placed else "+ INSTALL",
            key="build_" + str(index),
            type="primary" if placed else "secondary",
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

            if placed:
                st.session_state.board[index] = None
                st.rerun()

            st.toast("Choose a part first.")

    top = st.columns([1, 1, 1])

    with top[0]:
        slot(1)

    with top[1]:
        st.html('<div class="lab-rail">━━ →</div>')

    with top[2]:
        slot(2)

    middle = st.columns([1, 2, 1])

    with middle[0]:
        st.html('<div class="lab-rail">↑</div>')

    with middle[1]:
        count = sum(
            item is not None
            for item in st.session_state.board
        )

        st.html(f"""
        <div class="lab-hub">
            <span class="lab-mini">CLOSED STEAM CYCLE</span>
            <h3>{count} / 4 installed</h3>
            <span class="lab-note">
                Pump · Boiler · Turbine · Condenser
            </span>
        </div>
        """)

    with middle[2]:
        st.html('<div class="lab-rail">↓</div>')

    bottom = st.columns([1, 1, 1])

    with bottom[0]:
        slot(0)

    with bottom[1]:
        st.html('<div class="lab-rail">← ━━</div>')

    with bottom[2]:
        slot(3)

    st.caption(
        "Click an installed component with no tray "
        "selection to remove it."
    )

    verify, reset = st.columns([3, 1])

    if verify.button(
        "VERIFY CYCLE",
        type="primary",
        use_container_width=True,
    ):
        board = st.session_state.board

        if any(item is None for item in board):
            st.error("Install all four machines first.")

        elif board == list(PARTS):
            if st.session_state.mission_stage != 4:
                st.info(
                    "Correct assembly! Mission credit "
                    "unlocks after the first three missions."
                )
            else:
                complete(
                    4,
                    "The pump pressurizes liquid, the boiler "
                    "adds heat, the turbine extracts work "
                    "and the condenser rejects heat.",
                )

        else:
            correct = sum(
                a == b
                for a, b in zip(board, PARTS)
            )

            st.warning(
                f"{correct}/4 positions correct. "
                "Start at the condenser outlet: "
                "liquid enters the pump."
            )

    if reset.button(
        "Reset assembly",
        use_container_width=True,
    ):
        st.session_state.board = [None] * 4
        st.session_state.chosen = None
        st.rerun()

# ==========================================================
# SEQUENTIAL MISSION ACADEMY
# ==========================================================

elif page == "Missions":
    st.html("""
    <div class="lab-intro">
        <span class="lab-eyebrow">
            ENGINEERING ACADEMY / SIX STAGES
        </span>
        <h1>Your power-plant journey.</h1>
        <p>
            Complete one challenge to unlock the next.
            Every stage introduces a new engineering decision.
        </p>
    </div>
    """)

    names = (
        "Power dispatch",
        "Efficiency challenge",
        "Balanced optimization",
        "Build the cycle",
        "Fault detective",
        "Operator shift",
    )

    descriptions = (
        "Deliver enough power without exceeding a flow limit.",
        "Improve efficiency while protecting the turbine.",
        "Meet power, efficiency, moisture and flow limits together.",
        "Build the four-machine steam circuit.",
        "Use measurements to identify an operating fault.",
        "Complete three changing operator checkpoints.",
    )

    current = st.session_state.mission_stage

    st.progress(
        len(st.session_state.completed) / 6,
        text=(
            f"ACADEMY PROGRESS · "
            f"{len(st.session_state.completed)} OF 6 COMPLETE"
        ),
    )

    # Six stages displayed in order. Only current one is active.

    for start in (1, 4):
        columns = st.columns(3)

        for col, number in zip(
            columns,
            range(start, start + 3),
        ):
            if number in st.session_state.completed:
                status = "done"
                label = "✓ COMPLETE"

            elif number == current:
                status = "live"
                label = "● CURRENT CHALLENGE"

            else:
                status = "locked"
                label = "🔒 LOCKED"

            col.html(f"""
            <div class="lab-step {status}">
                <div class="lab-step-number">
                    STAGE {number:02d}
                </div>
                <div class="lab-step-title">
                    {names[number-1]}
                </div>
                <div class="lab-step-status">
                    {label}
                </div>
            </div>
            """)

    st.html(f"""
    <div class="lab-mission-focus">
        <span class="lab-eyebrow">
            MISSION {current:02d} / 06
        </span>
        <h2>{names[current-1]}</h2>
        <p class="lab-note">
            {descriptions[current-1]}
        </p>
    </div>
    """)

    # Completion screen shown before advancing.

    if current in st.session_state.completed:
        st.success(
            f"Stage {current} complete — "
            "the next stage is unlocked!"
        )

        if st.session_state.mission_insight:
            st.info(
                "**What you learned:** "
                + st.session_state.mission_insight
            )

        if current < 6:
            if st.button(
                f"CONTINUE TO MISSION {current+1:02d} →",
                type="primary",
                use_container_width=True,
            ):
                st.session_state.mission_stage += 1
                st.session_state.mission_insight = ""
                st.rerun()

        else:
            st.header("Academy completed 🏆")
            st.write(
                "All six engineering missions are complete. "
                "You can now review your investigations "
                "and validation results."
            )

    else:
        quality = result.states[3].quality
        dry = quality is None or quality >= .85

        # Stages 1–3: numerical engineering challenges

        if current in (1, 2, 3):
            requirements = {
                1: [
                    (
                        "Net output ≥45 MW",
                        result.net_power_mw >= 45,
                    ),
                    (
                        "Steam flow ≤55 kg/s",
                        settings.flow_kg_s <= 55,
                    ),
                ],
                2: [
                    (
                        "Thermal efficiency ≥36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Exhaust quality ≥0.85 or superheated",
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
                        "Steam flow ≤60 kg/s",
                        settings.flow_kg_s <= 60,
                    ),
                ],
            }[current]

            st.subheader("Mission targets")

            for label, passed in requirements:
                st.write(
                    ("✅ " if passed else "○ ")
                    + label
                )

            a, b, c = st.columns(3)

            a.metric(
                "NET POWER",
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

            st.caption(
                "Use Operating Conditions above to adjust "
                "pressure, temperature, efficiency and flow."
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
                            "Mass flow scales total power "
                            "at fixed thermodynamic states."
                        ),
                        2: (
                            "Efficiency improvements "
                            "must be balanced against "
                            "exhaust moisture."
                        ),
                        3: (
                            "Real optimization requires "
                            "satisfying competing constraints."
                        ),
                    }

                    complete(
                        current,
                        insights[current],
                    )

                else:
                    st.error(
                        "Not quite. Meet all targets, "
                        "then check your design again."
                    )

        # Stage 4: build the actual cycle

        elif current == 4:
            st.write(
                "The next challenge takes place in the "
                "**Build** laboratory. Install the four "
                "components in their proper positions."
            )

            if st.button(
                "OPEN THE CYCLE BUILDER →",
                type="primary",
                use_container_width=True,
            ):
                st.session_state.pending_nav = "Build"
                st.rerun()

        # Stage 5: fault diagnosis

        elif current == 5:
            cases = [
                (
                    replace(Settings(), turbine_eff=.65),
                    "Turbine efficiency decreased",
                ),
                (
                    replace(Settings(), condenser_kpa=40),
                    "Condenser pressure increased",
                ),
                (
                    replace(Settings(), inlet_c=390),
                    "Turbine inlet temperature decreased",
                ),
            ]

            if st.button("Generate another fault"):
                st.session_state.fault = random.randrange(3)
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
                    100 * faulty.turbine_eff,
                    damaged.net_power_mw,
                ],
            })

            st.dataframe(
                readings.round(3),
                hide_index=True,
                use_container_width=True,
            )

            guess = st.radio(
                "Identify the cause",
                [item[1] for item in cases],
            )

            if st.button(
                "SUBMIT DIAGNOSIS →",
                type="primary",
                use_container_width=True,
            ):
                if guess == correct_answer:
                    complete(
                        5,
                        "Compare sensor measurements against "
                        "a healthy reference before diagnosing "
                        "power losses.",
                    )
                else:
                    st.error(
                        "Check which measured input differs "
                        "from the reference."
                    )

        # Stage 6: three sequential operator checkpoints

        else:
            stages = [
                ("Morning demand", 40, 45, None),
                ("Peak demand", 55, 60, None),
                ("Night efficiency", None, 70, .36),
            ]

            step = st.session_state.shift

            name, min_power, max_flow, min_eff = stages[step]

            st.progress(
                step / 3,
                text=f"SHIFT CHECKPOINT {step+1} OF 3",
            )

            st.subheader(name)

            if min_power is not None:
                st.write(
                    f"Steam flow ≤{max_flow} kg/s "
                    f"and net output ≥{min_power} MW."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.net_power_mw >= min_power
                )

            else:
                st.write(
                    "Thermal efficiency ≥36%, "
                    f"steam flow ≤{max_flow} kg/s "
                    "and acceptable exhaust quality."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.efficiency >= min_eff
                    and dry
                )

            if st.button(
                "APPROVE OPERATING CONDITIONS →",
                type="primary",
                use_container_width=True,
            ):
                if passed:
                    st.session_state.shift += 1

                    if st.session_state.shift == 3:
                        complete(
                            6,
                            "Operators balance changing "
                            "power, flow, efficiency "
                            "and moisture limits.",
                        )
                    else:
                        st.rerun()

                else:
                    st.error(
                        "The current plant settings do not "
                        "meet this checkpoint."
                    )

# ==========================================================
# GUIDED LEARNING
# ==========================================================

elif page == "Learn":
    st.caption("GUIDED TOUR")
    st.title("Follow the water.")

    index = st.session_state.tour
    part = PARTS[index]
    state_path, equation, description = LESSONS[part]

    st.progress(
        (index+1)/4,
        text=f"STEP {index+1}/4 · {part}",
    )

    a, b = st.columns(2)

    with a:
        st.plotly_chart(
            power_plant_chart(result, focus=index),
            use_container_width=True,
        )

    with b:
        st.subheader(
            f"{part} · States {state_path}"
        )
        st.write(description)
        st.latex(equation)
        st.info("**What you learned:** " + description)

        if st.button("Open lesson"):
            lesson(part)

    a, b = st.columns(2)

    if a.button(
        "← Back",
        disabled=index == 0,
        use_container_width=True,
    ):
        st.session_state.tour -= 1
        st.rerun()

    if b.button(
        "Next →",
        disabled=index == 3,
        use_container_width=True,
    ):
        st.session_state.tour += 1
        st.rerun()

# ==========================================================
# COMPARISON
# ==========================================================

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
        "Hotter inlet": replace(Settings(), inlet_c=550),
        "Lower condenser pressure": replace(
            Settings(), condenser_kpa=5
        ),
        "Ideal components": replace(
            Settings(), turbine_eff=1., pump_eff=1.
        ),
        "High-performance scenario": Settings(
            12000, 5, 600, 50, .85, .85
        ),
    }

    sa = presets[
        a.selectbox("Scenario A", list(presets), index=0)
    ]
    sb = presets[
        b.selectbox("Scenario B", list(presets), index=1)
    ]

    ra = solve(sa)
    rb = solve(sb)

    rows = [
        (
            "Efficiency (%)",
            ra.efficiency*100,
            rb.efficiency*100,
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

    st.dataframe(
        pd.DataFrame([
            {
                "Metric": name,
                "A": first,
                "B": second,
                "Change (%)": (
                    100*(second-first)/first
                    if first else None
                ),
            }
            for name, first, second in rows
        ]).round(3),
        hide_index=True,
        use_container_width=True,
    )

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[
            "Efficiency (%)", "Net power (MW)"
        ],
    )

    for i, values in enumerate(
        (
            (
                ra.efficiency*100,
                rb.efficiency*100,
            ),
            (
                ra.net_power_mw,
                rb.net_power_mw,
            ),
        ),
        1,
    ):
        fig.add_trace(
            go.Bar(
                x=["A", "B"],
                y=values,
                marker_color=["#78a8cf", COPPER],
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
        "More MW does not necessarily mean higher "
        "thermal efficiency. Compare specific work "
        "and mass flow separately."
    )

# ==========================================================
# FIVE INVESTIGATIONS
# ==========================================================

elif page == "Experiments":
    st.caption("PARAMETRIC INVESTIGATIONS")
    st.title("Explore the thermodynamics.")

    reference = st.radio(
        "Reference",
        ["Baseline", "Current plant"],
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

    field, low, high, unit = STUDIES[name]

    df = pd.DataFrame(
        sweep(base, field, low, high, 25)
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
        ("net_power_mw", "#6fa9c1"),
        ("exit_quality", "#6cb7a0"),
    ]

    for i, (column, color) in enumerate(
        variables, 1
    ):
        fig.add_trace(
            go.Scatter(
                x=df["input"],
                y=df[column],
                mode="lines+markers",
                showlegend=False,
                line=dict(color=color, width=3),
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
        line_color="#ce695c",
        row=1,
        col=3,
    )

    st.plotly_chart(
        plot_style(fig, 395),
        use_container_width=True,
    )

    st.caption(
        f"{(df['status']=='OK').sum()}/25 points solved. "
        "Check Status for invalid operating conditions."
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
            "Higher boiler pressure may improve efficiency "
            "but can reduce turbine exhaust quality."
        ),
        "condenser_kpa": (
            "Higher condenser pressure generally reduces "
            "turbine work and efficiency."
        ),
        "inlet_c": (
            "Superheat affects turbine work and "
            "exhaust dryness."
        ),
        "turbine_eff": (
            "Turbine losses reduce shaft work and efficiency."
        ),
        "flow_kg_s": (
            "At fixed states, total power scales with flow "
            "while efficiency stays constant."
        ),
    }

    st.info(
        "**What you learned:** "
        + interpretations[field]
    )

    archive_data = io.BytesIO()

    with ZipFile(
        archive_data, "w", ZIP_DEFLATED
    ) as archive:
        for _, (
            variable, sweep_low, sweep_high, _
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

# ==========================================================
# VALIDATION
# ==========================================================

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
        (h[2]-h[3])
        / (h[2]-result.turbine_isentropic_h)
    )

    eta_p = (
        (result.pump_isentropic_h-h[0])
        / (h[1]-h[0])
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
            abs(eta_t-settings.turbine_eff) < 1e-7,
            eta_t*100,
            "%",
        ),
        (
            "Pump efficiency recovery",
            abs(eta_p-settings.pump_eff) < 1e-7,
            eta_p*100,
            "%",
        ),
        (
            "Efficiency below loose Carnot bound",
            result.efficiency < result.carnot_limit,
            result.carnot_limit*100,
            "%",
        ),
        (
            "Ideal efficiency not lower",
            ideal.efficiency+1e-8 >= result.efficiency,
            ideal.efficiency*100,
            "%",
        ),
    ]

    st.subheader("01 / Internal consistency")

    st.dataframe(
        pd.DataFrame([
            {
                "Check": name,
                "Status": (
                    "PASS" if passed else "REVIEW"
                ),
                "Value": value,
                "Unit": unit,
            }
            for name, passed, value, unit in tests
        ]).round(8),
        hide_index=True,
        use_container_width=True,
    )

    if all(passed for _, passed, _, _ in tests):
        st.success(
            "All internal consistency checks passed."
        )
    else:
        st.error(
            "One or more checks require review."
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
                "Property calculations agree with "
                "reference values within tolerance."
            )
        else:
            st.error(
                "A property reference comparison failed."
            )

    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))

    st.subheader("03 / Baseline reference")

    baseline = solve(Settings())

    a, b, c = st.columns(3)

    a.metric(
        "Net power",
        f"{baseline.net_power_mw:.3f} MW",
    )

    b.metric(
        "Efficiency",
        f"{baseline.efficiency:.3%}",
    )

    c.metric(
        "Energy residual",
        f"{baseline.energy_residual:.2e} kJ/kg",
    )

    st.warning(
        "Internal checks and IF97 property points "
        "do not replace independent textbook Rankine "
        "cycle worked-example validation."
    )

    st.latex(
        r"\eta_{th}="
        r"\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    with st.expander(
        "Model assumptions and limitations",
        expanded=True,
    ):
        st.write(
            "Steady-flow pure-water Rankine cycle; "
            "IF97 properties; saturated-liquid condenser "
            "outlet; superheated turbine inlet; adiabatic "
            "pump and turbine; no modeled boiler/condenser "
            "pressure loss; negligible kinetic and potential "
            "energy changes. The handwheel sets mass flow, "
            "not valve-throttling losses. Intermediate T–s "
            "curves are schematic guides."
        )

st.html("""
<div style="
    border-top:1px solid #344354;
    margin-top:35px;
    padding-top:15px;
    font-size:12px;
    color:#93a7b8
">
    RANKINELAB / AME 310 /
    FOUR-STATE STEAM POWER LABORATORY /
    IAPWS-IF97
</div>
""")
