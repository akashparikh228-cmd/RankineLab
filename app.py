"""RankineLab V11: polished Streamlit front-end for rankine_model.py."""
import io
import html
import random
from dataclasses import asdict, replace
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components
from rankine_model import (Settings, solve, state_rows, sweep, required_flow,
                           saturation_dome, cycle_paths, if97_reference_checks)

st.set_page_config(page_title="RankineLab | Steam Power Academy", page_icon="⚡",
                   layout="wide", initial_sidebar_state="collapsed")
NAVY, PANEL, GRID = "#080f1d", "#142239", "#29405b"
WHITE, MUTE = "#f0f6ff", "#a4bbd2"
TEAL, BLUE, AMBER, GREEN = "#62e5e9", "#78a8ff", "#ffb671", "#61e2af"
PARTS = ("Pump", "Boiler", "Turbine", "Condenser")
COLORS = dict(zip(PARTS, (BLUE, AMBER, GREEN, TEAL)))
PAGES = ("Overview", "Build Lab", "Missions", "Guided Tour", "Compare", "Investigations", "Validation")
STUDIES = {
    "Boiler pressure (kPa)": ("boiler_kpa", 3000., 15000.),
    "Condenser pressure (kPa)": ("condenser_kpa", 5., 50.),
    "Turbine inlet temperature (°C)": ("inlet_c", 360., 600.),
    "Turbine efficiency": ("turbine_eff", .60, 1.),
    "Steam flow (kg/s)": ("flow_kg_s", 10., 100.),
}
LESSONS = {
    "Pump": ("Pressure is raised", "Liquid water enters the pump at condenser pressure and leaves at boiler pressure.", r"w_p=h_2-h_1", "Pressure increase requires pump work, but liquid pumping requires relatively little work."),
    "Boiler": ("Heat is supplied", "The pressurized water receives heat until it becomes superheated steam.", r"q_{in}=h_3-h_2", "Heat input changes the working fluid enthalpy without a modeled pressure drop."),
    "Turbine": ("Useful shaft work", "Expanding steam transfers energy to the turbine shaft.", r"w_t=h_3-h_4", "Turbine efficiency reduces actual work relative to an isentropic expansion; exhaust quality matters."),
    "Condenser": ("Heat is rejected", "The exhaust rejects heat and becomes saturated liquid before returning to the pump.", r"q_{out}=h_4-h_1", "Lower condenser pressure often improves output but depends on cooling conditions."),
}

st.markdown('''<style>
.stApp{background:radial-gradient(ellipse at 90% -12%,#163653 0%,#091427 40%,#080f1d 80%);color:#f0f6ff}
[data-testid="stSidebar"]{display:none}
.block-container{max-width:1460px;padding-top:1rem;padding-bottom:2rem}
h1,h2,h3{letter-spacing:-.035em}
[data-testid="stMetric"]{background:linear-gradient(145deg,#1a314a,#111e32);border:1px solid #365572;border-radius:15px;padding:15px}
[data-testid="stMetricValue"]{color:#72e1e8;font-weight:800}
.stButton>button{border-radius:12px;min-height:2.6rem;font-weight:700;border-color:#395a79;transition:all .18s ease}
.stButton>button:hover{border-color:#62e5e9;transform:translateY(-1px)}
.stButton>button[kind="primary"]{background:linear-gradient(110deg,#367edc,#159eae);border:0}
.hero{padding:26px 30px;margin:8px 0 17px;background:linear-gradient(115deg,#1c4161,#102037 78%);border:1px solid #426c88;border-radius:21px}
.eyebrow{color:#80e7ef;font-size:11px;letter-spacing:.19em;font-weight:800}
.hero h1{font-size:clamp(30px,4vw,50px);line-height:1.08;margin:10px 0;color:#fff}
.hero p{color:#b5cce0;margin:0;font-size:15px}
.panel{padding:19px;background:linear-gradient(150deg,#162b43,#101e32);border:1px solid #34516d;border-radius:17px;margin:8px 0 15px}
.panel h3{margin:4px 0 10px}.muted{color:#a4bbd2;font-size:13px}
.rule{height:1px;background:#2b435c;margin:19px 0}
div[data-testid="stRadio"] div[role="radiogroup"]{gap:7px;flex-wrap:wrap}
div[data-testid="stRadio"] div[role="radiogroup"] label{background:#14253a;border:1px solid #2e4b65;border-radius:12px;padding:7px 10px;transition:.15s}
div[data-testid="stRadio"] div[role="radiogroup"] label:hover{border-color:#65dfe6}
div[data-testid="stRadio"] div[role="radiogroup"] label[data-baseweb="radio"]>div:first-child{display:none}
.small-tag{display:inline-block;border:1px solid #4b718b;color:#a0ebf0;border-radius:50px;padding:5px 11px;font-size:11px;font-weight:700;margin:11px 7px 0 0}
[data-testid="stDataFrame"]{border-radius:11px;overflow:hidden}
@media(max-width:700px){.block-container{padding-left:.6rem;padding-right:.6rem}.hero{padding:18px}.hero h1{font-size:30px}}
</style>''', unsafe_allow_html=True)

