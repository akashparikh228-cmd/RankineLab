"""RankineLab | Dark Laboratory Edition.
USC AME 310 — interactive Rankine steam power plant.
Run: streamlit run app.py

Requires existing rankine_model.py and requirements.txt.
"""

import io
import random
import tempfile
from dataclasses import asdict, replace
from pathlib import Path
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

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power Laboratory",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BG = "#0b1018"
PANEL = "#141c27"
PANEL2 = "#192433"
BORDER = "#2d3948"
TEXT = "#f2f4f7"
MUTED = "#91a0af"
COPPER = "#e8a06c"
CYAN = "#74bfd4"
GREEN = "#83bfa9"
BLUE = "#91aee1"

PAGES = [
    "Laboratory",
    "Build",
    "Missions",
    "Learn",
    "Compare",
    "Experiments",
    "Validation",
]

PARTS = [
    "Pump",
    "Boiler",
    "Turbine",
    "Condenser",
]

PART_COLORS = {
    "Pump": BLUE,
    "Boiler": COPPER,
    "Turbine": GREEN,
    "Condenser": CYAN,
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
        "1 → 2",
        r"w_p=h_2-h_1",
        "The pump raises liquid water from condenser pressure "
        "to boiler pressure. It consumes shaft work.",
    ),
    "Boiler": (
        "2 → 3",
        r"q_{in}=h_3-h_2",
        "The boiler adds heat at high pressure and produces "
        "superheated steam.",
    ),
    "Turbine": (
        "3 → 4",
        r"w_t=h_3-h_4",
        "Steam expands through the turbine, producing shaft "
        "work. Isentropic efficiency and moisture matter.",
    ),
    "Condenser": (
        "4 → 1",
        r"q_{out}=h_4-h_1",
        "The condenser rejects heat, returning the fluid "
        "to saturated liquid and completing the cycle.",
    ),
}

# ============================================================
# DARK VISUAL DESIGN
# ============================================================

