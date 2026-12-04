"""RankineLab: interactive Steam Power Plant Academy.
Run: streamlit run app.py
"""

from dataclasses import replace, asdict
from zipfile import ZipFile, ZIP_DEFLATED
import io
import random

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from streamlit_sortables import sort_items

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
# RANKINELAB V8
# AME 310 - ENGINEERING THERMODYNAMICS
# STREAMLIT STEAM POWER PLANT ACADEMY
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power Academy",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAVY = "#090F1B"
PANEL = "#142238"
INK = "#EFF6FF"
SOFT = "#9AB0CB"
CYAN = "#47D4F0"
BLUE = "#6196FF"
ORANGE = "#FFA461"
GREEN = "#49DCAA"
PINK = "#FF6E89"
GRID = "#283A51"

COMPONENTS = [
    "Pump",
    "Boiler",
    "Turbine",
    "Condenser",
]

PALETTE = {
    "Pump": BLUE,
    "Boiler": ORANGE,
    "Turbine": GREEN,
    "Condenser": CYAN,
}

INPUTS = {
    "boiler_kpa": (
        "Boiler pressure · kPa",
        3000., 15000., 100.
    ),
    "condenser_kpa": (
        "Condenser pressure · kPa",
        5., 50., 0.5
    ),
    "inlet_c": (
        "Turbine inlet · °C",
        360., 600., 5.
    ),
    "flow_kg_s": (
        "Steam flow · kg/s",
        1., 200., 1.
    ),
    "turbine_eff": (
        "Turbine isentropic efficiency",
        .60, 1., .01
    ),
    "pump_eff": (
        "Pump isentropic efficiency",
        .60, 1., .01
    ),
}

LESSONS = {
    "Pump": (
        "Raise the liquid pressure",
        "The pump raises saturated-liquid water from "
        "condenser pressure to boiler pressure. It consumes "
        "a relatively small amount of work.",
        r"w_p=h_2-h_1",
        "Increasing pump efficiency reduces the pump work "
        "required for the same pressure rise.",
    ),
    "Boiler": (
        "Add heat at high pressure",
        "The boiler adds heat at nearly constant pressure "
        "until the working fluid is superheated steam.",
        r"q_{in}=h_3-h_2",
        "Superheating generally increases turbine work "
        "and can improve exhaust dryness.",
    ),
    "Turbine": (
        "Convert steam energy to shaft work",
        "The turbine expands high-pressure steam, turning "
        "its enthalpy drop into shaft work.",
        r"w_t=h_3-h_4",
        "Turbine irreversibility reduces available work; "
        "a wet exit can create erosion concerns.",
    ),
    "Condenser": (
        "Reject heat and close the loop",
        "The condenser removes exhaust-steam energy at "
        "low pressure until liquid exits and returns "
        "to the pump.",
        r"q_{out}=h_4-h_1",
        "Lower condenser pressure can increase efficiency, "
        "but cooling-water feasibility must be checked.",
    ),
}