if "settings" not in st.session_state:
    st.session_state.settings = Settings()
for key, value in {
    "nav":"Overview", "completed":set(), "selected_part":None,
    "board":[None]*4, "tour":0, "fault":0, "shift":0,
    "case_a":Settings(), "case_b":replace(Settings(),inlet_c=550),
}.items():
    if key not in st.session_state:
        st.session_state[key]=value

# Widget keys are synchronized by callback BEFORE rerender. No post-widget key mutation.
def load_widget_values(x):
    for key, value in asdict(x).items():
        st.session_state["control_"+key]=float(value)

if "control_boiler_kpa" not in st.session_state:
    load_widget_values(st.session_state.settings)

def update_cycle():
    keys=Settings.__dataclass_fields__
    trial=Settings(**{key:st.session_state["control_"+key] for key in keys})
    try:
        solve(trial)
        st.session_state.settings=trial
        st.session_state.control_error=""
    except (ValueError, RuntimeError) as exc:
        st.session_state.control_error=str(exc)

def set_flow(change):
    val=round(max(1.,min(200.,st.session_state.control_flow_kg_s+change)),2)
    st.session_state.control_flow_kg_s=val
    update_cycle()

def reset_cycle():
    x=Settings()
    load_widget_values(x)
    st.session_state.settings=x
    st.session_state.control_error=""

@st.dialog("What you learned", width="large")
def lesson(part):
    title, description, formula, takeaway=LESSONS[part]
    st.caption("POWER PLANT ENGINEERING · "+part.upper())
    st.title(title)
    st.write(description)
    st.latex(formula)
    st.info("**Engineering takeaway:** "+takeaway)
    if st.button("Continue",type="primary",use_container_width=True): st.rerun()

@st.dialog("Mission accomplished", width="large")
def award(title, takeaway):
    st.success("All mission requirements satisfied")
    st.header(title)
    st.write("**What you learned:** "+takeaway)
    if st.button("Continue exploring",type="primary",use_container_width=True): st.rerun()

def complete(n, title, takeaway):
    st.session_state.completed.add(n)
    award(title,takeaway)

def chart_style(fig, height=395):
    fig.update_layout(height=height,paper_bgcolor=PANEL,plot_bgcolor=PANEL,
       font=dict(color=WHITE,size=12),margin=dict(l=45,r=25,t=35,b=50),
       xaxis=dict(gridcolor=GRID,zeroline=False),yaxis=dict(gridcolor=GRID,zeroline=False),
       legend=dict(orientation="h",y=-.23))
    return fig


def plant_plot(r,focus=None):
    points=[(1,1),(1,5),(9,5),(9,1)]
    fig=go.Figure()
    for i in range(4):
        x0,y0=points[i]; x1,y1=points[(i+1)%4]
        fig.add_trace(go.Scatter(x=[x0,x1],y=[y0,y1],mode="lines",
                     line=dict(color="#2b8ca7",width=12),hoverinfo="skip",showlegend=False))
        fig.add_annotation(x=(x0+x1)/2,y=(y0+y1)/2,text=["▲","▶","▼","◀"][i],
                           showarrow=False,font=dict(color="#a0f4f4",size=22))
    for i,(xx,yy) in enumerate(points):
        part=PARTS[i]; active=focus is None or focus==i
        fig.add_shape(type="rect",x0=xx-1.35,x1=xx+1.35,y0=yy-.66,y1=yy+.66,
                      fillcolor=COLORS[part] if active else "#22364b",
                      line=dict(color="#c8edf4",width=2))
        fig.add_annotation(x=xx,y=yy+.13,text=f"<b>{part.upper()}</b>",showarrow=False,
                           font=dict(color="#0e2637" if active else WHITE,size=15))
        fig.add_annotation(x=xx,y=yy-.30,text=["1 → 2","2 → 3","3 → 4","4 → 1"][i],
                           showarrow=False,font=dict(color="#143348" if active else WHITE,size=11))
    fig.add_annotation(x=5,y=3.4,text="<b>STEAM POWER PLANT</b>",showarrow=False,font=dict(color=WHITE,size=20))
    fig.add_annotation(x=5,y=2.8,text=f"{r.net_power_mw:.2f} MW  ·  {r.efficiency:.2%}",
                       showarrow=False,font=dict(color=TEAL,size=16))
    fig.update_layout(paper_bgcolor=PANEL,plot_bgcolor=PANEL,height=395,showlegend=False,
         margin=dict(l=10,r=10,t=10,b=10),dragmode=False,
         xaxis=dict(visible=False,range=[-1,11],fixedrange=True),
         yaxis=dict(visible=False,range=[-.6,6.5],fixedrange=True))
    return fig