st.markdown("""
<style>
:root {
    color-scheme: dark;
}

.stApp {
    background:
        radial-gradient(
            ellipse at 85% -10%,
            #172232 0%,
            #0b1018 47%
        );
    color: #f2f4f7;
}

[data-testid="stSidebar"] {
    display: none;
}

.block-container {
    max-width: 1320px;
    padding-top: 1.1rem;
    padding-bottom: 3rem;
}

header[data-testid="stHeader"] {
    background: transparent;
}

h1, h2, h3, h4 {
    color: #f2f4f7;
    letter-spacing: -.035em;
}

h1 {
    font-size: clamp(32px, 3.6vw, 49px);
    font-weight: 750;
}

p {
    line-height: 1.55;
}

[data-testid="stMetric"] {
    background: #141c27;
    border: 1px solid #2d3948;
    border-radius: 13px;
    padding: 16px 18px;
}

[data-testid="stMetricLabel"] p {
    color: #91a0af;
    font-size: 12px;
    font-weight: 650;
}

[data-testid="stMetricValue"] {
    color: #f2f4f7;
    letter-spacing: -.04em;
}

.stButton button {
    background: #182331;
    border: 1px solid #374657;
    color: #e9eef4;
    border-radius: 10px;
    font-weight: 650;
    min-height: 2.75rem;
    transition: all .18s ease;
}

.stButton button:hover {
    color: #ffffff;
    border-color: #e8a06c;
    background: #243345;
}

.stButton button[kind="primary"] {
    background: #e8a06c;
    border-color: #e8a06c;
    color: #131b25;
}

.stButton button[kind="primary"]:hover {
    background: #f6b98c;
    border-color: #f6b98c;
    color: #131b25;
}

[data-testid="stExpander"] {
    background: #141c27;
    border: 1px solid #2d3948;
    border-radius: 12px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #2d3948;
    border-radius: 12px;
    overflow: hidden;
}

div[data-testid="stRadio"] div[role="radiogroup"] {
    gap: 8px;
    flex-wrap: wrap;
}

div[data-testid="stRadio"] div[role="radiogroup"] label {
    background: #141c27;
    border: 1px solid #2d3948;
    border-radius: 9px;
    padding: 8px 12px;
    transition: all .18s;
}

div[data-testid="stRadio"] div[role="radiogroup"] label:hover {
    border-color: #e8a06c;
}

.lab-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #2d3948;
    padding: 12px 0 20px;
    margin-bottom: 15px;
}

.lab-logo {
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -.05em;
    color: #f2f4f7;
}

.lab-logo em {
    color: #e8a06c;
    font-style: normal;
}

.lab-sub {
    color: #8293a4;
    font-size: 12px;
    letter-spacing: .05em;
}

.lab-intro {
    padding: 32px 0 25px;
}

.lab-intro h1 {
    margin: 6px 0 10px;
}

.lab-intro p {
    color: #a1afbd;
    font-size: 15px;
    margin: 0;
}

.eyebrow {
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .17em;
    color: #e8a06c;
}

.section {
    font-size: 21px;
    font-weight: 750;
    letter-spacing: -.03em;
    color: #f2f4f7;
    margin: 26px 0 13px;
}

.card {
    border: 1px solid #2d3948;
    background: #141c27;
    border-radius: 15px;
    padding: 23px;
}

.card h3 {
    font-size: 19px;
    margin: 8px 0 12px;
}

.note {
    font-size: 14px;
    color: #a1afbd;
    line-height: 1.65;
}

.small {
    font-size: 12px;
    color: #8293a4;
}

.rail {
    text-align: center;
    color: #e8a06c;
    font-size: 36px;
    padding: 17px 0;
}

.hub {
    text-align: center;
    padding: 30px 12px;
    background: #141c27;
    border: 1px solid #2d3948;
    border-radius: 14px;
}

.hub h3 {
    margin: 9px 0;
}

.footer {
    border-top: 1px solid #2d3948;
    margin-top: 36px;
    padding-top: 18px;
    color: #7f8f9e;
    font-size: 12px;
    letter-spacing: .04em;
}

@media(max-width: 760px) {
    .block-container {
        padding-left: 12px;
        padding-right: 12px;
    }

    .lab-sub {
        display: none;
    }

    .lab-intro {
        padding-top: 19px;
    }

    .lab-logo {
        font-size: 19px;
    }
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# SESSION STATE
# ============================================================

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
    load_controls(Settings())
    st.session_state.settings = Settings()
    st.session_state.control_error = ""


# Apply wheel events before Streamlit creates its widgets.

if "pending_wheel_flow" in st.session_state:
    candidate = float(
        st.session_state.pop("pending_wheel_flow")
    )

    candidate = round(
        min(200., max(1., candidate)),
        1,
    )

    st.session_state.ctl_flow_kg_s = candidate

    st.session_state.settings = replace(
        st.session_state.settings,
        flow_kg_s=candidate,
    )

# ============================================================
# LEARNING POPUPS
# ============================================================

@st.dialog("Engineering insight", width="large")
def lesson(part):
    state_path, equation, description = LESSONS[part]

    st.caption(
        part.upper() + " / STATES " + state_path
    )

    st.title(part)
    st.write(description)
    st.latex(equation)

    st.info(
        "**What you learned:** " + description
    )

    if st.button(
        "Return to the lab",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


@st.dialog("Mission complete", width="large")
def reward(title, insight):
    st.success(title)
    st.markdown("### What you learned")
    st.write(insight)

    if st.button(
        "Continue",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


def complete(number, title, insight):
    st.session_state.completed.add(number)
    reward(title, insight)

# ============================================================
# PLOTS
# ============================================================

def plot_style(fig, height=360):
    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=TEXT, size=12),
        margin=dict(l=45, r=20, t=30, b=45),
        legend=dict(orientation="h", y=-.25),
        xaxis=dict(
            gridcolor="#2d3948",
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor="#2d3948",
            zeroline=False,
        ),
    )

    return fig


@st.cache_data(show_spinner=False)
def dome():
    return saturation_dome(110)


def ts_chart(settings, result):
    fig = go.Figure()

    data = dome()

    for j, label in (
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ):
        fig.add_trace(
            go.Scatter(
                x=[p[j] for p in data],
                y=[p[2] for p in data],
                mode="lines",
                name=label,
                line=dict(
                    color="#637e95",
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
                    color=PART_COLORS[part],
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
            mode="markers+text",
            text=["1", "2", "3", "4"],
            textposition="top right",
            name="Calculated states",
            marker=dict(
                size=10,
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
                    color="#486278",
                    width=12,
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
                size=24,
            ),
        )

    for i, (xx, yy) in enumerate(positions):
        part = PARTS[i]

        active = focus is None or focus == i

        fig.add_shape(
            type="rect",
            x0=xx - 1.34,
            x1=xx + 1.34,
            y0=yy - .65,
            y1=yy + .65,
            fillcolor=(
                PART_COLORS[part]
                if active
                else "#293442"
            ),
            line=dict(
                color="#7d93a3",
                width=1.5,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy + .12,
            text="<b>" + part.upper() + "</b>",
            showarrow=False,
            font=dict(
                color=(
                    "#14202c"
                    if active
                    else TEXT
                ),
                size=15,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy - .3,
            text=[
                "1 → 2",
                "2 → 3",
                "3 → 4",
                "4 → 1",
            ][i],
            showarrow=False,
            font=dict(
                color=(
                    "#273949"
                    if active
                    else MUTED
                ),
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
            size=20,
        ),
    )

    fig.add_annotation(
        x=5,
        y=2.85,
        text=(
            f"{result.net_power_mw:.2f} MW"
            f"  ·  {result.efficiency*100:.2f}%"
        ),
        showarrow=False,
        font=dict(
            color=COPPER,
            size=15,
        ),
    )

    fig.update_layout(
        height=385,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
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
# PHYSICALLY DRAGGABLE STEAM HANDWHEEL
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
    background: #141c27;
    color: #f2f4f7;
}

.frame {
    height: 355px;
    overflow: hidden;
    text-align: center;
    background:
        radial-gradient(
            circle at center,
            #25364a 0%,
            #141c27 75%
        );
    border: 1px solid #344456;
    border-radius: 15px;
}

.kicker {
    padding-top: 15px;
    color: #e8a06c;
    font-weight: 800;
    letter-spacing: 1.7px;
    font-size: 11px;
}

.subtitle {
    margin-top: 5px;
    color: #a1afbd;
    font-size: 12px;
}

svg {
    width: 100%;
    height: 250px;
    display: block;
    touch-action: none;
    cursor: grab;
    user-select: none;
    outline: none;
}

svg.dragging {
    cursor: grabbing;
}

svg:focus-visible {
    outline: 2px solid #e8a06c;
}

.bottom {
    font-size: 12px;
    color: #91a0af;
    display: flex;
    align-items: center;
    justify-content: space-around;
}

.bottom b {
    font-size: 21px;
    color: #f2f4f7;
}

.hint {
    font-size: 11px;
    color: #91a0af;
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
Grab the orange wheel and rotate it
</div>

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
            <stop stop-color="#ffe0b4"/>
            <stop offset=".5" stop-color="#e8a06c"/>
            <stop offset="1" stop-color="#bd7144"/>
        </linearGradient>
    </defs>

    <circle
        cx="210"
        cy="122"
        r="107"
        fill="#111b28"
        stroke="#3b5064"
        stroke-width="2"
    />

    <circle
        cx="210"
        cy="122"
        r="94"
        fill="#1b2b3b"
        stroke="#526578"
        stroke-width="2"
    />

    <g id="wheel">

        <circle
            cx="210"
            cy="122"
            r="72"
            fill="none"
            stroke="#844a2d"
            stroke-width="20"
        />

        <circle
            cx="210"
            cy="122"
            r="72"
            fill="none"
            stroke="url(#rim)"
            stroke-width="13"
        />

        <g
            stroke="#e5a274"
            stroke-width="15"
            stroke-linecap="round"
        >
            <line
                x1="210"
                y1="58"
                x2="210"
                y2="186"
            />

            <line
                x1="154"
                y1="90"
                x2="266"
                y2="154"
            />

            <line
                x1="154"
                y1="154"
                x2="266"
                y2="90"
            />
        </g>

        <circle
            cx="210"
            cy="122"
            r="25"
            fill="#30475c"
            stroke="#f5cfad"
            stroke-width="4"
        />

        <circle
            cx="210"
            cy="122"
            r="9"
            fill="#d1dbe4"
        />

        <rect
            x="200"
            y="33"
            width="20"
            height="26"
            rx="5"
            fill="#ffdbb8"
        />
    </g>

    <text
        x="51"
        y="119"
        text-anchor="middle"
        font-size="23"
        font-weight="800"
        fill="#f2f4f7"
        id="flow"
    >35.0</text>

    <text
        x="51"
        y="137"
        text-anchor="middle"
        font-size="11"
        fill="#91a0af"
    >kg/s</text>

    <text
        x="366"
        y="119"
        text-anchor="middle"
        font-size="22"
        font-weight="800"
        fill="#f2f4f7"
        id="power"
    >--</text>

    <text
        x="366"
        y="137"
        text-anchor="middle"
        font-size="11"
        fill="#91a0af"
    >net MW</text>

</svg>

<div class="bottom">
    <span>MIN 1 kg/s</span>
    <b id="percent">17%</b>
    <span>MAX 200 kg/s</span>
</div>

<div class="hint" id="status">
Turn and release to apply · Arrow keys supported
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
        {
            isStreamlitMessage: true,
            type,
            ...more
        },
        "*"
    );
}

function render() {
    wheel.setAttribute(
        "transform",
        `rotate(${(flow - 1) / perDegree} 210 122)`
    );

    textFlow.textContent = flow.toFixed(1);

    textPower.textContent = (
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

function pointerAngle(ev) {
    const p = dial.createSVGPoint();

    p.x = ev.clientX;
    p.y = ev.clientY;

    const ctm = dial.getScreenCTM();

    if (!ctm) return 0;

    const q = p.matrixTransform(ctm.inverse());

    return Math.atan2(
        q.y - 122,
        q.x - 210
    ) * 180 / Math.PI;
}

function commit() {
    if (!dragging) return;

    dragging = false;

    dial.classList.remove("dragging");

    flow = Math.round(flow * 2) / 2;

    render();

    status.textContent =
        "Applied to the Rankine cycle";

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

dial.addEventListener("pointerdown", ev => {
    if (
        ev.pointerType === "mouse" &&
        ev.button !== 0
    ) return;

    dragging = true;

    last = pointerAngle(ev);

    dial.setPointerCapture(ev.pointerId);

    dial.classList.add("dragging");

    status.textContent =
        "Turning... release to update";

    ev.preventDefault();
});

dial.addEventListener("pointermove", ev => {
    if (!dragging) return;

    const current = pointerAngle(ev);

    let delta = current - last;

    if (delta > 180) delta -= 360;
    if (delta < -180) delta += 360;

    last = current;

    flow = clamp(
        flow + delta * perDegree
    );

    render();
});

dial.addEventListener("pointerup", commit);
dial.addEventListener("pointercancel", commit);
dial.addEventListener("lostpointercapture", commit);

dial.addEventListener("keydown", ev => {
    let change = 0;

    if (
        ev.key === "ArrowRight" ||
        ev.key === "ArrowUp"
    ) change = 1;

    if (
        ev.key === "ArrowLeft" ||
        ev.key === "ArrowDown"
    ) change = -1;

    if (!change) return;

    ev.preventDefault();

    flow = clamp(flow + change);

    render();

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

# Register the interactive component.

wheel_path = (
    Path(tempfile.gettempdir())
    / "rankinelab_dark_wheel_v1"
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
    "rankinelab_dark_handwheel",
    path=str(wheel_path),
)

# ============================================================
# HEADER AND TOP NAVIGATION
# ============================================================

st.markdown("""
<div class="lab-head">
    <div class="lab-logo">
        <em>◉</em> RankineLab
        <span style="color:#8293a4;font-weight:400">
            / Steam Power
        </span>
    </div>

    <div class="lab-sub">
        USC · AME 310 &nbsp; | &nbsp;
        INTERACTIVE ENGINEERING LABORATORY
    </div>
</div>
""", unsafe_allow_html=True)

page = st.radio(
    "Navigate",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="nav",
)

# ============================================================
# OPERATING INPUTS
# ============================================================

with st.expander(
    "OPERATING CONDITIONS / Adjust pressure, temperature, efficiencies and flow",
    expanded=False,
):
    a, b, c = st.columns(3)

    with a:
        st.number_input(
            "Boiler pressure · kPa",
            3000.,
            15000.,
            step=100.,
            key="ctl_boiler_kpa",
            on_change=apply_controls,
        )

        st.number_input(
            "Condenser pressure · kPa",
            5.,
            50.,
            step=.5,
            key="ctl_condenser_kpa",
            on_change=apply_controls,
        )

    with b:
        st.number_input(
            "Turbine inlet · °C",
            360.,
            600.,
            step=5.,
            key="ctl_inlet_c",
            on_change=apply_controls,
        )

        st.slider(
            "Turbine efficiency",
            .60,
            1.,
            step=.01,
            key="ctl_turbine_eff",
            on_change=apply_controls,
        )

    with c:
        st.slider(
            "Pump efficiency",
            .60,
            1.,
            step=.01,
            key="ctl_pump_eff",
            on_change=apply_controls,
        )

        st.number_input(
            "Steam flow · kg/s",
            1.,
            200.,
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
            "Previous valid operating point retained: "
            + st.session_state.control_error
        )

settings = st.session_state.settings

try:
    result = solve(settings)

except (ValueError, RuntimeError) as exc:
    st.error(
        "Model could not solve: " + str(exc)
    )
    st.stop()

# ============================================================
# PAGE 1: LABORATORY
# ============================================================

if page == "Laboratory":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">
            EXPERIMENT 01 / STEAM POWER
        </span>

        <h1>
            Turn steam into power.
        </h1>

        <p>
            Operate a four-state power plant.
            Turn the handwheel and watch the
            thermodynamic system respond.
        </p>
    </div>
    """, unsafe_allow_html=True)

    quality = result.states[3].quality

    kpis = [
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
            "TURBINE EXIT",
            (
                f"x = {quality:.3f}"
                if quality is not None
                else "Vapor"
            ),
        ),
    ]

    for col, (label, value) in zip(
        st.columns(4),
        kpis,
    ):
        col.metric(label, value)

    for note in result.warnings:
        st.warning(note)

    st.markdown(
        '<div class="section">The experiment</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns(
        [1.03, 1],
        gap="large",
    )

    with left:
        wheel_event = wheel_component(
            flow=settings.flow_kg_s,
            specific_work=result.net_work,
            key="rankinelab_drag_wheel",
            default=None,
        )

        if (
            isinstance(wheel_event, dict)
            and wheel_event.get("event_id")
            != st.session_state.wheel_seen
        ):
            st.session_state.wheel_seen = (
                wheel_event.get("event_id")
            )

            try:
                candidate = round(
                    max(
                        1.,
                        min(
                            200.,
                            float(wheel_event["flow"]),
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
            "Grab and rotate using a mouse, trackpad or "
            "touchscreen. Release to update the model."
        )

    with right:

        st.markdown("""
        <div class="card">
            <span class="eyebrow">
                LIVE ENGINEERING RESPONSE
            </span>

            <h3>
                What happens when you turn the wheel?
            </h3>

            <p class="note">
                The handwheel controls the
                <b>prescribed steam mass flow</b>.
                Increasing flow means more steam
                passes through the turbine every second.
            </p>

            <p class="note">
                That increases total power output and
                heat-transfer rates. With the cycle
                state conditions unchanged, thermal
                efficiency stays constant.
            </p>

            <p class="small">
                This is an educational steady-state
                control. It does not simulate actual
                throttling losses or startup dynamics.
            </p>
        </div>
        """, unsafe_allow_html=True)

        a, b = st.columns(2)

        a.metric(
            "Turbine output",
            f"{result.turbine_power_mw:.2f} MW",
        )

        b.metric(
            "Boiler heat input",
            f"{result.heat_in_mw:.2f} MW",
        )

        with st.expander(
            "What did I learn?"
        ):
            st.latex(
                r"\dot W_{net}="
                r"\dot m[(h_3-h_4)-(h_2-h_1)]"
            )

            st.write(
                "At fixed pressure, inlet temperature "
                "and machine efficiencies, specific "
                "net work stays constant. Therefore "
                "total net power is proportional "
                "to mass flow."
            )

    st.markdown(
        '<div class="section">Inside the power plant</div>',
        unsafe_allow_html=True,
    )

    a, b = st.columns(2, gap="large")

    with a:
        st.plotly_chart(
            plant_chart(result),
            use_container_width=True,
        )

        st.caption(
            "Pump → Boiler → Turbine → "
            "Condenser → Pump"
        )

    with b:
        st.plotly_chart(
            ts_chart(settings, result),
            use_container_width=True,
        )

        st.caption(
            "Dotted process segments are schematic "
            "guides; the four state points are "
            "calculated using IF97."
        )

    st.markdown(
        '<div class="section">Component lessons</div>',
        unsafe_allow_html=True,
    )

    for col, part in zip(
        st.columns(4),
        PARTS,
    ):
        if col.button(
            part + " ↗",
            key="lesson_" + part,
            use_container_width=True,
        ):
            lesson(part)

    st.markdown(
        '<div class="section">State-property ledger</div>',
        unsafe_allow_html=True,
    )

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
        "Calculate flow required for a target output"
    ):
        target = st.number_input(
            "Desired net power · MW",
            1.,
            250.,
            45.,
            step=1.,
        )

        st.metric(
            "Required flow",
            f"{required_flow(target, settings):.2f} kg/s",
        )

# ============================================================
# PAGE 2: BUILD THE CYCLE
# ============================================================

elif page == "Build":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">
            MISSION 04 / CYCLE BUILDER
        </span>

        <h1>Build the power plant.</h1>

        <p>
            Select a component, then install it
            into the four-device power plant.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section">Equipment tray</div>',
        unsafe_allow_html=True,
    )

    for col, part in zip(
        st.columns(4),
        PARTS,
    ):
        installed = (
            part in st.session_state.board
        )

        if col.button(
            ("✓ " if installed else "+ ") + part,
            key="tray_" + part,
            disabled=installed,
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
            + "**. Click a machine slot below."
        )

    st.markdown(
        '<div class="section">Assembly diagram</div>',
        unsafe_allow_html=True,
    )

    def slot(index):
        placed = st.session_state.board[index]

        locations = [
            "LOWER LEFT",
            "UPPER LEFT",
            "UPPER RIGHT",
            "LOWER RIGHT",
        ]

        st.caption(
            f"SLOT {index+1:02d} · "
            + locations[index]
        )

        if st.button(
            (
                placed.upper()
                if placed
                else "+ INSTALL COMPONENT"
            ),
            key="build_" + str(index),
            type=(
                "primary"
                if placed
                else "secondary"
            ),
            use_container_width=True,
        ):
            selected = st.session_state.chosen

            if selected:
                st.session_state.board = [
                    None if p == selected else p
                    for p in st.session_state.board
                ]

                st.session_state.board[index] = selected
                st.session_state.chosen = None

                st.rerun()

            if placed:
                st.session_state.board[index] = None
                st.rerun()

            st.toast(
                "Select a component from the tray."
            )

    # Upper row

    top = st.columns([1, 1, 1])

    with top[0]:
        slot(1)

    with top[1]:
        st.markdown(
            '<div class="rail">━━ →</div>',
            unsafe_allow_html=True,
        )

    with top[2]:
        slot(2)

    # Middle

    mid = st.columns([1, 2, 1])

    with mid[0]:
        st.markdown(
            '<div class="rail">↑</div>',
            unsafe_allow_html=True,
        )

    with mid[1]:
        count = sum(
            p is not None
            for p in st.session_state.board
        )

        st.markdown(
            f"""
            <div class="hub">
                <span class="eyebrow">
                    CLOSED STEAM CYCLE
                </span>

                <h3>
                    {count} / 4 installed
                </h3>

                <span class="small">
                    Pressure · Heat · Work · Condensation
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with mid[2]:
        st.markdown(
            '<div class="rail">↓</div>',
            unsafe_allow_html=True,
        )

    # Bottom row

    bottom = st.columns([1, 1, 1])

    with bottom[0]:
        slot(0)

    with bottom[1]:
        st.markdown(
            '<div class="rail">← ━━</div>',
            unsafe_allow_html=True,
        )

    with bottom[2]:
        slot(3)

    st.caption(
        "Click a placed part with no tray selection "
        "to remove it."
    )

    verify, reset = st.columns([3, 1])

    if verify.button(
        "VERIFY CYCLE",
        type="primary",
        use_container_width=True,
    ):
        board = st.session_state.board

        if any(p is None for p in board):
            st.error(
                "Install all four components first."
            )

        elif board == PARTS:
            complete(
                4,
                "Cycle assembled correctly.",
                "The pump raises liquid pressure, "
                "the boiler adds heat, the turbine "
                "produces useful work, and the "
                "condenser rejects heat.",
            )

        else:
            count_correct = sum(
                a == b
                for a, b in zip(
                    board,
                    PARTS,
                )
            )

            st.warning(
                f"{count_correct}/4 positions correct. "
                "Start from the condenser outlet: "
                "the liquid enters the pump."
            )

    if reset.button(
        "Reset assembly",
        use_container_width=True,
    ):
        st.session_state.board = [None] * 4
        st.session_state.chosen = None
        st.rerun()

# ============================================================
# PAGE 3: SIX MISSIONS
# ============================================================

elif page == "Missions":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">
            ENGINEERING ACADEMY
        </span>

        <h1>Six missions. One power plant.</h1>

        <p>
            Meet numerical operating targets,
            diagnose faults and learn thermodynamics.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.progress(
        len(st.session_state.completed) / 6,
        text=(
            f"{len(st.session_state.completed)} "
            "of 6 missions complete"
        ),
    )

    mission_names = [
        "Power dispatch",
        "Efficiency challenge",
        "Balanced optimization",
        "Build the cycle",
        "Fault detective",
        "Operator shift",
    ]

    mission = st.selectbox(
        "Select a mission",
        range(1, 7),
        format_func=lambda n: (
            f"{n:02d} · {mission_names[n-1]}"
        ),
    )

    quality = result.states[3].quality

    dry = (
        quality is None or quality >= .85
    )

    if mission == 4:
        st.info(
            "Open the **Build** tab to complete "
            "this mission."
        )

    elif mission in (1, 2, 3):

        requirements = {
            1: [
                (
                    "Net power ≥45 MW",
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
                    "Turbine quality ≥0.85 or superheated",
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
                    "Acceptable exhaust moisture",
                    dry,
                ),
                (
                    "Steam flow ≤60 kg/s",
                    settings.flow_kg_s <= 60,
                ),
            ],
        }[mission]

        st.markdown(
            '<div class="section">Engineering targets</div>',
            unsafe_allow_html=True,
        )

        for label, passed in requirements:
            st.write(
                ("✅ " if passed else "○ ") + label
            )

        if st.button(
            "EVALUATE MISSION",
            type="primary",
        ):
            if all(
                passed
                for _, passed in requirements
            ):
                insights = {
                    1: (
                        "Mass flow determines total power "
                        "for fixed thermodynamic states."
                    ),
                    2: (
                        "Thermal efficiency improvements "
                        "must be balanced against "
                        "exhaust moisture."
                    ),
                    3: (
                        "Power plant optimization requires "
                        "meeting several constraints "
                        "simultaneously."
                    ),
                }

                complete(
                    mission,
                    "Mission passed.",
                    insights[mission],
                )

            else:
                st.error(
                    "The current settings do not meet "
                    "all requirements. Adjust the "
                    "operating conditions above."
                )

    elif mission == 5:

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
                "Inlet temperature decreased",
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

        reference = solve(Settings())
        damaged = solve(faulty)

        st.dataframe(
            pd.DataFrame({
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
                    reference.net_power_mw,
                ],

                "Faulty plant": [
                    faulty.condenser_kpa,
                    faulty.inlet_c,
                    100 * faulty.turbine_eff,
                    damaged.net_power_mw,
                ],
            }).round(3),

            hide_index=True,
            use_container_width=True,
        )

        guess = st.radio(
            "Identify the fault",
            [case[1] for case in cases],
        )

        if st.button(
            "SUBMIT DIAGNOSIS",
            type="primary",
        ):
            if guess == correct_answer:
                complete(
                    5,
                    "Fault identified.",
                    "Comparing measured inputs with "
                    "reference conditions helps "
                    "identify the cause of "
                    "underperformance.",
                )

            else:
                st.error(
                    "Compare the measured parameters "
                    "against the reference conditions."
                )

    else:

        stages = [
            ("Morning", 40, 45, None),
            ("Peak", 55, 60, None),
            ("Efficiency shift", None, 70, .36),
        ]

        step = st.session_state.shift

        if step >= 3:
            st.success(
                "All three operator checkpoints completed."
            )

            if st.button("Restart shift"):
                st.session_state.shift = 0
                st.rerun()

        else:
            name, target_power, max_flow, min_eff = (
                stages[step]
            )

            st.subheader(
                f"Checkpoint {step+1}/3 · {name}"
            )

            if target_power is not None:
                st.write(
                    f"Generate at least {target_power} MW "
                    f"with flow ≤{max_flow} kg/s."
                )
                ok = (
                    settings.flow_kg_s <= max_flow
                    and result.net_power_mw >= target_power
                )

            else:
                st.write(
                    f"Achieve at least {min_eff:.0%} "
                    f"thermal efficiency, flow ≤{max_flow} "
                    "kg/s, and acceptable exhaust quality."
                )

                ok = (
                    settings.flow_kg_s <= max_flow
                    and result.efficiency >= min_eff
                    and dry
                )

            if st.button(
                "APPROVE CHECKPOINT",
                type="primary",
            ):
                if ok:
                    st.session_state.shift += 1

                    if st.session_state.shift == 3:
                        st.session_state.completed.add(6)

                    reward(
                        "Checkpoint passed.",
                        "Power plant operators must "
                        "respond to changing power "
                        "and efficiency constraints.",
                    )

                else:
                    st.error(
                        "Operating conditions do not "
                        "satisfy the checkpoint."
                    )

# ============================================================
# PAGE 4: GUIDED LEARNING
# ============================================================

elif page == "Learn":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">GUIDED TOUR</span>

        <h1>Follow the water.</h1>

        <p>
            Explore the thermodynamics of each
            machine, one stage at a time.
        </p>
    </div>
    """, unsafe_allow_html=True)

    index = st.session_state.tour
    part = PARTS[index]

    state_path, equation, description = (
        LESSONS[part]
    )

    st.progress(
        (index + 1) / 4,
        text=(
            f"STEP {index+1}/4 · "
            + part.upper()
        ),
    )

    a, b = st.columns(2)

    with a:
        st.plotly_chart(
            plant_chart(result, focus=index),
            use_container_width=True,
        )

    with b:
        st.subheader(
            part + " · States " + state_path
        )

        st.write(description)
        st.latex(equation)

        st.info(
            "**What you learned:** "
            + description
        )

        if st.button(
            "Open learning pop-up"
        ):
            lesson(part)

    previous, next_step = st.columns(2)

    if previous.button(
        "← Previous",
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
# PAGE 5: COMPARE
# ============================================================

elif page == "Compare":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">DESIGN STUDIO</span>

        <h1>Compare operating strategies.</h1>

        <p>
            Compare two sets of conditions to
            understand power and efficiency trade-offs.
        </p>
    </div>
    """, unsafe_allow_html=True)

    a, b = st.columns(2)

    if a.button(
        "Save current as Case A",
        use_container_width=True,
    ):
        st.session_state.case_a = settings
        st.rerun()

    if b.button(
        "Save current as Case B",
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
            "Thermal efficiency (%)",
            ra.efficiency * 100,
            rb.efficiency * 100,
        ),
        (
            "Net power (MW)",
            ra.net_power_mw,
            rb.net_power_mw,
        ),
        (
            "Specific net work (kJ/kg)",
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
            "Case A": first,
            "Case B": second,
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

    chart_values = [
        [
            ra.efficiency * 100,
            rb.efficiency * 100,
        ],
        [
            ra.net_power_mw,
            rb.net_power_mw,
        ],
    ]

    for i, values in enumerate(
        chart_values,
        1,
    ):
        fig.add_trace(
            go.Bar(
                x=["A", "B"],
                y=values,
                marker_color=[
                    CYAN,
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
        "Higher total MW does not necessarily mean "
        "better thermal efficiency. Compare specific "
        "work and mass flow separately."
    )

# ============================================================
# PAGE 6: FIVE INVESTIGATIONS
# ============================================================

elif page == "Experiments":

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">
            PARAMETRIC INVESTIGATIONS
        </span>

        <h1>Explore the thermodynamics.</h1>

        <p>
            Vary one parameter at a time.
            Discover trends and export the data.
        </p>
    </div>
    """, unsafe_allow_html=True)

    reference_choice = st.radio(
        "Reference",
        [
            "Baseline",
            "Current plant",
        ],
        horizontal=True,
    )

    base = (
        Settings()
        if reference_choice == "Baseline"
        else settings
    )

    study_name = st.selectbox(
        "Investigation",
        list(STUDIES),
    )

    field, low, high, unit = (
        STUDIES[study_name]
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
        ("net_power_mw", CYAN),
        ("exit_quality", GREEN),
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
                marker=dict(
                    size=4,
                ),
            ),
            row=1,
            col=i,
        )

        fig.update_xaxes(
            title_text=(
                study_name + " (" + unit + ")"
            ),
            row=1,
            col=i,
        )

    fig.add_hline(
        y=.85,
        line_dash="dot",
        line_color="#e27e78",
        row=1,
        col=3,
    )

    st.plotly_chart(
        plot_style(fig, 395),
        use_container_width=True,
    )

    valid = (
        df["status"] == "OK"
    ).sum()

    st.caption(
        f"{valid}/25 operating points solved. "
        "Check the Status column for invalid "
        "conditions. Single-phase exhaust has "
        "no vapor quality."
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
            "Increasing boiler pressure can improve "
            "thermal efficiency but may reduce "
            "turbine exhaust quality."
        ),
        "condenser_kpa": (
            "Higher condenser back pressure generally "
            "decreases turbine output and efficiency."
        ),
        "inlet_c": (
            "Higher turbine inlet temperature affects "
            "specific work, efficiency and exhaust dryness."
        ),
        "turbine_eff": (
            "Increased turbine losses reduce useful "
            "shaft work and thermal efficiency."
        ),
        "flow_kg_s": (
            "At fixed thermodynamic states, total power "
            "scales with mass flow while thermal "
            "efficiency remains unchanged."
        ),
    }

    st.info(
        "**What you learned:** "
        + interpretations[field]
    )

    package = io.BytesIO()

    with ZipFile(
        package,
        "w",
        ZIP_DEFLATED,
    ) as archive:
        for _, (
            variable,
            sweep_low,
            sweep_high,
            _,
        ) in STUDIES.items():

            study_data = pd.DataFrame(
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
                study_data.to_csv(index=False),
            )

    st.download_button(
        "Export all five investigations",
        package.getvalue(),
        "rankinelab_investigations.zip",
        "application/zip",
    )