# ============================================================
# DESIGN SYSTEM
# ============================================================

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(
            ellipse at top right,
            #152e45 0%,
            #090f1b 55%
        );
        color: #eff6ff;
    }

    [data-testid="stSidebar"] {
        background: #101b2c;
        border-right: 1px solid #2b4058;
    }

    .block-container {
        max-width: 1560px;
        padding-top: 1.2rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3 {
        letter-spacing: -.03em;
    }

    div[data-testid="stMetric"] {
        background: linear-gradient(
            130deg, #1b3047, #121e31
        );
        padding: 16px;
        border: 1px solid #35506c;
        border-radius: 15px;
    }

    div[data-testid="stMetricValue"] {
        color: #60d9eb;
        font-weight: 800;
    }

    .stButton button {
        border-radius: 10px;
        font-weight: 700;
        min-height: 2.5rem;
    }

    .stButton button[kind="primary"] {
        background: linear-gradient(
            90deg, #3477df, #1c9eb0
        );
        border: 0;
    }

    .hero {
        background: linear-gradient(
            110deg, #1a3b5b, #15243a 75%
        );
        border: 1px solid #355671;
        border-radius: 19px;
        padding: 25px 30px;
        margin-bottom: 18px;
    }

    .hero h1 {
        font-size: clamp(27px, 4vw, 46px);
        color: #f1f8ff;
        margin: 7px 0;
    }

    .hero p {
        color: #b6cde1;
        margin: 0;
    }

    .kicker {
        font-size: 11px;
        letter-spacing: .14em;
        color: #65ddeb;
        font-weight: 800;
    }

    .panel {
        background: #142238;
        padding: 17px;
        border: 1px solid #334b65;
        border-radius: 13px;
        margin-bottom: 12px;
    }

    .panel small {
        color: #9ab0cb;
    }

    .pill {
        border: 1px solid #468c91;
        border-radius: 20px;
        color: #78e1e0;
        padding: 5px 11px;
        display: inline-block;
        font-size: 11px;
        font-weight: 700;
        margin-top: 12px;
    }

    [data-testid="stDataFrame"] {
        border-radius: 12px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# SESSION STATE
# ============================================================

if "settings" not in st.session_state:
    st.session_state.settings = Settings()

defaults = {
    "case_a": Settings(),
    "case_b": replace(Settings(), inlet_c=550),
    "completed": set(),
    "tour": 0,
    "shift": 0,
    "fault": 0,
    "build_rev": 0,
    "build_completed": False,
    "build_board": None,
    "run": True,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ============================================================
# LEARNING POPUPS
# ============================================================

@st.dialog("What you learned", width="large")
def teaching_popup(title, body, equation=None):

    st.markdown("### " + title)
    st.write(body)

    if equation:
        st.latex(equation)

    if st.button(
        "Continue",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


@st.dialog("Mission accomplished", width="large")
def celebration(title, body):

    st.success(title)
    st.markdown("### Engineering takeaway")
    st.write(body)

    if st.button(
        "Back to the laboratory",
        type="primary",
        use_container_width=True,
    ):
        st.rerun()


def completed(n, title, lesson):

    st.session_state.completed.add(n)
    celebration(title, lesson)

# ============================================================
# CHART STYLING
# ============================================================

def style(fig, height=390):

    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=INK, size=12),
        margin=dict(
            l=35,
            r=22,
            t=45,
            b=42
        ),
        legend=dict(
            orientation="h",
            y=-0.18
        ),
        xaxis=dict(
            gridcolor=GRID,
            zeroline=False
        ),
        yaxis=dict(
            gridcolor=GRID,
            zeroline=False
        ),
    )

    return fig

# ============================================================
# POWER PLANT DIAGRAM
# ============================================================

def graph(r=None, slots=None, focus=None):

    if slots is None:
        slots = COMPONENTS

    xy = [
        (1, 1),
        (1, 5),
        (9, 5),
        (9, 1),
    ]

    f = go.Figure()

    # Connecting steam pipes
    for i, (a, b) in enumerate(
        zip(xy, xy[1:] + xy[:1])
    ):

        f.add_trace(
            go.Scatter(
                x=[a[0], b[0]],
                y=[a[1], b[1]],
                mode="lines",
                line=dict(
                    color="#2586a5",
                    width=12,
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

        mx = (a[0] + b[0]) / 2
        my = (a[1] + b[1]) / 2

        f.add_annotation(
            x=mx,
            y=my,
            text=["▲", "▶", "▼", "◀"][i],
            showarrow=False,
            font=dict(
                color="#b8f1ff",
                size=23,
            ),
        )

    # Four power plant components
    for i, (x, y) in enumerate(xy):

        name = slots[i]
        color = PALETTE.get(name, "#17283d")

        if focus is not None and i != focus:
            color = "#213248"

        f.add_shape(
            type="rect",
            x0=x - 1.26,
            y0=y - .64,
            x1=x + 1.26,
            y1=y + .64,
            fillcolor=color,
            line=dict(
                color=(
                    "#c4e5ef"
                    if name
                    else "#78a5bc"
                ),
                width=2,
                dash=(
                    "solid"
                    if name
                    else "dash"
                ),
            ),
        )

        label = (
            "<b>" + name.upper() + "</b>"
            if name
            else f"<b>EMPTY {i+1}</b>"
        )

        text_color = (
            "#0b2136"
            if name and focus is None
            and name != "Pump"
            else "#f3faff"
        )

        f.add_annotation(
            x=x,
            y=y + .12,
            text=label,
            showarrow=False,
            font=dict(
                color=text_color,
                size=15,
            ),
        )

        f.add_annotation(
            x=x,
            y=y - .3,
            text=[
                "1 → 2",
                "2 → 3",
                "3 → 4",
                "4 → 1",
            ][i],
            showarrow=False,
            font=dict(
                color=(
                    "#111a29"
                    if name and focus is None
                    and name != "Pump"
                    else "#b4cfe4"
                ),
                size=11,
            ),
        )

    f.add_annotation(
        x=5,
        y=3.5,
        text="<b>STEAM POWER PLANT</b>",
        showarrow=False,
        font=dict(
            color=INK,
            size=22,
        ),
    )

    center_text = (
        f"{r.net_power_mw:.2f} MW"
        f"  |  {100*r.efficiency:.2f}%"
        if r
        else "PLACE ALL FOUR COMPONENTS"
    )

    f.add_annotation(
        x=5,
        y=2.8,
        text=center_text,
        showarrow=False,
        font=dict(
            color=CYAN,
            size=16,
        ),
    )

    # Illustrative flow particles
    if r is not None and focus is None:

        path = [
            (1, 1),
            (1, 5),
            (9, 5),
            (9, 1),
            (1, 1),
        ]

        def position(progress):

            t = (progress % 1.0) * 4
            segment = min(int(t), 3)
            u = t - segment

            ax, ay = path[segment]
            bx, by = path[segment + 1]

            return (
                ax + (bx - ax) * u,
                ay + (by - ay) * u,
            )

        px, py = zip(
            *[
                position(j / 4)
                for j in range(4)
            ]
        )

        f.add_trace(
            go.Scatter(
                x=px,
                y=py,
                mode="markers",
                marker=dict(
                    size=12,
                    color="#EFFFFF",
                    line=dict(
                        color=CYAN,
                        width=2,
                    ),
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

        frames = []

        for k in range(24):

            positions = [
                position(j / 4 + k / 24)
                for j in range(4)
            ]

            frames.append(
                go.Frame(
                    data=[
                        go.Scatter(
                            x=[
                                p[0]
                                for p in positions
                            ],
                            y=[
                                p[1]
                                for p in positions
                            ],
                            mode="markers",
                            marker=dict(
                                size=12,
                                color="#EFFFFF",
                                line=dict(
                                    color=CYAN,
                                    width=2,
                                ),
                            ),
                        )
                    ],
                    traces=[4],
                    name=str(k),
                )
            )

        f.frames = frames

        f.update_layout(
            updatemenus=[
                dict(
                    type="buttons",
                    showactive=False,
                    x=.03,
                    y=.03,
                    xanchor="left",
                    yanchor="bottom",
                    buttons=[
                        dict(
                            label="▶ Animate flow",
                            method="animate",
                            args=[
                                None,
                                dict(
                                    frame=dict(
                                        duration=95,
                                        redraw=True,
                                    ),
                                    transition=dict(
                                        duration=0
                                    ),
                                    fromcurrent=True,
                                    mode="immediate",
                                ),
                            ],
                        ),
                        dict(
                            label="Ⅱ Pause",
                            method="animate",
                            args=[
                                [None],
                                dict(
                                    frame=dict(
                                        duration=0,
                                        redraw=False,
                                    ),
                                    mode="immediate",
                                ),
                            ],
                        ),
                    ],
                )
            ]
        )

    f.update_layout(
        height=425,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        margin=dict(
            l=8,
            r=8,
            t=8,
            b=8,
        ),
        xaxis=dict(
            visible=False,
            range=[-1, 11],
            fixedrange=True,
        ),
        yaxis=dict(
            visible=False,
            range=[-.3, 6.5],
            fixedrange=True,
        ),
        showlegend=False,
        dragmode=False,
    )

    return f

# ============================================================
# TEMPERATURE-ENTROPY DIAGRAM
# ============================================================

@st.cache_data(show_spinner=False)
def dome_cache():

    return saturation_dome(105)


@st.cache_data(show_spinner=False)
def paths_cache(x):

    return cycle_paths(x, 30)


def ts_chart(x, r):

    f = go.Figure()
    dome = dome_cache()

    if dome:

        for idx, label in [
            (0, "Sat. liquid"),
            (1, "Sat. vapor"),
        ]:

            f.add_trace(
                go.Scatter(
                    x=[
                        d[idx]
                        for d in dome
                    ],
                    y=[
                        d[2]
                        for d in dome
                    ],
                    mode="lines",
                    name=label,
                    line=dict(
                        color="#3f89a6",
                        width=2,
                    ),
                )
            )

    try:

        for name, points in paths_cache(x).items():

            f.add_trace(
                go.Scatter(
                    x=[
                        v[0]
                        for v in points
                    ],
                    y=[
                        v[1]
                        for v in points
                    ],
                    mode="lines",
                    name=name,
                    line=dict(
                        color=PALETTE[name],
                        width=3,
                    ),
                )
            )

    except (ValueError, RuntimeError) as exc:

        st.caption(
            "Illustrative process paths unavailable: "
            + str(exc)
        )

    f.add_trace(
        go.Scatter(
            x=[
                q.entropy_kj_kgk
                for q in r.states
            ],
            y=[
                q.temperature_c
                for q in r.states
            ],
            mode="markers+text",
            text=["1", "2", "3", "4"],
            textposition="top right",
            name="States",
            marker=dict(
                color="white",
                size=9,
            ),
        )
    )

    f.update_xaxes(
        title="Specific entropy, kJ/(kg·K)"
    )

    f.update_yaxes(
        title="Temperature, °C"
    )

    return style(f, 425)

# ============================================================
# METRICS AND WARNINGS
# ============================================================

def metrics(r):

    cols = st.columns(5)

    values = [
        (
            "NET OUTPUT",
            f"{r.net_power_mw:.2f} MW"
        ),
        (
            "THERMAL EFF.",
            f"{r.efficiency*100:.2f}%"
        ),
        (
            "TURBINE",
            f"{r.turbine_power_mw:.2f} MW"
        ),
        (
            "BACK-WORK",
            f"{r.back_work_ratio*100:.2f}%"
        ),
        (
            "EXHAUST",
            (
                f"{r.states[3].quality:.3f}"
                if r.states[3].quality is not None
                else "Superheated"
            ),
        ),
    ]

    for col, (label, value) in zip(
        cols,
        values,
    ):

        col.metric(label, value)


def show_notes(r):

    for note in r.warnings:
        st.warning(note)

# ============================================================
# SIDEBAR AND OPERATING CONTROLS
# ============================================================

def controls():

    st.sidebar.markdown(
        '<span class="kicker">USC / AME 310</span>',
        unsafe_allow_html=True,
    )

    st.sidebar.title("⚡ RANKINELAB")

    menu = st.sidebar.radio(
        "Explore",
        [
            "Control Room",
            "Build the Cycle",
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
        "OPERATING CONSOLE",
        expanded=(menu == "Control Room"),
    ):

        with st.form("operating_form"):

            values = {}

            for k, (
                label,
                lo,
                hi,
                step,
            ) in INPUTS.items():

                v = getattr(
                    st.session_state.settings,
                    k,
                )

                if k in (
                    "turbine_eff",
                    "pump_eff",
                ):

                    values[k] = (
                        st.slider(
                            label,
                            60,
                            100,
                            int(round(v * 100)),
                            key="field_" + k,
                        ) / 100
                    )

                else:

                    values[k] = st.number_input(
                        label,
                        min_value=lo,
                        max_value=hi,
                        value=float(v),
                        step=step,
                        key="field_" + k,
                    )

            if st.form_submit_button(
                "Apply & recalculate",
                type="primary",
                use_container_width=True,
            ):

                try:

                    trial = Settings(**values)
                    solve(trial)

                    st.session_state.settings = trial
                    st.rerun()

                except (
                    ValueError,
                    RuntimeError,
                ) as exc:

                    st.error(str(exc))

        if st.button(
            "Reset reference cycle",
            use_container_width=True,
        ):

            st.session_state.settings = Settings()

            for k in INPUTS:
                st.session_state.pop(
                    "field_" + k,
                    None,
                )

            st.rerun()

    st.sidebar.progress(
        len(st.session_state.completed) / 6,
        text=(
            "Mission progress: "
            f"{len(st.session_state.completed)}/6"
        ),
    )

    st.sidebar.caption(
        "Steady-flow, pure water · IAPWS-IF97"
    )

    return menu


menu = controls()

try:

    x = st.session_state.settings
    r = solve(x)

except (ValueError, RuntimeError) as exc:

    st.error(
        "Invalid operating point: "
        + str(exc)
    )

    st.stop()

# ============================================================
# MAIN HEADER
# ============================================================

st.markdown(
    """
    <div class="hero">
      <span class="kicker">
        RANKINELAB / POWER PLANT ACADEMY
      </span>

      <h1>Engineer the power of steam.</h1>

      <p>
        Explore the cycle. Operate a virtual plant.
        Solve engineering challenges using real
        steam properties.
      </p>

      <span class="pill">IAPWS-IF97</span>
      &nbsp;
      <span class="pill">6 MISSIONS</span>
      &nbsp;
      <span class="pill">LIVE CALCULATIONS</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# PAGE 1 - CONTROL ROOM
# ============================================================

if menu == "Control Room":

    st.subheader(
        "Live plant performance"
    )

    metrics(r)
    show_notes(r)

    c1, c2 = st.columns(
        [1.08, 1]
    )

    with c1:

        st.markdown(
            "#### Power cycle · four connected devices"
        )

        st.plotly_chart(
            graph(r),
            use_container_width=True,
            config={
                "displayModeBar": False
            },
        )

        st.caption(
            "Arrows show working-fluid circulation. "
            "These are steady-state results, not a "
            "time-dependent startup calculation."
        )

    with c2:

        st.markdown(
            "#### Temperature–entropy diagram"
        )

        st.plotly_chart(
            ts_chart(x, r),
            use_container_width=True,
        )

        st.caption(
            "Intermediate pump and turbine curves "
            "are illustrative constant-efficiency paths. "
            "Endpoints are calculated thermodynamic states."
        )

    st.markdown(
        "#### Explore the equipment"
    )

    buttons = st.columns(4)

    for col, name in zip(
        buttons,
        COMPONENTS,
    ):

        if col.button(
            name + " · Learn",
            key="learn_" + name,
            use_container_width=True,
        ):

            title, body, eq, insight = LESSONS[name]

            teaching_popup(
                title,
                body + "\n\n" + insight,
                eq,
            )

    st.markdown(
        "#### State-property table"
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
            "quality": "x",
            "phase": "Phase",
        }
    )

    st.dataframe(
        df.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Export states CSV",
        df.to_csv(index=False),
        file_name="rankine_states.csv",
        mime="text/csv",
    )

    st.markdown(
        "#### Energy transfers"
    )

    m1, m2, m3, m4 = st.columns(4)

    for col, title, value in zip(
        [m1, m2, m3, m4],
        [
            "Heat in",
            "Heat out",
            "Pump input",
            "Turbine output",
        ],
        [
            r.heat_in_mw,
            r.heat_out_mw,
            r.pump_power_mw,
            r.turbine_power_mw,
        ],
    ):

        col.metric(
            title,
            f"{value:.2f} MW",
        )

    with st.expander(
        "Calculate steam flow from a net-power target"
    ):

        target = st.number_input(
            "Target net power · MW",
            min_value=1.,
            max_value=200.,
            value=45.,
            step=1.,
        )

        target_flow = required_flow(
            target,
            x,
        )

        st.metric(
            "Required flow at current cycle conditions",
            f"{target_flow:.2f} kg/s",
        )

        if target_flow > 200:

            st.warning(
                "Required flow exceeds modeled "
                "200 kg/s range."
            )

# ============================================================
# PAGE 2 - BUILD THE CYCLE
# ============================================================

elif menu == "Build the Cycle":

    st.markdown(
        "### Mission 04 · Assemble a complete Rankine cycle"
    )

    st.write(
        "Follow the arrows starting at the lower-left "
        "pump position. Drag exactly one component "
        "from the equipment bay into each of the "
        "four labeled slots. The slots map to the "
        "schematic above them."
    )

    if st.session_state.build_board is None:

        locations = [
            "LOWER LEFT",
            "UPPER LEFT",
            "UPPER RIGHT",
            "LOWER RIGHT",
        ]

        st.session_state.build_board = [
            {
                "header": f"SLOT {i+1} · {loc}",
                "items": [],
            }
            for i, loc in enumerate(locations)
        ] + [
            {
                "header": "EQUIPMENT BAY · DRAG FROM HERE",
                "items": [
                    "Turbine",
                    "Condenser",
                    "Pump",
                    "Boiler",
                ],
            }
        ]

    board = st.session_state.build_board

    placed = [
        box["items"][0]
        if len(box["items"]) == 1
        else None
        for box in board[:4]
    ]

    st.plotly_chart(
        graph(
            slots=placed,
            r=(
                r
                if st.session_state.build_completed
                else None
            ),
        ),
        use_container_width=True,
        config={
            "displayModeBar": False
        },
    )

    st.markdown(
        """
        <div class="panel">
          <b>ASSEMBLY BAY</b>
          <p>
            Drag parts into the four numbered zones.
            Return any extra parts to the equipment bay.
            The drawing updates when Streamlit receives
            your new placements.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    custom_css = """
    .sortable-component {
        background: transparent !important;
        color: #eef7ff !important;
    }

    .sortable-container {
        background: #16273c !important;
        border: 2px dashed #4c89a4 !important;
        border-radius: 12px !important;
        margin: 7px 0 !important;
        padding: 9px !important;
        min-height: 65px !important;
    }

    .sortable-container-header {
        background: transparent !important;
        color: #8cdeef !important;
        font-weight: 700 !important;
        font-size: 13px !important;
    }

    .sortable-container-body {
        background: transparent !important;
        min-height: 27px !important;
    }

    .sortable-item {
        background: #2b6797 !important;
        border: 1px solid #80dcf3 !important;
        color: white !important;
        border-radius: 9px !important;
        padding: 10px !important;
        margin: 5px !important;
        font-weight: 700 !important;
        cursor: grab !important;
    }
    """

    updated = sort_items(
        board,
        multi_containers=True,
        custom_style=custom_css,
        key=(
            "build_"
            + str(st.session_state.build_rev)
        ),
    )

    st.session_state.build_board = updated

    left, right = st.columns(2)

    if left.button(
        "Verify assembly",
        type="primary",
        use_container_width=True,
    ):

        invalid = (
            any(
                len(q["items"]) != 1
                for q in updated[:4]
            )
            or len(updated[4]["items"]) != 0
        )

        if invalid:

            st.error(
                "Every cycle slot needs exactly one part "
                "and the equipment bay must be empty."
            )

        else:

            attempt = [
                q["items"][0]
                for q in updated[:4]
            ]

            correct = sum(
                a == b
                for a, b in zip(
                    attempt,
                    COMPONENTS,
                )
            )

            if correct == 4:

                st.session_state.build_completed = True

                completed(
                    4,
                    "Your Rankine plant is correctly assembled.",
                    "The pump pressurizes liquid, the boiler "
                    "adds heat, the turbine extracts shaft "
                    "work, and the condenser rejects heat. "
                    "The cycle returns to its starting state.",
                )

            else:

                st.warning(
                    f"{correct}/4 slots are correct. "
                    "Hint: saturated liquid first "
                    "enters the pump."
                )

    if right.button(
        "Reset assembly",
        use_container_width=True,
    ):

        st.session_state.build_board = None
        st.session_state.build_completed = False
        st.session_state.build_rev += 1

        st.rerun()

    if st.session_state.build_completed:

        st.success(
            "Plant assembled! Explore each component "
            "to unlock the underlying equations."
        )

        cols = st.columns(4)

        for col, name in zip(
            cols,
            COMPONENTS,
        ):

            if col.button(
                "Study " + name,
                key="assembly_" + name,
                use_container_width=True,
            ):

                h, b, e, takeaway = LESSONS[name]

                teaching_popup(
                    h,
                    b + "\n\n" + takeaway,
                    e,
                )

# ============================================================
# PAGE 3 - SIX ENGINEERING MISSIONS
# ============================================================

elif menu == "Mission Academy":

    st.markdown(
        "### Six engineering missions"
    )

    catalog = [
        (
            "01",
            "Power Delivery",
            "Meet electrical demand within a flow cap",
        ),
        (
            "02",
            "Efficiency Challenge",
            "Increase efficiency without an "
            "excessively wet exhaust",
        ),
        (
            "03",
            "Balanced Plant",
            "Meet power, efficiency, quality, "
            "and flow limits",
        ),
        (
            "04",
            "Build the Plant",
            "Assemble and understand the four machines",
        ),
        (
            "05",
            "Fault Detective",
            "Compare sensors and identify a malfunction",
        ),
        (
            "06",
            "Operator Shift",
            "Respond to three successive operating demands",
        ),
    ]

    tiles = st.columns(3)

    for i, (number, name, desc) in enumerate(catalog):

        status = (
            "COMPLETE"
            if i + 1 in st.session_state.completed
            else "READY"
        )

        tiles[i % 3].markdown(
            f"""
            <div class="panel">
              <span class="kicker">
                MISSION {number} · {status}
              </span>
              <h4>{name}</h4>
              <small>{desc}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )

    mission = st.selectbox(
        "Select challenge",
        list(range(1, 7)),
        format_func=lambda n: catalog[n-1][1],
    )

    if mission == 4:

        st.info(
            "Open **Build the Cycle** in the sidebar "
            "to complete Mission 04."
        )

    # --------------------------------------------------------
    # Missions 1-3
    # --------------------------------------------------------

    elif mission in (1, 2, 3):

        exit_dry = (
            r.states[3].quality is None
            or r.states[3].quality >= .85
        )

        checks = {
            1: [
                (
                    "Produce ≥45 MW",
                    r.net_power_mw >= 45,
                ),
                (
                    "Steam flow ≤55 kg/s",
                    x.flow_kg_s <= 55,
                ),
            ],

            2: [
                (
                    "Efficiency ≥36%",
                    r.efficiency >= .36,
                ),
                (
                    "Exhaust quality ≥0.85 or superheated",
                    exit_dry,
                ),
            ],

            3: [
                (
                    "Power ≥45 MW",
                    r.net_power_mw >= 45,
                ),
                (
                    "Efficiency ≥36%",
                    r.efficiency >= .36,
                ),
                (
                    "Quality ≥0.85 or superheated",
                    exit_dry,
                ),
                (
                    "Flow ≤60 kg/s",
                    x.flow_kg_s <= 60,
                ),
            ],
        }[mission]

        metrics(r)

        st.markdown(
            "#### Mission requirements"
        )

        for label, ok in checks:

            st.write(
                ("✅" if ok else "◻️")
                + " "
                + label
            )

        if st.button(
            "Evaluate current plant",
            type="primary",
        ):

            if all(
                passed
                for _, passed in checks
            ):

                explanations = {
                    1: (
                        "At fixed cycle conditions, net power "
                        "scales with steam mass flow. Flow "
                        "capacity is still a limiting constraint."
                    ),
                    2: (
                        "Raising thermal efficiency is useful "
                        "only if the exhaust state remains "
                        "within the selected moisture constraint."
                    ),
                    3: (
                        "A strong design balances multiple "
                        "competing engineering criteria rather "
                        "than optimizing only one output."
                    ),
                }

                completed(
                    mission,
                    "All constraints achieved!",
                    explanations[mission],
                )

            else:

                st.error(
                    "Conditions not yet met. Adjust the "
                    "plant in the sidebar and try again."
                )

    # --------------------------------------------------------
    # Mission 5: Fault Detective
    # --------------------------------------------------------

    elif mission == 5:

        scenarios = [
            (
                "Turbine wear",
                replace(
                    Settings(),
                    turbine_eff=.65,
                ),
                "Turbine efficiency decreased",
            ),
            (
                "High back-pressure",
                replace(
                    Settings(),
                    condenser_kpa=40,
                ),
                "Condenser pressure increased",
            ),
            (
                "Insufficient superheat",
                replace(
                    Settings(),
                    inlet_c=390,
                ),
                "Turbine inlet temperature decreased",
            ),
        ]

        if st.button(
            "Generate new fault"
        ):

            st.session_state.fault = random.randrange(3)

        title, bad, answer = scenarios[
            st.session_state.fault
        ]

        healthy = solve(Settings())
        damaged = solve(bad)

        st.caption(
            "DIAGNOSTIC CASE · A plant is underperforming"
        )

        rows = []

        readings = [
            (
                "Boiler pressure (kPa)",
                8000,
                8000,
            ),
            (
                "Condenser pressure (kPa)",
                10,
                bad.condenser_kpa,
            ),
            (
                "Inlet temperature (°C)",
                480,
                bad.inlet_c,
            ),
            (
                "Turbine efficiency (%)",
                85,
                bad.turbine_eff * 100,
            ),
            (
                "Net output (MW)",
                healthy.net_power_mw,
                damaged.net_power_mw,
            ),
            (
                "Cycle efficiency (%)",
                healthy.efficiency * 100,
                damaged.efficiency * 100,
            ),
        ]

        for label, healthy_v, bad_v in readings:

            rows.append({
                "Reading": label,
                "Reference": healthy_v,
                "Problem plant": bad_v,
            })

        st.dataframe(
            pd.DataFrame(rows).round(2),
            hide_index=True,
            use_container_width=True,
        )

        guess = st.radio(
            "Select the underlying cause",
            [
                scenario[2]
                for scenario in scenarios
            ],
        )

        if st.button(
            "Submit diagnosis",
            type="primary",
        ):

            if guess == answer:

                completed(
                    5,
                    "Fault located.",
                    "Comparing a plant against reference "
                    "sensor readings reveals what changed. "
                    "A thermodynamic diagnosis should connect "
                    "that change to power and efficiency.",
                )

            else:

                st.error(
                    "Check which measured operating condition "
                    "differs from the reference."
                )

    # --------------------------------------------------------
    # Mission 6: Operator Shift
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
                "Efficient night operation",
                0,
                70,
                .36,
            ),
        ]

        idx = st.session_state.shift

        if idx >= 3:

            st.success(
                "Operator shift complete."
            )

            st.progress(1.)

            if st.button(
                "Restart shift"
            ):

                st.session_state.shift = 0
                st.rerun()

        else:

            title, power, maxflow, eff = stages[idx]

            st.progress(idx / 3)

            st.subheader(
                f"Checkpoint {idx+1} / 3 · {title}"
            )

            description = (
                f"Flow must remain ≤{maxflow} kg/s. "
            )

            if eff == 0:

                description += (
                    f"Power must be ≥{power} MW."
                )

            else:

                description += (
                    f"Efficiency must be ≥{eff*100:.0f}% "
                    "and exhaust quality ≥0.85 "
                    "(or superheated)."
                )

            st.write(description)
            metrics(r)

            exhaust_ok = (
                r.states[3].quality is None
                or r.states[3].quality >= .85
            )

            ok = (
                x.flow_kg_s <= maxflow
                and (
                    r.net_power_mw >= power
                    if eff == 0
                    else (
                        r.efficiency >= eff
                        and exhaust_ok
                    )
                )
            )

            if st.button(
                "Approve operating conditions",
                type="primary",
            ):

                if ok:

                    st.session_state.shift += 1

                    if st.session_state.shift == 3:
                        st.session_state.completed.add(6)

                    celebration(
                        "Checkpoint passed",
                        "Operators manage changing demands "
                        "and equipment constraints. "
                        "Engineering choices affect total "
                        "power, efficiency and moisture.",
                    )

                else:

                    st.error(
                        "Not within the current "
                        "operating constraints."
                    )

# ============================================================
# PAGE 4 - GUIDED TOUR
# ============================================================

elif menu == "Guided Tour":

    idx = st.session_state.tour
    name = COMPONENTS[idx]

    title, body, equation, takeaway = LESSONS[name]

    st.caption(
        "FOLLOW THE WATER · ONE MACHINE AT A TIME"
    )

    st.header(
        f"{idx+1:02d} / 04 · {name}"
    )

    st.progress(
        (idx+1) / 4
    )

    a, b = st.columns([1.15, 1])

    with a:

        st.plotly_chart(
            graph(r, focus=idx),
            use_container_width=True,
            config={
                "displayModeBar": False
            },
        )

    with b:

        st.markdown(
            "### " + title
        )

        st.write(body)
        st.latex(equation)

        st.info(
            "**What you learned:** "
            + takeaway
        )

        if st.button(
            "Open lesson pop-up"
        ):

            teaching_popup(
                title,
                body + "\n\n" + takeaway,
                equation,
            )

    back, forward = st.columns(2)

    if back.button(
        "← Previous",
        disabled=idx == 0,
        use_container_width=True,
    ):

        st.session_state.tour -= 1
        st.rerun()

    if forward.button(
        "Next →",
        disabled=idx == 3,
        use_container_width=True,
    ):

        st.session_state.tour += 1
        st.rerun()

    if idx == 3:

        st.success(
            "Tour complete. Net cycle work equals "
            "heat supplied minus heat rejected."
        )

# ============================================================
# PAGE 5 - COMPARISON STUDIO
# ============================================================

elif menu == "Compare":

    st.header(
        "Operating strategy studio"
    )

    presets = {
        "Saved A": st.session_state.case_a,
        "Saved B": st.session_state.case_b,
        "Baseline": Settings(),
        "Higher inlet temperature": replace(
            Settings(),
            inlet_c=550,
        ),
        "Lower condenser pressure": replace(
            Settings(),
            condenser_kpa=5,
        ),
        "Ideal equipment": replace(
            Settings(),
            turbine_eff=1,
            pump_eff=1,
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

    a, b = st.columns(2)

    if a.button(
        "Save current → Case A"
    ):

        st.session_state.case_a = x
        st.rerun()

    if b.button(
        "Save current → Case B"
    ):

        st.session_state.case_b = x
        st.rerun()

    pick_a = a.selectbox(
        "Scenario A",
        list(presets),
        index=0,
    )

    pick_b = b.selectbox(
        "Scenario B",
        list(presets),
        index=1,
    )

    sa = presets[pick_a]
    sb = presets[pick_b]

    ra = solve(sa)
    rb = solve(sb)

    fields = [
        (
            "Efficiency (%)",
            100 * ra.efficiency,
            100 * rb.efficiency,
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
            "Heat supplied (MW)",
            ra.heat_in_mw,
            rb.heat_in_mw,
        ),
        (
            "Steam flow (kg/s)",
            sa.flow_kg_s,
            sb.flow_kg_s,
        ),
        (
            "Back-work ratio (%)",
            100 * ra.back_work_ratio,
            100 * rb.back_work_ratio,
        ),
    ]

    table = pd.DataFrame([
        {
            "Metric": label,
            "A": v1,
            "B": v2,
            "Change (%)": (
                100 * (v2-v1) / v1
                if v1
                else None
            ),
        }
        for label, v1, v2 in fields
    ])

    st.dataframe(
        table.round(3),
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
            100 * ra.efficiency,
            100 * rb.efficiency,
        ],
        [
            ra.net_power_mw,
            rb.net_power_mw,
        ],
    ]

    for j, pair in enumerate(pairs, 1):

        f.add_trace(
            go.Bar(
                x=["A", "B"],
                y=pair,
                marker_color=[
                    CYAN,
                    ORANGE,
                ],
                showlegend=False,
            ),
            row=1,
            col=j,
        )

    st.plotly_chart(
        style(f, 350),
        use_container_width=True,
    )

    st.info(
        "A higher net power does not necessarily "
        "mean better efficiency. When mass flow changes, "
        "compare the specific net work as well as total MW."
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
# PAGE 6 - INVESTIGATIONS
# ============================================================

elif menu == "Investigations":

    st.header(
        "Parameter investigation laboratory"
    )

    st.write(
        "Run one-factor-at-a-time studies. "
        "Every sweep changes one input and keeps "
        "the remaining settings fixed."
    )

    ref_choice = st.radio(
        "Reference cycle",
        [
            "Default baseline",
            "Current operating point",
        ],
        horizontal=True,
    )

    reference = (
        Settings()
        if ref_choice == "Default baseline"
        else x
    )

    studies = {
        "Boiler pressure": (
            "boiler_kpa",
            3000,
            15000,
        ),
        "Condenser pressure": (
            "condenser_kpa",
            5,
            50,
        ),
        "Turbine inlet temperature": (
            "inlet_c",
            360,
            600,
        ),
        "Turbine efficiency": (
            "turbine_eff",
            .60,
            1.,
        ),
        "Steam mass flow": (
            "flow_kg_s",
            10,
            100,
        ),
    }

    label = st.selectbox(
        "Investigation",
        list(studies),
    )

    field, low, high = studies[label]

    df = pd.DataFrame(
        sweep(
            reference,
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
            "Thermal efficiency (%)",
            "Net power (MW)",
            "Turbine exit quality",
        ],
    )

    chart_variables = [
        (
            "efficiency_pct",
            CYAN,
        ),
        (
            "net_power_mw",
            ORANGE,
        ),
        (
            "exit_quality",
            GREEN,
        ),
    ]

    for j, (key, color) in enumerate(
        chart_variables,
        1,
    ):

        fig.add_trace(
            go.Scatter(
                x=df["input"],
                y=df[key],
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=3,
                ),
                marker=dict(
                    size=5
                ),
                showlegend=False,
            ),
            row=1,
            col=j,
        )

        fig.update_xaxes(
            title_text=label,
            row=1,
            col=j,
        )

    fig.add_hline(
        y=.85,
        line_dash="dash",
        line_color=PINK,
        row=1,
        col=3,
    )

    st.plotly_chart(
        style(fig, 400),
        use_container_width=True,
    )

    valid_count = (
        df["status"] == "OK"
    ).sum()

    st.caption(
        f"{valid_count}/25 operating points solved. "
        "Undefined quality means single-phase or "
        "solver-invalid; see the status column."
    )

    st.dataframe(
        df.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Download this experiment CSV",
        df.to_csv(index=False),
        file_name=f"rankine_{field}.csv",
        mime="text/csv",
    )

    with st.expander(
        "Interpret these trends"
    ):

        interpretations = {
            "Boiler pressure": (
                "Raising boiler pressure often increases "
                "efficiency, but it can reduce turbine "
                "exit quality. Look for the efficiency-"
                "moisture tradeoff."
            ),
            "Condenser pressure": (
                "Higher condenser pressure reduces "
                "turbine expansion and usually decreases "
                "power and efficiency, while potentially "
                "increasing exhaust dryness."
            ),
            "Turbine inlet temperature": (
                "More inlet superheat generally raises "
                "turbine work and may improve exhaust "
                "dryness, but material temperature limits "
                "matter."
            ),
            "Turbine efficiency": (
                "Lower turbine isentropic efficiency yields "
                "less specific turbine work, reducing "
                "cycle performance."
            ),
            "Steam mass flow": (
                "For fixed thermodynamic states, specific "
                "cycle efficiency is unchanged while total "
                "power scales linearly with mass flow."
            ),
        }

        st.write(
            interpretations[label]
        )

    # Download all five investigation datasets
    all_zip = io.BytesIO()

    with ZipFile(
        all_zip,
        "w",
        ZIP_DEFLATED,
    ) as archive:

        for study, (
            variable,
            lo,
            hi,
        ) in studies.items():

            data = pd.DataFrame(
                sweep(
                    reference,
                    variable,
                    lo,
                    hi,
                    25,
                )
            )

            archive.writestr(
                variable + ".csv",
                data.to_csv(
                    index=False
                ),
            )

    st.download_button(
        "Download all five investigations",
        all_zip.getvalue(),
        file_name="rankinelab_five_investigations.zip",
        mime="application/zip",
    )

# ============================================================
# PAGE 7 - VALIDATION
# ============================================================

else:

    st.header(
        "Engineering validation and assumptions"
    )

    ideal = solve(
        replace(
            x,
            turbine_eff=1,
            pump_eff=1,
        )
    )

    eff_t = (
        (
            r.states[2].enthalpy_kj_kg
            - r.states[3].enthalpy_kj_kg
        )
        /
        (
            r.states[2].enthalpy_kj_kg
            - r.turbine_isentropic_h
        )
    )

    eff_p = (
        (
            r.pump_isentropic_h
            - r.states[0].enthalpy_kj_kg
        )
        /
        (
            r.states[1].enthalpy_kj_kg
            - r.states[0].enthalpy_kj_kg
        )
    )

    checks = [
        (
            "First-law energy closure",
            abs(r.energy_residual) < 1e-7,
            r.energy_residual,
            "kJ/kg",
        ),
        (
            "Turbine isentropic efficiency",
            abs(eff_t - x.turbine_eff) < 1e-7,
            eff_t * 100,
            "%",
        ),
        (
            "Pump isentropic efficiency",
            abs(eff_p - x.pump_eff) < 1e-7,
            eff_p * 100,
            "%",
        ),
        (
            "Actual efficiency below loose Carnot bound",
            r.efficiency < r.carnot_limit,
            r.carnot_limit * 100,
            "% bound",
        ),
        (
            "Ideal-component efficiency ≥ actual",
            ideal.efficiency + 1e-8 >= r.efficiency,
            ideal.efficiency * 100,
            "% ideal",
        ),
    ]

    check_table = pd.DataFrame([
        {
            "Check": name,
            "Status": (
                "PASS"
                if ok
                else "REVIEW"
            ),
            "Value": value,
            "Units": units,
        }
        for name, ok, value, units in checks
    ])

    st.dataframe(
        check_table.round(8),
        hide_index=True,
        use_container_width=True,
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Actual efficiency",
        f"{r.efficiency*100:.3f}%",
    )

    c2.metric(
        "Ideal-component efficiency",
        f"{ideal.efficiency*100:.3f}%",
    )

    c3.metric(
        "Energy residual",
        f"{r.energy_residual:.2e} kJ/kg",
    )

    if all(
        ok
        for _, ok, _, _ in checks
    ):

        st.success(
            "All internal consistency checks pass "
            "for this operating point."
        )

    else:

        st.error(
            "One or more checks need attention."
        )

    st.warning(
        "Internal checks are NOT independent validation. "
        "Two independently sourced textbook worked examples "
        "and steam-table comparisons must still be recorded "
        "in the final report. Do not invent reference values."
    )

    st.latex(
        r"\eta_{th}="
        r"\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}"
    )

    st.latex(
        r"\dot W_{net}="
        r"\dot m\left[(h_3-h_4)-(h_2-h_1)\right]"
    )

    st.markdown(
        "#### Model assumptions"
    )

    st.write(
        "Steady-state and steady-flow; pure water; "
        "saturated liquid exiting condenser; "
        "superheated turbine inlet; no boiler or "
        "condenser pressure drop; adiabatic pump/turbine; "
        "negligible kinetic and potential energy changes; "
        "specified isentropic equipment efficiencies. "
        "Heat-transfer paths are constant-pressure. "
        "The cycle is not a transient start-up model."
    )

    st.markdown(
        "#### Engineering limits"
    )

    st.write(
        "The input ranges and mission thresholds are "
        "illustrative choices for this educational "
        "application, not manufacturer design limits. "
        "Warning thresholds: x < 0.85 (wet exhaust), "
        "turbine inlet > 540°C (materials caution), "
        "condenser < 10 kPa (cooling feasibility caution). "
        "The actual feasible limits depend on turbine "
        "materials, moisture tolerance, ambient/cooling-"
        "water temperature and site design. An operating "
        "point outside these limits should be reviewed, "
        "not assumed safe."
    )

# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "RANKINELAB · AME 310 · Pure-water steam-cycle "
    "laboratory · IF97 · Educational limits are not "
    "equipment ratings"
)
