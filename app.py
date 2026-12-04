"""RankineLab V10, interactive Rankine cycle laboratory.
Replace repository app.py with this file. Requires rankine_model.py.
"""
import io
import math
import random
from dataclasses import asdict, replace
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from rankine_model import (Settings, solve, required_flow, state_rows,
                           sweep, saturation_dome, cycle_paths)

st.set_page_config(page_title="RankineLab | Steam Power Academy", page_icon="⚡", layout="wide")
NAVY, CARD, GRID = "#09121e", "#13263c", "#274159"
WHITE, MUTED = "#eef7ff", "#a5bfd3"
CYAN, BLUE, ORANGE, GREEN = "#52e0eb", "#79a7ff", "#ffb473", "#58e3ae"
PARTS = ("Pump", "Boiler", "Turbine", "Condenser")
COLOR = dict(zip(PARTS, (BLUE, ORANGE, GREEN, CYAN)))
LESSONS = {
    "Pump": ("Pressure up", "The pump raises liquid water to boiler pressure while consuming shaft work.",
             r"w_p=h_2-h_1", "A pump consumes a smaller amount of specific work than the turbine produces."),
    "Boiler": ("Heat added", "The boiler heats the high-pressure working fluid into superheated steam.",
               r"q_{in}=h_3-h_2", "Raising inlet temperature generally affects power, efficiency and moisture."),
    "Turbine": ("Power generated", "Steam expands through the turbine, dropping in enthalpy and producing shaft work.",
                r"w_t=h_3-h_4", "Turbine efficiency and exit moisture both matter to performance."),
    "Condenser": ("Heat rejected", "The condenser removes heat and returns the working fluid to saturated liquid.",
                  r"q_{out}=h_4-h_1", "Lower back pressure may improve power, subject to cooling-water feasibility."),
}

st.markdown("""
<style>
.stApp {background:radial-gradient(ellipse at 90% -10%,#173852,#09121e 52%);color:#eef7ff}
[data-testid="stSidebar"] {background:#0c1929;border-right:1px solid #294660}
.block-container {max-width:1450px;padding-top:1.2rem;padding-bottom:3rem}
h1,h2,h3 {letter-spacing:-.03em}
[data-testid="stMetric"] {background:linear-gradient(140deg,#19364e,#102034);border:1px solid #355570;border-radius:14px;padding:13px}
[data-testid="stMetricValue"] {color:#66e6eb}
.stButton button {border-radius:11px;font-weight:700;min-height:2.6rem;border-color:#3d5d7a}
.stButton button[kind="primary"] {background:linear-gradient(90deg,#3579da,#168fa2);border:0}
.hero {background:linear-gradient(112deg,#1d4263,#12253a 77%);border:1px solid #3a6a86;border-radius:19px;padding:27px 30px;margin:0 0 22px}
.hero h1 {color:#f5faff;font-size:clamp(30px,4vw,48px);margin:6px 0}
.hero p {color:#b9d1e2;margin:0}
.eyebrow {color:#7ae6f0;letter-spacing:.16em;font-size:11px;font-weight:800}
.card {background:#13263c;border:1px solid #33516b;border-radius:16px;padding:20px;margin-bottom:13px}
.small {color:#a8c1d6;font-size:13px}
.machine {border:1px solid #48718d;border-radius:13px;padding:13px;text-align:center;background:#182c42}
.rail {text-align:center;color:#68dde9;font-size:27px;font-weight:800;padding:15px 0}
.cycle-center {text-align:center;padding:18px 7px;border:1px solid #30516b;background:#10233b;border-radius:14px;color:#cde8ef}
.wheel-wrap {background:radial-gradient(circle at 50% 40%,#203b54,#0e1d31 72%);border:1px solid #385c79;border-radius:18px;padding:16px;text-align:center}
.wheel-label {color:#80e1e9;font-size:12px;font-weight:800;letter-spacing:.13em}
</style>""", unsafe_allow_html=True)

# --- State and callbacks: these run before widgets are drawn. ---
if "settings" not in st.session_state:
    st.session_state.settings = Settings()
if "mass_flow_ui" not in st.session_state:
    st.session_state.mass_flow_ui = float(st.session_state.settings.flow_kg_s)
for key, val in {
    "boiler_f": 8000.0, "condenser_f": 10.0, "temp_f": 480.0,
    "turbine_f": 85, "pump_f": 85, "completed": set(),
    "board": [None, None, None, None], "chosen": None,
    "tour": 0, "fault": 0, "shift": 0,
    "case_a": Settings(), "case_b": replace(Settings(), inlet_c=550),
    "form_error": "",
}.items():
    if key not in st.session_state:
        st.session_state[key] = val


