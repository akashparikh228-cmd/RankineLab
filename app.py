"""RankineLab — Interactive Steam Power Laboratory.

AME 310 — Engineering Thermodynamics

Features:
- Four-state Rankine cycle using IAPWS-IF97 properties
- Animated steam power plant
- Interactive mass-flow handwheel
- Temperature–entropy diagram
- Ten sequential engineering missions
- Cycle assembly and fault diagnosis
- Guided lessons
- Operating scenario comparisons
- Five parametric investigations
- Numerical validation

The saturation dome is closed at the critical point for display.
Thermodynamic calculations remain in rankine_model.py.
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
from plotly.subplots import make_subplots

import streamlit as st
import streamlit.components.v1 as components

from rankine_model import (
    prop,
    Settings,
    solve,
    state_rows,
    sweep,
    saturation_dome,
    required_flow,
    if97_reference_checks,
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power",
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

PARTS = (
    "Pump",
    "Boiler",
    "Turbine",
    "Condenser",
)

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
    "Boiler Pressure": (
        "boiler_kpa",
        3000.,
        15000.,
        "kPa",
    ),
    "Condenser Pressure": (
        "condenser_kpa",
        5.,
        50.,
        "kPa",
    ),
    "Turbine Inlet Temperature": (
        "inlet_c",
        360.,
        600.,
        "°C",
    ),
    "Turbine Efficiency": (
        "turbine_eff",
        .60,
        1.,
        "fraction",
    ),
    "Steam Mass Flow": (
        "flow_kg_s",
        10.,
        100.,
        "kg/s",
    ),
}

COLUMN_NAMES = {
    "input": "Input Value",
    "efficiency_pct": "Thermal Efficiency (%)",
    "net_power_mw": "Net Power (MW)",
    "net_work_kj_kg": "Specific Net Work (kJ/kg)",
    "exit_quality": "Turbine Exhaust Quality",
    "heat_in_mw": "Boiler Heat Input (MW)",
    "energy_residual": "Energy Balance Residual (kJ/kg)",
    "status": "Calculation Status",
}


# ============================================================
# TEN-STAGE MISSION ACADEMY
# ============================================================

MISSIONS = (
    "Power Dispatch",
    "Efficiency Challenge",
    "Balanced Optimization",
    "Build the Cycle",
    "Fault Detective",
    "Operator Shift",
    "Condenser Rescue",
    "Superheat Safeguard",
    "Turbine Rehabilitation",
    "Chief Engineer Certification",
)

MISSION_DESCRIPTIONS = (
    "Deliver the required electrical power without "
    "exceeding the steam-flow limit.",

    "Improve thermal efficiency while protecting "
    "the turbine from excessive moisture.",

    "Meet power, efficiency, flow and exhaust-quality "
    "limits simultaneously.",

    "Install all four components in the correct "
    "closed-loop positions.",

    "Diagnose a malfunction by comparing plant readings "
    "with a healthy reference.",

    "Complete three changing operator-demand "
    "checkpoints in sequence.",

    "Reduce condenser back pressure while maintaining "
    "reliable net output and exhaust quality.",

    "Use superheat strategically without exceeding "
    "the 500°C training-temperature ceiling.",

    "Restore turbine efficiency and produce useful "
    "power without excessive wet steam.",

    "Commission a high-efficiency, high-output plant "
    "meeting every final safety constraint.",
)

LESSONS = {
    "Pump": (
        "1 → 2",
        r"w_p=h_2-h_1",
        "Liquid is pressurized by the pump, "
        "which consumes shaft work.",
    ),
    "Boiler": (
        "2 → 3",
        r"q_{in}=h_3-h_2",
        "Heat is added at high pressure to "
        "generate superheated steam.",
    ),
    "Turbine": (
        "3 → 4",
        r"w_t=h_3-h_4",
        "Steam expands and produces useful shaft work. "
        "Exhaust moisture matters.",
    ),
    "Condenser": (
        "4 → 1",
        r"q_{out}=h_4-h_1",
        "Heat is rejected to return the working "
        "fluid to saturated liquid.",
    ),
}


# ============================================================
# GLOBAL VISUAL DESIGN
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
    color: #eff4f8;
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

div[data-testid="stRadio"] div[role="radiogroup"] {
    gap: 7px;
    flex-wrap: wrap;
}

div[data-testid="stRadio"] div[role="radiogroup"] label {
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

.mission-stage {
    background: #151f2d;
    border: 1px solid #34475a;
    border-radius: 13px;
    padding: 15px;
    min-height: 115px;
}

.mission-stage.current {
    background: #292322;
    border-color: #e8a06c;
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

.control-heading {
    display: flex;
    justify-content: space-between;
    border-bottom: 1px solid #344657;
    padding-bottom: 11px;
    margin: 20px 0 14px;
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
# SESSION STATE AND OPERATING CONDITIONS
# ============================================================

if "settings" not in st.session_state:
    st.session_state.settings = Settings()

DEFAULT_SESSION_STATE = {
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
    "plot_measure": "Thermal Efficiency (%)",
    "wheel_seen": None,
    "control_error": "",
    "pending_nav": None,
}

for key, value in DEFAULT_SESSION_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


def load_controls(settings):
    """Copy operating settings into Streamlit widgets."""

    for key, value in asdict(settings).items():
        st.session_state["ctl_" + key] = float(value)


if "ctl_boiler_kpa" not in st.session_state:
    load_controls(st.session_state.settings)


def apply_controls():
    """Validate new widget inputs using the thermodynamic solver."""

    try:
        trial = Settings(**{
            key: st.session_state["ctl_" + key]
            for key in Settings.__dataclass_fields__
        })

        solve(trial)

        st.session_state.settings = trial
        st.session_state.control_error = ""

    except (ValueError, RuntimeError) as exc:
        st.session_state.control_error = str(exc)


def reset_controls():
    """Restore baseline operating conditions."""

    load_controls(Settings())
    st.session_state.settings = Settings()
    st.session_state.control_error = ""


# ============================================================
# REPLAY THE TEN MISSIONS
# ============================================================

def replay_academy():
    """Reset all mission progress and restore baseline settings."""

    st.session_state.completed = set()
    st.session_state.mission_stage = 1
    st.session_state.mission_insight = ""

    st.session_state.shift = 0
    st.session_state.fault = 0

    st.session_state.board = [None] * 4
    st.session_state.chosen = None

    st.session_state.pending_nav = None
    st.session_state.nav = "Missions"

    st.session_state.wheel_seen = None
    st.session_state.pop("pending_wheel_flow", None)

    reset_controls()


if "pending_wheel_flow" in st.session_state:
    value = round(
        max(
            1.,
            min(
                200.,
                float(
                    st.session_state.pop("pending_wheel_flow")
                )
            )
        ),
        1,
    )

    st.session_state["ctl_flow_kg_s"] = value

    st.session_state.settings = replace(
        st.session_state.settings,
        flow_kg_s=value,
    )


@st.dialog("Engineering insight", width="large")
def lesson(part):
    """Display an interactive component lesson."""

    path, equation, description = LESSONS[part]

    st.caption(
        f"{part.upper()} · STATES {path}"
    )

    st.header(part)
    st.write(description)
    st.latex(equation)

    st.info(
        "**What you learned:** " + description
    )

    if st.button(
        "Continue",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


def complete(n, insight):
    """Mark one mission complete and refresh the interface."""

    st.session_state.completed.add(n)
    st.session_state.mission_insight = insight

    if n == 4:
        st.session_state.pending_nav = "Missions"

    st.rerun()


# ============================================================
# PLOTLY GRAPH STYLING
# ============================================================

def chart_style(fig, height=375):
    """Apply the RankineLab dark visualization theme."""

    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(
            color=TEXT,
            size=12,
        ),
        margin=dict(
            l=45,
            r=20,
            t=30,
            b=45,
        ),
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


# ============================================================
# FIXED SATURATION DOME
# ============================================================

@st.cache_data(show_spinner=False)
def dome():
    """
    Generate the complete saturation dome for the T-s plot.

    The original saturation_dome() function stops at 370°C,
    below water's critical temperature of approximately
    373.946°C. This creates an artificial gap between the
    saturated-liquid and saturated-vapor curves.

    This function preserves the original IF97 saturation
    data, adds extra IF97 property calculations near the
    critical region, and terminates both branches at the
    same critical-point coordinate.

    This changes visualization data only. It does not
    modify the thermodynamic cycle solver.
    """

    points = list(
        saturation_dome(110)
    )

    # Add more saturation-property samples close to
    # the critical temperature to improve the curve.

    near_critical_temperatures_c = (
        370.5,
        371.0,
        371.5,
        372.0,
        372.5,
        373.0,
        373.3,
        373.5,
        373.7,
        373.8,
        373.9,
        373.94,
    )

    for temperature_c in near_critical_temperatures_c:

        temperature_k = temperature_c + 273.15

        try:
            entropy_liquid = (
                prop(
                    "S",
                    "T",
                    temperature_k,
                    "Q",
                    0,
                ) / 1000
            )

            entropy_vapor = (
                prop(
                    "S",
                    "T",
                    temperature_k,
                    "Q",
                    1,
                ) / 1000
            )

            if (
                math.isfinite(entropy_liquid)
                and math.isfinite(entropy_vapor)
            ):
                points.append(
                    (
                        entropy_liquid,
                        entropy_vapor,
                        temperature_c,
                    )
                )

        except (ValueError, RuntimeError):
            # Property calls extremely close to the
            # critical point may be numerically
            # sensitive. Skip those samples.
            continue

    # Both branches terminate at water's critical point.
    #
    # T_critical = 373.946°C
    # s_critical ≈ 4.412 kJ/(kg·K)
    #
    # This rounded endpoint is for visualization only.

    points.append(
        (
            4.412,
            4.412,
            373.946,
        )
    )

    # Ensure both branches are plotted in increasing
    # temperature order, ending at the shared point.

    points.sort(
        key=lambda item: item[2]
    )

    return points


# ============================================================
# PROPERTY-BASED T-S CYCLE PATHS
# ============================================================

@st.cache_data(
    show_spinner=False,
    max_entries=128,
)
def physical_ts_paths(settings):
    """
    Calculate intermediate T-s visualization points.

    Boiler and condenser:
        Constant-pressure enthalpy interpolation
        with IF97 property lookups.

    Pump and turbine:
        Smooth intermediate pressure and entropy
        coordinates evaluated using IF97.

    Paths are quasi-equilibrium visualizations
    between calculated states, not transient CFD.
    """

    result = solve(settings)

    paths = {}

    for i, component in enumerate(PARTS):

        state_a = result.states[i]
        state_b = result.states[(i + 1) % 4]

        points = []

        for j in range(49):

            fraction = j / 48

            if j == 0:
                points.append(
                    (
                        state_a.entropy_kj_kgk,
                        state_a.temperature_c,
                    )
                )
                continue

            if j == 48:
                points.append(
                    (
                        state_b.entropy_kj_kgk,
                        state_b.temperature_c,
                    )
                )
                continue

            try:

                if component in ("Boiler", "Condenser"):

                    pressure_pa = (
                        state_a.pressure_kpa * 1000
                    )

                    enthalpy_j_kg = (
                        state_a.enthalpy_kj_kg
                        + fraction * (
                            state_b.enthalpy_kj_kg
                            - state_a.enthalpy_kj_kg
                        )
                    ) * 1000

                    entropy = (
                        prop(
                            "S",
                            "P",
                            pressure_pa,
                            "H",
                            enthalpy_j_kg,
                        ) / 1000
                    )

                    temperature = (
                        prop(
                            "T",
                            "P",
                            pressure_pa,
                            "H",
                            enthalpy_j_kg,
                        ) - 273.15
                    )

                else:

                    pressure_pa = (
                        1000
                        * math.exp(
                            (1 - fraction)
                            * math.log(
                                state_a.pressure_kpa
                            )
                            + fraction
                            * math.log(
                                state_b.pressure_kpa
                            )
                        )
                    )

                    entropy = (
                        state_a.entropy_kj_kgk
                        + fraction * (
                            state_b.entropy_kj_kgk
                            - state_a.entropy_kj_kgk
                        )
                    )

                    temperature = (
                        prop(
                            "T",
                            "P",
                            pressure_pa,
                            "S",
                            entropy * 1000,
                        ) - 273.15
                    )

                if (
                    math.isfinite(entropy)
                    and math.isfinite(temperature)
                ):
                    points.append(
                        (
                            entropy,
                            temperature,
                        )
                    )

            except (ValueError, RuntimeError):
                continue

        paths[component] = points

    return paths


# ============================================================
# TEMPERATURE–ENTROPY DIAGRAM
# ============================================================

def ts_chart(settings, result):
    """
    Plot the saturation dome, component process paths,
    and four calculated Rankine-cycle states.
    """

    fig = go.Figure()

    saturation = dome()

    # The two saturation curves now share the exact
    # same final point, closing the critical-point gap.

    for index, label in (
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ):

        fig.add_trace(
            go.Scatter(
                x=[
                    point[index]
                    for point in saturation
                ],
                y=[
                    point[2]
                    for point in saturation
                ],
                mode="lines",
                name=label,
                line=dict(
                    color="#829eaf",
                    width=2,
                ),
                hovertemplate=(
                    "s=%{x:.3f} kJ/kg·K"
                    "<br>T=%{y:.1f} °C"
                    "<extra>" + label + "</extra>"
                ),
            )
        )

    # Add IF97-evaluated process paths.

    paths = physical_ts_paths(settings)

    for component, path in paths.items():

        fig.add_trace(
            go.Scatter(
                x=[
                    point[0]
                    for point in path
                ],
                y=[
                    point[1]
                    for point in path
                ],
                mode="lines",
                name=component,
                line=dict(
                    color=COLORS[component],
                    width=4,
                ),
                hovertemplate=(
                    "s=%{x:.3f}"
                    "<br>T=%{y:.1f} °C"
                    "<extra>" + component + "</extra>"
                ),
            )
        )

    # Plot calculated cycle states.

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
            text=[
                "State 1",
                "State 2",
                "State 3",
                "State 4",
            ],
            mode="markers+text",
            textposition="top right",
            name="Calculated state points",
            marker=dict(
                size=12,
                color=COPPER,
                line=dict(
                    color="white",
                    width=1,
                ),
            ),
            hovertemplate=(
                "%{text}<br>"
                "s=%{x:.4f} kJ/kg·K"
                "<br>T=%{y:.2f} °C"
                "<extra></extra>"
            ),
        )
    )

    fig.update_xaxes(
        title="Specific entropy (kJ/kg·K)"
    )

    fig.update_yaxes(
        title="Temperature (°C)"
    )

    return chart_style(
        fig,
        height=440,
    )


# ============================================================
# ANIMATED POWER-PLANT VISUALIZATION
# ============================================================

def animated_plant(result, focus=None):
    """
    Display the four Rankine components with animated
    machinery indicators and steam-flow connections.

    All displayed pressures, temperatures and energy
    rates originate from the current solved cycle.
    """

    states = result.states

    stages = [
        (
            "BOILER",
            states[1],
            states[2],
            "HEAT INPUT",
            f"{result.heat_in_mw:.1f} MW",
            "hot",
        ),
        (
            "TURBINE",
            states[2],
            states[3],
            "SHAFT POWER",
            f"{result.turbine_power_mw:.1f} MW",
            "work",
        ),
        (
            "PUMP",
            states[0],
            states[1],
            "POWER USED",
            f"{result.pump_power_mw:.2f} MW",
            "pump",
        ),
        (
            "CONDENSER",
            states[3],
            states[0],
            "HEAT REJECTED",
            f"{result.heat_out_mw:.1f} MW",
            "cold",
        ),
    ]

    cards = []

    symbols = {
        "BOILER": '<span class="device-symbol">♨</span>',
        "TURBINE": '<span class="device-symbol rotor">✺</span>',
        "PUMP": '<span class="device-symbol rotor">⚙</span>',
        "CONDENSER": '<span class="device-symbol">❄</span>',
    }

    for name, state_a, state_b, tag, value, category in stages:

        selected = (
            " selected"
            if (
                focus is None
                or name.title() == PARTS[focus]
            )
            else " muted"
        )

        icon = symbols[name]

        cards.append(
            f"""
            <div class="unit {category}{selected}">

                <div class="unit-title">
                    {icon} {name}
                </div>

                <div class="unit-val">
                    {value}
                </div>

                <div class="unit-caption">
                    {tag}
                </div>

                <div class="unit-state">
                    {state_a.pressure_kpa:,.0f}
                    →
                    {state_b.pressure_kpa:,.0f} kPa

                    <br>

                    {state_a.temperature_c:.1f}
                    →
                    {state_b.temperature_c:.1f} °C
                </div>

            </div>
            """
        )

    content = "".join(cards)

    st.html(
        f"""
        <div class="plant-scene">

        <style>

        .plant-scene {{
            background:
                radial-gradient(
                    circle at 50% 38%,
                    #1d3449,
                    #0e1926 80%
                );
            border: 1px solid #36526a;
            border-radius: 18px;
            padding: 16px 18px 23px;
            overflow: hidden;
        }}

        .plant-scene .plant-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            color: #91a9bb;
            font-size: 12px;
            letter-spacing: .08em;
            margin: 0 0 10px;
        }}

        .plant-scene .plant-top b {{
            color: #e8a06c;
        }}

        .plant-scene .plant-loop {{
            position: relative;
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 42px 72px;
            max-width: 740px;
            margin: 0 auto;
            padding: 8px 30px;
        }}

        .plant-scene .plant-loop:before {{
            content: "";
            position: absolute;
            z-index: 0;
            inset: 58px 135px;
            border: 13px solid #45687e;
            border-radius: 15px;
            box-shadow: inset 0 0 18px #0d1b28;
        }}

        .plant-scene .plant-loop:after {{
            content: "";
            position: absolute;
            z-index: 0;
            inset: 63px 140px;
            border: 4px dashed #e8a06c;
            border-radius: 11px;
            animation: plantflow 5s linear infinite;
        }}

        .plant-scene .unit {{
            position: relative;
            z-index: 1;
            min-height: 153px;
            border: 1px solid #52738a;
            border-radius: 13px;
            background: #172b40;
            padding: 14px 18px;
            text-align: center;
            box-shadow: 0 9px 24px #0005;
        }}

        .plant-scene .unit.hot {{
            border-color: #e8a06c;
        }}

        .plant-scene .unit.work {{
            border-color: #7bd7bb;
        }}

        .plant-scene .unit.muted {{
            opacity: .40;
        }}

        .plant-scene .unit-title {{
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 9px;
            font-size: 15px;
            font-weight: 850;
            letter-spacing: .12em;
            color: #fff;
        }}

        .plant-scene .device-symbol {{
            font-size: 22px;
            color: #e8a06c;
            display: inline-block;
            line-height: 1;
        }}

        .plant-scene .rotor {{
            animation: labrotor 5s linear infinite;
        }}

        @keyframes labrotor {{
            to {{
                transform: rotate(360deg);
            }}
        }}

        .plant-scene .unit-val {{
            font-size: 24px;
            font-weight: 850;
            color: #f0b78a;
            margin-top: 5px;
        }}

        .plant-scene .unit-caption {{
            font-size: 10px;
            font-weight: 700;
            color: #a3bdce;
            letter-spacing: .10em;
        }}

        .plant-scene .unit-state {{
            font-size: 12px;
            line-height: 1.65;
            color: #c8dbe5;
            margin-top: 10px;
        }}

        .plant-scene .net {{
            text-align: center;
            font-size: 12px;
            color: #b8ccda;
            margin-top: 12px;
        }}

        .plant-scene .net strong {{
            color: #80dbbe;
            font-size: 20px;
        }}

        @keyframes plantflow {{
            to {{
                border-style: dashed;
                filter: drop-shadow(0 0 7px #e8a06c);
                opacity: .65;
            }}

            50% {{
                opacity: 1;
            }}
        }}

        @media(max-width:600px) {{
            .plant-scene .plant-loop {{
                gap: 18px;
                padding: 8px 0;
            }}

            .plant-scene .plant-loop:before,
            .plant-scene .plant-loop:after {{
                inset: 50px 40px;
            }}

            .plant-scene .unit {{
                padding: 12px 5px;
                min-height: 150px;
            }}

            .plant-scene .unit-val {{
                font-size: 18px;
            }}
        }}

        </style>

        <div class="plant-top">
            <span>LIVE STEAM-CYCLE FLOW</span>
            <b>IF97 STEAM PROPERTIES</b>
        </div>

        <div class="plant-loop">
            {content}
        </div>

        <div class="net">
            NET CYCLE OUTPUT
            <strong>{result.net_power_mw:.2f} MW</strong>
            · THERMAL EFFICIENCY
            <strong>{100 * result.efficiency:.2f}%</strong>
        </div>

        </div>
        """
    )


# ============================================================
# STATIC PLANT SCHEMATIC FOR SUPPORTING VIEWS
# ============================================================

def plant_chart(result, focus=None):
    """Draw a four-component Rankine-cycle schematic."""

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
                x=[
                    a[0],
                    b[0],
                ],
                y=[
                    a[1],
                    b[1],
                ],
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
            text=[
                "▲",
                "▶",
                "▼",
                "◀",
            ][i],
            showarrow=False,
            font=dict(
                color=COPPER,
                size=23,
            ),
        )

    for i, (px, py) in enumerate(positions):

        part = PARTS[i]

        active = (
            focus is None
            or focus == i
        )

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
                color="#718a9d",
                width=1,
            ),
        )

        foreground = (
            "#183244"
            if active
            else TEXT
        )

        fig.add_annotation(
            x=px,
            y=py + .10,
            text=f"<b>{part.upper()}</b>",
            showarrow=False,
            font=dict(
                color=foreground,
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
                color=foreground,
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
            f"{result.efficiency * 100:.2f}%"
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
        margin=dict(
            l=5,
            r=5,
            t=5,
            b=5,
        ),
        dragmode=False,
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
# USER OPERATING CONTROLS
# ============================================================

def operating_controls():
    """Draw six adjustable plant operating parameters."""

    a, b, c = st.columns(
        3,
        gap="large",
    )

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

        st.number_input(
            "Steam flow · kg/s",
            1.,
            200.,
            step=.5,
            key="ctl_flow_kg_s",
            on_change=apply_controls,
        )

        st.slider(
            "Pump efficiency",
            .60,
            1.,
            step=.01,
            key="ctl_pump_eff",
            on_change=apply_controls,
        )

    reset_col, note_col = st.columns(
        [1, 3]
    )

    reset_col.button(
        "↺ Reset to baseline",
        on_click=reset_controls,
        use_container_width=True,
    )

    note_col.caption(
        "All settings recalculate the same "
        "IF97 thermodynamic model."
    )

    if st.session_state.control_error:

        st.error(
            "Previous valid settings retained: "
            + st.session_state.control_error
        )


# ============================================================
# DRAGGABLE STEAM-FLOW HANDWHEEL
# ============================================================

WHEEL_HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
* {
    box-sizing: border-box;
}
body {
    margin: 0;
    font-family: system-ui, Arial;
    background: #151f2d;
    color: #edf4f9;
}
.frame {
    height: 355px;
    border: 1px solid #344657;
    border-radius: 15px;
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
    font-size: 11px;
    color: #91a5b7;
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

        <circle
            cx="210"
            cy="122"
            r="107"
            fill="#101a27"
            stroke="#3e586d"
            stroke-width="2"
        />

        <circle
            cx="210"
            cy="122"
            r="94"
            fill="#1d2e41"
            stroke="#466275"
            stroke-width="2"
        />

        <g id="wheel">

            <circle
                cx="210"
                cy="122"
                r="72"
                fill="none"
                stroke="#d67d45"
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
                stroke="#e9a06a"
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
                fill="#364b60"
                stroke="#b4c6d0"
                stroke-width="4"
            />

            <circle
                cx="210"
                cy="122"
                r="9"
                fill="#dce8ef"
            />

            <rect
                x="200"
                y="33"
                width="20"
                height="26"
                rx="5"
                fill="#f8c99f"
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
            fill="#9cabbc"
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

const dial = document.getElementById('dial');
const wheel = document.getElementById('wheel');

const output = document.getElementById('flow');
const power = document.getElementById('power');
const percent = document.getElementById('percent');
const status = document.getElementById('status');

let flow = 35;
let specific = 1000;
let dragging = false;
let last = 0;

const clamp = value => (
    Math.min(200, Math.max(1, value))
);

const perDegree = 199 / 1080;

function emit(type, more = {}) {

    window.parent.postMessage(
        {
            isStreamlitMessage: true,
            type,
            ...more
        },
        '*'
    );
}

function render() {

    wheel.setAttribute(
        'transform',
        `rotate(${(flow - 1) / perDegree} 210 122)`
    );

    output.textContent = flow.toFixed(1);

    power.textContent = (
        flow * specific / 1000
    ).toFixed(1);

    percent.textContent = (
        Math.round(100 * (flow - 1) / 199) + '%'
    );

    dial.setAttribute(
        'aria-valuenow',
        flow.toFixed(1)
    );
}

function angle(event) {

    const p = dial.createSVGPoint();

    p.x = event.clientX;
    p.y = event.clientY;

    const matrix = dial.getScreenCTM();

    if (!matrix) return 0;

    const q = p.matrixTransform(
        matrix.inverse()
    );

    return Math.atan2(
        q.y - 122,
        q.x - 210
    ) * 180 / Math.PI;
}

function submit() {

    emit(
        'streamlit:setComponentValue',
        {
            value: {
                flow,
                event_id: (
                    Date.now() + Math.random()
                )
            },
            dataType: 'json'
        }
    );
}

function finish() {

    if (!dragging) return;

    dragging = false;

    dial.classList.remove(
        'dragging'
    );

    flow = Math.round(flow * 2) / 2;

    render();

    status.textContent = (
        'Applied to Rankine cycle'
    );

    submit();
}

dial.addEventListener(
    'pointerdown',
    event => {

        if (
            event.pointerType === 'mouse'
            && event.button !== 0
        ) return;

        dragging = true;

        last = angle(event);

        dial.setPointerCapture(
            event.pointerId
        );

        dial.classList.add(
            'dragging'
        );

        status.textContent = (
            'Turning… release to update'
        );

        event.preventDefault();
    }
);

dial.addEventListener(
    'pointermove',
    event => {

        if (!dragging) return;

        let now = angle(event);
        let delta = now - last;

        if (delta > 180) delta -= 360;
        if (delta < -180) delta += 360;

        last = now;

        flow = clamp(
            flow + delta * perDegree
        );

        render();
    }
);

dial.addEventListener(
    'pointerup',
    finish
);

dial.addEventListener(
    'pointercancel',
    finish
);

dial.addEventListener(
    'lostpointercapture',
    finish
);

dial.addEventListener(
    'keydown',
    event => {

        let direction = 0;

        if (
            ['ArrowRight', 'ArrowUp'].includes(
                event.key
            )
        ) direction = 1;

        if (
            ['ArrowLeft', 'ArrowDown'].includes(
                event.key
            )
        ) direction = -1;

        if (!direction) return;

        event.preventDefault();

        flow = clamp(
            flow + direction
        );

        render();
        submit();
    }
);

window.addEventListener(
    'message',
    event => {

        if (
            event.data?.type
            !== 'streamlit:render'
        ) return;

        const args = event.data.args || {};

        specific = (
            Number(args.specific_work) || 0
        );

        if (!dragging) {

            const value = Number(args.flow);

            if (Number.isFinite(value)) {
                flow = clamp(value);
            }

            render();
        }

        emit(
            'streamlit:setFrameHeight',
            {
                height: 357
            }
        );
    }
);

emit(
    'streamlit:componentReady',
    {
        apiVersion: 1
    }
);

emit(
    'streamlit:setFrameHeight',
    {
        height: 357
    }
);

</script>

</body>
</html>'''


# ============================================================
# INITIALIZE HANDWHEEL COMPONENT
# ============================================================

wheel_path = (
    Path(tempfile.gettempdir())
    / "rankinelab_replay_wheel_v1"
)

wheel_path.mkdir(
    parents=True,
    exist_ok=True,
)

wheel_file = (
    wheel_path / "index.html"
)

if (
    not wheel_file.exists()
    or wheel_file.read_text(
        encoding="utf-8"
    ) != WHEEL_HTML
):

    wheel_file.write_text(
        WHEEL_HTML,
        encoding="utf-8",
    )

wheel_component = (
    components.declare_component(
        "rankinelab_replay_wheel",
        path=str(wheel_path),
    )
)


# ============================================================
# TOP NAVIGATION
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
        USC · AME 310 &nbsp; | &nbsp;
        INTERACTIVE ENGINEERING LAB
    </div>

</div>
""")

