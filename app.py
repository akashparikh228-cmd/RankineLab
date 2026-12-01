
import math
import io
import random
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from CoolProp.CoolProp import PropsSI

try:
    from streamlit_sortables import sort_items
    HAS_DRAG = True
except ImportError:
    HAS_DRAG = False


# ============================================================
# RANKINELAB V5
# AME 310 - INTERACTIVE RANKINE CYCLE LABORATORY
#
# Python + Streamlit + CoolProp + Plotly
#
# Main features:
#   Power plant simulator
#   Six interactive engineering missions
#   Drag-and-drop cycle building
#   Guided component tour
#   Operating strategy comparison
#   Five thermodynamic investigations
#   First-law validation
#
# Units:
# Pressure: kPa
# Temperature: degrees Celsius
# Mass flow: kg/s
# Specific energy: kJ/kg
# Power: MW
#
# Model:
# Simple four-state Rankine cycle
# Steady-state, steady-flow
# Pure water
# Negligible KE and PE changes
# No boiler/condenser pressure losses
# Saturated liquid at condenser outlet
# Specified pump and turbine efficiencies
#
# ============================================================


# ============================================================
# 1. PAGE SETTINGS AND DARK THEME
# ============================================================

st.set_page_config(
    page_title="RankineLab | Power Plant Academy",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

BG = "#090f1b"
PANEL = "#151f30"
CYAN = "#36c9ec"
ORANGE = "#ff9552"
GREEN = "#48d6a0"
RED = "#fa647b"
TEXT = "#ecf4ff"

st.markdown(
    """
    <style>
    .stApp {
        background: #090f1b;
        color: #ecf4ff;
    }

    [data-testid="stSidebar"] {
        background: #111a29;
    }

    .block-container {
        padding-top: 1.1rem;
        padding-bottom: 3rem;
        max-width: 1600px;
    }

    h1, h2, h3 {
        color: #ecf4ff !important;
    }

    [data-testid="stMetric"] {
        background: #152136;
        border: 1px solid #283b53;
        border-radius: 12px;
        padding: 13px;
    }

    [data-testid="stMetricLabel"] {
        color: #a1b2cc;
    }

    [data-testid="stMetricValue"] {
        color: #36c9ec;
    }

    div.stButton > button {
        border-radius: 9px;
        font-weight: 650;
    }

    .intro {
        background: #131e2f;
        border: 1px solid #2a3d56;
        padding: 16px 20px;
        border-radius: 12px;
        margin-bottom: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# 2. REFERENCE OPERATING CONDITIONS
# ============================================================

BASE = {
    "boiler_kpa": 8000.0,
    "condenser_kpa": 10.0,
    "inlet_c": 480.0,
    "flow": 35.0,
    "eta_t": 85.0,
    "eta_p": 85.0
}

LIMITS = {
    "boiler_kpa": (3000.0, 15000.0),
    "condenser_kpa": (5.0, 50.0),
    "inlet_c": (360.0, 600.0),
    "flow": (10.0, 100.0),
    "eta_t": (60.0, 100.0),
    "eta_p": (60.0, 100.0)
}

LABELS = {
    "boiler_kpa": "Boiler pressure (kPa)",
    "condenser_kpa": "Condenser pressure (kPa)",
    "inlet_c": "Turbine inlet (°C)",
    "flow": "Steam flow (kg/s)",
    "eta_t": "Turbine efficiency (%)",
    "eta_p": "Pump efficiency (%)"
}


# ============================================================
# 3. SESSION STATE
# ============================================================

if "settings" not in st.session_state:
    st.session_state.settings = BASE.copy()

if "case_a" not in st.session_state:
    st.session_state.case_a = BASE.copy()

if "case_b" not in st.session_state:
    st.session_state.case_b = {
        **BASE,
        "inlet_c": 550.0
    }

if "tour_step" not in st.session_state:
    st.session_state.tour_step = 0

if "build_done" not in st.session_state:
    st.session_state.build_done = False

if "operator_stage" not in st.session_state:
    st.session_state.operator_stage = 0

if "mission_completed" not in st.session_state:
    st.session_state.mission_completed = set()


# ============================================================
# 4. COOLPROP PROPERTY FUNCTION
# ============================================================

def cp(output, key1, value1, key2, value2):

    result = float(
        PropsSI(
            output,
            key1,
            float(value1),
            key2,
            float(value2),
            "Water"
        )
    )

    if not math.isfinite(result):
        raise ValueError(
            "CoolProp returned a nonfinite property."
        )

    return result


# ============================================================
# 5. RANKINE CYCLE THERMODYNAMIC MODEL
# ============================================================

@st.cache_data(show_spinner=False)
def cycle_from_values(
    pb_kpa,
    pc_kpa,
    t3_c,
    flow,
    eta_t,
    eta_p
):

    pb = pb_kpa * 1000.0
    pc = pc_kpa * 1000.0

    if pb <= pc:
        raise ValueError(
            "Boiler pressure must exceed condenser pressure."
        )

    tsat = cp("T", "P", pb, "Q", 1)

    if t3_c + 273.15 <= tsat + 1:
        raise ValueError(
            "Turbine inlet must be superheated."
        )

    if not (
        0 < eta_t <= 100
        and 0 < eta_p <= 100
    ):
        raise ValueError("Invalid component efficiency.")

    # --------------------------------------------------------
    # State 1: saturated liquid leaving condenser
    # --------------------------------------------------------

    h1 = cp("H", "P", pc, "Q", 0)
    s1 = cp("S", "P", pc, "Q", 0)

    # --------------------------------------------------------
    # State 2: actual pump outlet
    # --------------------------------------------------------

    h2s = cp("H", "P", pb, "S", s1)

    h2 = h1 + (h2s - h1) / (eta_p / 100)

    # --------------------------------------------------------
    # State 3: superheated turbine inlet
    # --------------------------------------------------------

    h3 = cp(
        "H",
        "P",
        pb,
        "T",
        t3_c + 273.15
    )

    s3 = cp(
        "S",
        "P",
        pb,
        "T",
        t3_c + 273.15
    )

    # --------------------------------------------------------
    # State 4: actual turbine outlet
    # --------------------------------------------------------

    h4s = cp("H", "P", pc, "S", s3)

    h4 = h3 - (eta_t / 100) * (h3 - h4s)

    H = [h1, h2, h3, h4]
    P = [pc, pb, pb, pc]

    T = []
    S = []
    Q = []

    for i, (p, h) in enumerate(zip(P, H)):

        if i == 0:

            T.append(
                cp("T", "P", pc, "Q", 0) - 273.15
            )

            S.append(s1 / 1000)
            Q.append(0.0)

        elif i == 2:

            T.append(t3_c)
            S.append(s3 / 1000)
            Q.append(None)

        else:

            T.append(
                cp("T", "P", p, "H", h) - 273.15
            )

            S.append(
                cp("S", "P", p, "H", h) / 1000
            )

            q = cp("Q", "P", p, "H", h)

            if 0 <= q <= 1:
                Q.append(q)
            else:
                Q.append(None)

    # Specific energy balances

    wt = (h3 - h4) / 1000
    wp = (h2 - h1) / 1000

    qin = (h3 - h2) / 1000
    qout = (h4 - h1) / 1000

    wnet = wt - wp

    if (
        min(wnet, qin, qout) <= 0
        or wnet >= qin
    ):
        raise ValueError(
            "Nonphysical Rankine operating point."
        )

    efficiency = 100 * wnet / qin

    return {
        "P": [p / 1000 for p in P],
        "T": T,
        "h": [h / 1000 for h in H],
        "s": S,
        "q": Q,

        "H": H,
        "S": [s * 1000 for s in S],
        "h2s": h2s,
        "h4s": h4s,

        "wt": wt,
        "wp": wp,
        "qin": qin,
        "qout": qout,
        "wn": wnet,

        "eta": efficiency,

        "net_mw": wnet * flow / 1000,
        "turbine_mw": wt * flow / 1000,
        "pump_mw": wp * flow / 1000,
        "heat_mw": qin * flow / 1000,
        "reject_mw": qout * flow / 1000,

        "flow": flow,

        "input": {
            "boiler_kpa": pb_kpa,
            "condenser_kpa": pc_kpa,
            "inlet_c": t3_c,
            "flow": flow,
            "eta_t": eta_t,
            "eta_p": eta_p
        }
    }


def solve(settings):

    values = [
        float(settings[k])
        for k in BASE
    ]

    return cycle_from_values(*values)


# ============================================================
# 6. SATURATION DOME
# ============================================================

@st.cache_data(show_spinner=False)
def saturation_dome():

    temperatures = np.linspace(5, 370, 90)

    liquid = []
    vapor = []

    for tc in temperatures:

        try:

            liquid.append(
                cp(
                    "S", "T",
                    tc + 273.15,
                    "Q", 0
                ) / 1000
            )

            vapor.append(
                cp(
                    "S", "T",
                    tc + 273.15,
                    "Q", 1
                ) / 1000
            )

        except Exception:

            liquid.append(np.nan)
            vapor.append(np.nan)

    return temperatures, liquid, vapor


# ============================================================
# 7. CALCULATED T-S PROCESS PATHS
# ============================================================

@st.cache_data(show_spinner=False)
def process_paths(
    pb_kpa,
    pc_kpa,
    t3_c,
    flow,
    eta_t,
    eta_p
):

    r = cycle_from_values(
        pb_kpa,
        pc_kpa,
        t3_c,
        flow,
        eta_t,
        eta_p
    )

    pb = pb_kpa * 1000
    pc = pc_kpa * 1000

    H = r["H"]
    S = r["S"]

    n = 22
    paths = {}

    # Pump path: intermediate pressure states
    # with an assumed constant isentropic efficiency.

    pressures = np.linspace(pc, pb, n)

    hp = [
        H[0] +
        (
            cp("H", "P", p, "S", S[0]) - H[0]
        ) / (eta_p / 100)
        for p in pressures
    ]

    paths["Pump"] = (
        [
            cp("S", "P", p, "H", h) / 1000
            for p, h in zip(pressures, hp)
        ],
        [
            cp("T", "P", p, "H", h) - 273.15
            for p, h in zip(pressures, hp)
        ]
    )

    # Boiler: constant pressure heating.

    hs = np.linspace(H[1], H[2], n)

    paths["Boiler"] = (
        [
            cp("S", "P", pb, "H", h) / 1000
            for h in hs
        ],
        [
            cp("T", "P", pb, "H", h) - 273.15
            for h in hs
        ]
    )

    # Turbine: cumulative efficiency approximation
    # at intermediate pressures.

    pressures = np.geomspace(pb, pc, n)

    ht = [
        H[2] -
        (eta_t / 100) *
        (
            H[2] -
            cp("H", "P", p, "S", S[2])
        )
        for p in pressures
    ]

    paths["Turbine"] = (
        [
            cp("S", "P", p, "H", h) / 1000
            for p, h in zip(pressures, ht)
        ],
        [
            cp("T", "P", p, "H", h) - 273.15
            for p, h in zip(pressures, ht)
        ]
    )

    # Condenser: constant pressure heat rejection.

    hs = np.linspace(H[3], H[0], n)

    paths["Condenser"] = (
        [
            cp("S", "P", pc, "H", h) / 1000
            for h in hs
        ],
        [
            cp("T", "P", pc, "H", h) - 273.15
            for h in hs
        ]
    )

    return paths


# ============================================================
# 8. PLOT STYLING
# ============================================================

def chart_layout(
    fig,
    height=370,
    x_title=None,
    y_title=None
):

    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=TEXT),
        margin=dict(l=30, r=20, t=42, b=35),
        legend=dict(
            orientation="h",
            y=-0.18
        ),
        xaxis=dict(
            gridcolor="#28374b",
            title=x_title,
            zeroline=False
        ),
        yaxis=dict(
            gridcolor="#28374b",
            title=y_title,
            zeroline=False
        )
    )

    return fig


# ============================================================
# 9. INTERACTIVE POWER PLANT DIAGRAM
# ============================================================

def plant_figure(r, focus=None):

    fig = go.Figure()

    xy = {
        "Pump": (1, 1),
        "Boiler": (1, 4),
        "Turbine": (8, 4),
        "Condenser": (8, 1)
    }

    edges = [
        ("Pump", "Boiler"),
        ("Boiler", "Turbine"),
        ("Turbine", "Condenser"),
        ("Condenser", "Pump")
    ]

    # Connecting pipes and direction arrows.

    for a, b in edges:

        x0, y0 = xy[a]
        x1, y1 = xy[b]

        fig.add_trace(
            go.Scatter(
                x=[x0, x1],
                y=[y0, y1],
                mode="lines",
                line=dict(
                    color=CYAN,
                    width=9
                ),
                showlegend=False,
                hoverinfo="skip"
            )
        )

        fig.add_annotation(
            x=x0 + 0.58 * (x1-x0),
            y=y0 + 0.58 * (y1-y0),
            ax=x0 + 0.42 * (x1-x0),
            ay=y0 + 0.42 * (y1-y0),
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowsize=1.5,
            arrowwidth=2,
            arrowcolor="#ffffff"
        )

    # Component blocks.

    for name, (xc, yc) in xy.items():

        color = (
            ORANGE if name == "Boiler"
            else "#2c6fb7"
        )

        if focus == name:
            color = GREEN

        elif focus and focus != name:
            color = "#253248"

        fig.add_shape(
            type="rect",
            x0=xc-1,
            x1=xc+1,
            y0=yc-0.40,
            y1=yc+0.40,
            fillcolor=color,
            line=dict(
                color="#c8e9ff",
                width=1.7
            )
        )

        fig.add_annotation(
            x=xc,
            y=yc,
            text=f"<b>{name.upper()}</b>",
            showarrow=False,
            font=dict(
                color="#ffffff",
                size=14
            )
        )

    fig.add_annotation(
        x=4.5,
        y=2.9,
        text=f"<b>{r['net_mw']:.2f} MW NET</b>",
        showarrow=False,
        font=dict(color=TEXT, size=19)
    )

    fig.add_annotation(
        x=4.5,
        y=2.35,
        text=f"Efficiency: {r['eta']:.2f}%",
        showarrow=False,
        font=dict(color=CYAN, size=15)
    )

    fig.update_layout(
        height=380,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        margin=dict(l=5, r=5, t=5, b=5),
        xaxis=dict(range=[-0.4, 9.5], visible=False),
        yaxis=dict(range=[0.1, 5], visible=False),
        showlegend=False
    )

    return fig


# ============================================================
# 10. T-S DIAGRAM
# ============================================================

def ts_figure(r):

    fig = go.Figure()

    temperatures, sf, sg = saturation_dome()

    fig.add_trace(
        go.Scatter(
            x=sf,
            y=temperatures,
            mode="lines",
            name="Saturated liquid",
            line=dict(color=CYAN, width=2)
        )
    )

    fig.add_trace(
        go.Scatter(
            x=sg,
            y=temperatures,
            mode="lines",
            name="Saturated vapor",
            line=dict(color=CYAN, width=2)
        )
    )

    try:

        paths = process_paths(
            *(r["input"][k] for k in BASE)
        )

        colors = {
            "Pump": "#6d9aff",
            "Boiler": ORANGE,
            "Turbine": GREEN,
            "Condenser": "#f6ce6c"
        }

        for name, (s, t) in paths.items():

            fig.add_trace(
                go.Scatter(
                    x=s,
                    y=t,
                    mode="lines",
                    name=name,
                    line=dict(
                        color=colors[name],
                        width=3
                    )
                )
            )

    except Exception as err:

        st.warning(
            f"Process paths could not be drawn: {err}"
        )

    fig.add_trace(
        go.Scatter(
            x=r["s"],
            y=r["T"],
            mode="markers+text",
            text=["1", "2", "3", "4"],
            textposition="top right",
            name="States",
            marker=dict(
                color="white",
                size=9
            )
        )
    )

    return chart_layout(
        fig,
        410,
        "Entropy, s (kJ/kg-K)",
        "Temperature (°C)"
    )


# ============================================================
# 11. STATE PROPERTIES AND METRICS
# ============================================================

def state_df(r):

    return pd.DataFrame({
        "State": [1, 2, 3, 4],
        "Pressure (kPa)": r["P"],
        "Temperature (°C)": r["T"],
        "Enthalpy (kJ/kg)": r["h"],
        "Entropy (kJ/kg-K)": r["s"],
        "Quality": r["q"]
    })


def summary_metrics(r):

    a, b, c, d = st.columns(4)

    a.metric(
        "Net power",
        f"{r['net_mw']:.2f} MW"
    )

    b.metric(
        "Thermal efficiency",
        f"{r['eta']:.2f}%"
    )

    c.metric(
        "Turbine output",
        f"{r['turbine_mw']:.2f} MW"
    )

    quality = r["q"][3]

    d.metric(
        "Exhaust quality",
        "Superheated"
        if quality is None
        else f"{quality:.3f}"
    )


def quality_ok(r):

    q = r["q"][3]

    return q is None or q >= 0.85


def record_mission(number):

    st.session_state.mission_completed.add(number)


# ============================================================
# 12. NAVIGATION AND SIDEBAR CONTROLS
# ============================================================

st.sidebar.title("⚡ RANKINELAB")
st.sidebar.caption("Interactive Power Plant Academy")

page = st.sidebar.radio(
    "Navigation",
    [
        "Power plant",
        "Six missions",
        "Guided plant tour",
        "Compare",
        "Investigations",
        "Validation"
    ],
    label_visibility="collapsed"
)

st.sidebar.divider()

with st.sidebar.expander(
    "⚙️ Operating controls",
    expanded=(page == "Power plant")
):

    with st.form("controls"):

        pending = {}

        for key in BASE:

            step = (
                100.0 if key == "boiler_kpa"
                else 0.5 if key == "condenser_kpa"
                else 1.0
            )

            pending[key] = st.number_input(
                LABELS[key],
                min_value=LIMITS[key][0],
                max_value=LIMITS[key][1],
                value=float(
                    st.session_state.settings[key]
                ),
                step=step,
                key="field_" + key
            )

        applied = st.form_submit_button(
            "Apply operating conditions",
            use_container_width=True
        )

        if applied:

            try:

                solve(pending)

                st.session_state.settings = pending.copy()

                st.success(
                    "Operating conditions updated."
                )

            except Exception as exc:

                st.error(str(exc))

    if st.button(
        "Reset to baseline",
        use_container_width=True
    ):

        st.session_state.settings = BASE.copy()

        for key in BASE:

            st.session_state["field_" + key] = (
                float(BASE[key])
            )

        st.rerun()

st.sidebar.caption(
    "Steady-state model · Pure water · "
    "No line pressure losses"
)

try:

    r = solve(st.session_state.settings)

except Exception as err:

    st.error(
        f"Current operating point is invalid: {err}"
    )

    st.stop()


# ============================================================
# 13. APPLICATION HEADER
# ============================================================

st.title("RANKINELAB / STEAM POWER PLANT")

st.caption(
    "Four-state Rankine thermodynamics · "
    "CoolProp steam properties · "
    "Six interactive engineering missions"
)


# ============================================================
# PAGE 1 - POWER PLANT
# ============================================================

if page == "Power plant":

    summary_metrics(r)

    left, right = st.columns([1.1, 1])

    with left:

        st.subheader("Power plant schematic")

        st.plotly_chart(
            plant_figure(r),
            use_container_width=True
        )

        st.info(
            "Arrows show the working-fluid direction. "
            "This is a steady-flow schematic."
        )

    with right:

        st.subheader("Temperature–entropy diagram")

        st.plotly_chart(
            ts_figure(r),
            use_container_width=True
        )

    st.subheader("State properties and energy balances")

    a, b = st.columns([1.7, 1])

    with a:

        st.dataframe(
            state_df(r).round(3),
            hide_index=True,
            use_container_width=True
        )

        st.download_button(
            "Download state data (CSV)",
            state_df(r).to_csv(index=False).encode(),
            "rankinelab_states.csv",
            "text/csv"
        )

    with b:

        st.markdown(
            f"**Turbine work:** {r['wt']:.3f} kJ/kg  \n"
            f"**Pump work:** {r['wp']:.3f} kJ/kg  \n"
            f"**Heat added:** {r['qin']:.3f} kJ/kg  \n"
            f"**Heat rejected:** {r['qout']:.3f} kJ/kg  \n"
            f"**First-law closure:** "
            f"{r['qin']-r['qout']-r['wn']:.2e} kJ/kg"
        )

        if not quality_ok(r):

            st.warning(
                "Turbine exhaust quality is below "
                "the illustrative limit of 0.85."
            )


# ============================================================
# PAGE 2 - SIX MISSIONS
# ============================================================

elif page == "Six missions":

    st.subheader("Choose a challenge")

    missions = [
        "1 · Power production",
        "2 · Efficiency challenge",
        "3 · Plant optimization",
        "4 · Build the plant",
        "5 · Thermodynamic detective",
        "6 · Operator shift"
    ]

    selected = st.radio(
        "Mission",
        missions,
        horizontal=True
    )

    idx = missions.index(selected) + 1

    st.caption(
        f"Completed missions this session: "
        f"{len(st.session_state.mission_completed)} / 6"
    )

    # --------------------------------------------------------
    # Missions 1, 2 and 3
    # --------------------------------------------------------

    if idx in (1, 2, 3):

        st.markdown(
            """
            <div class="intro">
            Adjust operating conditions in the sidebar.
            Then evaluate whether your plant satisfies
            the engineering requirements.
            </div>
            """,
            unsafe_allow_html=True
        )

        if idx == 1:

            checks = {
                "Net power ≥ 45 MW":
                    r["net_mw"] >= 45,

                "Mass flow ≤ 55 kg/s":
                    r["flow"] <= 55
            }

        elif idx == 2:

            checks = {
                "Efficiency ≥ 36%":
                    r["eta"] >= 36,

                "Exhaust quality ≥ 0.85 or superheated":
                    quality_ok(r)
            }

        else:

            checks = {
                "Net power ≥ 45 MW":
                    r["net_mw"] >= 45,

                "Efficiency ≥ 36%":
                    r["eta"] >= 36,

                "Exhaust quality ≥ 0.85 or superheated":
                    quality_ok(r),

                "Mass flow ≤ 60 kg/s":
                    r["flow"] <= 60
            }

        summary_metrics(r)

        if st.button(
            "Evaluate operating point",
            type="primary"
        ):

            for name, passed in checks.items():

                if passed:

                    st.success(
                        f"PASS · {name}"
                    )

                else:

                    st.error(
                        f"NOT MET · {name}"
                    )

            if all(checks.values()):

                record_mission(idx)

                st.balloons()

                st.success(
                    "Mission complete! "
                    "All operating constraints satisfied."
                )

        with st.expander("What this mission teaches"):

            if idx == 1:

                st.write(
                    "At fixed thermodynamic states, "
                    "net power is proportional to "
                    "steam mass flow rate."
                )

            elif idx == 2:

                st.write(
                    "Thermal efficiency improvements "
                    "must be balanced against "
                    "turbine exhaust moisture."
                )

            else:

                st.write(
                    "Power plant operation requires "
                    "meeting power, efficiency, "
                    "moisture and flow constraints."
                )

    # --------------------------------------------------------
    # Mission 4 - Build the Power Plant
    # --------------------------------------------------------

    elif idx == 4:

        st.markdown("### Build the Rankine Cycle")

        st.write(
            "Arrange the four components in the correct "
            "flow order, beginning immediately after "
            "the condenser."
        )

        starting_order = [
            "Turbine",
            "Pump",
            "Condenser",
            "Boiler"
        ]

        if HAS_DRAG:

            result = sort_items(
                starting_order,
                key="rankine_drag_v1"
            )

        else:

            st.warning(
                "Drag-and-drop is unavailable. "
                "Use the selection boxes instead."
            )

            result = [
                st.selectbox(
                    f"Position {i+1}",
                    starting_order,
                    index=i,
                    key=f"build_{i}"
                )
                for i in range(4)
            ]

        if st.button(
            "Check build",
            type="primary"
        ):

            correct = [
                "Pump",
                "Boiler",
                "Turbine",
                "Condenser"
            ]

            if result == correct:

                st.session_state.build_done = True

                record_mission(4)

                st.success(
                    "Correct! "
                    "Pump → Boiler → Turbine → "
                    "Condenser → Pump."
                )

            else:

                st.error(
                    "Not quite. Start with the component "
                    "that raises the liquid pressure."
                )

        if st.session_state.build_done:

            st.plotly_chart(
                plant_figure(r),
                use_container_width=True
            )

            st.info(
                "What you learned: the pump consumes work, "
                "the boiler adds heat, the turbine produces "
                "work, and the condenser rejects heat."
            )

    # --------------------------------------------------------
    # Mission 5 - Thermodynamic Detective
    # --------------------------------------------------------

    elif idx == 5:

        st.markdown("### Thermodynamic Detective")

        st.write(
            "Your plant is underperforming. "
            "Compare the data against healthy operation "
            "and identify the likely malfunction."
        )

        cases = {
            "Excessive condenser pressure": (
                {
                    **BASE,
                    "condenser_kpa": 40.0
                },
                "Condenser pressure is too high"
            ),

            "Turbine wear": (
                {
                    **BASE,
                    "eta_t": 65.0
                },
                "Turbine efficiency has fallen"
            ),

            "Reduced inlet temperature": (
                {
                    **BASE,
                    "inlet_c": 390.0
                },
                "Turbine inlet temperature is too low"
            )
        }

        if "fault" not in st.session_state:

            st.session_state.fault = "Turbine wear"

        if st.button("Generate a new fault"):

            st.session_state.fault = random.choice(
                list(cases)
            )

        fault_settings, correct_answer = cases[
            st.session_state.fault
        ]

        problem = solve(fault_settings)
        healthy = solve(BASE)

        data = pd.DataFrame({
            "Metric": [
                "Boiler pressure (kPa)",
                "Condenser pressure (kPa)",
                "Inlet temperature (°C)",
                "Turbine efficiency (%)",
                "Net power (MW)",
                "Cycle efficiency (%)"
            ],

            "Healthy": [
                BASE["boiler_kpa"],
                BASE["condenser_kpa"],
                BASE["inlet_c"],
                BASE["eta_t"],
                healthy["net_mw"],
                healthy["eta"]
            ],

            "Problem plant": [
                fault_settings["boiler_kpa"],
                fault_settings["condenser_kpa"],
                fault_settings["inlet_c"],
                fault_settings["eta_t"],
                problem["net_mw"],
                problem["eta"]
            ]
        })

        st.dataframe(
            data.round(2),
            hide_index=True,
            use_container_width=True
        )

        answer = st.radio(
            "Most likely fault",
            [
                "Condenser pressure is too high",
                "Turbine efficiency has fallen",
                "Turbine inlet temperature is too low"
            ],
            key="fault_answer"
        )

        if st.button(
            "Submit diagnosis",
            type="primary"
        ):

            if answer == correct_answer:

                record_mission(5)

                st.success(
                    "Correct! You identified the "
                    "underperforming component or condition."
                )

            else:

                st.error(
                    "Try again. Identify which parameter "
                    "changed from the healthy reference."
                )

    # --------------------------------------------------------
    # Mission 6 - Power Plant Operator
    # --------------------------------------------------------

    else:

        st.markdown(
            "### Power Plant Operator — Three Checkpoints"
        )

        st.write(
            "Operate a power plant through a changing "
            "daily demand cycle. Complete each stage "
            "before advancing."
        )

        stage = st.session_state.operator_stage

        targets = [
            (
                "Morning demand",
                "Generate at least 40 MW "
                "with flow ≤ 45 kg/s.",
                lambda q:
                    q["net_mw"] >= 40
                    and q["flow"] <= 45
            ),

            (
                "Peak demand",
                "Generate at least 55 MW "
                "with flow ≤ 60 kg/s.",
                lambda q:
                    q["net_mw"] >= 55
                    and q["flow"] <= 60
            ),

            (
                "Efficient night operation",
                "Achieve at least 36% efficiency "
                "with acceptable exhaust quality.",
                lambda q:
                    q["eta"] >= 36
                    and quality_ok(q)
            )
        ]

        if stage >= 3:

            st.progress(1.0)

            st.success(
                "Shift complete! "
                "You balanced energy demand, flow "
                "capacity and thermodynamic efficiency."
            )

            record_mission(6)

            if st.button("Restart operator shift"):

                st.session_state.operator_stage = 0
                st.rerun()

        else:

            title, description, test = targets[stage]

            st.progress(stage / 3)

            st.subheader(
                f"Checkpoint {stage+1}: {title}"
            )

            st.write(description)

            summary_metrics(r)

            if st.button(
                "Validate checkpoint",
                type="primary"
            ):

                if test(r):

                    st.session_state.operator_stage += 1

                    st.success(
                        "Checkpoint passed."
                    )

                    st.rerun()

                else:

                    st.error(
                        "Operating targets not satisfied. "
                        "Adjust the plant controls."
                    )


# ============================================================
# PAGE 3 - GUIDED PLANT TOUR
# ============================================================

elif page == "Guided plant tour":

    tour_components = [
        "Pump",
        "Boiler",
        "Turbine",
        "Condenser"
    ]

    descriptions = [
        (
            "1 → 2",
            "The pump raises the pressure of saturated "
            "liquid water. It consumes mechanical work.",
            r"w_p=h_2-h_1",
            r["wp"]
        ),

        (
            "2 → 3",
            "The boiler adds heat at approximately "
            "constant pressure, producing superheated steam.",
            r"q_{in}=h_3-h_2",
            r["qin"]
        ),

        (
            "3 → 4",
            "The turbine expands steam and produces "
            "shaft work. Irreversible expansion "
            "increases entropy.",
            r"w_t=h_3-h_4",
            r["wt"]
        ),

        (
            "4 → 1",
            "The condenser rejects heat and returns "
            "the working fluid to saturated liquid.",
            r"q_{out}=h_4-h_1",
            r["qout"]
        )
    ]

    step = st.session_state.tour_step

    st.progress((step+1)/4)

    st.subheader(
        f"Component {step+1} of 4: "
        f"{tour_components[step]}"
    )

    left, right = st.columns([1.3, 1])

    with left:

        st.plotly_chart(
            plant_figure(
                r,
                focus=tour_components[step]
            ),
            use_container_width=True
        )

    with right:

        state_range, description, equation, value = (
            descriptions[step]
        )

        st.markdown(
            f"**Thermodynamic states:** {state_range}"
        )

        st.write(description)

        st.latex(equation)

        st.metric(
            "Specific energy transfer",
            f"{value:.2f} kJ/kg"
        )

        with st.expander(
            "What happens to the working fluid?"
        ):

            st.write(
                "Compare the inlet and outlet pressure, "
                "enthalpy and temperature values on "
                "the Power Plant page."
            )

    back, forward = st.columns(2)

    with back:

        if st.button(
            "← Previous",
            disabled=step == 0
        ):

            st.session_state.tour_step -= 1
            st.rerun()

    with forward:

        if st.button(
            "Next component →",
            disabled=step == 3
        ):

            st.session_state.tour_step += 1
            st.rerun()

    if step == 3:

        st.success(
            "You have completed the Rankine cycle."
        )

        st.write(
            "Turbine work minus pump work equals "
            "net cycle work. It also equals heat "
            "input minus heat rejection."
        )

        st.plotly_chart(
            ts_figure(r),
            use_container_width=True
        )


# ============================================================
# PAGE 4 - COMPARISON
# ============================================================

elif page == "Compare":

    st.subheader("Compare Operating Strategies")

    c1, c2, c3 = st.columns(3)

    if c1.button("Save current as Case A"):

        st.session_state.case_a = (
            st.session_state.settings.copy()
        )

    if c2.button("Save current as Case B"):

        st.session_state.case_b = (
            st.session_state.settings.copy()
        )

    presets = {
        "Baseline": BASE,

        "Higher inlet temperature": {
            **BASE,
            "inlet_c": 550
        },

        "Low condenser pressure": {
            **BASE,
            "condenser_kpa": 5
        },

        "Ideal components": {
            **BASE,
            "eta_t": 100,
            "eta_p": 100
        },

        "Mission 3 example": {
            **BASE,
            "boiler_kpa": 12000,
            "condenser_kpa": 5,
            "inlet_c": 600,
            "flow": 50
        }
    }

    with c3:

        st.caption(
            "You can also compare preset configurations."
        )

    ca, cb = st.columns(2)

    with ca:

        preset_a = st.selectbox(
            "Case A",
            ["Saved A"] + list(presets),
            key="preset_a"
        )

        av = (
            st.session_state.case_a
            if preset_a == "Saved A"
            else presets[preset_a]
        )

    with cb:

        preset_b = st.selectbox(
            "Case B",
            ["Saved B"] + list(presets),
            key="preset_b"
        )

        bv = (
            st.session_state.case_b
            if preset_b == "Saved B"
            else presets[preset_b]
        )

    a = solve(av)
    b = solve(bv)

    metric_names = [
        "Efficiency (%)",
        "Net power (MW)",
        "Turbine power (MW)",
        "Pump input (MW)",
        "Heat input (MW)"
    ]

    values_a = [
        a["eta"],
        a["net_mw"],
        a["turbine_mw"],
        a["pump_mw"],
        a["heat_mw"]
    ]

    values_b = [
        b["eta"],
        b["net_mw"],
        b["turbine_mw"],
        b["pump_mw"],
        b["heat_mw"]
    ]

    changes = [
        100 * (y-x)/x if x else np.nan
        for x, y in zip(values_a, values_b)
    ]

    df = pd.DataFrame({
        "Metric": metric_names,
        "Case A": values_a,
        "Case B": values_b,
        "Change (%)": changes
    })

    st.dataframe(
        df.round(3),
        hide_index=True,
        use_container_width=True
    )

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Thermal efficiency (%)",
            "Net power (MW)"
        )
    )

    fig.add_trace(
        go.Bar(
            x=["A", "B"],
            y=[a["eta"], b["eta"]],
            marker_color=[CYAN, ORANGE],
            showlegend=False
        ),
        row=1,
        col=1
    )

    fig.add_trace(
        go.Bar(
            x=["A", "B"],
            y=[a["net_mw"], b["net_mw"]],
            marker_color=[CYAN, ORANGE],
            showlegend=False
        ),
        row=1,
        col=2
    )

    st.plotly_chart(
        chart_layout(fig, 360),
        use_container_width=True
    )

    st.subheader("Input Conditions")

    inputs = pd.DataFrame({
        "Parameter": list(LABELS.values()),
        "Case A": [av[k] for k in BASE],
        "Case B": [bv[k] for k in BASE]
    })

    st.dataframe(
        inputs.round(2),
        hide_index=True,
        use_container_width=True
    )

    st.caption(
        "When mass flow changes, the total power "
        "difference cannot be attributed only "
        "to cycle efficiency."
    )


# ============================================================
# PAGE 5 - FIVE INVESTIGATIONS
# ============================================================

elif page == "Investigations":

    st.subheader("Thermodynamic Investigations")

    st.write(
        "Each investigation varies one parameter "
        "while holding the others constant. "
        "Each sweep evaluates 20 operating points."
    )

    reference = st.radio(
        "Reference configuration",
        [
            "Baseline",
            "Current sidebar settings"
        ],
        horizontal=True
    )

    anchor = (
        BASE
        if reference == "Baseline"
        else st.session_state.settings
    )

    selected = st.selectbox(
        "Investigate",
        [
            "boiler_kpa",
            "condenser_kpa",
            "inlet_c",
            "eta_t",
            "flow"
        ],
        format_func=lambda k: LABELS[k]
    )

    @st.cache_data(show_spinner=False)
    def sweep(key, values_tuple):

        reference_settings = dict(
            zip(BASE, values_tuple)
        )

        xs = np.linspace(
            *LIMITS[key],
            20
        )

        rows = []

        for value in xs:

            vv = reference_settings.copy()
            vv[key] = float(value)

            try:

                result = solve(vv)

                rows.append({
                    "Input": value,
                    "Efficiency (%)": result["eta"],
                    "Net power (MW)": result["net_mw"],
                    "Exit quality": result["q"][3],
                    "Status": "OK"
                })

            except Exception as exc:

                rows.append({
                    "Input": value,
                    "Efficiency (%)": np.nan,
                    "Net power (MW)": np.nan,
                    "Exit quality": np.nan,
                    "Status": str(exc)[:80]
                })

        return pd.DataFrame(rows)

    reference_tuple = tuple(
        anchor[k]
        for k in BASE
    )

    result = sweep(
        selected,
        reference_tuple
    )

    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=(
            "Efficiency (%)",
            "Net power (MW)",
            "Exit quality"
        )
    )

    chart_variables = [
        ("Efficiency (%)", CYAN),
        ("Net power (MW)", ORANGE),
        ("Exit quality", GREEN)
    ]

    for i, (variable, color) in enumerate(
        chart_variables,
        1
    ):

        fig.add_trace(
            go.Scatter(
                x=result["Input"],
                y=result[variable],
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=3
                ),
                marker=dict(size=6),
                showlegend=False
            ),
            row=1,
            col=i
        )

    fig.add_hline(
        y=0.85,
        line_dash="dash",
        line_color=RED,
        row=1,
        col=3
    )

    fig.update_xaxes(
        title_text=LABELS[selected]
    )

    st.plotly_chart(
        chart_layout(fig, 400),
        use_container_width=True
    )

    valid = result["Status"] == "OK"

    st.caption(
        f"Valid points: {int(valid.sum())} / 20. "
        "Undefined quality can indicate single-phase "
        "exhaust rather than a failed cycle."
    )

    st.dataframe(
        result.round(4),
        hide_index=True,
        use_container_width=True
    )

    st.download_button(
        "Download Selected CSV",
        result.to_csv(index=False).encode(),
        f"investigation_{selected}.csv",
        "text/csv"
    )

    st.subheader("Export All Five Investigations")

    if st.button(
        "Prepare All Five Investigations"
    ):

        memory = io.BytesIO()

        with ZipFile(
            memory,
            "w",
            ZIP_DEFLATED
        ) as zf:

            keys = [
                "boiler_kpa",
                "condenser_kpa",
                "inlet_c",
                "eta_t",
                "flow"
            ]

            for key in keys:

                data = sweep(
                    key,
                    reference_tuple
                )

                zf.writestr(
                    f"{key}.csv",
                    data.to_csv(index=False)
                )

        st.session_state.all_sweeps_zip = (
            memory.getvalue()
        )

    if "all_sweeps_zip" in st.session_state:

        st.download_button(
            "Download All Five CSV Files",
            st.session_state.all_sweeps_zip,
            "rankinelab_investigations.zip",
            "application/zip"
        )

    st.info(
        "Engineering insight: increasing boiler "
        "pressure may improve efficiency while "
        "reducing turbine exhaust quality."
    )


# ============================================================
# PAGE 6 - VALIDATION
# ============================================================

else:

    st.subheader("Thermodynamic Validation")

    ideal_settings = {
        **st.session_state.settings,
        "eta_t": 100,
        "eta_p": 100
    }

    ideal = solve(ideal_settings)

    energy_residual = (
        r["qin"] -
        r["qout"] -
        r["wn"]
    )

    turbine_efficiency = (
        (r["H"][2] - r["H"][3]) /
        (r["H"][2] - r["h4s"])
        * 100
    )

    pump_efficiency = (
        (r["h2s"] - r["H"][0]) /
        (r["H"][1] - r["H"][0])
        * 100
    )

    carnot = 100 * (
        1 -
        (r["T"][0]+273.15) /
        (r["T"][2]+273.15)
    )

    checks = pd.DataFrame({
        "Check": [
            "First-law residual (kJ/kg)",
            "Turbine efficiency recovered (%)",
            "Pump efficiency recovered (%)",
            "Actual cycle efficiency (%)",
            "Loose Carnot bound (%)"
        ],

        "Value": [
            energy_residual,
            turbine_efficiency,
            pump_efficiency,
            r["eta"],
            carnot
        ]
    })

    st.dataframe(
        checks.round(8),
        hide_index=True,
        use_container_width=True
    )

    a, b = st.columns(2)

    a.metric(
        "Actual net power",
        f"{r['net_mw']:.2f} MW"
    )

    b.metric(
        "Ideal-component net power",
        f"{ideal['net_mw']:.2f} MW"
    )

    if abs(energy_residual) < 1e-6:

        st.success(
            "First-law energy balance closes "
            "to numerical precision."
        )

    else:

        st.error(
            "Energy balance requires investigation."
        )

    st.warning(
        "These are internal consistency checks, "
        "not independent numerical validation. "
        "Compare a full operating case against "
        "published steam tables or a separately "
        "solved reference problem."
    )

    st.markdown("### Governing Equations")

    st.latex(
        r"w_t=h_3-h_4,\quad "
        r"w_p=h_2-h_1"
    )

    st.latex(
        r"q_{in}=h_3-h_2,\quad "
        r"q_{out}=h_4-h_1"
    )

    st.latex(
        r"\eta_{th}="
        r"\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    st.latex(
        r"\dot W_{net}=\dot m\,w_{net}"
    )

    st.markdown("### Modeling Assumptions")

    st.write(
        "Steady-state operation; pure water; "
        "negligible kinetic and potential energy "
        "changes; no boiler or condenser pressure "
        "losses; saturated liquid at the pump inlet; "
        "specified isentropic equipment efficiencies."
    )

    st.caption(
        "Intermediate T–s pump and turbine paths "
        "use constant-efficiency approximations."
    )


# ============================================================
# APPLICATION FOOTER
# ============================================================

st.divider()

st.caption(
    "RankineLab | AME 310 Educational Simulation. "
    "Mission targets and the 0.85 exhaust-quality "
    "limit are illustrative engineering constraints, "
    "not universal plant specifications."
)
