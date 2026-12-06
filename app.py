"""RankineLab — Dark Laboratory Edition.
USC AME 310 | Interactive Steam Power Laboratory
Run with: streamlit run app.py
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
# 01 / PAGE SETUP
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power Laboratory",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BG = "#0a1018"
PANEL = "#151f2d"
TEXT = "#eff3f7"
MUTED = "#9cabbc"
COPPER = "#e5a070"
BLUE = "#769fc8"
GREEN = "#67bdab"
CYAN = "#87b8d0"

PAGES = (
    "Laboratory",
    "Build",
    "Missions",
    "Learn",
    "Compare",
    "Experiments",
    "Validation",
)

PARTS = (
    "Pump",
    "Boiler",
    "Turbine",
    "Condenser",
)

COLORS = {
    "Pump": BLUE,
    "Boiler": "#f2b47d",
    "Turbine": GREEN,
    "Condenser": CYAN,
}

STUDIES = {
    "Boiler pressure": (
        "boiler_kpa", 3000., 15000., "kPa"
    ),
    "Condenser pressure": (
        "condenser_kpa", 5., 50., "kPa"
    ),
    "Turbine inlet temperature": (
        "inlet_c", 360., 600., "°C"
    ),
    "Turbine efficiency": (
        "turbine_eff", .60, 1., "fraction"
    ),
    "Mass flow": (
        "flow_kg_s", 10., 100., "kg/s"
    ),
}

LESSONS = {
    "Pump": (
        "1 → 2",
        r"w_p=h_2-h_1",
        "Liquid water enters the pump at condenser "
        "pressure. The pump raises its pressure "
        "while consuming a relatively small amount "
        "of shaft work.",
    ),
    "Boiler": (
        "2 → 3",
        r"q_{in}=h_3-h_2",
        "The boiler adds heat at high pressure, "
        "producing superheated steam that enters "
        "the turbine.",
    ),
    "Turbine": (
        "3 → 4",
        r"w_t=h_3-h_4",
        "Steam expands through the turbine and "
        "produces shaft work. Turbine efficiency "
        "and exhaust moisture affect performance.",
    ),
    "Condenser": (
        "4 → 1",
        r"q_{out}=h_4-h_1",
        "The condenser rejects heat and returns "
        "the working fluid to saturated liquid, "
        "completing the cycle.",
    ),
}

# ============================================================
# 02 / COMPLETE DARK DESIGN SYSTEM
# ============================================================

# Use st.html for static HTML and CSS.
# Unlike Markdown, this correctly renders multiline HTML
# without displaying literal <h1>, <p>, or <div> tags.

st.html("""
<style>
.stApp {
    background:
        radial-gradient(
            ellipse at 85% -20%,
            #17293a,
            #0a1018 56%
        );
    color: #eff3f7;
}

[data-testid="stSidebar"] {
    display: none;
}

.block-container {
    max-width: 1300px;
    padding-top: 1.15rem;
    padding-bottom: 3rem;
}

header[data-testid="stHeader"] {
    background: transparent;
}

h1, h2, h3, h4 {
    color: #eff3f7;
    letter-spacing: -.035em;
}

h1 {
    font-size: clamp(31px, 3.2vw, 46px);
    font-weight: 750;
}

[data-testid="stMetric"] {
    background: #151e2b;
    border: 1px solid #2a3949;
    border-radius: 13px;
    padding: 16px 18px;
}

[data-testid="stMetricLabel"] p {
    color: #9cabbc;
    font-weight: 650;
    font-size: 12px;
}

[data-testid="stMetricValue"] {
    color: #f1f5f8;
    letter-spacing: -.04em;
}

.stButton button {
    background: #182534;
    border: 1px solid #354657;
    color: #f0f4f8;
    border-radius: 10px;
    font-weight: 650;
    min-height: 2.65rem;
}

.stButton button:hover {
    background: #253445;
    border-color: #e5a070;
    color: #fff;
}

.stButton button[kind="primary"] {
    background: #e5a070;
    color: #111a25;
    border-color: #e5a070;
}

.stButton button[kind="primary"]:hover {
    background: #f4b888;
    color: #111a25;
}