if st.session_state.pending_nav is not None:

    st.session_state.nav = (
        st.session_state.pending_nav
    )

    st.session_state.pending_nav = None

page = st.radio(
    "Navigate",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="nav",
)

if page != "Missions":

    with st.expander(
        "⚙ OPERATING CONDITIONS / Adjust the plant",
        expanded=False,
    ):

        operating_controls()

settings = st.session_state.settings

try:
    result = solve(settings)

except (ValueError, RuntimeError) as exc:

    st.error(
        "Unable to solve operating point: "
        + str(exc)
    )

    st.stop()


# ============================================================
# LABORATORY PAGE
# ============================================================

if page == "Laboratory":

    st.html("""
    <div class="lab-intro">

        <span class="lab-eyebrow">
            EXPERIMENT 01 / STEAM POWER
        </span>

        <h1>Turn steam into power.</h1>

        <p>
            Operate a four-state steam plant
            and turn the interactive control wheel.
        </p>

    </div>
    """)

    exhaust_quality = (
        result.states[3].quality
    )

    metrics = [
        (
            "NET POWER",
            f"{result.net_power_mw:.2f} MW",
        ),
        (
            "THERMAL EFFICIENCY",
            f"{result.efficiency * 100:.2f}%",
        ),
        (
            "STEAM FLOW",
            f"{settings.flow_kg_s:.1f} kg/s",
        ),
        (
            "EXHAUST QUALITY",
            (
                f"x = {exhaust_quality:.3f}"
                if exhaust_quality is not None
                else "Superheated"
            ),
        ),
    ]

    for column, (name, value) in zip(
        st.columns(4),
        metrics,
    ):

        column.metric(
            name,
            value,
        )

    for warning in result.warnings:
        st.warning(warning)

    st.subheader(
        "The experiment"
    )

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

                value = round(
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
                    value - settings.flow_kg_s
                ) > .01:

                    st.session_state.pending_wheel_flow = (
                        value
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
            "Grab and rotate the wheel, "
            "then release to update the plant."
        )

    with right:

        st.html("""
        <div class="lab-card">

            <span class="lab-mini">
                LIVE ENGINEERING RESPONSE
            </span>

            <h3>
                Turn the wheel. Change the power.
            </h3>

            <p class="lab-note">
                The wheel changes prescribed
                steam mass flow. At fixed states,
                more steam means more total work
                and heat transfer, while thermal
                efficiency stays constant.
            </p>

            <p class="lab-note">
                This is a steady-flow teaching
                control, not a physical
                throttling-valve simulation.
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

        with st.expander(
            "What did I learn?"
        ):

            st.latex(
                r"\dot W_{net}=\dot m[(h_3-h_4)-(h_2-h_1)]"
            )

            st.write(
                "At fixed state properties, "
                "net power is proportional "
                "to steam mass flow."
            )

    st.subheader(
        "Inside the power plant"
    )

    a, b = st.columns(
        2,
        gap="large",
    )

    with a:
        animated_plant(result)

    with b:

        st.plotly_chart(
            ts_chart(
                settings,
                result,
            ),
            use_container_width=True,
        )

    st.caption(
        "T–s curves use IF97 property lookups "
        "at intermediate points. Machinery paths "
        "are quasi-equilibrium visualization guides, "
        "not transient flow-field predictions."
    )

    st.subheader(
        "Component lessons"
    )

    for column, part in zip(
        st.columns(4),
        PARTS,
    ):

        if column.button(
            part + " ↗",
            key="lesson_" + part,
            use_container_width=True,
        ):

            lesson(part)

    st.subheader(
        "Thermodynamic state properties"
    )

    state_table = pd.DataFrame(
        state_rows(result)
    ).rename(
        columns={
            "State": "State Number",
            "P (kPa)": "Pressure (kPa)",
            "T (°C)": "Temperature (°C)",
            "h (kJ/kg)": (
                "Specific Enthalpy (kJ/kg)"
            ),
            "s (kJ/kg·K)": (
                "Specific Entropy (kJ/kg·K)"
            ),
            "Quality": "Vapor Quality",
            "Phase": "Thermodynamic Phase",
        }
    )

    st.dataframe(
        state_table.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Export state table CSV",
        state_table.to_csv(
            index=False
        ),
        "rankinelab_state_properties.csv",
        "text/csv",
    )

    with st.expander(
        "Calculate flow for target power"
    ):

        target = st.number_input(
            "Desired net power (MW)",
            1.,
            250.,
            45.,
            step=1.,
        )

        st.metric(
            "Required steam flow",
            (
                f"{required_flow(target, settings):.2f}"
                " kg/s"
            ),
        )


# ============================================================
# BUILD PAGE
# ============================================================

elif page == "Build":

    st.caption(
        "MISSION 04 / CYCLE BUILDER"
    )

    st.title(
        "Build the power plant."
    )

    st.write(
        "Select an equipment part, then click "
        "the corresponding installation bay."
    )

    for column, part in zip(
        st.columns(4),
        PARTS,
    ):

        used = (
            part in st.session_state.board
        )

        if column.button(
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
            + "**. Click an installation bay."
        )

    def installation_slot(i):
        """Display an interactive cycle-assembly slot."""

        part = st.session_state.board[i]

        location = (
            "LOWER LEFT",
            "UPPER LEFT",
            "UPPER RIGHT",
            "LOWER RIGHT",
        )[i]

        st.caption(
            f"SLOT {i + 1:02d} · {location}"
        )

        if st.button(
            (
                part.upper()
                if part
                else "+ INSTALL"
            ),
            key="build_" + str(i),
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
                    None if p == selected else p
                    for p in st.session_state.board
                ]

                st.session_state.board[i] = selected
                st.session_state.chosen = None

                st.rerun()

            if part:

                st.session_state.board[i] = None

                st.rerun()

            st.toast(
                "Choose a part from the tray first."
            )

    top = st.columns(
        [1, 1, 1]
    )

    with top[0]:
        installation_slot(1)

    with top[1]:

        st.html(
            '<div class="lab-rail">━━ →</div>'
        )

    with top[2]:
        installation_slot(2)

    middle = st.columns(
        [1, 2, 1]
    )

    with middle[0]:

        st.html(
            '<div class="lab-rail">↑</div>'
        )

    with middle[1]:

        count = sum(
            part is not None
            for part in st.session_state.board
        )

        st.html(
            f'<div class="lab-hub">'
            f'<span class="lab-mini">'
            f'CLOSED STEAM CYCLE'
            f'</span>'
            f'<h3>{count} / 4 installed</h3>'
            f'<span class="lab-note">'
            f'Pressure · Heat · Work · Condensation'
            f'</span>'
            f'</div>'
        )

    with middle[2]:

        st.html(
            '<div class="lab-rail">↓</div>'
        )

    bottom = st.columns(
        [1, 1, 1]
    )

    with bottom[0]:
        installation_slot(0)

    with bottom[1]:

        st.html(
            '<div class="lab-rail">← ━━</div>'
        )

    with bottom[2]:
        installation_slot(3)

    st.caption(
        "Click an installed component without "
        "a tray selection to remove it."
    )

    verify_column, reset_column = (
        st.columns([3, 1])
    )

    if verify_column.button(
        "VERIFY CYCLE",
        type="primary",
        use_container_width=True,
    ):

        board = st.session_state.board

        if any(
            part is None
            for part in board
        ):

            st.error(
                "Install all four machines first."
            )

        elif board == list(PARTS):

            if (
                st.session_state.mission_stage
                == 4
            ):

                complete(
                    4,
                    "Pump → Boiler → Turbine → Condenser. "
                    "Each component transfers energy "
                    "differently.",
                )

            else:

                st.success(
                    "Correct assembly! Mission 4 "
                    "unlocks after Missions 1–3."
                )

        else:

            correct = sum(
                a == b
                for a, b in zip(
                    board,
                    PARTS,
                )
            )

            st.warning(
                f"{correct}/4 positions correct. "
                "Liquid from the condenser "
                "enters the pump."
            )

    if reset_column.button(
        "Reset assembly",
        use_container_width=True,
    ):

        st.session_state.board = [None] * 4
        st.session_state.chosen = None

        st.rerun()


# ============================================================
# TEN-STAGE MISSION ACADEMY
# ============================================================

elif page == "Missions":

    st.html("""
    <div class="lab-intro">

        <span class="lab-eyebrow">
            ENGINEERING ACADEMY / TEN STAGES
        </span>

        <h1>
            Your power-plant journey.
        </h1>

        <p>
            Complete a mission to unlock the next.
            Replay the academy whenever you're done.
        </p>

    </div>
    """)

    current = (
        st.session_state.mission_stage
    )

    st.progress(
        (
            len(st.session_state.completed)
            / len(MISSIONS)
        ),
        text=(
            f"ACADEMY PROGRESS · "
            f"{len(st.session_state.completed)} "
            f"OF {len(MISSIONS)} COMPLETE"
        ),
    )

    # Display mission cards in rows.

    for start in (
        1,
        4,
        7,
        10,
    ):

        row_numbers = list(
            range(
                start,
                min(
                    start + 3,
                    len(MISSIONS) + 1,
                ),
            )
        )

        for column, number in zip(
            st.columns(
                len(row_numbers)
            ),
            row_numbers,
        ):

            if (
                number
                in st.session_state.completed
            ):

                status = "complete"
                label = "✓ COMPLETED"

            elif number == current:

                status = "current"
                label = "● CURRENT MISSION"

            else:

                status = "locked"
                label = "🔒 LOCKED"

            column.html(
                f'<div class="mission-stage {status}">'
                f'<div class="stage-number">'
                f'STAGE {number:02d}'
                f'</div>'
                f'<div class="stage-name">'
                f'{MISSIONS[number - 1]}'
                f'</div>'
                f'<div class="stage-status">'
                f'{label}'
                f'</div>'
                f'</div>'
            )

    st.html(
        f'<div class="mission-focus">'
        f'<span class="lab-eyebrow">'
        f'MISSION {current:02d} / {len(MISSIONS):02d}'
        f'</span>'
        f'<h2>{MISSIONS[current - 1]}</h2>'
        f'<p class="lab-note">'
        f'{MISSION_DESCRIPTIONS[current - 1]}'
        f'</p>'
        f'</div>'
    )

    # Operating controls remain visible for active missions.

    if (
        current
        not in st.session_state.completed
    ):

        st.html("""
        <div class="control-heading">

            <div class="control-title">
                ⚙ OPERATING CONDITIONS / MISSION CONTROL
            </div>

            <div class="control-description">
                Always visible · Live settings
            </div>

        </div>
        """)

        with st.container(
            border=True
        ):

            operating_controls()

    settings = (
        st.session_state.settings
    )

    try:
        result = solve(settings)

    except (ValueError, RuntimeError) as exc:

        st.error(str(exc))
        st.stop()

    # --------------------------------------------------------
    # COMPLETED MISSION SCREEN
    # --------------------------------------------------------

    if (
        current
        in st.session_state.completed
    ):

        st.success(
            f"MISSION {current:02d} COMPLETE"
        )

        if st.session_state.mission_insight:

            st.info(
                "**What you learned:** "
                + st.session_state.mission_insight
            )

        if current < len(MISSIONS):

            if st.button(
                f"CONTINUE TO MISSION "
                f"{current + 1:02d} →",
                type="primary",
                use_container_width=True,
            ):

                st.session_state.mission_stage += 1

                st.session_state.mission_insight = ""

                st.rerun()

        else:

            st.html("""
            <div class="lab-card"
                 style="text-align:center;margin:18px 0">

                <span class="lab-eyebrow">
                    ALL TEN STAGES COMPLETE
                </span>

                <h2 style="margin:12px 0">
                    🏆 Academy Completed
                </h2>

                <p class="lab-note">
                    You successfully operated, optimized,
                    assembled and diagnosed the Rankine cycle.
                </p>

            </div>
            """)

            st.button(
                "↺ REPLAY ALL TEN MISSIONS · START FROM 01",
                on_click=replay_academy,
                type="primary",
                use_container_width=True,
                key="replay_after_win",
            )

            st.caption(
                "Replay resets mission progress, "
                "the cycle builder, operator checkpoints "
                "and operating values. Your other pages "
                "remain available."
            )

    # --------------------------------------------------------
    # ACTIVE MISSION
    # --------------------------------------------------------

    else:

        quality = result.states[3].quality

        dry = (
            quality is None
            or quality >= .85
        )

        # ----------------------------------------------------
        # MISSIONS 1–3 AND 7–10
        # ----------------------------------------------------

        if current in (
            1,
            2,
            3,
            7,
            8,
            9,
            10,
        ):

            all_rules = {

                1: [
                    (
                        "Net power ≥ 45 MW",
                        result.net_power_mw >= 45,
                    ),
                    (
                        "Steam flow ≤ 55 kg/s",
                        settings.flow_kg_s <= 55,
                    ),
                ],

                2: [
                    (
                        "Thermal efficiency ≥ 36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Exhaust quality ≥ 0.85 "
                        "or superheated",
                        dry,
                    ),
                ],

                3: [
                    (
                        "Net power ≥ 45 MW",
                        result.net_power_mw >= 45,
                    ),
                    (
                        "Efficiency ≥ 36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Acceptable exhaust moisture",
                        dry,
                    ),
                    (
                        "Steam flow ≤ 60 kg/s",
                        settings.flow_kg_s <= 60,
                    ),
                ],

                7: [
                    (
                        "Condenser pressure ≤ 8 kPa",
                        settings.condenser_kpa <= 8,
                    ),
                    (
                        "Net power ≥ 35 MW",
                        result.net_power_mw >= 35,
                    ),
                    (
                        "Exhaust quality ≥ 0.85 "
                        "or superheated",
                        dry,
                    ),
                ],

                8: [
                    (
                        "Turbine inlet temperature ≤ 500°C",
                        settings.inlet_c <= 500,
                    ),
                    (
                        "Exhaust quality ≥ 0.90 "
                        "or superheated",
                        (
                            quality is None
                            or quality >= .90
                        ),
                    ),
                    (
                        "Net power ≥ 38 MW",
                        result.net_power_mw >= 38,
                    ),
                    (
                        "Steam flow ≤ 50 kg/s",
                        settings.flow_kg_s <= 50,
                    ),
                ],

                9: [
                    (
                        "Turbine efficiency ≥ 92%",
                        settings.turbine_eff >= .92,
                    ),
                    (
                        "Net power ≥ 40 MW",
                        result.net_power_mw >= 40,
                    ),
                    (
                        "Exhaust quality ≥ 0.85 "
                        "or superheated",
                        dry,
                    ),
                    (
                        "Steam flow ≤ 50 kg/s",
                        settings.flow_kg_s <= 50,
                    ),
                ],

                10: [
                    (
                        "Net power ≥ 55 MW",
                        result.net_power_mw >= 55,
                    ),
                    (
                        "Thermal efficiency ≥ 36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Condenser pressure ≤ 10 kPa",
                        settings.condenser_kpa <= 10,
                    ),
                    (
                        "Exhaust quality ≥ 0.85 "
                        "or superheated",
                        dry,
                    ),
                    (
                        "Steam flow ≤ 60 kg/s",
                        settings.flow_kg_s <= 60,
                    ),
                ],
            }

            rules = all_rules[current]

            st.subheader(
                "Live mission targets"
            )

            if current >= 7:

                st.caption(
                    "Design tip: Start from the baseline "
                    "or the high-performance scenario, "
                    "then adjust pressure, superheat, "
                    "efficiency and flow to satisfy "
                    "every constraint."
                )

            for name, passed in rules:

                css = (
                    "target-pass"
                    if passed
                    else "target-fail"
                )

                label = (
                    "PASS ✓"
                    if passed
                    else "NOT YET"
                )

                st.html(
                    f'<div class="target-row">'
                    f'<span>{name}</span>'
                    f'<span class="{css}">{label}</span>'
                    f'</div>'
                )

            a, b, c = st.columns(3)

            a.metric(
                "NET POWER",
                f"{result.net_power_mw:.2f} MW",
            )

            b.metric(
                "EFFICIENCY",
                f"{result.efficiency * 100:.2f}%",
            )

            c.metric(
                "STEAM FLOW",
                f"{settings.flow_kg_s:.1f} kg/s",
            )

            if st.button(
                "CHECK MY DESIGN →",
                type="primary",
                use_container_width=True,
            ):

                if all(
                    passed
                    for _, passed in rules
                ):

                    insights = {
                        1: (
                            "At fixed states, net power "
                            "scales with mass flow."
                        ),
                        2: (
                            "Higher efficiency can compete "
                            "with turbine moisture limits."
                        ),
                        3: (
                            "Optimizing a real plant involves "
                            "multiple constraints."
                        ),
                        7: (
                            "Lower condenser back pressure "
                            "increases expansion work but "
                            "must be feasible."
                        ),
                        8: (
                            "Superheat can improve exhaust "
                            "dryness while respecting an "
                            "inlet-temperature ceiling."
                        ),
                        9: (
                            "A more efficient turbine "
                            "extracts more shaft work, "
                            "with possible moisture tradeoffs."
                        ),
                        10: (
                            "Final certification requires "
                            "power, efficiency, dryness, "
                            "pressure and flow simultaneously."
                        ),
                    }

                    complete(
                        current,
                        insights[current],
                    )

                else:

                    st.error(
                        "Not all targets are met. "
                        "Adjust the controls above "
                        "and retry."
                    )

        # ----------------------------------------------------
        # MISSION 4 — BUILD THE CYCLE
        # ----------------------------------------------------

        elif current == 4:

            st.write(
                "Open Build and assemble all four components."
            )

            if st.button(
                "OPEN CYCLE BUILDER →",
                type="primary",
                use_container_width=True,
            ):

                st.session_state.pending_nav = "Build"

                st.rerun()

        # ----------------------------------------------------
        # MISSION 5 — FAULT DETECTIVE
        # ----------------------------------------------------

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

            faulty, correct = cases[
                st.session_state.fault
            ]

            normal = solve(
                Settings()
            )

            damaged = solve(faulty)

            fault_table = pd.DataFrame(
                {
                    "Measurement": [
                        "Condenser Pressure (kPa)",
                        "Inlet Temperature (°C)",
                        "Turbine Efficiency (%)",
                        "Net Power (MW)",
                    ],
                    "Healthy Reference": [
                        10,
                        480,
                        85,
                        normal.net_power_mw,
                    ],
                    "Underperforming Plant": [
                        faulty.condenser_kpa,
                        faulty.inlet_c,
                        100 * faulty.turbine_eff,
                        damaged.net_power_mw,
                    ],
                }
            )

            st.dataframe(
                fault_table.round(3),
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

                if guess == correct:

                    complete(
                        5,
                        "Compare measurements with healthy "
                        "reference values before diagnosing "
                        "loss of power.",
                    )

                else:

                    st.error(
                        "Compare all sensor readings "
                        "against the reference."
                    )

        # ----------------------------------------------------
        # MISSION 6 — OPERATOR SHIFT
        # ----------------------------------------------------

        elif current == 6:

            steps = [
                (
                    "Morning Demand",
                    40,
                    45,
                    None,
                ),
                (
                    "Peak Demand",
                    55,
                    60,
                    None,
                ),
                (
                    "Efficiency Shift",
                    None,
                    70,
                    .36,
                ),
            ]

            step = st.session_state.shift

            if step >= 3:

                complete(
                    6,
                    "Plant operators respond to changing "
                    "power, efficiency and flow targets.",
                )

            label, min_power, max_flow, min_eta = (
                steps[step]
            )

            st.progress(
                step / 3,
                text=(
                    f"OPERATOR CHECKPOINT "
                    f"{step + 1} / 3"
                ),
            )

            st.subheader(label)

            if min_power is not None:

                st.write(
                    f"Net output ≥ {min_power} MW; "
                    f"steam flow ≤ {max_flow} kg/s."
                )

                passed = (
                    result.net_power_mw >= min_power
                    and settings.flow_kg_s <= max_flow
                )

            else:

                st.write(
                    f"Efficiency ≥ 36%; "
                    f"flow ≤ {max_flow} kg/s; "
                    "acceptable exhaust quality."
                )

                passed = (
                    result.efficiency >= min_eta
                    and settings.flow_kg_s <= max_flow
                    and dry
                )

            a, b, c = st.columns(3)

            a.metric(
                "NET POWER",
                f"{result.net_power_mw:.2f} MW",
            )

            b.metric(
                "EFFICIENCY",
                f"{result.efficiency * 100:.2f}%",
            )

            c.metric(
                "STEAM FLOW",
                f"{settings.flow_kg_s:.1f} kg/s",
            )

            if st.button(
                "APPROVE CHECKPOINT →",
                type="primary",
                use_container_width=True,
            ):

                if passed:

                    st.session_state.shift += 1

                    if (
                        st.session_state.shift
                        >= 3
                    ):

                        complete(
                            6,
                            "Plant operators balance changing "
                            "power, flow and efficiency "
                            "constraints.",
                        )

                    else:

                        st.rerun()

                else:

                    st.error(
                        "Current operating conditions "
                        "do not satisfy this checkpoint."
                    )


# ============================================================
# LEARN PAGE
# ============================================================

elif page == "Learn":

    st.caption(
        "GUIDED TOUR"
    )

    st.title(
        "Follow the water."
    )

    index = st.session_state.tour
    part = PARTS[index]

    path, equation, description = (
        LESSONS[part]
    )

    st.progress(
        (index + 1) / 4,
        text=(
            f"STEP {index + 1}/4 · {part}"
        ),
    )

    a, b = st.columns(2)

    with a:

        animated_plant(
            result,
            focus=index,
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

    previous, next_button = (
        st.columns(2)
    )

    if previous.button(
        "← Previous",
        disabled=index == 0,
        use_container_width=True,
    ):

        st.session_state.tour -= 1

        st.rerun()

    if next_button.button(
        "Next →",
        disabled=index == 3,
        use_container_width=True,
    ):

        st.session_state.tour += 1

        st.rerun()


# ============================================================
# COMPARE PAGE
# ============================================================

elif page == "Compare":

    st.caption(
        "OPERATING STRATEGY STUDIO"
    )

    st.title(
        "Compare operating conditions."
    )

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
        "Saved Case A": (
            st.session_state.case_a
        ),
        "Saved Case B": (
            st.session_state.case_b
        ),
        "Baseline": Settings(),
        "Hotter Turbine Inlet": replace(
            Settings(),
            inlet_c=550,
        ),
        "Lower Condenser Pressure": replace(
            Settings(),
            condenser_kpa=5,
        ),
        "Ideal Components": replace(
            Settings(),
            turbine_eff=1.,
            pump_eff=1.,
        ),
        "High-Performance Scenario": Settings(
            12000,
            5,
            600,
            50,
            .85,
            .85,
        ),
    }

    scenario_a_name = a.selectbox(
        "Scenario A",
        list(presets),
        index=0,
    )

    scenario_b_name = b.selectbox(
        "Scenario B",
        list(presets),
        index=1,
    )

    scenario_a = presets[
        scenario_a_name
    ]

    scenario_b = presets[
        scenario_b_name
    ]

    result_a = solve(
        scenario_a
    )

    result_b = solve(
        scenario_b
    )

    comparison_rows = [
        (
            "Thermal Efficiency (%)",
            result_a.efficiency * 100,
            result_b.efficiency * 100,
        ),
        (
            "Net Power (MW)",
            result_a.net_power_mw,
            result_b.net_power_mw,
        ),
        (
            "Boiler Pressure (kPa)",
            scenario_a.boiler_kpa,
            scenario_b.boiler_kpa,
        ),
        (
            "Condenser Pressure (kPa)",
            scenario_a.condenser_kpa,
            scenario_b.condenser_kpa,
        ),
        (
            "Turbine Inlet Temperature (°C)",
            scenario_a.inlet_c,
            scenario_b.inlet_c,
        ),
        (
            "Specific Net Work (kJ/kg)",
            result_a.net_work,
            result_b.net_work,
        ),
        (
            "Boiler Heat Input (MW)",
            result_a.heat_in_mw,
            result_b.heat_in_mw,
        ),
        (
            "Steam Mass Flow (kg/s)",
            scenario_a.flow_kg_s,
            scenario_b.flow_kg_s,
        ),
    ]

    comparison = pd.DataFrame(
        [
            {
                "Performance Metric": name,
                "Case A": value_a,
                "Case B": value_b,
                "Change from A to B (%)": (
                    100
                    * (value_b - value_a)
                    / value_a
                    if value_a
                    else None
                ),
            }

            for (
                name,
                value_a,
                value_b,
            ) in comparison_rows
        ]
    )

    st.dataframe(
        comparison.round(3),
        hide_index=True,
        use_container_width=True,
    )

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[
            "Thermal Efficiency (%)",
            "Net Power (MW)",
        ],
    )

    chart_values = (
        [
            result_a.efficiency * 100,
            result_b.efficiency * 100,
        ],
        [
            result_a.net_power_mw,
            result_b.net_power_mw,
        ],
    )

    for index, values in enumerate(
        chart_values,
        1,
    ):

        fig.add_trace(
            go.Bar(
                x=[
                    "A",
                    "B",
                ],
                y=values,
                marker_color=[
                    "#78a8cf",
                    COPPER,
                ],
                showlegend=False,
            ),
            row=1,
            col=index,
        )

    fig = chart_style(
        fig,
        390,
    )

    fig.update_layout(
        margin=dict(
            l=45,
            r=20,
            t=100,
            b=65,
        ),
        showlegend=False,
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displayModeBar": False,
        },
    )

    st.info(
        "Higher net power does not necessarily "
        "mean higher thermal efficiency."
    )


# ============================================================
# EXPERIMENTS PAGE
# ============================================================

elif page == "Experiments":

    st.caption(
        "PARAMETRIC INVESTIGATIONS"
    )

    st.title(
        "Explore the thermodynamics."
    )

    reference = st.radio(
        "Reference",
        [
            "Baseline",
            "Current Plant",
        ],
        horizontal=True,
    )

    base = (
        Settings()
        if reference == "Baseline"
        else settings
    )

    study_name = st.selectbox(
        "Investigation",
        list(STUDIES),
    )

    field, low, high, unit = (
        STUDIES[study_name]
    )

    raw = pd.DataFrame(
        sweep(
            base,
            field,
            low,
            high,
            25,
        )
    )

    # Convert plotted values to numeric columns.
    # Undefined values are preserved as missing.

    for column in (
        "input",
        "efficiency_pct",
        "net_power_mw",
        "exit_quality",
    ):

        raw[column] = pd.to_numeric(
            raw[column],
            errors="coerce",
        )

    valid_mask = (
        raw["status"].eq("OK")
    )

    finite_mask = (
        raw["efficiency_pct"].notna()
        & raw["net_power_mw"].notna()
    )

    valid_count = int(
        (
            valid_mask
            & finite_mask
        ).sum()
    )

    invalid_rows = raw.loc[
        ~valid_mask | ~finite_mask
    ]

    superheated_rows = raw.loc[
        valid_mask
        & raw["exit_quality"].isna()
    ]

    st.metric(
        "VALID OPERATING POINTS",
        f"{valid_count} / {len(raw)}",
    )

    if len(invalid_rows):

        st.warning(
            f"{len(invalid_rows)} operating points "
            "could not be solved. The chart leaves "
            "gaps rather than inventing values."
        )

        with st.expander(
            "Show invalid operating points and reasons"
        ):

            st.dataframe(
                invalid_rows[
                    [
                        "input",
                        "status",
                    ]
                ],
                hide_index=True,
                use_container_width=True,
            )

    if len(superheated_rows):

        st.info(
            f"At {len(superheated_rows)} valid "
            "operating points, the turbine exhaust "
            "is superheated. Vapor quality is "
            "undefined there; those points are "
            "intentionally absent from the quality curve."
        )

    def investigation_figure(
        column,
        color,
        title,
        y_label,
    ):
        """Create one large, readable investigation chart."""

        values = raw[column].where(
            valid_mask
        )

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=raw["input"],
                y=values,
                mode="lines+markers",
                connectgaps=False,
                line=dict(
                    color=color,
                    width=3,
                ),
                marker=dict(
                    size=7,
                ),
                name=title,
                hovertemplate=(
                    f"{study_name}: "
                    f"%{{x:.3f}} {unit}"
                    f"<br>{title}: "
                    f"%{{y:.4f}}"
                    f"<extra></extra>"
                ),
            )
        )

        if column == "exit_quality":

            fig.add_hline(
                y=.85,
                line_dash="dash",
                line_color="#d8a17d",
                annotation_text=(
                    "Teaching caution: quality = 0.85"
                ),
                annotation_position="top right",
            )

        fig.update_layout(
            title=dict(
                text=title,
                font=dict(
                    size=17,
                ),
            ),
            margin=dict(
                l=55,
                r=25,
                t=70,
                b=75,
            ),
            legend=dict(
                orientation="h",
                y=-.30,
            ),
            height=380,
            hovermode="closest",
            paper_bgcolor=PANEL,
            plot_bgcolor=PANEL,
            font=dict(
                color=TEXT,
            ),
        )

        fig.update_xaxes(
            title=f"{study_name} ({unit})",
            showgrid=True,
            gridcolor="#304356",
        )

        fig.update_yaxes(
            title=y_label,
            showgrid=True,
            gridcolor="#304356",
        )

        return fig

    efficiency_column, power_column = (
        st.columns(
            2,
            gap="large",
        )
    )

    with efficiency_column:

        st.plotly_chart(
            investigation_figure(
                "efficiency_pct",
                COPPER,
                "Cycle thermal efficiency",
                "Efficiency (%)",
            ),
            use_container_width=True,
            config={
                "displayModeBar": False,
            },
        )

    with power_column:

        st.plotly_chart(
            investigation_figure(
                "net_power_mw",
                "#7cb2d6",
                "Net cycle shaft power",
                "Power (MW)",
            ),
            use_container_width=True,
            config={
                "displayModeBar": False,
            },
        )

    st.plotly_chart(
        investigation_figure(
            "exit_quality",
            "#6fcbb4",
            "Turbine exhaust quality",
            "Vapor quality (0–1)",
        ),
        use_container_width=True,
        config={
            "displayModeBar": False,
        },
    )

    st.caption(
        "Each graph uses the selected reference "
        "operating point; invalid cases remain gaps, "
        "and superheated vapor is identified explicitly."
    )

    readable = raw.rename(
        columns=COLUMN_NAMES
    )

    readable = readable.rename(
        columns={
            "Input Value": (
                f"{study_name} ({unit})"
            ),
        }
    )

    st.dataframe(
        readable.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Download investigation CSV",
        readable.to_csv(
            index=False
        ),
        field + "_investigation.csv",
        "text/csv",
    )

    insights = {
        "boiler_kpa": (
            "Boiler pressure influences efficiency "
            "and turbine-exhaust moisture."
        ),
        "condenser_kpa": (
            "Higher condenser back pressure "
            "reduces turbine expansion work."
        ),
        "inlet_c": (
            "Superheat affects turbine work, "
            "efficiency and exhaust quality."
        ),
        "turbine_eff": (
            "Turbine losses reduce shaft work; "
            "greater extraction can produce wetter exhaust."
        ),
        "flow_kg_s": (
            "At fixed states, MW scales with flow "
            "while efficiency and quality remain constant."
        ),
    }

    st.info(
        "**What you learned:** "
        + insights[field]
    )

    archive_stream = io.BytesIO()

    with ZipFile(
        archive_stream,
        "w",
        ZIP_DEFLATED,
    ) as archive:

        for name, (
            variable,
            minimum,
            maximum,
            units,
        ) in STUDIES.items():

            study = pd.DataFrame(
                sweep(
                    base,
                    variable,
                    minimum,
                    maximum,
                    25,
                )
            ).rename(
                columns=COLUMN_NAMES
            )

            study = study.rename(
                columns={
                    "Input Value": (
                        f"{name} ({units})"
                    ),
                }
            )

            archive.writestr(
                variable + "_investigation.csv",
                study.to_csv(
                    index=False
                ),
            )

    st.download_button(
        "Export all five investigations (ZIP)",
        archive_stream.getvalue(),
        "rankinelab_five_investigations.zip",
        "application/zip",
    )


# ============================================================
# VALIDATION PAGE
# ============================================================

else:

    st.caption(
        "ENGINEERING VERIFICATION"
    )

    st.title(
        "Can we trust the results?"
    )

    ideal = solve(
        replace(
            settings,
            turbine_eff=1.,
            pump_eff=1.,
        )
    )

    enthalpies = [
        state.enthalpy_kj_kg
        for state in result.states
    ]

    turbine_efficiency_recovered = (
        (
            enthalpies[2]
            - enthalpies[3]
        )
        /
        (
            enthalpies[2]
            - result.turbine_isentropic_h
        )
    )

    pump_efficiency_recovered = (
        (
            result.pump_isentropic_h
            - enthalpies[0]
        )
        /
        (
            enthalpies[1]
            - enthalpies[0]
        )
    )

    checks = [
        (
            "First-law energy closure",
            abs(
                result.energy_residual
            ) < 1e-7,
            result.energy_residual,
            "kJ/kg",
        ),
        (
            "Turbine efficiency recovery",
            abs(
                turbine_efficiency_recovered
                - settings.turbine_eff
            ) < 1e-7,
            turbine_efficiency_recovered * 100,
            "%",
        ),
        (
            "Pump efficiency recovery",
            abs(
                pump_efficiency_recovered
                - settings.pump_eff
            ) < 1e-7,
            pump_efficiency_recovered * 100,
            "%",
        ),
        (
            "Below loose Carnot upper bound",
            (
                result.efficiency
                < result.carnot_limit
            ),
            result.carnot_limit * 100,
            "%",
        ),
        (
            "Ideal equipment efficiency not lower",
            (
                ideal.efficiency + 1e-8
                >= result.efficiency
            ),
            ideal.efficiency * 100,
            "%",
        ),
    ]

    st.subheader(
        "01 / Internal consistency"
    )

    validation_table = pd.DataFrame(
        [
            {
                "Engineering Check": name,
                "Result": (
                    "PASS"
                    if passed
                    else "REVIEW"
                ),
                "Calculated Value": value,
                "Units": units,
            }

            for (
                name,
                passed,
                value,
                units,
            ) in checks
        ]
    )

    st.dataframe(
        validation_table.round(8),
        hide_index=True,
        use_container_width=True,
    )

    if all(
        passed
        for _, passed, _, _ in checks
    ):

        st.success(
            "All internal consistency checks passed."
        )

    else:

        st.error(
            "One or more internal checks "
            "require investigation."
        )

    st.subheader(
        "02 / Published IF97 property reference points"
    )

    try:

        reference_table = pd.DataFrame(
            if97_reference_checks()
        ).rename(
            columns={
                "Pressure (MPa)": "Pressure (MPa)",
                "Temperature (K)": "Temperature (K)",
                "h reference": (
                    "Reference Enthalpy (kJ/kg)"
                ),
                "h computed": (
                    "Calculated Enthalpy (kJ/kg)"
                ),
                "h error (%)": (
                    "Enthalpy Error (%)"
                ),
                "s reference": (
                    "Reference Entropy (kJ/kg·K)"
                ),
                "s computed": (
                    "Calculated Entropy (kJ/kg·K)"
                ),
                "s error (%)": (
                    "Entropy Error (%)"
                ),
                "PASS": (
                    "Reference Check Passed"
                ),
            }
        )

        st.dataframe(
            reference_table.round(7),
            hide_index=True,
            use_container_width=True,
        )

        if reference_table[
            "Reference Check Passed"
        ].all():

            st.success(
                "IF97 property reference checks passed."
            )

        else:

            st.error(
                "At least one IF97 comparison failed."
            )

    except (ValueError, RuntimeError) as exc:

        st.error(
            str(exc)
        )

    st.subheader(
        "03 / Baseline reference"
    )

    baseline = solve(
        Settings()
    )

    a, b, c = st.columns(3)

    a.metric(
        "Net Power",
        f"{baseline.net_power_mw:.3f} MW",
    )

    b.metric(
        "Thermal Efficiency",
        f"{baseline.efficiency:.3%}",
    )

    c.metric(
        "First-law Residual",
        (
            f"{baseline.energy_residual:.2e}"
            " kJ/kg"
        ),
    )

    st.warning(
        "These checks do not replace an independent "
        "complete Rankine-cycle textbook worked example."
    )

    st.latex(
        r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    with st.expander(
        "Model assumptions and limitations"
    ):

        st.write(
            "Steady-state, steady-flow water cycle "
            "using IF97 properties. Saturated-liquid "
            "condenser outlet, superheated turbine inlet, "
            "adiabatic turbine/pump with isentropic "
            "efficiencies, no modeled boiler or condenser "
            "pressure drop. The wheel changes prescribed "
            "mass flow rather than valve throttling; "
            "T–s machinery paths are quasi-equilibrium "
            "visualizations."
        )


# ============================================================
# FOOTER
# ============================================================

st.html("""
<div style="
    border-top: 1px solid #344354;
    margin-top: 35px;
    padding-top: 15px;
    font-size: 12px;
    color: #93a7b8;
">
    RANKINELAB / AME 310 /
    FOUR-STATE STEAM POWER LABORATORY / IAPWS-IF97
</div>
""")