@st.cache_data(show_spinner=False)
def dome(): return saturation_dome(100)

def ts_plot(x,r):
    fig=go.Figure()
    data=dome()
    for col,label in ((0,"Saturated liquid"),(1,"Saturated vapor")):
        fig.add_trace(go.Scatter(x=[p[col] for p in data],y=[p[2] for p in data],
                                 mode="lines",name=label,line=dict(color="#3d91ad",width=2)))
    for part,points in cycle_paths(x).items():
        fig.add_trace(go.Scatter(x=[p[0] for p in points],y=[p[1] for p in points],
                                 mode="lines",name=part+" guide",line=dict(color=COLORS[part],width=2,dash="dash")))
    fig.add_trace(go.Scatter(x=[z.entropy_kj_kgk for z in r.states],
                             y=[z.temperature_c for z in r.states],mode="markers+text",
                             text=["1","2","3","4"],textposition="top right",name="Solved states",
                             marker=dict(color="white",size=10)))
    fig.update_xaxes(title="Specific entropy (kJ/kg·K)")
    fig.update_yaxes(title="Temperature (°C)")
    return chart_style(fig,400)

def metrics(r):
    q=r.states[3].quality
    vals=[("NET POWER",f"{r.net_power_mw:.2f} MW"),("THERMAL EFFICIENCY",f"{r.efficiency:.2%}"),
          ("TURBINE OUTPUT",f"{r.turbine_power_mw:.2f} MW"),("BACK-WORK RATIO",f"{r.back_work_ratio:.2%}"),
          ("EXHAUST",f"x = {q:.3f}" if q is not None else "Superheated")]
    for col,(label,val) in zip(st.columns(5),vals): col.metric(label,val)


def wheel_html(flow):
    frac=(flow-1)/199
    rotation=-90+frac*540
    return f'''<!doctype html><html><head><style>
    body{{margin:0;background:#142239;font-family:Arial;color:#eff6ff;text-align:center}}
    .surface{{border:1px solid #395672;border-radius:17px;background:radial-gradient(circle at center,#25435e,#101e32 75%);height:285px;overflow:hidden}}
    .tag{{font-size:11px;color:#89e9ee;letter-spacing:2px;font-weight:bold;padding-top:14px}}
    .sub{{font-size:12px;color:#b6c9da;margin-top:5px}}
    </style></head><body><div class="surface"><div class="tag">STEAM FLOW / CONTROL STATION 01</div>
    <div class="sub">Turn to regulate simulated mass flow</div>
    <svg viewBox="0 0 400 220" width="100%" height="211" aria-label="Rotating orange industrial handwheel">
    <defs><linearGradient id="rim"><stop stop-color="#ffdbac"/><stop offset="1" stop-color="#e58a43"/></linearGradient></defs>
    <circle cx="200" cy="112" r="95" fill="#142940" stroke="#446882" stroke-width="2"/>
    <circle cx="200" cy="112" r="80" fill="#152c45" stroke="#37566c" stroke-width="3"/>
    <g transform="rotate({rotation:.2f} 200 112)">
    <circle cx="200" cy="112" r="68" fill="none" stroke="url(#rim)" stroke-width="16"/>
    <g stroke="#ffc188" stroke-width="14" stroke-linecap="round">
    <line x1="200" y1="52" x2="200" y2="172"/>
    <line x1="149" y1="82" x2="251" y2="142"/>
    <line x1="149" y1="142" x2="251" y2="82"/></g>
    <circle cx="200" cy="112" r="25" fill="#28455d" stroke="#ffe1b5" stroke-width="4"/>
    <circle cx="200" cy="112" r="11" fill="#d7e4ee"/>
    <rect x="191" y="23" width="18" height="27" rx="4" fill="#fff0db"/></g>
    <text x="40" y="115" fill="#7be6ef" font-size="19" font-weight="bold">{flow:.1f}</text>
    <text x="40" y="130" fill="#aac5d7" font-size="10">kg/s</text>
    <text x="350" y="115" fill="#7be6ef" font-size="19" font-weight="bold" text-anchor="middle">{frac*100:.0f}%</text>
    <text x="350" y="130" fill="#aac5d7" font-size="10" text-anchor="middle">range</text>
    </svg></div></body></html>'''