[data-testid="stExpander"] {
    background: #121d2a;
    border: 1px solid #293a4b;
    border-radius: 12px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #2a3949;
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
    padding: 8px 12px;
    border-radius: 9px;
    border: 1px solid #344455;
    background: #152131;
    color: #eff3f7;
}

.lab-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #2a3949;
    padding: 10px 0 18px;
    margin-bottom: 12px;
}

.lab-mark {
    font-weight: 800;
    font-size: 23px;
    letter-spacing: -.045em;
    color: #f1f5f8;
}

.lab-mark em {
    font-style: normal;
    color: #e5a070;
}

.lab-head-sub {
    color: #9cabbc;
    font-size: 12px;
}

.lab-intro {
    padding: 27px 0 24px;
}

.lab-intro h1 {
    margin: 7px 0 10px;
    font-weight: 780;
}

.lab-intro p {
    color: #a5b5c2;
    font-size: 15px;
    margin: 0;
}

.lab-eyebrow {
    font-size: 11px;
    letter-spacing: .16em;
    font-weight: 800;
    color: #e5a070;
}

.lab-card {
    border: 1px solid #2b3b4b;
    background: #151f2d;
    border-radius: 15px;
    padding: 22px;
}

.lab-card h3 {
    font-size: 19px;
    margin: 7px 0 13px;
}

.lab-note {
    font-size: 14px;
    color: #b3bfcb;
    line-height: 1.65;
}

.lab-section {
    font-weight: 750;
    color: #f1f5f8;
    font-size: 20px;
    letter-spacing: -.025em;
    margin: 22px 0 11px;
}

.lab-rail {
    color: #e5a070;
    text-align: center;
    font-size: 35px;
    padding: 20px 0;
}

.lab-hub {
    border-radius: 12px;
    border: 1px solid #2d3c4d;
    text-align: center;
    padding: 28px 10px;
    background: #172536;
}

