"""RankineLab V9 | USC AME 310. Run with: streamlit run app.py"""

import io
import random
from dataclasses import replace, asdict
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from rankine_model import (
    Settings,
    solve,
    required_flow,
    state_rows,
    sweep,
    saturation_dome,
    cycle_paths,
)

# ============================================================
# RANKINELAB V9 - DESIGN SYSTEM
# ============================================================

st.set_page_config(
    page_title="RankineLab | Power Plant Academy",
    page_icon="⚡",
    layout="wide",
)

BG = "#09111F"
PANEL = "#122238"
EDGE = "#294561"
CYAN = "#61E3E8"
BLUE = "#78A9FF"
ORANGE = "#FFB16D"
GREEN = "#57DEB1"
INK = "#EDF6FF"

PARTS = ("Pump", "Boiler", "Turbine", "Condenser")

C = dict(zip(PARTS, (BLUE, ORANGE, GREEN, CYAN)))

LOCATIONS = (
    "Lower left",
    "Upper left",
    "Upper right",
    "Lower right",
)

LESSONS = {
    "Pump": (
        "Pressure rises",
        "The pump takes saturated liquid from condenser "
        "pressure to boiler pressure. It needs work input.",
        r"w_p=h_2-h_1",
        "Pumping liquid needs relatively little specific work.",
    ),
    "Boiler": (
        "Heat enters",
        "The boiler adds heat at high pressure until "
        "the working fluid reaches the superheated "
        "turbine inlet.",
        r"q_{in}=h_3-h_2",
        "More superheat can change efficiency, power, "
        "and turbine exit moisture.",
    ),
    "Turbine": (
        "Shaft work is produced",
        "Expanding steam releases enthalpy to the "
        "turbine shaft. Irreversibilities reduce useful work.",
        r"w_t=h_3-h_4",
        "Efficiency and exhaust quality must both "
        "be considered.",
    ),
    "Condenser": (
        "Waste heat leaves",
        "The condenser rejects heat at low pressure "
        "and returns the steam to saturated liquid.",
        r"q_{out}=h_4-h_1",
        "Condenser pressure depends partly on cooling "
        "conditions.",
    ),
}

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(
            ellipse at 85% 0%,
            #183854 0%,
            #09111f 53%
        );
        color: #edf6ff;
    }

    [data-testid="stSidebar"] {
        background: #0c192b;
        border-right: 1px solid #2c435d;
    }

    .block-container {
        max-width: 1420px;
        padding-top: 1.4rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3 {
        letter-spacing: -.035em;
    }

    [data-testid="stMetric"] {
        background: linear-gradient(
            140deg,
            #192f49,
            #112137
        );
        padding: 14px;
        border: 1px solid #335575;
        border-radius: 14px;
    }

    [data-testid="stMetricValue"] {
        color: #64e1eb;
        font-size: 1.7rem;
    }

    .stButton > button {
        border-radius: 12px;
        min-height: 2.9rem;
        font-weight: 700;
        border: 1px solid #3a5876;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(
            100deg,
            #316cda,
            #169ca9
        );
        border: 0;
    }

    .hero {
        border: 1px solid #37627c;
        background: linear-gradient(
            112deg,
            #193c60,
            #122238 72%
        );
        border-radius: 19px;
        padding: 26px 30px;
        margin: 4px 0 23px;
    }

    .hero h1 {
        color: #f4faff;
        font-size: clamp(30px, 4vw, 49px);
        margin: 8px 0;
    }

    .hero p {
        color: #b9cee2;
        margin: 0;
    }

    .kicker {
        color: #77e3ee;
        font-weight: 800;
        letter-spacing: .17em;
        font-size: 11px;
    }

    .pill {
        display: inline-block;
        padding: 6px 11px;
        border: 1px solid #3b6d82;
        border-radius: 25px;
        margin: 14px 6px 0 0;
        color: #9fe8ee;
        font-size: 11px;
        font-weight: 700;
    }

    .info-panel {
        border: 1px solid #324d69;
        background: #142740;
        border-radius: 15px;
        padding: 17px 20px;
        margin: 10px 0 18px;
    }

    .pipe {
        color: #66dce9;
        text-align: center;
        font-weight: 800;
        font-size: 26px;
        letter-spacing: 5px;
        margin: 1px 0 9px;
    }

    .cycle-side {
        height: 90px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #73dce9;
        font-size: 36px;
        font-weight: 800;
    }

    .cycle-mid {
        height: 90px;
        text-align: center;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        color: #ddebf5;
        background: #102239;
        border: 1px solid #2b4a64;
        border-radius: 13px;
    }

    [data-testid="stAlert"] {
        border-radius: 11px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# SESSION STATE
# ============================================================

DEFAULTS = {
    "settings": Settings(),
    "case_a": Settings(),
    "case_b": replace(Settings(), inlet_c=550),
    "completed": set(),
    "board": [None] * 4,
    "selected": None,
    "tour": 0,
    "fault": 0,
    "shift": 0,
    "lesson_open": None,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ============================================================
# EDUCATIONAL POP-UPS
# ============================================================

@st.dialog("Engineering insight", width="large")
def teaching(part):
    title, desc, equation, takeaway = LESSONS[part]

    st.caption(part.upper() + " / COMPONENT EXPLAINED")
    st.header(title)
    st.write(desc)
    st.latex(equation)

    st.info("**What you learned:** " + takeaway)

    if st.button(
        "Continue learning",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


@st.dialog("Mission accomplished", width="large")
def success(title, insight):
    st.header("🏆 " + title)
    st.success("Engineering requirements satisfied")
    st.subheader("What you learned")
    st.write(insight)

    if st.button(
        "Back to the lab",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


def win(number, title, insight):
    st.session_state.completed.add(number)
    success(title, insight)

# ============================================================
# PLOTLY CHART STYLING
# ============================================================

def style(fig, height=410):
    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=INK),
        margin=dict(
            l=35,
            r=22,
            t=40,
            b=40,
        ),
        xaxis=dict(gridcolor="#263d55"),
        yaxis=dict(gridcolor="#263d55"),
        legend=dict(
            orientation="h",
            y=-.23,
        ),
    )
    return fig

# ============================================================
# CORRECT RANKINE POWER PLANT SCHEMATIC
# ============================================================

def schematic(r=None, focus=None):
    """
    Correct flow:
    Pump (bottom left)
      -> Boiler (top left)
      -> Turbine (top right)
      -> Condenser (bottom right)
      -> Pump.
    """

    xy = [
        (1, 1),
        (1, 5),
        (9, 5),
        (9, 1),
    ]

    fig = go.Figure()

    # Connected flow lines
    for i in range(4):
        a = xy[i]
        b = xy[(i + 1) % 4]

        fig.add_trace(
            go.Scatter(
                x=[a[0], b[0]],
                y=[a[1], b[1]],
                mode="lines",
                line=dict(
                    color="#228ca4",
                    width=12,
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

        fig.add_annotation(
            x=(a[0] + b[0]) / 2,
            y=(a[1] + b[1]) / 2,
            text=["▲", "▶", "▼", "◀"][i],
            showarrow=False,
            font=dict(
                color=CYAN,
                size=23,
            ),
        )

    # Four components
    for i, (xx, yy) in enumerate(xy):
        name = PARTS[i]
        on = focus is None or focus == i

        fig.add_shape(
            type="rect",
            x0=xx - 1.35,
            x1=xx + 1.35,
            y0=yy - .65,
            y1=yy + .65,
            fillcolor=(
                C[name] if on else "#20324a"
            ),
            line=dict(
                color="#c5f0fa",
                width=2,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy + .12,
            text="<b>" + name.upper() + "</b>",
            showarrow=False,
            font=dict(
                color=(
                    "#0b2238" if on else INK
                ),
                size=15,
            ),
        )

        fig.add_annotation(
            x=xx,
            y=yy - .31,
            text=[
                "1 → 2",
                "2 → 3",
                "3 → 4",
                "4 → 1",
            ][i],
            showarrow=False,
            font=dict(
                color=(
                    "#0b2238" if on else INK
                ),
                size=11,
            ),
        )

    fig.add_annotation(
        x=5,
        y=3.45,
        text="<b>RANKINE POWER CYCLE</b>",
        showarrow=False,
        font=dict(
            color=INK,
            size=20,
        ),
    )

    if r is not None:
        fig.add_annotation(
            x=5,
            y=2.85,
            text=(
                f"{r.net_power_mw:.2f} MW"
                f"  /  {r.efficiency:.2%}"
            ),
            showarrow=False,
            font=dict(
                color=CYAN,
                size=15,
            ),
        )

    fig.update_layout(
        height=410,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        margin=dict(
            l=10,
            r=10,
            t=10,
            b=10,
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
        showlegend=False,
        dragmode=False,
    )

    return fig

# ============================================================
# T-S DIAGRAM
# ============================================================

@st.cache_data(show_spinner=False)
def dome():
    return saturation_dome(105)


@st.cache_data(show_spinner=False)
def paths(settings):
    return cycle_paths(settings, 30)


def ts_plot(settings, result):
    fig = go.Figure()
    d = dome()

    for index, label in [
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ]:
        fig.add_trace(
            go.Scatter(
                x=[p[index] for p in d],
                y=[p[2] for p in d],
                mode="lines",
                name=label,
                line=dict(
                    color="#4c90a8",
                    width=2,
                ),
            )
        )

    try:
        for name, points in paths(settings).items():
            fig.add_trace(
                go.Scatter(
                    x=[p[0] for p in points],
                    y=[p[1] for p in points],
                    mode="lines",
                    name=name,
                    line=dict(
                        color=C[name],
                        width=3,
                    ),
                )
            )

    except (ValueError, RuntimeError) as exc:
        st.caption(
            "Intermediate process path unavailable: "
            + str(exc)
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
            mode="markers+text",
            text=["1", "2", "3", "4"],
            textposition="top right",
            name="States",
            marker=dict(
                size=9,
                color="#ffffff",
            ),
        )
    )

    fig.update_xaxes(
        title="Specific entropy (kJ/kg·K)"
    )
    fig.update_yaxes(
        title="Temperature (°C)"
    )

    return style(fig, 410)

# ============================================================
# PERFORMANCE METRICS
# ============================================================

def metrics(r):
    quality = r.states[3].quality

    items = [
        (
            "NET POWER",
            f"{r.net_power_mw:.2f} MW",
        ),
        (
            "EFFICIENCY",
            f"{r.efficiency*100:.2f}%",
        ),
        (
            "TURBINE",
            f"{r.turbine_power_mw:.2f} MW",
        ),
        (
            "BACK-WORK",
            f"{r.back_work_ratio*100:.2f}%",
        ),
        (
            "EXHAUST",
            (
                f"x = {quality:.3f}"
                if quality is not None
                else "Single-phase"
            ),
        ),
    ]

    for col, (label, val) in zip(
        st.columns(5),
        items,
    ):
        col.metric(label, val)

# ============================================================
# SIDEBAR AND OPERATING CONTROLS
# ============================================================

def plant_controls():
    current = st.session_state.settings

    st.sidebar.markdown(
        "<span class='kicker'>USC · AME 310</span>",
        unsafe_allow_html=True,
    )

    st.sidebar.title("⚡ RANKINELAB")

    page = st.sidebar.radio(
        "Navigation",
        [
            "Control Room",
            "Build the Plant",
            "Mission Academy",
            "Guided Tour",
            "Compare",
            "Investigations",
            "Validation",
        ],
        label_visibility="collapsed",
    )

    st.sidebar.divider()

    with st.sidebar.expander(
        "OPERATING CONTROLS",
        expanded=page == "Control Room",
    ):

        with st.form("controls"):
            boiler = st.number_input(
                "Boiler pressure (kPa)",
                3000.,
                15000.,
                float(current.boiler_kpa),
                100.,
            )

            condenser = st.number_input(
                "Condenser pressure (kPa)",
                5.,
                50.,
                float(current.condenser_kpa),
                .5,
            )

            inlet = st.number_input(
                "Turbine inlet (°C)",
                360.,
                600.,
                float(current.inlet_c),
                5.,
            )

            flow = st.number_input(
                "Steam flow (kg/s)",
                1.,
                200.,
                float(current.flow_kg_s),
                1.,
            )

            turbine = st.slider(
                "Turbine efficiency (%)",
                60,
                100,
                int(current.turbine_eff * 100),
            )

            pump = st.slider(
                "Pump efficiency (%)",
                60,
                100,
                int(current.pump_eff * 100),
            )

            apply = st.form_submit_button(
                "Apply & recalculate",
                type="primary",
                use_container_width=True,
            )

            if apply:
                new = Settings(
                    boiler,
                    condenser,
                    inlet,
                    flow,
                    turbine / 100,
                    pump / 100,
                )

                try:
                    solve(new)
                    st.session_state.settings = new
                    st.rerun()

                except (
                    ValueError,
                    RuntimeError,
                ) as exc:
                    st.error(str(exc))

        if st.button(
            "Reset baseline",
            use_container_width=True,
        ):
            st.session_state.settings = Settings()
            st.rerun()

    st.sidebar.progress(
        len(st.session_state.completed) / 6,
        text=(
            "Academy progress: "
            f"{len(st.session_state.completed)}/6"
        ),
    )

    st.sidebar.caption(
        "Real-water steam properties · IAPWS-IF97"
    )

    return page


page = plant_controls()

try:
    x = st.session_state.settings
    r = solve(x)

except (ValueError, RuntimeError) as exc:
    st.error(
        "Plant cannot run at these conditions: "
        + str(exc)
    )
    st.stop()

# ============================================================
# MAIN WEBSITE HEADER
# ============================================================

st.markdown(
    """
    <div class='hero'>
        <span class='kicker'>
            RANKINELAB / VIRTUAL POWER PLANT ACADEMY
        </span>

        <h1>Engineer the power of steam.</h1>

        <p>
            Operate your plant, build the Rankine cycle,
            run experiments, and solve six engineering missions.
        </p>

        <span class='pill'>STEAM PROPERTY MODEL</span>
        <span class='pill'>FOUR-STATE CYCLE</span>
        <span class='pill'>SIX MISSIONS</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# PAGE 1: CONTROL ROOM
# ============================================================

if page == "Control Room":

    st.subheader(
        "Live performance dashboard"
    )

    metrics(r)

    for warning in r.warnings:
        st.warning(warning)

    left, right = st.columns([1.1, 1])

    with left:
        st.markdown(
            "#### Working-fluid flow"
        )

        st.plotly_chart(
            schematic(r),
            use_container_width=True,
            config={
                "displayModeBar": False
            },
        )

    with right:
        st.markdown(
            "#### Temperature–entropy diagram"
        )

        st.plotly_chart(
            ts_plot(x, r),
            use_container_width=True,
        )

    st.markdown(
        "#### Understand each machine"
    )

    for col, part in zip(
        st.columns(4),
        PARTS,
    ):
        if col.button(
            "Explore " + part,
            key="learn_" + part,
            use_container_width=True,
        ):
            teaching(part)

    st.markdown(
        "#### State properties"
    )

    df = pd.DataFrame(
        state_rows(r)
    ).rename(
        columns={
            "number": "State",
            "pressure_kpa": "P (kPa)",
            "temperature_c": "T (°C)",
            "enthalpy_kj_kg": "h (kJ/kg)",
            "entropy_kj_kgk": "s (kJ/kg·K)",
            "quality": "Quality x",
            "phase": "Phase",
        }
    )

    st.dataframe(
        df.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Download four states CSV",
        df.to_csv(index=False),
        "rankine_states.csv",
        "text/csv",
    )

    cols = st.columns(4)

    for col, title, val in zip(
        cols,
        [
            "Heat added",
            "Heat rejected",
            "Turbine work",
            "Pump input",
        ],
        [
            r.heat_in_mw,
            r.heat_out_mw,
            r.turbine_power_mw,
            r.pump_power_mw,
        ],
    ):
        col.metric(
            title,
            f"{val:.2f} MW",
        )

    with st.expander(
        "Steam needed for a target net power"
    ):
        target = st.number_input(
            "Target net MW",
            1.,
            200.,
            45.,
            1.,
        )

        needed = required_flow(
            target,
            x,
        )

        st.metric(
            "Required flow",
            f"{needed:.2f} kg/s",
        )

        if needed > 200:
            st.warning(
                "Required flow exceeds the "
                "configured model range."
            )

# ============================================================
# PAGE 2: BUILD THE PLANT
# ============================================================

elif page == "Build the Plant":

    st.caption(
        "MISSION 04 · INTERACTIVE POWER PLANT CONSTRUCTION"
    )

    st.header(
        "Assemble the actual Rankine cycle"
    )

    st.write(
        "Select a component from the equipment tray, "
        "then click the blank machine position on the "
        "cycle to install it. Each position is an "
        "interactive part of the diagram, not a "
        "separate drag list."
    )

    # --------------------------------------------------------
    # EQUIPMENT TRAY
    # --------------------------------------------------------

    st.markdown(
        "#### 1 / Choose a component"
    )

    tray = st.columns(4)

    for col, part in zip(tray, PARTS):

        installed = (
            part in st.session_state.board
        )

        label = (
            ("✓ " if installed else "＋ ")
            + part
        )

        if col.button(
            label,
            key="tray_" + part,
            disabled=installed,
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.selected == part
                else "secondary"
            ),
        ):
            st.session_state.selected = part
            st.rerun()

    if st.session_state.selected:

        st.info(
            f"Selected: **{st.session_state.selected}**. "
            "Click one of the four machine positions "
            "below to install it."
        )

    else:

        st.caption(
            "Select an available component above, "
            "then choose a machine position."
        )

    # --------------------------------------------------------
    # INTERACTIVE CYCLE DIAGRAM
    # --------------------------------------------------------

    st.markdown(
        "#### 2 / Complete the closed-loop schematic"
    )

    st.markdown(
        """
        <div class='info-panel'>
            <span class='kicker'>
                RANKINE CYCLE · CLOCKWISE FLOW
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    def slot(index):

        name = st.session_state.board[index]

        display = (
            name.upper()
            if name
            else "+ INSTALL COMPONENT"
        )

        state = [
            "STATE 1 → 2",
            "STATE 2 → 3",
            "STATE 3 → 4",
            "STATE 4 → 1",
        ][index]

        st.caption(
            f"POSITION {index+1:02d} · "
            f"{LOCATIONS[index].upper()} · "
            f"{state}"
        )

        if st.button(
            display,
            key=f"direct_slot_{index}",
            use_container_width=True,
            type=(
                "primary"
                if name
                else "secondary"
            ),
        ):

            if st.session_state.selected:

                new_part = (
                    st.session_state.selected
                )

                st.session_state.board = [
                    None if item == new_part else item
                    for item in st.session_state.board
                ]

                st.session_state.board[index] = new_part

                st.session_state.selected = None

                st.rerun()

            elif name:

                st.session_state.board[index] = None

                st.rerun()

            else:

                st.toast(
                    "Select a component "
                    "from the tray first."
                )

    # The layout below follows the actual flow:
    #
    #       BOILER ---> TURBINE
    #         ^           |
    #         |           v
    #        PUMP <--- CONDENSER
    #
    # Slot positions match this exact layout.

    top = st.columns([1, 1, 1])

    with top[0]:
        slot(1)

    with top[1]:
        st.markdown(
            "<div class='pipe'>━━━━━━ ➜</div>",
            unsafe_allow_html=True,
        )

    with top[2]:
        slot(2)

    middle = st.columns([1, 2, 1])

    with middle[0]:
        st.markdown(
            "<div class='cycle-side'>↑</div>",
            unsafe_allow_html=True,
        )

    with middle[1]:

        filled = sum(
            part is not None
            for part in st.session_state.board
        )

        st.markdown(
            f"""
            <div class='cycle-mid'>
                <b>STEAM POWER CYCLE</b>
                <span style='color:#8bb4d2;font-size:13px'>
                    {filled} / 4 machines installed
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with middle[2]:
        st.markdown(
            "<div class='cycle-side'>↓</div>",
            unsafe_allow_html=True,
        )

    bottom = st.columns([1, 1, 1])

    with bottom[0]:
        slot(0)

    with bottom[1]:
        st.markdown(
            "<div class='pipe'>⬅ ━━━━━━</div>",
            unsafe_allow_html=True,
        )

    with bottom[2]:
        slot(3)

    st.caption(
        "Click an installed machine when no tray "
        "component is selected to remove it. "
        "To replace one, select another part first."
    )

    # --------------------------------------------------------
    # VERIFY AND RESET
    # --------------------------------------------------------

    b1, b2 = st.columns([3, 1])

    if b1.button(
        "VERIFY POWER PLANT",
        type="primary",
        use_container_width=True,
    ):

        board = st.session_state.board

        if any(
            part is None
            for part in board
        ):

            st.error(
                "Install all four machines before "
                "verifying your plant."
            )

        elif board == list(PARTS):

            win(
                4,
                "Cycle assembled correctly",
                "Steam leaves the condenser as saturated "
                "liquid, passes through the pump and boiler, "
                "expands through the turbine, then condenses "
                "and returns to state 1. You connected all "
                "four energy-transfer processes in their "
                "correct order.",
            )

        else:

            number = sum(
                a == b
                for a, b in zip(
                    board,
                    PARTS,
                )
            )

            st.warning(
                f"{number} of 4 positions are correct. "
                "Hint: liquid from the condenser enters "
                "the pump before the boiler. Select a "
                "placed machine to remove it and revise "
                "the cycle."
            )

    if b2.button(
        "Reset build",
        use_container_width=True,
    ):

        st.session_state.board = [None] * 4

        st.session_state.selected = None

        st.rerun()

    if 4 in st.session_state.completed:

        st.success(
            "Mission complete! Explore what each "
            "component contributes."
        )

        for col, part in zip(
            st.columns(4),
            PARTS,
        ):

            if col.button(
                "Lesson: " + part,
                key="post_" + part,
                use_container_width=True,
            ):

                teaching(part)

# ============================================================
# PAGE 3: SIX MISSIONS
# ============================================================

elif page == "Mission Academy":

    st.header(
        "Engineering mission academy"
    )

    challenges = [
        "Power delivery",
        "Improve efficiency",
        "Balanced optimization",
        "Build the plant",
        "Fault detective",
        "Operator shift",
    ]

    for row in (0, 3):

        cols = st.columns(3)

        for i, col in enumerate(cols, row):

            status = (
                "COMPLETE ✓"
                if i + 1 in st.session_state.completed
                else "READY"
            )

            col.markdown(
                f"""
                <div class='info-panel'>
                    <span class='kicker'>
                        MISSION {i+1:02d} · {status}
                    </span>
                    <h4>{challenges[i]}</h4>
                </div>
                """,
                unsafe_allow_html=True,
            )

    choice = st.selectbox(
        "Choose challenge",
        range(1, 7),
        format_func=lambda n: (
            f"{n:02d} · {challenges[n-1]}"
        ),
    )

    # --------------------------------------------------------
    # CONSTRUCTION MISSION
    # --------------------------------------------------------

    if choice == 4:

        st.info(
            "Use **Build the Plant** in the sidebar. "
            "The build mission has four clickable "
            "positions in the flow diagram."
        )

    # --------------------------------------------------------
    # POWER, EFFICIENCY, OPTIMIZATION
    # --------------------------------------------------------

    elif choice in (1, 2, 3):

        q = r.states[3].quality

        dry = (
            q is None or q >= .85
        )

        checks = {
            1: [
                (
                    "Net power at least 45 MW",
                    r.net_power_mw >= 45,
                ),
                (
                    "Steam flow no more than 55 kg/s",
                    x.flow_kg_s <= 55,
                ),
            ],

            2: [
                (
                    "Thermal efficiency at least 36%",
                    r.efficiency >= .36,
                ),
                (
                    "Exit quality at least 0.85 "
                    "or superheated",
                    dry,
                ),
            ],

            3: [
                (
                    "Power at least 45 MW",
                    r.net_power_mw >= 45,
                ),
                (
                    "Efficiency at least 36%",
                    r.efficiency >= .36,
                ),
                (
                    "Exhaust quality acceptable",
                    dry,
                ),
                (
                    "Flow at most 60 kg/s",
                    x.flow_kg_s <= 60,
                ),
            ],
        }[choice]

        metrics(r)

        st.subheader(
            "Performance targets"
        )

        for text, ok in checks:

            st.write(
                ("✅ " if ok else "⬜ ") + text
            )

        if st.button(
            "Check mission targets",
            type="primary",
        ):

            if all(
                v for _, v in checks
            ):

                why = {
                    1: (
                        "Power output is specific net work "
                        "multiplied by steam mass flow. "
                        "A flow cap creates a genuine "
                        "operating limit."
                    ),

                    2: (
                        "Thermal efficiency must be "
                        "balanced against turbine exhaust "
                        "moisture, not optimized in isolation."
                    ),

                    3: (
                        "Good operation requires meeting "
                        "output, efficiency, moisture and "
                        "resource limits simultaneously."
                    ),
                }[choice]

                win(
                    choice,
                    "Challenge passed",
                    why,
                )

            else:

                st.error(
                    "Not all conditions are met. "
                    "Adjust the controls in the sidebar "
                    "and try again."
                )

    # --------------------------------------------------------
    # FAULT DETECTIVE
    # --------------------------------------------------------

    elif choice == 5:

        scenarios = [
            (
                "Turbine degradation",
                replace(
                    Settings(),
                    turbine_eff=.65,
                ),
                "Turbine efficiency fell",
            ),

            (
                "High back pressure",
                replace(
                    Settings(),
                    condenser_kpa=40,
                ),
                "Condenser pressure rose",
            ),

            (
                "Reduced superheat",
                replace(
                    Settings(),
                    inlet_c=390,
                ),
                "Inlet temperature fell",
            ),
        ]

        if st.button(
            "New fault scenario"
        ):

            st.session_state.fault = (
                random.randrange(3)
            )

            st.rerun()

        _, bad, answer = scenarios[
            st.session_state.fault
        ]

        base = solve(Settings())

        observed = solve(bad)

        st.dataframe(
            pd.DataFrame({
                "Reading": [
                    "Condenser kPa",
                    "Turbine inlet °C",
                    "Turbine efficiency %",
                    "Net power MW",
                    "Thermal efficiency %",
                ],

                "Reference": [
                    10,
                    480,
                    85,
                    base.net_power_mw,
                    base.efficiency * 100,
                ],

                "Faulty": [
                    bad.condenser_kpa,
                    bad.inlet_c,
                    bad.turbine_eff * 100,
                    observed.net_power_mw,
                    observed.efficiency * 100,
                ],
            }).round(3),

            hide_index=True,
            use_container_width=True,
        )

        guess = st.radio(
            "Identify the changed condition",
            [
                a[2]
                for a in scenarios
            ],
        )

        if st.button(
            "Submit diagnosis",
            type="primary",
        ):

            if guess == answer:

                win(
                    5,
                    "Fault correctly identified",
                    "Compare sensor readings with a "
                    "baseline and connect the changed "
                    "parameter to reduced cycle performance.",
                )

            else:

                st.error(
                    "Look for the changed operating "
                    "parameter, then connect it to "
                    "the performance loss."
                )

    # --------------------------------------------------------
    # OPERATOR SHIFT
    # --------------------------------------------------------

    else:

        stages = [
            (
                "Morning demand",
                40,
                45,
                0,
            ),

            (
                "Peak demand",
                55,
                60,
                0,
            ),

            (
                "Efficiency shift",
                0,
                70,
                .36,
            ),
        ]

        step = st.session_state.shift

        if step >= 3:

            st.success(
                "Shift complete. All three operating "
                "objectives satisfied."
            )

            if st.button(
                "Restart shift"
            ):

                st.session_state.shift = 0

                st.rerun()

        else:

            name, power, maxflow, eff = (
                stages[step]
            )

            st.progress(
                step / 3,
                text=(
                    f"CHECKPOINT {step+1} OF 3"
                    f" · {name}"
                ),
            )

            st.write(
                f"Flow ≤ {maxflow} kg/s. "
                + (
                    f"Net power ≥ {power} MW."
                    if eff == 0
                    else (
                        f"Efficiency ≥ {eff:.0%}; "
                        "exhaust quality ≥ 0.85 "
                        "or superheated."
                    )
                )
            )

            metrics(r)

            q = r.states[3].quality

            ok = (
                x.flow_kg_s <= maxflow
                and (
                    r.net_power_mw >= power
                    if eff == 0
                    else (
                        r.efficiency >= eff
                        and (
                            q is None or q >= .85
                        )
                    )
                )
            )

            if st.button(
                "Validate checkpoint",
                type="primary",
            ):

                if ok:

                    st.session_state.shift += 1

                    if st.session_state.shift == 3:
                        st.session_state.completed.add(6)

                    success(
                        "Checkpoint passed",
                        "Operating targets change over "
                        "a shift. Adjusting thermodynamic "
                        "inputs can meet demand while "
                        "respecting flow and cycle limitations.",
                    )

                else:

                    st.error(
                        "The current plant settings "
                        "do not satisfy this checkpoint."
                    )

# ============================================================
# PAGE 4: GUIDED TOUR
# ============================================================

elif page == "Guided Tour":

    i = st.session_state.tour
    part = PARTS[i]

    st.caption(
        f"GUIDED JOURNEY · STAGE {i+1}/4"
    )

    st.header(part)

    st.progress(
        (i+1) / 4
    )

    a, b = st.columns([1.1, 1])

    with a:

        st.plotly_chart(
            schematic(r, focus=i),
            use_container_width=True,
            config={
                "displayModeBar": False
            },
        )

    with b:

        title, desc, eq, learning = (
            LESSONS[part]
        )

        st.subheader(title)
        st.write(desc)
        st.latex(eq)

        st.info(
            "**What you learned:** "
            + learning
        )

        if st.button(
            "Open learning pop-up",
            use_container_width=True,
        ):
            teaching(part)

    left, right = st.columns(2)

    if left.button(
        "← Previous",
        disabled=i == 0,
        use_container_width=True,
    ):

        st.session_state.tour -= 1
        st.rerun()

    if right.button(
        "Next →",
        disabled=i == 3,
        use_container_width=True,
    ):

        st.session_state.tour += 1
        st.rerun()

    if i == 3:

        st.success(
            "Tour complete: the four components "
            "form a closed steady-flow energy "
            "conversion cycle."
        )

# ============================================================
# PAGE 5: COMPARE STRATEGIES
# ============================================================

elif page == "Compare":

    st.header(
        "Compare operating strategies"
    )

    aa, bb = st.columns(2)

    if aa.button(
        "Save current as A",
        use_container_width=True,
    ):

        st.session_state.case_a = x
        st.rerun()

    if bb.button(
        "Save current as B",
        use_container_width=True,
    ):

        st.session_state.case_b = x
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

        "Mission optimization": Settings(
            12000,
            5,
            600,
            50,
            .85,
            .85,
        ),
    }

    name_a = aa.selectbox(
        "Case A",
        list(presets),
        index=0,
    )

    name_b = bb.selectbox(
        "Case B",
        list(presets),
        index=1,
    )

    sa = presets[name_a]
    sb = presets[name_b]

    ra = solve(sa)
    rb = solve(sb)

    data = [
        (
            "Net power (MW)",
            ra.net_power_mw,
            rb.net_power_mw,
        ),

        (
            "Thermal efficiency (%)",
            ra.efficiency * 100,
            rb.efficiency * 100,
        ),

        (
            "Specific net work (kJ/kg)",
            ra.net_work,
            rb.net_work,
        ),

        (
            "Heat supplied (MW)",
            ra.heat_in_mw,
            rb.heat_in_mw,
        ),

        (
            "Back-work ratio (%)",
            ra.back_work_ratio * 100,
            rb.back_work_ratio * 100,
        ),

        (
            "Steam flow (kg/s)",
            sa.flow_kg_s,
            sb.flow_kg_s,
        ),
    ]

    st.dataframe(
        pd.DataFrame([
            {
                "Metric": label,
                "A": a,
                "B": b,
                "Relative change (%)": (
                    100 * (b-a) / a
                    if a else None
                ),
            }
            for label, a, b in data
        ]).round(3),

        hide_index=True,
        use_container_width=True,
    )

    f = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[
            "Thermal efficiency (%)",
            "Net power (MW)",
        ],
    )

    pairs = [
        [
            ra.efficiency * 100,
            rb.efficiency * 100,
        ],

        [
            ra.net_power_mw,
            rb.net_power_mw,
        ],
    ]

    for j, vals in enumerate(pairs, 1):

        f.add_trace(
            go.Bar(
                x=["A", "B"],
                y=vals,
                marker_color=[
                    BLUE,
                    ORANGE,
                ],
                showlegend=False,
            ),
            row=1,
            col=j,
        )

    st.plotly_chart(
        style(f, 330),
        use_container_width=True,
    )

    st.info(
        "Power output depends on both specific "
        "work and flow. Compare percentages and "
        "megawatts separately."
    )

    st.dataframe(
        pd.DataFrame({
            "Input": list(asdict(sa)),
            "A": list(asdict(sa).values()),
            "B": list(asdict(sb).values()),
        }),
        hide_index=True,
        use_container_width=True,
    )

# ============================================================
# PAGE 6: FIVE INVESTIGATIONS
# ============================================================

elif page == "Investigations":

    st.header(
        "Five engineering investigations"
    )

    st.write(
        "Each investigation changes one input "
        "while holding the other inputs constant. "
        "Export the data and interpret the physics "
        "in your report."
    )

    reference = st.radio(
        "Reference cycle",
        [
            "Baseline",
            "Current settings",
        ],
        horizontal=True,
    )

    base = (
        Settings()
        if reference == "Baseline"
        else x
    )

    studies = {
        "Boiler pressure (kPa)": (
            "boiler_kpa",
            3000,
            15000,
        ),

        "Condenser pressure (kPa)": (
            "condenser_kpa",
            5,
            50,
        ),

        "Turbine inlet temperature (°C)": (
            "inlet_c",
            360,
            600,
        ),

        "Turbine isentropic efficiency": (
            "turbine_eff",
            .60,
            1.,
        ),

        "Steam mass flow (kg/s)": (
            "flow_kg_s",
            10,
            100,
        ),
    }

    label = st.selectbox(
        "Study",
        list(studies),
    )

    key, lo, hi = studies[label]

    df = pd.DataFrame(
        sweep(
            base,
            key,
            lo,
            hi,
            25,
        )
    )

    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=[
            "Efficiency (%)",
            "Net power (MW)",
            "Turbine exit quality",
        ],
    )

    chart_vars = [
        ("efficiency_pct", CYAN),
        ("net_power_mw", ORANGE),
        ("exit_quality", GREEN),
    ]

    for i, (col, color) in enumerate(
        chart_vars,
        1,
    ):

        fig.add_trace(
            go.Scatter(
                x=df.input,
                y=df[col],
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=3,
                ),
                marker=dict(size=5),
                showlegend=False,
            ),
            row=1,
            col=i,
        )

        fig.update_xaxes(
            title_text=label,
            row=1,
            col=i,
        )

    fig.add_hline(
        y=.85,
        line_dash="dash",
        line_color="#ff7791",
        row=1,
        col=3,
    )

    st.plotly_chart(
        style(fig, 390),
        use_container_width=True,
    )

    st.dataframe(
        df.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.caption(
        f"Valid solutions: "
        f"{(df.status == 'OK').sum()}/25. "
        "Missing quality indicates single-phase "
        "steam or invalid settings; inspect Status."
    )

    st.download_button(
        "Download this study",
        df.to_csv(index=False),
        f"{key}.csv",
        "text/csv",
    )

    with st.expander(
        "Engineering interpretation"
    ):

        notes = {
            "boiler_kpa": (
                "Boiler pressure can raise efficiency "
                "while changing turbine exhaust quality."
            ),

            "condenser_kpa": (
                "Increasing back pressure usually "
                "reduces turbine expansion work."
            ),

            "inlet_c": (
                "Inlet superheat changes heat input, "
                "turbine work and exit moisture."
            ),

            "turbine_eff": (
                "Lower turbine efficiency reduces "
                "work recovered from a given pressure drop."
            ),

            "flow_kg_s": (
                "At fixed state conditions, changing "
                "mass flow scales total power but not "
                "thermal efficiency."
            ),
        }

        st.write(
            notes[key]
        )

    payload = io.BytesIO()

    with ZipFile(
        payload,
        "w",
        ZIP_DEFLATED,
    ) as z:

        for field, aa, bb in studies.values():

            z.writestr(
                field + ".csv",
                pd.DataFrame(
                    sweep(
                        base,
                        field,
                        aa,
                        bb,
                        25,
                    )
                ).to_csv(index=False),
            )

    st.download_button(
        "Download all five CSVs",
        payload.getvalue(),
        "rankinelab_five_studies.zip",
        "application/zip",
    )

# ============================================================
# PAGE 7: VALIDATION
# ============================================================

else:

    st.header(
        "Physical and numerical validation"
    )

    ideal = solve(
        replace(
            x,
            turbine_eff=1,
            pump_eff=1,
        )
    )

    h = [
        s.enthalpy_kj_kg
        for s in r.states
    ]

    recovered_t = (
        (h[2] - h[3])
        /
        (h[2] - r.turbine_isentropic_h)
    )

    recovered_p = (
        (r.pump_isentropic_h - h[0])
        /
        (h[1] - h[0])
    )

    checks = [
        (
            "First-law closure",
            abs(r.energy_residual) < 1e-7,
            r.energy_residual,
            "kJ/kg",
        ),

        (
            "Turbine isentropic efficiency",
            abs(recovered_t - x.turbine_eff) < 1e-7,
            recovered_t * 100,
            "%",
        ),

        (
            "Pump isentropic efficiency",
            abs(recovered_p - x.pump_eff) < 1e-7,
            recovered_p * 100,
            "%",
        ),

        (
            "Efficiency below a loose Carnot bound",
            r.efficiency < r.carnot_limit,
            r.carnot_limit * 100,
            "% bound",
        ),

        (
            "Ideal component efficiency >= actual",
            ideal.efficiency + 1e-8 >= r.efficiency,
            ideal.efficiency * 100,
            "% ideal",
        ),
    ]

    st.dataframe(
        pd.DataFrame([
            {
                "Check": name,
                "Result": (
                    "PASS" if ok else "REVIEW"
                ),
                "Value": value,
                "Unit": unit,
            }
            for name, ok, value, unit in checks
        ]).round(7),

        hide_index=True,
        use_container_width=True,
    )

    if all(
        c[1] for c in checks
    ):

        st.success(
            "Internal thermodynamic consistency "
            "checks passed for this operating point."
        )

    else:

        st.error(
            "At least one internal consistency "
            "check requires investigation."
        )

    st.warning(
        "Internal checks do not replace independent "
        "steam-table comparisons or two textbook "
        "Rankine worked examples. Those validation "
        "results must be reported separately."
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
        "Model assumptions and limits",
        expanded=True,
    ):

        st.write(
            "Steady-flow pure-water cycle; saturated "
            "liquid condenser exit; superheated turbine "
            "inlet; negligible kinetic/potential energy; "
            "adiabatic turbine and pump; no boiler or "
            "condenser pressure drop; specified component "
            "isentropic efficiencies. Temperature and "
            "pressure exploration ranges are educational. "
            "Quality below 0.85, turbine inlet above 540°C, "
            "and condenser pressure below 10 kPa trigger "
            "illustrative warnings, not certified equipment "
            "limits. Cooling-water feasibility and materials "
            "must be evaluated separately."
        )

# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "RankineLab · USC AME 310 · Steam properties "
    "from CoolProp IAPWS-IF97. Teaching limits "
    "are illustrative, not plant design specifications."
)