def adjust_flow(delta):
    new_flow = round(max(1., min(200., st.session_state.mass_flow_ui + delta)), 1)
    st.session_state.mass_flow_ui = new_flow
    st.session_state.settings = replace(st.session_state.settings, flow_kg_s=new_flow)


def flow_changed():
    st.session_state.settings = replace(st.session_state.settings,
                                        flow_kg_s=float(st.session_state.mass_flow_ui))


def apply_inputs():
    new = Settings(boiler_kpa=float(st.session_state.boiler_f),
                   condenser_kpa=float(st.session_state.condenser_f),
                   inlet_c=float(st.session_state.temp_f),
                   flow_kg_s=float(st.session_state.mass_flow_ui),
                   turbine_eff=st.session_state.turbine_f / 100,
                   pump_eff=st.session_state.pump_f / 100)
    try:
        solve(new)
        st.session_state.settings = new
        st.session_state.form_error = ""
    except (ValueError, RuntimeError) as exc:
        st.session_state.form_error = str(exc)


def reset_inputs():
    x = Settings()
    st.session_state.settings = x
    st.session_state.boiler_f, st.session_state.condenser_f = x.boiler_kpa, x.condenser_kpa
    st.session_state.temp_f, st.session_state.mass_flow_ui = x.inlet_c, x.flow_kg_s
    st.session_state.turbine_f, st.session_state.pump_f = 85, 85
    st.session_state.form_error = ""


@st.dialog("Engineering insight", width="large")
def teach(part):
    name, desc, equation, takeaway = LESSONS[part]
    st.caption(part.upper() + " · FOLLOW THE STEAM")
    st.header(name)
    st.write(desc)
    st.latex(equation)
    st.info("**What you learned:** " + takeaway)
    if st.button("Continue learning", type="primary", use_container_width=True):
        st.rerun()


@st.dialog("Mission complete", width="large")
def celebrate(title, takeaway):
    st.header("🏆 " + title)
    st.success("All engineering conditions satisfied")
    st.subheader("What you learned")
    st.write(takeaway)
    if st.button("Return to academy", type="primary", use_container_width=True):
        st.rerun()


def win(n, title, takeaway):
    st.session_state.completed.add(n)
    celebrate(title, takeaway)


def fig_style(f, h=400):
    f.update_layout(height=h, paper_bgcolor=CARD, plot_bgcolor=CARD,
                    font=dict(color=WHITE), margin=dict(l=35,r=22,t=45,b=40),
                    legend=dict(orientation="h", y=-.23),
                    xaxis=dict(gridcolor=GRID, zeroline=False),
                    yaxis=dict(gridcolor=GRID, zeroline=False))
    return f


def schematic(result=None, focus=None):
    # Clockwise: lower-left pump -> upper-left boiler -> upper-right turbine -> lower-right condenser.
    places = [(1,1), (1,5), (9,5), (9,1)]
    f = go.Figure()
    for i in range(4):
        a, b = places[i], places[(i+1)%4]
        f.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode="lines",
                                  line=dict(color="#268daa",width=12),hoverinfo="skip",showlegend=False))
        f.add_annotation(x=(a[0]+b[0])/2,y=(a[1]+b[1])/2,
                         text=["▲","▶","▼","◀"][i],showarrow=False,
                         font=dict(color=CYAN,size=24))
    for i, (xx,yy) in enumerate(places):
        part = PARTS[i]
        selected = focus is None or focus == i
        fill = COLOR[part] if selected else "#22364c"
        f.add_shape(type="rect", x0=xx-1.35,x1=xx+1.35,y0=yy-.68,y1=yy+.68,
                    fillcolor=fill,line=dict(color="#ccf3fc",width=2))
        ink = "#0d2337" if selected else WHITE
        f.add_annotation(x=xx,y=yy+.13,text=f"<b>{part.upper()}</b>",showarrow=False,
                         font=dict(color=ink,size=15))
        f.add_annotation(x=xx,y=yy-.32,text=["1 → 2","2 → 3","3 → 4","4 → 1"][i],
                         showarrow=False,font=dict(color=ink,size=11))
    f.add_annotation(x=5,y=3.4,text="<b>RANKINE POWER PLANT</b>",showarrow=False,
                     font=dict(color=WHITE,size=22))
    if result:
        f.add_annotation(x=5,y=2.8,
                         text=f"{result.net_power_mw:.2f} MW · {result.efficiency:.2%}",
                         showarrow=False,font=dict(color=CYAN,size=16))
    f.update_layout(height=405, paper_bgcolor=CARD,plot_bgcolor=CARD,showlegend=False,
                    margin=dict(l=7,r=7,t=7,b=7),dragmode=False,
                    xaxis=dict(visible=False,range=[-1,11],fixedrange=True),
                    yaxis=dict(visible=False,range=[-.5,6.5],fixedrange=True))
    return f