.lab-mini {
    font-size: 11px;
    font-weight: 780;
    letter-spacing: .1em;
    color: #e5a070;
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
}
</style>
""")

# ============================================================
# 03 / SESSION STATE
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
    settings = Settings()

    load_controls(settings)

    st.session_state.settings = settings
    st.session_state.control_error = ""


# Apply handwheel updates BEFORE input widgets are created.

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

# ============================================================
# 04 / EDUCATIONAL POPUPS
# ============================================================

@st.dialog("Engineering insight", width="large")
def lesson(part):
    path, equation, description = LESSONS[part]

    st.caption(
        f"{part.upper()} · STATES {path}"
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
# 05 / PLOTTING SYSTEM
# ============================================================

def plot_style(fig, height=360):
    fig.update_layout(
        height=height,
        paper_bgcolor="#141e2c",
        plot_bgcolor="#141e2c",
        font=dict(
            color=TEXT,
            size=12,
        ),
        margin=dict(
            l=45,
            r=15,
            t=27,
            b=42,
        ),
        legend=dict(
            orientation="h",
            y=-.25,
        ),
        xaxis=dict(
            gridcolor="#2a3a4a",
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor="#2a3a4a",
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

    for index, label in [
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ]:
        fig.add_trace(
            go.Scatter(
                x=[p[index] for p in saturation],
                y=[p[2] for p in saturation],
                mode="lines",
                name=label,
                line=dict(
                    color="#64879d",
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

    return plot_style(fig, 385)


def power_plant_chart(result, focus=None):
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
                    color="#42617a",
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
                else "#253345"
            ),
            line=dict(
                color="#62798e",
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
                    "#142334"
                    if active
                    else TEXT
                ),
                size=15,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy - .32,
            text=[
                "1 → 2",
                "2 → 3",
                "3 → 4",
                "4 → 1",
            ][i],
            showarrow=False,
            font=dict(
                color=(
                    "#23364a"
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
            size=19,
        ),
    )

    fig.add_annotation(
        x=5,
        y=2.85,
        text=(
            f"{result.net_power_mw:.2f} MW"
            f" · {result.efficiency*100:.2f}%"
        ),
        showarrow=False,
        font=dict(
            color=COPPER,
            size=14,
        ),
    )

    fig.update_layout(
        height=380,
        plot_bgcolor="#141e2c",
        paper_bgcolor="#141e2c",
        showlegend=False,
        dragmode=False,
        margin=dict(
            l=5,
            r=5,
            t=5,
            b=5,
        ),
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
# 06 / DIRECTLY DRAGGABLE STEAM HANDWHEEL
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
    color: #eff3f7;
}

.frame {
    border: 1px solid #354657;
    border-radius: 15px;
    height: 355px;
    overflow: hidden;
    text-align: center;
    background:
        radial-gradient(
            circle at center,
            #25384b,
            #151f2d 75%
        );
}

.kicker {
    padding-top: 14px;
    color: #e5a070;
    font-weight: 800;
    letter-spacing: 1.7px;
    font-size: 10px;
}

.subtitle {
    margin-top: 5px;
    color: #a4b4c4;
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
    outline: 2px solid #e5a070;
}

.bottom {
    font-size: 13px;
    color: #9cabbc;
    display: flex;
    justify-content: space-around;
    align-items: center;
}

.bottom b {
    font-size: 21px;
    color: #eff3f7;
}

.hint {
    font-size: 11px;
    color: #9cabbc;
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
    Grab the copper wheel and rotate it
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
        fill="#111b29"
        stroke="#375064"
        stroke-width="2"
    />

    <circle
        cx="210"
        cy="122"
        r="94"
        fill="#1d2f42"
        stroke="#466073"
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
            <line x1="210" y1="58" x2="210" y2="186"/>
            <line x1="154" y1="90" x2="266" y2="154"/>
            <line x1="154" y1="154" x2="266" y2="90"/>
        </g>

        <circle
            cx="210"
            cy="122"
            r="25"
            fill="#324d62"
            stroke="#a4b6c5"
            stroke-width="4"
        />

        <circle
            cx="210"
            cy="122"
            r="9"
            fill="#d2dfe9"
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
        fill="#eff3f7"
        id="flow"
    >35.0</text>

    <text
        x="51"
        y="137"
        text-anchor="middle"
        font-size="11"
        fill="#9aabba"
    >kg/s</text>

    <text
        x="366"
        y="119"
        text-anchor="middle"
        font-size="22"
        font-weight="800"
        fill="#eff3f7"
        id="power"
    >--</text>

    <text
        x="366"
        y="137"
        text-anchor="middle"
        font-size="11"
        fill="#9aabba"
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

    status.textContent = "Applied to Rankine cycle";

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
    ) {
        return;
    }

    dragging = true;
    last = pointerAngle(ev);

    dial.setPointerCapture(ev.pointerId);

    dial.classList.add("dragging");

    status.textContent = "Turning... release to update";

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
    ) {
        change = 1;
    }

    if (
        ev.key === "ArrowLeft" ||
        ev.key === "ArrowDown"
    ) {
        change = -1;
    }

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

wheel_path = (
    Path(tempfile.gettempdir())
    / "rankinelab_darklab_wheel_v2"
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
    "rankinelab_darklab_handwheel",
    path=str(wheel_path),
)

# ============================================================
# 07 / TOP NAVIGATION
# ============================================================

st.html("""
<div class="lab-head">
    <div class="lab-mark">
        <em>◉</em> RankineLab
        <span style="color:#9cabbc;font-weight:500">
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

page = st.radio(
    "Navigate",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="nav",
)

# ============================================================
# 08 / OPERATING CONTROLS
# ============================================================