# ============================================================
# PAGE 7: VALIDATION
# ============================================================

else:

    st.markdown("""
    <div class="lab-intro">
        <span class="eyebrow">
            ENGINEERING VERIFICATION
        </span>

        <h1>Can we trust the results?</h1>

        <p>
            Verify energy conservation, equipment
            efficiencies and steam properties.
        </p>
    </div>
    """, unsafe_allow_html=True)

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
        /
        (h[2] - result.turbine_isentropic_h)
    )

    eta_p = (
        (result.pump_isentropic_h - h[0])
        /
        (h[1] - h[0])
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
            "Efficiency below Carnot bound",
            result.efficiency < result.carnot_limit,
            result.carnot_limit * 100,
            "%",
        ),
        (
            "Ideal equipment efficiency ≥ actual",
            ideal.efficiency + 1e-8 >= result.efficiency,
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
                "PASS"
                if passed
                else "REVIEW"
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

    if all(row[1] for row in tests):
        st.success(
            "All internal checks pass for "
            "this operating point."
        )
    else:
        st.error(
            "One or more checks need review."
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
                "the published reference values "
                "within tolerance."
            )
        else:
            st.error(
                "An IF97 property comparison failed."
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
        "Internal closure and published IF97 property "
        "comparisons are not complete independent "
        "textbook Rankine-cycle validation. Include "
        "worked-example comparisons in the report."
    )

    st.latex(
        r"\eta_{th}="
        r"\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    st.latex(
        r"\dot W_{net}="
        r"\dot m[(h_3-h_4)-(h_2-h_1)]"
    )

    with st.expander(
        "Model assumptions and limitations",
        expanded=True,
    ):
        st.write(
            "The simulator models a steady-state, "
            "steady-flow Rankine cycle with pure water, "
            "IAPWS-IF97 properties, a saturated-liquid "
            "condenser outlet, a superheated turbine inlet, "
            "adiabatic pump and turbine, no boiler or "
            "condenser pressure drops, specified "
            "isentropic efficiencies, and negligible "
            "kinetic and potential energy changes. "
            "The wheel changes prescribed mass flow "
            "rather than valve throttling. T–s "
            "intermediate lines are schematic. "
            "Operating warnings are educational, "
            "not manufacturer-certified limits."
        )

# ============================================================
# FOOTER
# ============================================================

st.markdown("""
<div class="footer">
    RANKINELAB / AME 310 /
    FOUR-STATE STEAM POWER LABORATORY /
    IAPWS-IF97
</div>
""", unsafe_allow_html=True)