@st.cache_data(show_spinner=False)
def cached_dome():
    return saturation_dome(100)


@st.cache_data(show_spinner=False)
def cached_paths(settings):
    return cycle_paths(settings,30)


def ts_chart(x, result):
    f = go.Figure()
    for col,name in ((0,"Sat. liquid"),(1,"Sat. vapor")):
        d=cached_dome()
        f.add_trace(go.Scatter(x=[z[col] for z in d], y=[z[2] for z in d],
                                  mode="lines",name=name,line=dict(color="#468ba6",width=2)))
    try:
        for part, points in cached_paths(x).items():
            f.add_trace(go.Scatter(x=[p[0] for p in points],y=[p[1] for p in points],
                                      mode="lines",name=part,line=dict(color=COLOR[part],width=3)))
    except (ValueError,RuntimeError) as exc:
        st.caption("Intermediate process paths unavailable: "+str(exc))
    f.add_trace(go.Scatter(x=[s.entropy_kj_kgk for s in result.states],
                              y=[s.temperature_c for s in result.states],
                              mode="markers+text",text=["1","2","3","4"],
                              textposition="top right",name="States",
                              marker=dict(color="#ffffff",size=9)))
    f.update_xaxes(title="Entropy (kJ/kg·K)")
    f.update_yaxes(title="Temperature (°C)")
    return fig_style(f,410)


def metrics(r):
    q=r.states[3].quality
    values=[("NET POWER",f"{r.net_power_mw:.2f} MW"),
            ("EFFICIENCY",f"{100*r.efficiency:.2f}%"),
            ("TURBINE",f"{r.turbine_power_mw:.2f} MW"),
            ("BACK-WORK",f"{100*r.back_work_ratio:.2f}%"),
            ("EXHAUST",f"x = {q:.3f}" if q is not None else "Single phase")]
    for col,(label,value) in zip(st.columns(5),values):
        col.metric(label,value)


def wheel_markup(flow):
    # An SVG handwheel that rotates with the physically meaningful flow setting.
    # Its rotation is a UI indication, not an actual valve opening/pressure-drop model.
    fraction=(flow-1)/199
    angle=-110+fraction*520
    return f"""
    <div class='wheel-wrap'>
      <div class='wheel-label'>STEAM-FLOW HANDWHEEL / CONTROL STATION 01</div>
      <svg viewBox='0 0 400 260' style='width:100%;max-width:420px;height:260px' role='img'
           aria-label='Industrial handwheel graphic, rotation indicates steam flow setting'>
        <defs><radialGradient id='metal'><stop stop-color='#355f77'/><stop offset='1' stop-color='#12273e'/></radialGradient></defs>
        <circle cx='200' cy='126' r='107' fill='#0d1d30' stroke='#31516c' stroke-width='2'/>
        <circle cx='200' cy='126' r='93' fill='url(#metal)' stroke='#507991' stroke-width='3'/>
        <g transform='rotate({angle:.2f} 200 126)'>
          <circle cx='200' cy='126' r='73' fill='none' stroke='#f4b477' stroke-width='17'/>
          <circle cx='200' cy='126' r='68' fill='none' stroke='#ffd5a4' stroke-width='2' opacity='.6'/>
          <g stroke='#f4b477' stroke-width='16' stroke-linecap='round'>
            <line x1='200' y1='61' x2='200' y2='191'/>
            <line x1='144' y1='94' x2='256' y2='158'/>
            <line x1='144' y1='158' x2='256' y2='94'/>
          </g>
          <circle cx='200' cy='126' r='27' fill='#243e55' stroke='#fff0d5' stroke-width='5'/>
          <circle cx='200' cy='126' r='11' fill='#e0ecf6'/>
          <rect x='191' y='39' width='18' height='27' rx='5' fill='#fff0d5'/>
        </g>
        <rect x='14' y='104' width='93' height='47' rx='10' fill='#152e47' stroke='#486c88'/>
        <text x='60' y='122' fill='#9ebad1' text-anchor='middle' font-size='10'>STEAM FLOW</text>
        <text x='60' y='143' fill='#71e4ec' font-weight='bold' text-anchor='middle' font-size='18'>{flow:.1f}</text>
        <rect x='293' y='104' width='93' height='47' rx='10' fill='#152e47' stroke='#486c88'/>
        <text x='339' y='122' fill='#9ebad1' text-anchor='middle' font-size='10'>FLOW RANGE</text>
        <text x='339' y='143' fill='#71e4ec' font-weight='bold' text-anchor='middle' font-size='18'>{fraction*100:.0f}%</text>
      </svg>
      <div class='small'>Turn using the control buttons or slider below</div>
    </div>
    """