with st.expander(
    "OPERATING CONDITIONS / Adjust pressure, temperature, efficiency and flow",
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
    st.error("Model could not solve: " + str(exc))
    st.stop()

# ============================================================
# 09 / LABORATORY PAGE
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
            Turn the handwheel and watch the
            thermodynamic system respond.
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
            (
                f"x = {quality:.3f}"
                if quality is not None
                else "Vapor"
            ),
        ),
    ]

    for col, (label, value) in zip(
        st.columns(4),
        metric_values,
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
            "Grab and rotate with a mouse, trackpad "
            "or touchscreen. Release to recalculate."
        )

    with right:
        st.html("""
        <div class="lab-card">
            <span class="lab-mini">
                LIVE ENGINEERING RESPONSE
            </span>

            <h3>
                What happens when you turn the wheel?
            </h3>

            <p class="lab-note">
                The handwheel controls the
                <b>prescribed steam mass flow</b>.
                More steam passing through the turbine
                each second means more total shaft
                work and heat transfer.
            </p>

            <p class="lab-note">
                At unchanged thermodynamic state
                conditions, thermal efficiency stays
                constant as mass flow increases.
            </p>

            <p class="lab-note">
                This is a steady-state educational
                control, not a simulation of valve
                throttling or plant startup.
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
                "With fixed operating pressures, "
                "inlet temperature and efficiencies, "
                "specific net work stays constant. "
                "Net power therefore increases "
                "proportionally with mass flow."
            )

    st.subheader("Inside the power plant")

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
            "Dotted links are schematic process "
            "guides; state properties come from IF97."
        )

    st.subheader("Component lessons")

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

    st.subheader("State-property ledger")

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
        "Calculate flow for a target output"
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
# 10 / BUILD PAGE
# ============================================================

elif page == "Build":

    st.caption("MISSION 04 / CYCLE BUILDER")

    st.title("Build the power plant.")

    st.write(
        "Select a component from the equipment tray, "
        "then click its position in the connected "
        "four-device cycle."
    )

    st.subheader("Equipment tray")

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
            + "**. Click a slot in the diagram."
        )

    st.subheader("Assembly diagram")

    def slot(index):
        part = st.session_state.board[index]

        locations = [
            "LOWER LEFT",
            "UPPER LEFT",
            "UPPER RIGHT",
            "LOWER RIGHT",
        ]

        st.caption(
            f"SLOT {index+1:02d} · {locations[index]}"
        )

        if st.button(
            (
                part.upper()
                if part
                else "+ INSTALL COMPONENT"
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

            st.toast(
                "Choose a component first."
            )

    # Boiler -> Turbine
    top = st.columns([1, 1, 1])

    with top[0]:
        slot(1)

    with top[1]:
        st.html(
            '<div class="lab-rail">━━ →</div>'
        )

    with top[2]:
        slot(2)

    # Vertical flow and center hub
    middle = st.columns([1, 2, 1])

    with middle[0]:
        st.html(
            '<div class="lab-rail">↑</div>'
        )

    with middle[1]:
        count = sum(
            item is not None
            for item in st.session_state.board
        )

        st.html(
            f"""
            <div class="lab-hub">
                <span class="lab-mini">
                    CLOSED STEAM CYCLE
                </span>

                <h3>{count} / 4 installed</h3>

                <span class="lab-note">
                    Pressure · Heat · Work · Condensation
                </span>
            </div>
            """
        )

    with middle[2]:
        st.html(
            '<div class="lab-rail">↓</div>'
        )

    # Pump <- Condenser
    bottom = st.columns([1, 1, 1])

    with bottom[0]:
        slot(0)

    with bottom[1]:
        st.html(
            '<div class="lab-rail">← ━━</div>'
        )

    with bottom[2]:
        slot(3)

    st.caption(
        "To remove a placed part, click it while "
        "no equipment-tray item is selected."
    )

    verify, reset = st.columns([3, 1])

    if verify.button(
        "VERIFY CYCLE",
        type="primary",
        use_container_width=True,
    ):
        board = st.session_state.board

        if any(item is None for item in board):
            st.error(
                "Install all four components first."
            )

        elif board == list(PARTS):
            complete(
                4,
                "Cycle assembled correctly.",
                "Pump → Boiler → Turbine → Condenser. "
                "Each component changes the working "
                "fluid through pressure increase, "
                "heat addition, work production or "
                "heat rejection.",
            )

        else:
            correct = sum(
                a == b
                for a, b in zip(board, PARTS)
            )

            st.warning(
                f"{correct}/4 positions correct. "
                "Start from the condenser outlet: "
                "liquid enters the pump first."
            )

    if reset.button(
        "Reset assembly",
        use_container_width=True,
    ):
        st.session_state.board = [None] * 4
        st.session_state.chosen = None
        st.rerun()

# ============================================================
# 11 / MISSIONS PAGE
# ============================================================

elif page == "Missions":

    st.caption("ENGINEERING ACADEMY")

    st.title("Six missions. One power plant.")

    st.write(
        "Complete real operating challenges, "
        "diagnose faults and learn the physics "
        "behind your engineering decisions."
    )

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
        "Choose a mission",
        range(1, 7),
        format_func=lambda n: (
            f"{n:02d} · {mission_names[n-1]}"
        ),
    )

    quality = result.states[3].quality
    dry = quality is None or quality >= .85

    if mission == 4:
        st.info(
            "Open the **Build** tab to complete "
            "the cycle-assembly mission."
        )

    elif mission in (1, 2, 3):
        rules = {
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
                    "Steam flow ≤60 kg/s",
                    settings.flow_kg_s <= 60,
                ),
            ],
        }[mission]

        st.subheader("Engineering requirements")

        for label, passed in rules:
            st.write(
                ("✅ " if passed else "○ ") + label
            )

        if st.button(
            "EVALUATE MISSION",
            type="primary",
        ):
            if all(passed for _, passed in rules):
                insights = {
                    1: (
                        "Total power is proportional "
                        "to mass flow when specific "
                        "net work stays fixed."
                    ),
                    2: (
                        "Efficiency must be balanced "
                        "against turbine exhaust moisture."
                    ),
                    3: (
                        "A successful operating point "
                        "must meet several engineering "
                        "constraints simultaneously."
                    ),
                }

                complete(
                    mission,
                    "Mission passed.",
                    insights[mission],
                )

            else:
                st.error(
                    "The current operating settings "
                    "do not meet every requirement."
                )

    elif mission == 5:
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
                "Inlet temperature decreased",
            ),
        ]

        if st.button("Generate another fault"):
            st.session_state.fault = random.randrange(3)
            st.rerun()

        faulty, answer = cases[
            st.session_state.fault
        ]

        baseline = solve(Settings())
        damaged = solve(faulty)

        measurements = pd.DataFrame({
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
                baseline.net_power_mw,
            ],
            "Faulty plant": [
                faulty.condenser_kpa,
                faulty.inlet_c,
                faulty.turbine_eff * 100,
                damaged.net_power_mw,
            ],
        })

        st.dataframe(
            measurements.round(3),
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
            if guess == answer:
                complete(
                    5,
                    "Fault identified.",
                    "Compare measured inputs with "
                    "the healthy reference cycle "
                    "to identify the cause of "
                    "underperformance.",
                )
            else:
                st.error(
                    "Compare the input measurements "
                    "against the reference values."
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
            name, power, max_flow, eta = stages[step]

            st.subheader(
                f"Checkpoint {step+1}/3 · {name}"
            )

            if power is not None:
                st.write(
                    f"Generate at least {power} MW "
                    f"with flow ≤{max_flow} kg/s."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.net_power_mw >= power
                )

            else:
                st.write(
                    "Achieve at least 36% efficiency "
                    f"with flow ≤{max_flow} kg/s "
                    "and acceptable exhaust quality."
                )

                passed = (
                    settings.flow_kg_s <= max_flow
                    and result.efficiency >= eta
                    and dry
                )

            if st.button(
                "APPROVE CHECKPOINT",
                type="primary",
            ):
                if passed:
                    st.session_state.shift += 1

                    if st.session_state.shift == 3:
                        st.session_state.completed.add(6)

                    reward(
                        "Checkpoint passed.",
                        "Plant operators adjust "
                        "operating conditions to meet "
                        "changing production and "
                        "efficiency targets.",
                    )
                else:
                    st.error(
                        "Operating conditions do not "
                        "satisfy this checkpoint."
                    )

# ============================================================
# 12 / GUIDED TOUR
# ============================================================

elif page == "Learn":

    st.caption("GUIDED TOUR")
    st.title("Follow the water.")

    st.write(
        "Explore the thermodynamics of each "
        "machine, one component at a time."
    )

    index = st.session_state.tour
    part = PARTS[index]

    state_path, equation, description = LESSONS[part]

    st.progress(
        (index + 1) / 4,
        text=(
            f"STEP {index+1}/4 · {part.upper()}"
        ),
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

        st.info(
            "**What you learned:** " + description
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
# 13 / COMPARISON
# ============================================================

elif page == "Compare":

    st.caption("OPERATING STRATEGY STUDIO")
    st.title("Compare operating conditions.")

    st.write(
        "Save two operating points or select "
        "prepared scenarios to examine trade-offs."
    )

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
            12000, 5, 600, 50, .85, .85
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
            "Steam flow (kg/s)",
            sa.flow_kg_s,
            sb.flow_kg_s,
        ),
    ]

    comparison = pd.DataFrame([
        {
            "Metric": label,
            "A": first,
            "B": second,
            "Change (%)": (
                100 * (second-first) / first
                if first else None
            ),
        }
        for label, first, second in rows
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

    for i, values in enumerate(
        [
            [
                ra.efficiency * 100,
                rb.efficiency * 100,
            ],
            [
                ra.net_power_mw,
                rb.net_power_mw,
            ],
        ],
        1,
    ):
        fig.add_trace(
            go.Bar(
                x=["A", "B"],
                y=values,
                marker_color=[BLUE, COPPER],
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
        "Mass flow and specific work must "
        "be considered separately."
    )

# ============================================================
# 14 / FIVE INVESTIGATIONS
# ============================================================

elif page == "Experiments":

    st.caption("PARAMETRIC INVESTIGATIONS")

    st.title("Explore the thermodynamics.")

    st.write(
        "Change one parameter at a time. "
        "Discover performance trends and "
        "export numerical results."
    )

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

    field, low, high, unit = STUDIES[study_name]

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
                marker=dict(size=4),
            ),
            row=1,
            col=i,
        )

        fig.update_xaxes(
            title_text=f"{study_name} ({unit})",
            row=1,
            col=i,
        )

    fig.add_hline(
        y=.85,
        line_dash="dot",
        line_color="#d77875",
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
        "Check Status for invalid points. "
        "Single-phase vapor has no quality value."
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
            "Increasing boiler pressure may improve "
            "efficiency but can reduce turbine "
            "exhaust quality."
        ),
        "condenser_kpa": (
            "Higher condenser back pressure generally "
            "decreases turbine work and efficiency."
        ),
        "inlet_c": (
            "Additional superheat affects turbine "
            "work and exhaust dryness, subject "
            "to material limits."
        ),
        "turbine_eff": (
            "Turbine losses reduce useful shaft "
            "work and thermal efficiency."
        ),
        "flow_kg_s": (
            "At fixed state conditions, total "
            "power scales with mass flow while "
            "efficiency remains constant."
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
# 15 / VALIDATION
# ============================================================

else:

    st.caption("ENGINEERING VERIFICATION")
    st.title("Can we trust the results?")

    st.write(
        "Examine first-law conservation, "
        "isentropic-efficiency checks and "
        "published steam-property reference points."
    )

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
            "Ideal-equipment efficiency ≥ actual",
            ideal.efficiency + 1e-8
            >= result.efficiency,
            ideal.efficiency * 100,
            "%",
        ),
    ]

    st.subheader("01 / Internal consistency")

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
            "All internal checks pass "
            "for this operating point."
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
                "Steam-property calculations "
                "agree with the published reference "
                "points within tolerance."
            )
        else:
            st.error(
                "An IF97 property comparison failed."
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
        "Thermal efficiency",
        f"{baseline.efficiency:.3%}",
    )

    c.metric(
        "Energy residual",
        f"{baseline.energy_residual:.2e} kJ/kg",
    )

    st.warning(
        "Internal checks and IF97 property "
        "comparisons are not complete independent "
        "textbook Rankine-cycle validation. "
        "Include worked-example comparisons "
        "in the final report."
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
            "The simulator uses a steady-state, "
            "steady-flow pure-water Rankine cycle "
            "with IAPWS-IF97 properties. The "
            "condenser outlet is saturated liquid; "
            "the turbine inlet is superheated steam. "
            "Pump and turbine are adiabatic with "
            "specified isentropic efficiencies. "
            "Boiler/condenser pressure drops and "
            "kinetic/potential energy changes are "
            "neglected. The handwheel controls "
            "prescribed mass flow, not actual valve "
            "throttling. T–s process segments are "
            "schematic, and operating warnings are "
            "educational rather than certified limits."
        )

# ============================================================
# 16 / FOOTER
# ============================================================

st.html("""
<div style="
    border-top:1px solid #2b3b4b;
    margin-top:35px;
    padding-top:15px;
    font-size:12px;
    color:#94a7b8;
">
    RANKINELAB / AME 310 /
    FOUR-STATE STEAM POWER LABORATORY /
    IAPWS-IF97
</div>
""")