# The navigation stays at the top. Thermodynamic controls are a horizontal expander.
st.markdown('''<div class="hero"><span class="eyebrow">USC · AME 310 / ENGINEERING THERMODYNAMICS</span>
<h1>RANKINELAB <span style="color:#72dfe8">/</span> Steam Power Academy</h1>
<p>Interactive steam-cycle laboratory · Real-water IF97 properties · Six engineering missions</p>
<span class="small-tag">FOUR-STATE RANKINE</span><span class="small-tag">LIVE POWER OUTPUT</span><span class="small-tag">INVESTIGATION LAB</span></div>''',unsafe_allow_html=True)
page=st.radio("Navigate",PAGES,horizontal=True,label_visibility="collapsed",key="nav")

with st.expander("⚙  PLANT OPERATING CONTROLS",expanded=page=="Overview"):
    ca,cb,cc=st.columns(3)
    with ca:
        st.number_input("Boiler pressure (kPa)",3000.,15000.,step=100.,key="control_boiler_kpa",on_change=update_cycle)
        st.number_input("Condenser pressure (kPa)",5.,50.,step=.5,key="control_condenser_kpa",on_change=update_cycle)
    with cb:
        st.number_input("Turbine inlet (°C)",360.,600.,step=5.,key="control_inlet_c",on_change=update_cycle)
        st.slider("Turbine efficiency",.60,1.,step=.01,key="control_turbine_eff",on_change=update_cycle)
    with cc:
        st.slider("Pump efficiency",.60,1.,step=.01,key="control_pump_eff",on_change=update_cycle)
        st.number_input("Steam mass flow (kg/s)",1.,200.,step=1.,key="control_flow_kg_s",on_change=update_cycle)
    st.button("↺ Reset reference plant",on_click=reset_cycle)
    if st.session_state.get("control_error"):
        st.error("Input rejected; previous valid cycle is retained. "+st.session_state.control_error)

x=st.session_state.settings
try: r=solve(x)
except (ValueError,RuntimeError) as exc:
    st.error("Unable to calculate this operating point: "+str(exc)); st.stop()