# --- Sidebar: five other inputs, steam flow globally accessible. ---
st.sidebar.markdown("<span class='eyebrow'>USC / AME 310</span>",unsafe_allow_html=True)
st.sidebar.title("⚡ RANKINELAB")
page = st.sidebar.radio("Navigation",[
    "Control Room","Build the Plant","Mission Academy","Guided Tour",
    "Compare","Investigations","Validation"],label_visibility="collapsed")
st.sidebar.divider()
with st.sidebar.expander("THERMODYNAMIC CONTROLS",expanded=page=="Control Room"):
    with st.form("core_controls"):
        st.number_input("Boiler pressure (kPa)",3000.,15000.,step=100.,key="boiler_f")
        st.number_input("Condenser pressure (kPa)",5.,50.,step=.5,key="condenser_f")
        st.number_input("Turbine inlet (°C)",360.,600.,step=5.,key="temp_f")
        st.slider("Turbine efficiency (%)",60,100,key="turbine_f")
        st.slider("Pump efficiency (%)",60,100,key="pump_f")
        st.form_submit_button("Apply cycle settings",type="primary",
                              use_container_width=True,on_click=apply_inputs)
    if st.session_state.form_error:
        st.error(st.session_state.form_error)
    st.button("Reset reference plant",use_container_width=True,on_click=reset_inputs)
st.sidebar.caption("STEAM FLOW · Live control")
st.sidebar.slider("Mass flow (kg/s)",1.,200.,step=1.,key="mass_flow_ui",on_change=flow_changed)
st.sidebar.progress(len(st.session_state.completed)/6,
                    text=f"Missions: {len(st.session_state.completed)}/6 complete")
st.sidebar.caption("IF97 water properties · Steady-state model")

x=st.session_state.settings
try:
    r=solve(x)
except (ValueError,RuntimeError) as exc:
    st.error("The selected conditions cannot be solved: "+str(exc))
    st.stop()

st.markdown("""<div class='hero'><span class='eyebrow'>POWER PLANT ACADEMY / INTERACTIVE THERMODYNAMICS</span>
<h1>Engineer the power of steam.</h1><p>Operate the plant · Turn the flow handwheel · Build the cycle · Solve six engineering missions</p></div>""",
unsafe_allow_html=True)

if page=="Control Room":
    st.subheader("Live power-plant control room")
    metrics(r)
    for note in r.warnings: st.warning(note)
    st.markdown("### Steam-flow handwheel")
    a,b=st.columns([1,1])
    with a:
        st.html(wheel_markup(x.flow_kg_s))
        buttons=st.columns(4)
        for col,text,amount in zip(buttons,["↶ −10","↶ −1","+1 ↷","+10 ↷"],[-10,-1,1,10]):
            col.button(text,key=f"wheel_{amount}",on_click=adjust_flow,args=(amount,),use_container_width=True)
        st.caption("Fine adjustment: use the mass-flow slider in the sidebar. The wheel rotates as mass flow changes.")
    with b:
        st.markdown("<div class='card'><span class='eyebrow'>ENGINEERING RESPONSE</span><h3>What does turning the wheel do?</h3><p>In this simplified steady-state model, the wheel changes steam mass flow. Higher mass flow means more steam passes through the turbine each second.</p></div>",unsafe_allow_html=True)
        st.metric("Actual net output",f"{r.net_power_mw:.2f} MW")
        st.metric("Steam through turbine",f"{x.flow_kg_s:.1f} kg/s")
        st.metric("Thermal efficiency",f"{r.efficiency*100:.2f}%")
        if st.button("What did I learn from the handwheel?",use_container_width=True):
            st.info("Net power is mass flow multiplied by specific net work: "+
                    "Ẇnet = ṁ(wt − wp). With pressure, temperature and component efficiencies fixed, "+
                    "total power and heat-transfer rates change with flow; thermal efficiency remains constant. "+
                    "This control does not model actual valve throttling or pressure losses.")
    st.divider()
    left,right=st.columns([1.05,1])
    with left:
        st.subheader("Four-device plant")
        st.plotly_chart(schematic(r),use_container_width=True)
    with right:
        st.subheader("T–s thermodynamic path")
        st.plotly_chart(ts_chart(x,r),use_container_width=True)
    st.markdown("### Study the components")
    for col,name in zip(st.columns(4),PARTS):
        if col.button("Learn: "+name,key="learn_"+name,use_container_width=True): teach(name)
    st.markdown("### Four-state property table")
    states=pd.DataFrame(state_rows(r)).rename(columns={"number":"State","pressure_kpa":"P (kPa)",
          "temperature_c":"T (°C)","enthalpy_kj_kg":"h (kJ/kg)",
          "entropy_kj_kgk":"s (kJ/kg·K)","quality":"x","phase":"Phase"})
    st.dataframe(states.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download state CSV",states.to_csv(index=False),"rankinelab_states.csv","text/csv")
    cols=st.columns(4)
    for col,label,val in zip(cols,["Heat in","Heat out","Turbine output","Pump input"],
                              [r.heat_in_mw,r.heat_out_mw,r.turbine_power_mw,r.pump_power_mw]):
        col.metric(label,f"{val:.2f} MW")
    with st.expander("Net-power target calculator"):
        target=st.number_input("Desired net MW",min_value=1.,max_value=250.,value=45.,step=1.)
        needed=required_flow(target,x)
        st.metric("Steam mass flow required",f"{needed:.2f} kg/s")
        if needed>200: st.warning("Required mass flow exceeds configured limits.")

elif page=="Build the Plant":
    st.caption("MISSION 04 / DIRECT EQUIPMENT INSTALLATION")
    st.header("Build the four-device cycle")
    st.write("Choose an available machine, then click its location in the connected plant drawing. "+
             "The layout follows pump ↑ boiler → turbine ↓ condenser ← pump.")
    tray=st.columns(4)
    for col,name in zip(tray,PARTS):
        installed=name in st.session_state.board
        if col.button(("✓ " if installed else "+ ")+name,key="tray_"+name,
                      disabled=installed,use_container_width=True,
                      type="primary" if st.session_state.chosen==name else "secondary"):
            st.session_state.chosen=name
            st.rerun()
    if st.session_state.chosen:
        st.info("Selected **"+st.session_state.chosen+"**. Click a slot to install it.")
    st.markdown("### Closed-loop assembly board")
    def slot(i):
        name=st.session_state.board[i]
        state_label=["1 → 2","2 → 3","3 → 4","4 → 1"][i]
        st.caption(f"POSITION {i+1:02d} · {state_label}")
        if st.button(name.upper() if name else "+ INSTALL HERE",key=f"slot_{i}",
                     type="primary" if name else "secondary",use_container_width=True):
            picked=st.session_state.chosen
            if picked:
                st.session_state.board=[None if p==picked else p for p in st.session_state.board]
                st.session_state.board[i]=picked
                st.session_state.chosen=None
                st.rerun()
            if name:
                st.session_state.board[i]=None
                st.rerun()
            st.toast("Choose an item from the tray first.")
    top=st.columns([1,1,1])
    with top[0]: slot(1)
    with top[1]: st.markdown("<div class='rail'>━━━━ ➜</div>",unsafe_allow_html=True)
    with top[2]: slot(2)
    mid=st.columns([1,2,1])
    with mid[0]: st.markdown("<div class='rail'>↑</div>",unsafe_allow_html=True)
    with mid[1]:
        count=sum(v is not None for v in st.session_state.board)
        st.markdown(f"<div class='cycle-center'><b>RANKINE CYCLE</b><br><span class='small'>{count} of 4 machines installed</span></div>",unsafe_allow_html=True)
    with mid[2]: st.markdown("<div class='rail'>↓</div>",unsafe_allow_html=True)
    bottom=st.columns([1,1,1])
    with bottom[0]: slot(0)
    with bottom[1]: st.markdown("<div class='rail'>⬅ ━━━━</div>",unsafe_allow_html=True)
    with bottom[2]: slot(3)
    st.caption("With no part selected, click a machine to remove it. Select another part to replace it.")
    verify,reset=st.columns([3,1])
    if verify.button("VERIFY POWER PLANT",type="primary",use_container_width=True):
        board=st.session_state.board
        if any(name is None for name in board):
            st.error("Install all four components before verification.")
        elif board==list(PARTS):
            win(4,"Plant assembled successfully",
                "Liquid leaves the condenser, the pump raises its pressure, the boiler adds heat, "+
                "the turbine creates useful work, and the condenser completes the closed loop.")
        else:
            correct=sum(a==b for a,b in zip(board,PARTS))
            st.warning(f"{correct}/4 machine positions correct. Begin at the condenser exit: the pump comes first.")
    if reset.button("Reset build",use_container_width=True):
        st.session_state.board=[None]*4
        st.session_state.chosen=None
        st.rerun()
    if 4 in st.session_state.completed:
        st.success("Construction mission complete. Unlock the equipment lessons below.")
        for col,name in zip(st.columns(4),PARTS):
            if col.button("Study "+name,key="post_"+name,use_container_width=True): teach(name)

elif page=="Mission Academy":
    st.header("Six engineering missions")
    missions=["Power delivery","Efficiency challenge","Balanced optimization",
              "Build the plant","Fault detective","Operator shift"]
    for group_start in (0,3):
        group=st.columns(3)
        for j,col in enumerate(group):
            i=group_start+j
            state="COMPLETE ✓" if i+1 in st.session_state.completed else "READY"
            col.markdown(f"<div class='card'><span class='eyebrow'>MISSION {i+1:02d} · {state}</span><h4>{missions[i]}</h4></div>",unsafe_allow_html=True)
    choice=st.selectbox("Choose challenge",range(1,7),format_func=lambda n:f"{n:02d} · {missions[n-1]}")
    q=r.states[3].quality
    moisture_ok=q is None or q>=.85
    if choice==4:
        st.info("Use the **Build the Plant** page for the direct-installation mission.")
    elif choice in (1,2,3):
        tests={1:[("Net power ≥45 MW",r.net_power_mw>=45),
                  ("Steam flow ≤55 kg/s",x.flow_kg_s<=55)],
               2:[("Thermal efficiency ≥36%",r.efficiency>=.36),
                  ("Exit quality ≥0.85 or single-phase vapor",moisture_ok)],
               3:[("Net power ≥45 MW",r.net_power_mw>=45),
                  ("Thermal efficiency ≥36%",r.efficiency>=.36),
                  ("Exhaust quality acceptable",moisture_ok),
                  ("Flow ≤60 kg/s",x.flow_kg_s<=60)]}[choice]
        metrics(r)
        for label,passed in tests: st.write(("✅ " if passed else "⬜ ")+label)
        st.caption("Use the thermodynamic controls in the sidebar. Steam flow can also be adjusted by the handwheel in Control Room.")
        if st.button("CHECK ENGINEERING TARGETS",type="primary"):
            if all(ok for _,ok in tests):
                insight={1:"Power is specific net work multiplied by mass flow, so available flow matters.",
                         2:"Thermal efficiency and turbine exit moisture must be balanced.",
                         3:"Engineering optimization means satisfying several constraints at once."}[choice]
                win(choice,"Engineering mission passed",insight)
            else: st.error("Some targets remain unmet. Adjust your inputs and retry.")
    elif choice==5:
        scenarios=[(replace(Settings(),turbine_eff=.65),"Turbine efficiency decreased"),
                   (replace(Settings(),condenser_kpa=40),"Condenser pressure increased"),
                   (replace(Settings(),inlet_c=390),"Turbine inlet temperature decreased")]
        if st.button("Generate another fault"):
            st.session_state.fault=random.randrange(3)
            st.rerun()
        faulty,answer=scenarios[st.session_state.fault]
        good,bad=solve(Settings()),solve(faulty)
        st.dataframe(pd.DataFrame({"Reading":["Condenser pressure (kPa)","Inlet temperature (°C)",
                                "Turbine efficiency (%)","Net power (MW)","Efficiency (%)"],
          "Reference":[10,480,85,good.net_power_mw,good.efficiency*100],
          "Faulty":[faulty.condenser_kpa,faulty.inlet_c,faulty.turbine_eff*100,
                    bad.net_power_mw,bad.efficiency*100]}).round(3),hide_index=True,use_container_width=True)
        guess=st.radio("What caused the change?",[s[1] for s in scenarios])
        if st.button("Submit diagnosis",type="primary"):
            if guess==answer: win(5,"Fault correctly diagnosed",
                "A baseline comparison identifies the changed input and connects it to plant performance.")
            else: st.error("Compare the reference and faulty input measurements again.")
    else:
        stages=[("Morning demand",40,45,0),("Peak demand",55,60,0),
                ("Efficiency shift",0,70,.36)]
        stage=st.session_state.shift
        if stage>=len(stages):
            st.success("All operator-shift checkpoints complete.")
            if st.button("Restart operator shift"):
                st.session_state.shift=0
                st.rerun()
        else:
            name,power,max_flow,eff=stages[stage]
            st.progress(stage/3,text=f"CHECKPOINT {stage+1}/3 · {name}")
            st.write(f"Flow ≤{max_flow} kg/s; "+
                     (f"net power ≥{power} MW." if eff==0 else
                      f"efficiency ≥{eff:.0%} and acceptable exhaust quality."))
            metrics(r)
            ok=x.flow_kg_s<=max_flow and (r.net_power_mw>=power if eff==0 else
                                           r.efficiency>=eff and moisture_ok)
            if st.button("Validate shift conditions",type="primary"):
                if ok:
                    st.session_state.shift+=1
                    if st.session_state.shift==3: st.session_state.completed.add(6)
                    celebrate("Checkpoint passed","Operators adjust conditions to meet demand while respecting constraints.")
                else: st.error("Adjust operating settings to meet this checkpoint.")

elif page=="Guided Tour":
    i=st.session_state.tour
    name=PARTS[i]
    st.caption(f"COMPONENT {i+1} OF 4")
    st.header(name)
    st.progress((i+1)/4)
    a,b=st.columns([1.05,1])
    with a: st.plotly_chart(schematic(r,focus=i),use_container_width=True)
    with b:
        head,desc,equation,learn=LESSONS[name]
        st.subheader(head)
        st.write(desc)
        st.latex(equation)
        st.info("**What you learned:** "+learn)
        if st.button("Open interactive lesson",use_container_width=True): teach(name)
    prev,next_=st.columns(2)
    if prev.button("← Previous component",disabled=i==0,use_container_width=True):
        st.session_state.tour-=1; st.rerun()
    if next_.button("Next component →",disabled=i==3,use_container_width=True):
        st.session_state.tour+=1; st.rerun()
    if i==3: st.success("Cycle complete: pump → boiler → turbine → condenser → pump.")

elif page=="Compare":
    st.header("Compare operating strategies")
    a,b=st.columns(2)
    if a.button("Save current settings as A"):
        st.session_state.case_a=x; st.rerun()
    if b.button("Save current settings as B"):
        st.session_state.case_b=x; st.rerun()
    cases={"Saved A":st.session_state.case_a,"Saved B":st.session_state.case_b,
           "Baseline":Settings(),"Hotter inlet":replace(Settings(),inlet_c=550),
           "Lower condenser pressure":replace(Settings(),condenser_kpa=5),
           "Ideal components":replace(Settings(),turbine_eff=1.,pump_eff=1.),
           "High-performance mission":Settings(12000,5,600,50,.85,.85)}
    sa=cases[a.selectbox("Case A",list(cases),index=0)]
    sb=cases[b.selectbox("Case B",list(cases),index=1)]
    ra,rb=solve(sa),solve(sb)
    pairs=[("Net power (MW)",ra.net_power_mw,rb.net_power_mw),
           ("Efficiency (%)",ra.efficiency*100,rb.efficiency*100),
           ("Specific net work (kJ/kg)",ra.net_work,rb.net_work),
           ("Heat input (MW)",ra.heat_in_mw,rb.heat_in_mw),
           ("Steam flow (kg/s)",sa.flow_kg_s,sb.flow_kg_s),
           ("Back-work ratio (%)",ra.back_work_ratio*100,rb.back_work_ratio*100)]
    st.dataframe(pd.DataFrame([{"Metric":name,"A":left,"B":right,
        "Change (%)":(right-left)/left*100 if left else None}
        for name,left,right in pairs]).round(3),hide_index=True,use_container_width=True)
    f=make_subplots(rows=1,cols=2,subplot_titles=["Efficiency (%)","Net power (MW)"])
    for j,vals in enumerate(([ra.efficiency*100,rb.efficiency*100],
                              [ra.net_power_mw,rb.net_power_mw]),1):
        f.add_trace(go.Bar(x=["A","B"],y=vals,marker_color=[BLUE,ORANGE],showlegend=False),row=1,col=j)
    st.plotly_chart(fig_style(f,350),use_container_width=True)
    st.info("Higher MW does not necessarily mean higher efficiency: mass flow also affects total power.")
    st.dataframe(pd.DataFrame({"Input":list(asdict(sa)),
        "Case A":list(asdict(sa).values()),"Case B":list(asdict(sb).values())}),
        hide_index=True,use_container_width=True)

elif page=="Investigations":
    st.header("Five engineering investigations")
    st.caption("One-factor-at-a-time studies. Other inputs stay fixed at the reference operating point.")
    ref=st.radio("Reference cycle",["Baseline","Current settings"],horizontal=True)
    base=Settings() if ref=="Baseline" else x
    studies={"Boiler pressure (kPa)":("boiler_kpa",3000,15000),
             "Condenser pressure (kPa)":("condenser_kpa",5,50),
             "Turbine inlet temperature (°C)":("inlet_c",360,600),
             "Turbine efficiency":("turbine_eff",.60,1.),
             "Steam mass flow (kg/s)":("flow_kg_s",10,100)}
    label=st.selectbox("Choose study",list(studies))
    key,lo,hi=studies[label]
    df=pd.DataFrame(sweep(base,key,lo,hi,25))
    f=make_subplots(rows=1,cols=3,subplot_titles=["Efficiency (%)","Power (MW)","Exit quality"])
    for i,(field,color) in enumerate([("efficiency_pct",CYAN),("net_power_mw",ORANGE),
                                     ("exit_quality",GREEN)],1):
        f.add_trace(go.Scatter(x=df["input"],y=df[field],mode="lines+markers",
             line=dict(color=color,width=3),marker=dict(size=5),showlegend=False),row=1,col=i)
        f.update_xaxes(title_text=label,row=1,col=i)
    f.add_hline(y=.85,line_dash="dash",line_color="#ff718d",row=1,col=3)
    st.plotly_chart(fig_style(f,400),use_container_width=True)
    st.dataframe(df.round(4),hide_index=True,use_container_width=True)
    st.caption(f"Valid cases: {(df.status=='OK').sum()}/25. Undefined quality is a single-phase state or an invalid case; see Status.")
    st.download_button("Download study CSV",df.to_csv(index=False),key+".csv","text/csv")
    explanations={"boiler_kpa":"Changing boiler pressure influences efficiency and exhaust moisture.",
                  "condenser_kpa":"Increasing condenser pressure reduces turbine expansion work.",
                  "inlet_c":"More superheat can improve turbine work but raises material concerns.",
                  "turbine_eff":"Turbine irreversibility directly reduces specific work.",
                  "flow_kg_s":"Total MW scales with flow when state properties and specific work remain constant."}
    st.info("**Thermodynamic interpretation:** "+explanations[key])
    package=io.BytesIO()
    with ZipFile(package,"w",ZIP_DEFLATED) as archive:
        for name,(variable,low,high) in studies.items():
            archive.writestr(variable+".csv",pd.DataFrame(sweep(base,variable,low,high,25)).to_csv(index=False))
    st.download_button("Download all five investigation CSVs",package.getvalue(),
                       "rankinelab_investigations.zip","application/zip")

else:
    st.header("Engineering validation")
    ideal=solve(replace(x,turbine_eff=1.,pump_eff=1.))
    h=[state.enthalpy_kj_kg for state in r.states]
    recovered_t=(h[2]-h[3])/(h[2]-r.turbine_isentropic_h)
    recovered_p=(r.pump_isentropic_h-h[0])/(h[1]-h[0])
    checks=[("First-law residual",abs(r.energy_residual)<1e-7,r.energy_residual,"kJ/kg"),
            ("Recovered turbine efficiency",abs(recovered_t-x.turbine_eff)<1e-7,recovered_t*100,"%"),
            ("Recovered pump efficiency",abs(recovered_p-x.pump_eff)<1e-7,recovered_p*100,"%"),
            ("Efficiency below loose Carnot limit",r.efficiency<r.carnot_limit,r.carnot_limit*100,"% bound"),
            ("Ideal-component efficiency >= actual",ideal.efficiency+1e-8>=r.efficiency,
             ideal.efficiency*100,"% ideal")]
    st.dataframe(pd.DataFrame([{"Check":name,"Result":"PASS" if ok else "REVIEW",
             "Value":value,"Unit":unit} for name,ok,value,unit in checks]).round(8),
             hide_index=True,use_container_width=True)
    if all(row[1] for row in checks): st.success("Internal conservation and efficiency checks pass for this operating point.")
    else: st.error("At least one internal check requires review.")
    st.warning("These are internal consistency checks, not independent textbook validation. "
               "Steam-table and worked-example comparisons must be documented separately.")
    st.latex(r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}")
    st.latex(r"\dot W_{net}=\dot m[(h_3-h_4)-(h_2-h_1)]")
    with st.expander("Model assumptions and operating limits",expanded=True):
        st.write("Steady-flow pure-water Rankine cycle; saturated liquid leaving condenser; superheated turbine inlet; "
                 "adiabatic pump and turbine; negligible kinetic and potential energy changes; "
                 "zero boiler/condenser pressure drop; specified isentropic efficiencies. "
                 "The handwheel changes prescribed mass flow, not valve pressure loss or steam-plant dynamics. "
                 "Model warnings use educational thresholds for quality <0.85, inlet temperature >540 °C "
                 "and condenser pressure <10 kPa. They are not universal certified equipment limits.")

st.divider()
st.caption("RankineLab · USC AME 310 · IAPWS-IF97 steam properties · Educational steady-state model")