if page=="Overview":
    st.header("Live plant operations")
    metrics(r)
    for notice in r.warnings: st.warning(notice)
    st.markdown("### Operator station · steam-flow handwheel")
    wl,wr=st.columns([1,1])
    with wl:
        components.html(wheel_html(x.flow_kg_s),height=296,scrolling=False)
        for col,(label,delta) in zip(st.columns(4),[("↶  −10",-10),("↶  −1",-1),("+1  ↷",1),("+10  ↷",10)]):
            col.button(label,key=f"turn_{delta}",on_click=set_flow,args=(delta,),use_container_width=True)
        st.caption("Each click turns the wheel and recalculates the actual power and heat-transfer rates.")
    with wr:
        st.markdown('''<div class="panel"><span class="eyebrow">OPERATING PRINCIPLE</span>
        <h3>Turn the wheel. Change the power.</h3><p>Increase prescribed steam mass flow and more working fluid passes through the turbine per second. At fixed pressure, temperature, and equipment efficiencies, <b>MW increases while thermal efficiency remains constant</b>.</p>
        <span class="muted">This is a teaching flow control, not a valve-throttling or transient-flow model.</span></div>''',unsafe_allow_html=True)
        m1,m2=st.columns(2)
        m1.metric("Steam throughput",f"{x.flow_kg_s:.1f} kg/s")
        m2.metric("Boiler heat input",f"{r.heat_in_mw:.2f} MW")
        with st.expander("What did I learn from turning the handwheel?"):
            st.latex(r"\dot W_{net}=\dot m\left[(h_3-h_4)-(h_2-h_1)\right]")
            st.write("The wheel controls mass flow, not specific enthalpy. Net MW changes in direct proportion to flow if the four cycle states stay fixed. Thermal efficiency is independent of flow in this model.")
    st.markdown("### The closed-loop power plant")
    left,right=st.columns([1.05,1])
    with left: st.plotly_chart(plant_plot(r),use_container_width=True)
    with right: st.plotly_chart(ts_plot(x,r),use_container_width=True)
    st.caption("T–s dashed segments are visual guides connecting solved state points, not exact process-path integration.")
    st.markdown("### Learn the equipment")
    for col,part in zip(st.columns(4),PARTS):
        if col.button(part+"  ↗",key="study_"+part,use_container_width=True): lesson(part)
    st.markdown("### Thermodynamic state ledger")
    data=pd.DataFrame(state_rows(r))
    st.dataframe(data.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download state table CSV",data.to_csv(index=False),"rankinelab_states.csv","text/csv")
    c1,c2,c3,c4=st.columns(4)
    for col,label,value in zip((c1,c2,c3,c4),("Heat added","Heat rejected","Turbine power","Pump work"),
                               (r.heat_in_mw,r.heat_out_mw,r.turbine_power_mw,r.pump_power_mw)):
        col.metric(label,f"{value:.2f} MW")
    with st.expander("Calculate mass flow for a target net power"):
        target=st.number_input("Target net MW",1.,250.,45.,step=1.)
        st.metric("Required flow",f"{required_flow(target,x):.2f} kg/s")

elif page=="Build Lab":
    st.caption("MISSION 04 · FOUR-MACHINE CONSTRUCTION")
    st.header("Build a working steam cycle")
    st.write("Pick an equipment tile, then click its position in the schematic. Start from the condenser outlet and follow the arrows. No separate drag-list interface.")
    st.markdown("#### 1 · Equipment tray")
    for col,part in zip(st.columns(4),PARTS):
        used=part in st.session_state.board
        if col.button(("✓ Installed · " if used else "＋ ")+part,key="tray_"+part,disabled=used,
                     use_container_width=True,type="primary" if st.session_state.selected_part==part else "secondary"):
            st.session_state.selected_part=part; st.rerun()
    if st.session_state.selected_part: st.info(f"Selected: **{st.session_state.selected_part}** · Click its installation position below.")
    st.markdown("#### 2 · Install the machines")
    def installation_slot(i):
        part=st.session_state.board[i]
        st.caption(f"SLOT {i+1} · "+("LOWER LEFT","UPPER LEFT","UPPER RIGHT","LOWER RIGHT")[i])
        if st.button(part.upper() if part else "＋ EMPTY MACHINE BAY",key="bay_"+str(i),
                     type="primary" if part else "secondary",use_container_width=True):
            selected=st.session_state.selected_part
            if selected is not None:
                st.session_state.board=[None if p==selected else p for p in st.session_state.board]
                st.session_state.board[i]=selected
                st.session_state.selected_part=None
                st.rerun()
            if part is not None:
                st.session_state.board[i]=None; st.rerun()
            st.toast("Select a machine from the equipment tray first.")
    t=st.columns([1,1,1]);
    with t[0]: installation_slot(1)
    with t[1]: st.markdown('<div style="text-align:center;color:#62e5e9;font-size:35px;padding-top:21px">━━ ➜</div>',unsafe_allow_html=True)
    with t[2]: installation_slot(2)
    m=st.columns([1,2,1])
    with m[0]: st.markdown('<div style="text-align:center;color:#62e5e9;font-size:43px">↑</div>',unsafe_allow_html=True)
    with m[1]:
        num=sum(z is not None for z in st.session_state.board)
        st.markdown(f'<div class="panel" style="text-align:center"><span class="eyebrow">CLOSED LOOP</span><h3>{num} / 4 machines installed</h3><span class="muted">Pressure · Heat · Work · Condensation</span></div>',unsafe_allow_html=True)
    with m[2]: st.markdown('<div style="text-align:center;color:#62e5e9;font-size:43px">↓</div>',unsafe_allow_html=True)
    b=st.columns([1,1,1])
    with b[0]: installation_slot(0)
    with b[1]: st.markdown('<div style="text-align:center;color:#62e5e9;font-size:35px;padding-top:21px">⬅ ━━</div>',unsafe_allow_html=True)
    with b[2]: installation_slot(3)
    st.caption("Click an installed part with no tray selection to remove it. Every machine must occupy a unique position.")
    a1,a2=st.columns([3,1])
    if a1.button("VERIFY COMPLETE POWER PLANT",type="primary",use_container_width=True):
        if any(z is None for z in st.session_state.board): st.error("Install all four machines first.")
        elif st.session_state.board==list(PARTS):
            complete(4,"You assembled the Rankine cycle", "Pump → Boiler → Turbine → Condenser → Pump. Every component has a distinct energy-transfer role.")
        else:
            correct=sum(a==b for a,b in zip(st.session_state.board,PARTS))
            st.warning(f"{correct}/4 positions correct. Begin with liquid leaving the condenser; it enters the pump.")
    if a2.button("Reset assembly",use_container_width=True):
        st.session_state.board=[None]*4;st.session_state.selected_part=None;st.rerun()
    if 4 in st.session_state.completed:
        st.success("Assembly completed. Explore the physics behind each machine:")
        for col,part in zip(st.columns(4),PARTS):
            if col.button("Learn · "+part,key="after_"+part,use_container_width=True): lesson(part)

elif page=="Missions":
    st.header("Six-mission engineering academy")
    st.progress(len(st.session_state.completed)/6,text=f"{len(st.session_state.completed)} / 6 missions completed")
    mission_names=("01 · Power dispatch","02 · Efficiency challenge","03 · Balanced optimization",
                   "04 · Construct the cycle","05 · Fault detective","06 · Operator shift")
    for offset in (0,3):
        for col,i in zip(st.columns(3),range(offset,offset+3)):
            status="COMPLETED ✓" if i+1 in st.session_state.completed else "READY"
            col.markdown(f'<div class="panel"><span class="eyebrow">{status}</span><h3>{mission_names[i]}</h3></div>',unsafe_allow_html=True)
    chosen=st.selectbox("Choose mission",range(1,7),format_func=lambda n:mission_names[n-1])
    q=r.states[3].quality; dry=q is None or q>=.85
    if chosen==4: st.info("Open **Build Lab** in the top navigation to complete this mission.")
    elif chosen in (1,2,3):
        rules={1:[("Power ≥45 MW",r.net_power_mw>=45),("Mass flow ≤55 kg/s",x.flow_kg_s<=55)],
               2:[("Efficiency ≥36%",r.efficiency>=.36),("Quality ≥0.85 or superheated",dry)],
               3:[("Power ≥45 MW",r.net_power_mw>=45),("Efficiency ≥36%",r.efficiency>=.36),
                  ("Acceptable turbine exhaust",dry),("Flow ≤60 kg/s",x.flow_kg_s<=60)]}[chosen]
        metrics(r)
        for name,okay in rules: st.write(("✅ " if okay else "⬜ ")+name)
        if st.button("EVALUATE MISSION",type="primary"):
            if all(p for _,p in rules):
                notes={1:"At fixed states, mass flow sets the scale of total power.",
                       2:"Efficiency improvements must be balanced with turbine moisture.",
                       3:"Real optimization balances multiple engineering constraints."}
                complete(chosen,"Mission requirements achieved",notes[chosen])
            else: st.error("Not all requirements have been met. Change the top operating controls.")
    elif chosen==5:
        cases=[(replace(Settings(),turbine_eff=.65),"Lower turbine efficiency"),
               (replace(Settings(),condenser_kpa=40),"Higher condenser pressure"),
               (replace(Settings(),inlet_c=390),"Lower inlet temperature")]
        if st.button("Generate another fault"):
            st.session_state.fault=random.randrange(3);st.rerun()
        faulty,answer=cases[st.session_state.fault]
        base,failed=solve(Settings()),solve(faulty)
        st.dataframe(pd.DataFrame({"Reading":["Condenser pressure, kPa","Turbine inlet, °C","Turbine efficiency, %","Net power, MW"],
          "Reference":[10,480,85,base.net_power_mw],
          "Underperforming plant":[faulty.condenser_kpa,faulty.inlet_c,faulty.turbine_eff*100,failed.net_power_mw]}).round(3),
          hide_index=True,use_container_width=True)
        answer_given=st.radio("Identify the cause",[item[1] for item in cases])
        if st.button("SUBMIT DIAGNOSIS",type="primary"):
            if answer_given==answer: complete(5,"Fault identified","Compare measured inputs against a reference before interpreting power losses.")
            else: st.error("Compare which operating input has changed.")
    else:
        stages=[("Morning",40,45,None),("Peak",55,60,None),("Night efficiency",None,70,.36)]
        idx=st.session_state.shift
        if idx==3:
            st.success("Operator shift completed")
            if st.button("Restart shift"): st.session_state.shift=0;st.rerun()
        else:
            label,min_power,max_flow,min_eff=stages[idx]
            st.subheader(f"Checkpoint {idx+1} of 3 · {label}")
            st.write(f"Flow limit: {max_flow} kg/s. "+(f"Power target: ≥{min_power} MW." if min_power else "Efficiency target: ≥36%, with acceptable exhaust quality."))
            metrics(r)
            ok=x.flow_kg_s<=max_flow and (r.net_power_mw>=min_power if min_power else r.efficiency>=min_eff and dry)
            if st.button("APPROVE CHECKPOINT",type="primary"):
                if ok:
                    st.session_state.shift+=1
                    if st.session_state.shift==3: st.session_state.completed.add(6)
                    award("Checkpoint passed","Power plant operators respond to changing production and efficiency constraints.")
                else: st.error("Operating point does not satisfy this checkpoint.")

elif page=="Guided Tour":
    st.header("The journey of a water molecule")
    idx=st.session_state.tour; part=PARTS[idx]
    st.progress((idx+1)/4,text=f"STATION {idx+1} / 4 · {part.upper()}")
    a,b=st.columns([1.1,1])
    with a: st.plotly_chart(plant_plot(r,focus=idx),use_container_width=True)
    with b:
        head,desc,eq,takeaway=LESSONS[part]
        st.subheader(head);st.write(desc);st.latex(eq);st.info("**What you learned:** "+takeaway)
        if st.button("Open learning pop-up"): lesson(part)
    prev,nxt=st.columns(2)
    if prev.button("← Previous",disabled=idx==0,use_container_width=True):st.session_state.tour-=1;st.rerun()
    if nxt.button("Next →",disabled=idx==3,use_container_width=True):st.session_state.tour+=1;st.rerun()

elif page=="Compare":
    st.header("Operating strategy studio")
    a,b=st.columns(2)
    if a.button("Save current as Case A",use_container_width=True):st.session_state.case_a=x;st.rerun()
    if b.button("Save current as Case B",use_container_width=True):st.session_state.case_b=x;st.rerun()
    presets={"Saved A":st.session_state.case_a,"Saved B":st.session_state.case_b,
             "Baseline":Settings(),"Superheated":replace(Settings(),inlet_c=550),
             "Lower condenser pressure":replace(Settings(),condenser_kpa=5),
             "Ideal equipment":replace(Settings(),turbine_eff=1.,pump_eff=1.),
             "High-performance experiment":Settings(12000,5,600,50,.85,.85)}
    sa=presets[a.selectbox("Scenario A",list(presets),index=0)]
    sb=presets[b.selectbox("Scenario B",list(presets),index=1)]
    ra,rb=solve(sa),solve(sb)
    names=["Efficiency (%)","Net power (MW)","Specific net work (kJ/kg)","Heat input (MW)","Steam flow (kg/s)"]
    av=[ra.efficiency*100,ra.net_power_mw,ra.net_work,ra.heat_in_mw,sa.flow_kg_s]
    bv=[rb.efficiency*100,rb.net_power_mw,rb.net_work,rb.heat_in_mw,sb.flow_kg_s]
    st.dataframe(pd.DataFrame({"Metric":names,"Case A":av,"Case B":bv,
        "Relative change (%)":[100*(bb-aa)/aa if aa else None for aa,bb in zip(av,bv)]}).round(3),
        hide_index=True,use_container_width=True)
    fig=make_subplots(rows=1,cols=2,subplot_titles=["Efficiency (%)","Net power (MW)"])
    for idx,values in enumerate(([ra.efficiency*100,rb.efficiency*100],[ra.net_power_mw,rb.net_power_mw]),1):
        fig.add_trace(go.Bar(x=["A","B"],y=values,marker_color=[BLUE,AMBER],showlegend=False),row=1,col=idx)
    st.plotly_chart(chart_style(fig,330),use_container_width=True)
    st.info("Compare MW and thermal efficiency independently; increased flow raises total power without necessarily changing efficiency.")

elif page=="Investigations":
    st.header("Five parameter investigations")
    st.write("One factor is varied at a time, keeping all other input settings fixed. Export data for your technical report.")
    base=Settings() if st.radio("Reference",["Baseline","Current operating point"],horizontal=True)=="Baseline" else x
    label=st.selectbox("Study",list(STUDIES))
    field,lo,hi=STUDIES[label]
    df=pd.DataFrame(sweep(base,field,lo,hi,25))
    fig=make_subplots(rows=1,cols=3,subplot_titles=["Thermal efficiency (%)","Net power (MW)","Exit quality"])
    for idx,(column,color) in enumerate((("efficiency_pct",TEAL),("net_power_mw",AMBER),("exit_quality",GREEN)),1):
        fig.add_trace(go.Scatter(x=df["input"],y=df[column],mode="lines+markers",
            line=dict(color=color,width=3),marker=dict(size=4),showlegend=False),row=1,col=idx)
        fig.update_xaxes(title_text=label,row=1,col=idx)
    fig.add_hline(y=.85,line_dash="dash",line_color="#ff7c95",row=1,col=3)
    st.plotly_chart(chart_style(fig,400),use_container_width=True)
    count=(df["status"]=="OK").sum()
    st.caption(f"{count}/25 cases solved. Single-phase vapor has no quality; failed cases show reasons in Status.")
    st.dataframe(df.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download this study CSV",df.to_csv(index=False),field+".csv","text/csv")
    notes={"boiler_kpa":"Boiler pressure affects heat-addition conditions and turbine exit moisture.",
           "condenser_kpa":"Higher condenser back pressure generally decreases turbine work and thermal efficiency.",
           "inlet_c":"Superheat influences work, efficiency and exhaust quality, subject to material limitations.",
           "turbine_eff":"Turbine irreversibility directly reduces extracted shaft work.",
           "flow_kg_s":"At unchanged state properties, net MW is proportional to steam mass flow; efficiency stays constant."}
    st.info("**Engineering interpretation:** "+notes[field])
    archive_stream=io.BytesIO()
    with ZipFile(archive_stream,"w",ZIP_DEFLATED) as archive:
        for _,(variable,low,high) in STUDIES.items():
            archive.writestr(variable+".csv",pd.DataFrame(sweep(base,variable,low,high,25)).to_csv(index=False))
    st.download_button("Export all five investigations",archive_stream.getvalue(),"rankinelab_investigations.zip","application/zip")

else:
    st.header("Validation and engineering assumptions")
    ideal=solve(replace(x,turbine_eff=1.,pump_eff=1.))
    h=[z.enthalpy_kj_kg for z in r.states]
    test_t=(h[2]-h[3])/(h[2]-r.turbine_isentropic_h)
    test_p=(r.pump_isentropic_h-h[0])/(h[1]-h[0])
    internal=[("Energy balance closure",abs(r.energy_residual)<1e-7,r.energy_residual,"kJ/kg"),
              ("Turbine efficiency recovery",abs(test_t-x.turbine_eff)<1e-7,test_t*100,"%"),
              ("Pump efficiency recovery",abs(test_p-x.pump_eff)<1e-7,test_p*100,"%"),
              ("Below loose Carnot upper limit",r.efficiency<r.carnot_limit,r.carnot_limit*100,"%"),
              ("Ideal-component efficiency not lower",ideal.efficiency+1e-8>=r.efficiency,ideal.efficiency*100,"%")]
    st.subheader("1 · Internal first-law and consistency checks")
    st.dataframe(pd.DataFrame([{"Check":name,"Status":"PASS" if passed else "REVIEW","Value":v,"Units":u}
                               for name,passed,v,u in internal]).round(8),hide_index=True,use_container_width=True)
    st.success("All internal checks passed at this operating point.") if all(v for _,v,_,_ in internal) else st.error("An internal check needs investigation.")
    st.subheader("2 · Independent IF97 property reference points")
    st.write("The enthalpy and entropy values below are reference constants from published IAPWS-IF97 Region 1 verification points, compared against CoolProp output. These are property checks, not complete textbook cycle examples.")
    try:
        ref=pd.DataFrame(if97_reference_checks())
        st.dataframe(ref.round(7),hide_index=True,use_container_width=True)
        if ref["PASS"].all():st.success("Both IF97 property comparisons agree within the stated tolerances.")
        else:st.error("At least one IF97 property check differs from the reference.")
    except (ValueError,RuntimeError) as exc: st.error("Property-reference comparison failed: "+str(exc))
    st.subheader("3 · Baseline reference case")
    baseline=solve(Settings())
    a,b,c=st.columns(3)
    a.metric("Net power",f"{baseline.net_power_mw:.3f} MW")
    b.metric("Efficiency",f"{baseline.efficiency*100:.3f}%")
    c.metric("Energy residual",f"{baseline.energy_residual:.2e} kJ/kg")
    st.warning("The report must still include independent textbook/worked-example cycle comparisons. Internal energy closure and IF97 property checks are useful but do not replace those comparisons.")
    st.latex(r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}")
    st.latex(r"\dot W_{net}=\dot m[(h_3-h_4)-(h_2-h_1)]")
    with st.expander("Model scope and limitations",expanded=True):
        st.write("Pure water, IAPWS-IF97, steady-state/steady-flow, saturated liquid condenser outlet, superheated turbine inlet, no boiler or condenser pressure losses, adiabatic turbine and pump, specified isentropic efficiencies, and negligible kinetic and potential changes. The illustrative handwheel controls prescribed flow, not actual valve throttling. The T–s intermediate segments are schematic guides. Turbine exhaust quality below 0.85, inlet temperature above 540 °C and condenser pressure below 10 kPa are educational caution thresholds—not certified equipment limits.")

st.markdown('<div class="rule"></div><span class="muted">RANKINELAB · AME 310 · Interactive engineering education · IAPWS-IF97 property model · Educational constraints only</span>',unsafe_allow_html=True)
