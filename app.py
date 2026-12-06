"""RankineLab | Dark Laboratory — always-visible controls and sequential academy.
Replace app.py only. Requires existing rankine_model.py and requirements.txt.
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
from rankine_model import (Settings, solve, state_rows, sweep, saturation_dome,
                           cycle_paths, required_flow, if97_reference_checks)

st.set_page_config(page_title="RankineLab | Steam Power Laboratory", page_icon="⚙️",
                   layout="wide", initial_sidebar_state="collapsed")
PAGES = ("Laboratory", "Build", "Missions", "Learn", "Compare", "Experiments", "Validation")
PARTS = ("Pump", "Boiler", "Turbine", "Condenser")
COPPER, TEXT, PANEL = "#e8a06c", "#eff4f8", "#151f2d"
COLORS = {"Pump": "#78a8cf", "Boiler": "#f6af76", "Turbine": "#73c4b4", "Condenser": "#93b7d5"}
STUDIES = {
    "Boiler pressure": ("boiler_kpa", 3000., 15000., "kPa"),
    "Condenser pressure": ("condenser_kpa", 5., 50., "kPa"),
    "Turbine inlet temperature": ("inlet_c", 360., 600., "°C"),
    "Turbine efficiency": ("turbine_eff", .60, 1., "fraction"),
    "Mass flow": ("flow_kg_s", 10., 100., "kg/s"),
}
LESSONS = {
    "Pump": ("1 → 2", r"w_p=h_2-h_1", "Liquid is pressurized by the pump, requiring shaft work."),
    "Boiler": ("2 → 3", r"q_{in}=h_3-h_2", "Heat is supplied at high pressure, creating superheated steam."),
    "Turbine": ("3 → 4", r"w_t=h_3-h_4", "Steam expands, producing shaft work. Exhaust moisture matters."),
    "Condenser": ("4 → 1", r"q_{out}=h_4-h_1", "Heat is rejected and the steam returns to saturated liquid."),
}

st.html("""<style>
.stApp{background:radial-gradient(ellipse at 85% -12%,#1a2b3c,#0a1018 55%);color:#edf3f8}
[data-testid="stSidebar"]{display:none}
.block-container{max-width:1290px;padding-top:1.1rem;padding-bottom:3rem}
header[data-testid="stHeader"]{background:transparent}
h1,h2,h3,h4{color:#f0f4f8;letter-spacing:-.035em}
[data-testid="stMetric"]{background:#151f2d;border:1px solid #2e4052;border-radius:13px;padding:15px 17px}
[data-testid="stMetricLabel"] p{color:#9daebe;font-weight:650;font-size:12px}
[data-testid="stMetricValue"]{color:#f1f6fa;letter-spacing:-.04em}
.stButton button{background:#1b2b3e;border:1px solid #3a4c5e;color:#f3f6fa;border-radius:10px;font-weight:650;min-height:2.65rem}
.stButton button:hover{background:#27384c;color:#fff;border-color:#e8a06c}
.stButton button[kind="primary"]{background:#e8a06c;color:#15202b;border-color:#e8a06c}
[data-testid="stDataFrame"]{border:1px solid #344354;border-radius:12px;overflow:hidden}
div[data-testid="stRadio"] div[role="radiogroup"]{gap:7px;flex-wrap:wrap}
div[data-testid="stRadio"] div[role="radiogroup"] label{background:#172434;border:1px solid #34475b;border-radius:9px;padding:8px 12px}
.lab-head{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #344354;padding:8px 0 16px;margin-bottom:12px}
.lab-mark{font-size:22px;font-weight:800;letter-spacing:-.045em;color:#f1f6fa}
.lab-mark em{color:#e8a06c;font-style:normal}
.lab-head-sub{color:#a5b7c7;font-size:12px}
.lab-intro{padding:24px 0 20px}
.lab-intro h1{margin:6px 0 7px;font-size:clamp(30px,3vw,44px)}
.lab-intro p{color:#a6b5c5;font-size:15px;margin:0}
.lab-eyebrow{color:#e8a06c;font-size:11px;font-weight:800;letter-spacing:.16em}
.lab-card{background:#151f2d;border:1px solid #334455;border-radius:15px;padding:22px}
.lab-card h3{color:#f1f6fa;font-size:18px;margin:3px 0 10px}
.lab-note{color:#a6b5c5;font-size:13px;line-height:1.6}
.lab-section{color:#f1f6fa;font-size:19px;font-weight:750;margin:18px 0 10px}
.lab-rail{color:#e8a06c;text-align:center;font-size:35px;padding:20px 0}
.lab-hub{background:#1a293a;border:1px solid #34495a;border-radius:12px;padding:28px 10px;text-align:center}
.lab-mini{color:#e8a06c;font-size:11px;font-weight:780;letter-spacing:.1em}
.control-shell{background:linear-gradient(140deg,#162333,#111b28);border:1px solid #364b5e;border-radius:15px;padding:17px 20px 8px;margin:16px 0 8px}
.control-header{display:flex;align-items:center;justify-content:space-between;padding-bottom:10px;border-bottom:1px solid #273b4c;margin-bottom:12px}
.control-title{font-size:13px;font-weight:800;letter-spacing:.11em;color:#e8a06c}
.control-sub{font-size:12px;color:#a6b5c5}
.lab-step{background:#151f2d;border:1px solid #34475a;border-radius:14px;padding:15px;min-height:112px}
.lab-step.live{background:#241f22;border-color:#e8a06c}
.lab-step.done{background:#142b2a;border-color:#4c8b76}
.lab-step.locked{opacity:.46}
.lab-step-number{color:#e8a06c;font-size:11px;font-weight:800;letter-spacing:.1em}
.lab-step-title{color:#f0f4f8;font-size:14px;font-weight:750;margin-top:8px}
.lab-step-status{color:#9bafbf;font-size:11px;margin-top:8px}
.lab-mission-focus{background:#141f2d;border:1px solid #35485b;border-radius:18px;padding:24px;margin:18px 0}
.lab-mission-focus h2{font-size:29px;margin:10px 0}
@media(max-width:720px){.block-container{padding-left:12px;padding-right:12px}.lab-head-sub,.control-sub{display:none}.lab-step{padding:9px;min-height:110px}.lab-step-title{font-size:12px}}
</style>""")

if "settings" not in st.session_state: st.session_state.settings = Settings()
for key, value in {
    "nav": "Laboratory", "completed": set(), "board": [None]*4, "chosen": None,
    "tour": 0, "fault": 0, "shift": 0, "case_a": Settings(),
    "case_b": replace(Settings(), inlet_c=550), "wheel_seen": None,
    "control_error": "", "mission_stage": 1, "mission_insight": "", "pending_nav": None,
}.items():
    if key not in st.session_state: st.session_state[key] = value

def load_controls(x):
    for key, value in asdict(x).items(): st.session_state["ctl_"+key] = float(value)

if "ctl_boiler_kpa" not in st.session_state: load_controls(st.session_state.settings)

def apply_controls():
    try:
        trial = Settings(**{key: st.session_state["ctl_"+key] for key in Settings.__dataclass_fields__})
        solve(trial)
        st.session_state.settings = trial
        st.session_state.control_error = ""
    except (ValueError, RuntimeError) as exc:
        st.session_state.control_error = str(exc)

def reset_controls():
    load_controls(Settings())
    st.session_state.settings = Settings()
    st.session_state.control_error = ""

# Wheel values are applied before the visible controls are instantiated.
if "pending_wheel_flow" in st.session_state:
    v = round(min(200., max(1., float(st.session_state.pop("pending_wheel_flow")))), 1)
    st.session_state.ctl_flow_kg_s = v
    st.session_state.settings = replace(st.session_state.settings, flow_kg_s=v)

@st.dialog("Engineering insight", width="large")
def lesson(part):
    path, eq, body = LESSONS[part]
    st.caption(f"{part.upper()} · STATES {path}")
    st.header(part); st.write(body); st.latex(eq)
    st.info("**What you learned:** " + body)
    if st.button("Return to the lab", type="primary", use_container_width=True): st.rerun()

def complete(number, insight):
    st.session_state.completed.add(number)
    st.session_state.mission_insight = insight
    if number == 4: st.session_state.pending_nav = "Missions"
    st.rerun()

def plot_style(fig, height=365):
    fig.update_layout(height=height, paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(color=TEXT,size=12),margin=dict(l=45,r=15,t=27,b=42),
        legend=dict(orientation="h",y=-.25),
        xaxis=dict(gridcolor="#334556",zeroline=False),
        yaxis=dict(gridcolor="#334556",zeroline=False))
    return fig

@st.cache_data(show_spinner=False)
def dome(): return saturation_dome(110)

def ts_chart(x, r):
    fig=go.Figure(); d=dome()
    for k,label in ((0,"Saturated liquid"),(1,"Saturated vapor")):
        fig.add_trace(go.Scatter(x=[p[k] for p in d],y=[p[2] for p in d],mode="lines",
                   name=label,line=dict(color="#a5c1d2",width=2)))
    for part,path in cycle_paths(x).items():
        fig.add_trace(go.Scatter(x=[p[0] for p in path],y=[p[1] for p in path],mode="lines",
                   name=part+" schematic",line=dict(color=COLORS[part],width=2,dash="dot")))
    fig.add_trace(go.Scatter(x=[s.entropy_kj_kgk for s in r.states],
              y=[s.temperature_c for s in r.states],text=["1","2","3","4"],mode="markers+text",
              textposition="top right",name="Solved states",marker=dict(size=9,color=COPPER)))
    fig.update_xaxes(title="Specific entropy (kJ/kg·K)")
    fig.update_yaxes(title="Temperature (°C)")
    return plot_style(fig,385)

def plant_chart(r,focus=None):
    pos=[(1,1),(1,5),(9,5),(9,1)]; fig=go.Figure()
    for i in range(4):
        a,b=pos[i],pos[(i+1)%4]
        fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode="lines",
                   showlegend=False,hoverinfo="skip",line=dict(color="#3d596d",width=13)))
        fig.add_annotation(x=(a[0]+b[0])/2,y=(a[1]+b[1])/2,
                           text=["▲","▶","▼","◀"][i],showarrow=False,
                           font=dict(color=COPPER,size=23))
    for i,(px,py) in enumerate(pos):
        part=PARTS[i]; active=focus is None or focus==i
        fig.add_shape(type="rect",x0=px-1.32,y0=py-.65,x1=px+1.32,y1=py+.65,
                      fillcolor=COLORS[part] if active else "#243345",
                      line=dict(color="#718a9d",width=1))
        ink="#183244" if active else TEXT
        fig.add_annotation(x=px,y=py+.1,text=f"<b>{part.upper()}</b>",showarrow=False,
                           font=dict(color=ink,size=15))
        fig.add_annotation(x=px,y=py-.32,text=["1 → 2","2 → 3","3 → 4","4 → 1"][i],
                           showarrow=False,font=dict(color=ink,size=11))
    fig.add_annotation(x=5,y=3.35,text="<b>RANKINE CYCLE</b>",showarrow=False,
                       font=dict(color=TEXT,size=19))
    fig.add_annotation(x=5,y=2.85,text=f"{r.net_power_mw:.2f} MW · {r.efficiency*100:.2f}%",
                       showarrow=False,font=dict(color=COPPER,size=14))
    fig.update_layout(height=380,plot_bgcolor=PANEL,paper_bgcolor=PANEL,showlegend=False,
        dragmode=False,margin=dict(l=5,r=5,t=5,b=5),
        xaxis=dict(visible=False,range=[-1,11],fixedrange=True),
        yaxis=dict(visible=False,range=[-.5,6.5],fixedrange=True))
    return fig

# Drag-and-turn wheel. It returns numeric flow to Python when released.
WHEEL_HTML=r'''<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,Arial;background:#151f2d;color:#edf4f9}
.frame{border:1px solid #344657;border-radius:15px;height:355px;overflow:hidden;text-align:center;
background:radial-gradient(circle at center,#25384b,#151f2d 75%)}
.kicker{padding-top:14px;color:#e8a06c;font-weight:800;letter-spacing:1.7px;font-size:10px}
.subtitle{margin-top:5px;color:#9bafbf;font-size:12px}
svg{width:100%;height:250px;display:block;touch-action:none;cursor:grab;outline:none}
svg.dragging{cursor:grabbing}svg:focus-visible{outline:2px solid #e8a06c}
.bottom{font-size:13px;color:#98acbb;display:flex;justify-content:space-around;align-items:center}
.bottom b{font-size:21px;color:#f1f5f8}.hint{font-size:11px;color:#91a5b7;margin-top:7px}
</style></head><body><div class="frame"><div class="kicker">CONTROL 01 / STEAM FLOW</div>
<div class="subtitle">Grab the copper wheel and turn it</div>
<svg id="dial" viewBox="0 0 420 245" role="slider" tabindex="0" aria-label="Steam flow handwheel"
aria-valuemin="1" aria-valuemax="200" aria-valuenow="35">
<defs><linearGradient id="rim"><stop stop-color="#ffcb98"/><stop offset=".55" stop-color="#ed9759"/>
<stop offset="1" stop-color="#ca743d"/></linearGradient></defs>
<circle cx="210" cy="122" r="107" fill="#101a27" stroke="#3e586d" stroke-width="2"/>
<circle cx="210" cy="122" r="94" fill="#1d2e41" stroke="#466275" stroke-width="2"/>
<g id="wheel"><circle cx="210" cy="122" r="72" fill="none" stroke="#d67d45" stroke-width="20"/>
<circle cx="210" cy="122" r="72" fill="none" stroke="url(#rim)" stroke-width="13"/>
<g stroke="#e9a06a" stroke-width="15" stroke-linecap="round">
<line x1="210" y1="58" x2="210" y2="186"/><line x1="154" y1="90" x2="266" y2="154"/>
<line x1="154" y1="154" x2="266" y2="90"/></g>
<circle cx="210" cy="122" r="25" fill="#364b60" stroke="#b4c6d0" stroke-width="4"/>
<circle cx="210" cy="122" r="9" fill="#dce8ef"/>
<rect x="200" y="33" width="20" height="26" rx="5" fill="#f8c99f"/></g>
<text x="51" y="119" text-anchor="middle" font-size="23" font-weight="800" fill="#eff3f7" id="flow">35.0</text>
<text x="51" y="137" text-anchor="middle" font-size="11" fill="#9cabbc">kg/s</text>
<text x="366" y="119" text-anchor="middle" font-size="22" font-weight="800" fill="#eff3f7" id="power">--</text>
<text x="366" y="137" text-anchor="middle" font-size="11" fill="#9cabbc">net MW</text></svg>
<div class="bottom"><span>MIN 1 kg/s</span><b id="percent">17%</b><span>MAX 200 kg/s</span></div>
<div class="hint" id="status">Turn and release to apply · arrow keys supported</div></div>
<script>
const dial=document.getElementById('dial'),wheel=document.getElementById('wheel');
const output=document.getElementById('flow'),power=document.getElementById('power');
const percent=document.getElementById('percent'),status=document.getElementById('status');
let flow=35,specific=1000,dragging=false,last=0;
const clamp=v=>Math.min(200,Math.max(1,v)),perDegree=199/1080;
function emit(type,more={}){window.parent.postMessage({isStreamlitMessage:true,type,...more},'*')}
function render(){wheel.setAttribute('transform',`rotate(${(flow-1)/perDegree} 210 122)`);
 output.textContent=flow.toFixed(1);power.textContent=(flow*specific/1000).toFixed(1);
 percent.textContent=Math.round(100*(flow-1)/199)+'%';dial.setAttribute('aria-valuenow',flow.toFixed(1))}
function angle(ev){const p=dial.createSVGPoint();p.x=ev.clientX;p.y=ev.clientY;
 const ctm=dial.getScreenCTM();if(!ctm)return 0;const q=p.matrixTransform(ctm.inverse());
 return Math.atan2(q.y-122,q.x-210)*180/Math.PI}
function submit(){emit('streamlit:setComponentValue',{value:{flow,event_id:Date.now()+Math.random()},dataType:'json'})}
function commit(){if(!dragging)return;dragging=false;dial.classList.remove('dragging');
 flow=Math.round(flow*2)/2;render();status.textContent='Applied to Rankine cycle';submit()}
dial.addEventListener('pointerdown',ev=>{if(ev.pointerType==='mouse'&&ev.button!==0)return;
 dragging=true;last=angle(ev);dial.setPointerCapture(ev.pointerId);dial.classList.add('dragging');
 status.textContent='Turning… release to update';ev.preventDefault()});
dial.addEventListener('pointermove',ev=>{if(!dragging)return;let now=angle(ev),delta=now-last;
 if(delta>180)delta-=360;if(delta< -180)delta+=360;last=now;flow=clamp(flow+delta*perDegree);render()});
dial.addEventListener('pointerup',commit);dial.addEventListener('pointercancel',commit);
dial.addEventListener('lostpointercapture',commit);
dial.addEventListener('keydown',ev=>{let d=0;if(['ArrowRight','ArrowUp'].includes(ev.key))d=1;
 if(['ArrowLeft','ArrowDown'].includes(ev.key))d=-1;if(!d)return;ev.preventDefault();
 flow=clamp(flow+d);render();submit()});
window.addEventListener('message',ev=>{if(ev.data?.type!=='streamlit:render')return;
 const args=ev.data.args||{};specific=Number(args.specific_work)||0;
 if(!dragging){const incoming=Number(args.flow);if(Number.isFinite(incoming))flow=clamp(incoming);render()}
 emit('streamlit:setFrameHeight',{height:357})});
emit('streamlit:componentReady',{apiVersion:1});emit('streamlit:setFrameHeight',{height:357});
</script></body></html>'''
wheel_path=Path(tempfile.gettempdir())/"rankinelab_always_visible_wheel_v1"
wheel_path.mkdir(parents=True,exist_ok=True)
wheel_file=wheel_path/"index.html"
if not wheel_file.exists() or wheel_file.read_text(encoding="utf-8")!=WHEEL_HTML:
    wheel_file.write_text(WHEEL_HTML,encoding="utf-8")
wheel_component=components.declare_component("rankinelab_always_visible_wheel",path=str(wheel_path))

st.html('''<div class="lab-head"><div class="lab-mark"><em>◉</em> RankineLab
<span style="color:#9cabb4;font-weight:500"> / Steam Power</span></div>
<div class="lab-head-sub">USC · AME 310 &nbsp; | &nbsp; INTERACTIVE ENGINEERING LAB</div></div>''')

if st.session_state.pending_nav is not None:
    st.session_state.nav=st.session_state.pending_nav
    st.session_state.pending_nav=None
page=st.radio("Navigate",PAGES,horizontal=True,label_visibility="collapsed",key="nav")

# ALWAYS VISIBLE: no expander or dropdown around operating conditions.
st.html('''<div class="control-header" style="margin-top:18px">
<div class="control-title">OPERATING CONDITIONS <span style="color:#718a9c">/ LIVE CONTROLS</span></div>
<div class="control-sub">Adjust the plant at any time · every change updates the model</div></div>''')
with st.container(border=True):
    a,b,c=st.columns(3,gap="large")
    with a:
        st.number_input("Boiler pressure · kPa",3000.,15000.,step=100.,key="ctl_boiler_kpa",on_change=apply_controls)
        st.number_input("Condenser pressure · kPa",5.,50.,step=.5,key="ctl_condenser_kpa",on_change=apply_controls)
    with b:
        st.number_input("Turbine inlet · °C",360.,600.,step=5.,key="ctl_inlet_c",on_change=apply_controls)
        st.slider("Turbine efficiency",.60,1.,step=.01,key="ctl_turbine_eff",on_change=apply_controls)
    with c:
        st.number_input("Steam flow · kg/s",1.,200.,step=.5,key="ctl_flow_kg_s",on_change=apply_controls)
        st.slider("Pump efficiency",.60,1.,step=.01,key="ctl_pump_eff",on_change=apply_controls)
    reset_col,tip_col=st.columns([1,3])
    reset_col.button("↺ Reset reference plant",on_click=reset_controls,use_container_width=True)
    tip_col.caption("All six variables remain visible on every page. You can also turn the wheel in Laboratory.")
    if st.session_state.control_error:
        st.error("The previous valid cycle was retained: "+st.session_state.control_error)

settings=st.session_state.settings
try: result=solve(settings)
except (ValueError,RuntimeError) as exc:
    st.error("Unable to calculate the selected operating point: "+str(exc));st.stop()

if page=="Laboratory":
    st.html('''<div class="lab-intro"><span class="lab-eyebrow">EXPERIMENT 01 / STEAM POWER</span>
    <h1>Turn steam into power.</h1><p>Operate the plant, physically turn the handwheel, and watch the cycle respond.</p></div>''')
    q=result.states[3].quality
    vals=[("NET POWER",f"{result.net_power_mw:.2f} MW"),
          ("THERMAL EFFICIENCY",f"{result.efficiency*100:.2f}%"),
          ("STEAM FLOW",f"{settings.flow_kg_s:.1f} kg/s"),
          ("EXHAUST",f"x = {q:.3f}" if q is not None else "Superheated")]
    for col,(label,value) in zip(st.columns(4),vals):col.metric(label,value)
    for note in result.warnings:st.warning(note)
    st.subheader("The experiment")
    left,right=st.columns([1.02,1],gap="large")
    with left:
        event=wheel_component(flow=settings.flow_kg_s,specific_work=result.net_work,
                              key="rankinelab_drag_wheel",default=None)
        if isinstance(event,dict) and event.get("event_id")!=st.session_state.wheel_seen:
            st.session_state.wheel_seen=event.get("event_id")
            try:
                candidate=round(max(1.,min(200.,float(event["flow"]))),1)
                if abs(candidate-settings.flow_kg_s)>.01:
                    st.session_state.pending_wheel_flow=candidate
                    st.rerun()
            except (ValueError,TypeError,KeyError):st.warning("Invalid wheel value was ignored.")
        st.caption("Grab the copper wheel, rotate it, then release to update the plant.")
    with right:
        st.html('''<div class="lab-card"><span class="lab-mini">LIVE ENGINEERING RESPONSE</span>
        <h3>What happens when you turn it?</h3><p class="lab-note">The handwheel changes prescribed
        steam mass flow. With the cycle state conditions unchanged, more steam produces more MW,
        but thermal efficiency remains the same.</p><p class="lab-note">This is a steady-state teaching control,
        not a real valve-throttling model.</p></div>''')
        m1,m2=st.columns(2)
        m1.metric("Turbine output",f"{result.turbine_power_mw:.2f} MW")
        m2.metric("Boiler heat input",f"{result.heat_in_mw:.2f} MW")
        with st.expander("What did I learn?"):
            st.latex(r"\dot W_{net}=\dot m[(h_3-h_4)-(h_2-h_1)]")
            st.write("At fixed cycle states, power scales with mass flow while efficiency stays constant.")
    st.subheader("Inside the power plant")
    a,b=st.columns(2,gap="large")
    with a:st.plotly_chart(plant_chart(result),use_container_width=True)
    with b:st.plotly_chart(ts_chart(settings,result),use_container_width=True)
    st.caption("Dotted T–s segments are schematic guides, not integrated process trajectories.")
    st.subheader("Component lessons")
    for col,part in zip(st.columns(4),PARTS):
        if col.button(part+" ↗",key="study_"+part,use_container_width=True):lesson(part)
    st.subheader("State-property ledger")
    table=pd.DataFrame(state_rows(result))
    st.dataframe(table.round(4),hide_index=True,use_container_width=True)
    st.download_button("Export state data",table.to_csv(index=False),"rankinelab_states.csv","text/csv")
    with st.expander("Calculate flow for a target power"):
        target=st.number_input("Desired net power · MW",1.,250.,45.,step=1.)
        st.metric("Required steam flow",f"{required_flow(target,settings):.2f} kg/s")

elif page=="Build":
    st.caption("MISSION 04 / CYCLE BUILDER")
    st.title("Build the power plant.")
    st.write("Select equipment and install it directly in the four connected machine positions.")
    for col,part in zip(st.columns(4),PARTS):
        used=part in st.session_state.board
        if col.button(("✓ " if used else "+ ")+part,key="tray_"+part,disabled=used,
                      type="primary" if st.session_state.chosen==part else "secondary",use_container_width=True):
            st.session_state.chosen=part;st.rerun()
    if st.session_state.chosen:st.info("Selected: **"+st.session_state.chosen+"**. Click a slot to install.")
    def slot(i):
        part=st.session_state.board[i]
        st.caption(f"SLOT {i+1} · "+("LOWER LEFT","UPPER LEFT","UPPER RIGHT","LOWER RIGHT")[i])
        if st.button(part.upper() if part else "+ INSTALL",key="build_"+str(i),
                     type="primary" if part else "secondary",use_container_width=True):
            selected=st.session_state.chosen
            if selected:
                st.session_state.board=[None if p==selected else p for p in st.session_state.board]
                st.session_state.board[i]=selected;st.session_state.chosen=None;st.rerun()
            if part:st.session_state.board[i]=None;st.rerun()
            st.toast("Select a part from the tray first.")
    top=st.columns([1,1,1])
    with top[0]:slot(1)
    with top[1]:st.html('<div class="lab-rail">━━ →</div>')
    with top[2]:slot(2)
    middle=st.columns([1,2,1])
    with middle[0]:st.html('<div class="lab-rail">↑</div>')
    with middle[1]:
        count=sum(p is not None for p in st.session_state.board)
        st.html(f'<div class="lab-hub"><span class="lab-mini">CLOSED STEAM CYCLE</span><h3>{count}/4 installed</h3><span class="lab-note">Pump · Boiler · Turbine · Condenser</span></div>')
    with middle[2]:st.html('<div class="lab-rail">↓</div>')
    bottom=st.columns([1,1,1])
    with bottom[0]:slot(0)
    with bottom[1]:st.html('<div class="lab-rail">← ━━</div>')
    with bottom[2]:slot(3)
    st.caption("To remove a machine, click it with no equipment selected.")
    v,reset=st.columns([3,1])
    if v.button("VERIFY CYCLE",type="primary",use_container_width=True):
        board=st.session_state.board
        if any(p is None for p in board):st.error("Install all four machines first.")
        elif board==list(PARTS):
            if st.session_state.mission_stage==4:
                complete(4,"Pump → Boiler → Turbine → Condenser: each component transfers energy differently.")
            else:st.success("Correct assembly! It counts toward Mission 4 after stages 1–3.")
        else:
            correct=sum(a==b for a,b in zip(board,PARTS))
            st.warning(f"{correct}/4 correct. Liquid leaving the condenser enters the pump.")
    if reset.button("Reset assembly",use_container_width=True):
        st.session_state.board=[None]*4;st.session_state.chosen=None;st.rerun()

elif page=="Missions":
    st.html('''<div class="lab-intro"><span class="lab-eyebrow">ENGINEERING ACADEMY / SIX STAGES</span>
    <h1>Your power-plant journey.</h1><p>Complete one mission to unlock the next.</p></div>''')
    names=("Power dispatch","Efficiency challenge","Balanced optimization",
           "Build the cycle","Fault detective","Operator shift")
    descriptions=("Meet an electrical power demand under a steam-flow limit.",
                  "Increase efficiency without excessive turbine moisture.",
                  "Satisfy power, efficiency, moisture and flow targets together.",
                  "Build the steam circuit from four machines.",
                  "Identify a fault from plant sensor measurements.",
                  "Pass three successive operating checkpoints.")
    current=st.session_state.mission_stage
    st.progress(len(st.session_state.completed)/6,
                text=f"ACADEMY PROGRESS · {len(st.session_state.completed)} OF 6 COMPLETE")
    for start in (1,4):
        for col,n in zip(st.columns(3),range(start,start+3)):
            if n in st.session_state.completed:status,label="done","✓ COMPLETE"
            elif n==current:status,label="live","● CURRENT CHALLENGE"
            else:status,label="locked","🔒 LOCKED"
            col.html(f'<div class="lab-step {status}"><div class="lab-step-number">STAGE {n:02d}</div><div class="lab-step-title">{names[n-1]}</div><div class="lab-step-status">{label}</div></div>')
    st.html(f'<div class="lab-mission-focus"><span class="lab-eyebrow">MISSION {current:02d}/06</span><h2>{names[current-1]}</h2><p class="lab-note">{descriptions[current-1]}</p></div>')
    if current in st.session_state.completed:
        st.success(f"Mission {current} complete! The next mission is ready.")
        if st.session_state.mission_insight:st.info("**What you learned:** "+st.session_state.mission_insight)
        if current<6:
            if st.button(f"CONTINUE TO MISSION {current+1:02d} →",type="primary",use_container_width=True):
                st.session_state.mission_stage+=1
                st.session_state.mission_insight=""
                st.rerun()
        else:
            st.header("Academy completed 🏆")
            st.write("All six engineering missions are complete.")
    else:
        q=result.states[3].quality;dry=q is None or q>=.85
        if current in (1,2,3):
            rules={1:[("Power ≥45 MW",result.net_power_mw>=45),
                      ("Mass flow ≤55 kg/s",settings.flow_kg_s<=55)],
                   2:[("Efficiency ≥36%",result.efficiency>=.36),
                      ("Exhaust quality ≥0.85 or superheated",dry)],
                   3:[("Power ≥45 MW",result.net_power_mw>=45),
                      ("Efficiency ≥36%",result.efficiency>=.36),
                      ("Acceptable exhaust quality",dry),
                      ("Flow ≤60 kg/s",settings.flow_kg_s<=60)]}[current]
            st.subheader("Mission targets")
            for name,passed in rules:st.write(("✅ " if passed else "○ ")+name)
            a,b,c=st.columns(3)
            a.metric("NET POWER",f"{result.net_power_mw:.2f} MW")
            b.metric("EFFICIENCY",f"{result.efficiency*100:.2f}%")
            c.metric("FLOW",f"{settings.flow_kg_s:.1f} kg/s")
            st.caption("Operating conditions are always visible above. Adjust them to meet the targets.")
            if st.button("CHECK MY DESIGN →",type="primary",use_container_width=True):
                if all(p for _,p in rules):
                    insights={1:"Total power scales with mass flow when the thermodynamic states remain fixed.",
                              2:"Efficiency improvements must be balanced against turbine moisture.",
                              3:"Real design optimization requires satisfying several constraints simultaneously."}
                    complete(current,insights[current])
                else:st.error("Some targets aren't met yet. Adjust the controls above and retry.")
        elif current==4:
            st.write("Open the **Build** laboratory and assemble the correct Rankine cycle.")
            if st.button("OPEN CYCLE BUILDER →",type="primary",use_container_width=True):
                st.session_state.pending_nav="Build";st.rerun()
        elif current==5:
            cases=[(replace(Settings(),turbine_eff=.65),"Turbine efficiency decreased"),
                   (replace(Settings(),condenser_kpa=40),"Condenser pressure increased"),
                   (replace(Settings(),inlet_c=390),"Turbine inlet temperature decreased")]
            if st.button("Generate another fault"):
                st.session_state.fault=random.randrange(3);st.rerun()
            faulty,answer=cases[st.session_state.fault]
            normal,damaged=solve(Settings()),solve(faulty)
            st.dataframe(pd.DataFrame({"Reading":["Condenser pressure (kPa)","Inlet temperature (°C)","Turbine efficiency (%)","Net output (MW)"],
              "Reference":[10,480,85,normal.net_power_mw],
              "Faulty plant":[faulty.condenser_kpa,faulty.inlet_c,100*faulty.turbine_eff,damaged.net_power_mw]}).round(3),
              hide_index=True,use_container_width=True)
            guess=st.radio("Identify the cause",[z[1] for z in cases])
            if st.button("SUBMIT DIAGNOSIS →",type="primary",use_container_width=True):
                if guess==answer:complete(5,"Compare measurements to a healthy baseline to diagnose loss of performance.")
                else:st.error("Compare the sensor values with the healthy reference.")
        else:
            stages=[("Morning demand",40,45,None),("Peak demand",55,60,None),("Efficiency shift",None,70,.36)]
            step=st.session_state.shift
            if step>=3:
                complete(6,"Operating targets change; operators must balance power, flow and efficiency.")
            name,min_power,max_flow,min_eff=stages[step]
            st.progress(step/3,text=f"SHIFT CHECKPOINT {step+1}/3")
            st.subheader(name)
            if min_power is not None:
                st.write(f"Flow ≤{max_flow} kg/s; net power ≥{min_power} MW.")
                passed=settings.flow_kg_s<=max_flow and result.net_power_mw>=min_power
            else:
                st.write(f"Flow ≤{max_flow} kg/s; efficiency ≥36%; acceptable exhaust quality.")
                passed=settings.flow_kg_s<=max_flow and result.efficiency>=min_eff and dry
            if st.button("APPROVE CHECKPOINT →",type="primary",use_container_width=True):
                if passed:
                    st.session_state.shift+=1
                    if st.session_state.shift>=3:
                        complete(6,"Plant operators respond to changing power and efficiency constraints.")
                    else:st.rerun()
                else:st.error("The current conditions do not satisfy this checkpoint.")

elif page=="Learn":
    st.caption("GUIDED TOUR");st.title("Follow the water.")
    i=st.session_state.tour;part=PARTS[i];path,eq,desc=LESSONS[part]
    st.progress((i+1)/4,text=f"STEP {i+1}/4 · {part}")
    a,b=st.columns(2)
    with a:st.plotly_chart(plant_chart(result,focus=i),use_container_width=True)
    with b:
        st.subheader(f"{part} · States {path}");st.write(desc);st.latex(eq)
        st.info("**What you learned:** "+desc)
        if st.button("Open lesson"):lesson(part)
    prev,nxt=st.columns(2)
    if prev.button("← Back",disabled=i==0,use_container_width=True):
        st.session_state.tour-=1;st.rerun()
    if nxt.button("Next →",disabled=i==3,use_container_width=True):
        st.session_state.tour+=1;st.rerun()

elif page=="Compare":
    st.caption("OPERATING STRATEGY STUDIO");st.title("Compare operating conditions.")
    a,b=st.columns(2)
    if a.button("Save current as A",use_container_width=True):st.session_state.case_a=settings;st.rerun()
    if b.button("Save current as B",use_container_width=True):st.session_state.case_b=settings;st.rerun()
    presets={"Saved A":st.session_state.case_a,"Saved B":st.session_state.case_b,"Baseline":Settings(),
             "Hotter inlet":replace(Settings(),inlet_c=550),
             "Lower condenser pressure":replace(Settings(),condenser_kpa=5),
             "Ideal components":replace(Settings(),turbine_eff=1.,pump_eff=1.),
             "High-performance scenario":Settings(12000,5,600,50,.85,.85)}
    sa=presets[a.selectbox("Scenario A",list(presets),index=0)]
    sb=presets[b.selectbox("Scenario B",list(presets),index=1)]
    ra,rb=solve(sa),solve(sb)
    rows=[("Efficiency (%)",ra.efficiency*100,rb.efficiency*100),
          ("Net power (MW)",ra.net_power_mw,rb.net_power_mw),
          ("Net specific work (kJ/kg)",ra.net_work,rb.net_work),
          ("Heat input (MW)",ra.heat_in_mw,rb.heat_in_mw),
          ("Mass flow (kg/s)",sa.flow_kg_s,sb.flow_kg_s)]
    st.dataframe(pd.DataFrame([{"Metric":n,"A":aa,"B":bb,
        "Change (%)":100*(bb-aa)/aa if aa else None} for n,aa,bb in rows]).round(3),
        hide_index=True,use_container_width=True)
    fig=make_subplots(rows=1,cols=2,subplot_titles=["Efficiency (%)","Net power (MW)"])
    for i,values in enumerate(([ra.efficiency*100,rb.efficiency*100],
                                [ra.net_power_mw,rb.net_power_mw]),1):
        fig.add_trace(go.Bar(x=["A","B"],y=values,marker_color=["#78a8cf",COPPER],showlegend=False),row=1,col=i)
    st.plotly_chart(plot_style(fig,340),use_container_width=True)
    st.info("Higher power does not necessarily imply higher thermal efficiency.")

elif page=="Experiments":
    st.caption("PARAMETRIC INVESTIGATIONS");st.title("Explore the thermodynamics.")
    reference=st.radio("Reference",["Baseline","Current plant"],horizontal=True)
    base=Settings() if reference=="Baseline" else settings
    name=st.selectbox("Investigation",list(STUDIES))
    field,low,high,unit=STUDIES[name]
    df=pd.DataFrame(sweep(base,field,low,high,25))
    fig=make_subplots(rows=1,cols=3,subplot_titles=["Efficiency (%)","Net power (MW)","Exhaust quality"])
    for i,(col,color) in enumerate((("efficiency_pct",COPPER),("net_power_mw","#6fa9c1"),
                                     ("exit_quality","#6cb7a0")),1):
        fig.add_trace(go.Scatter(x=df.input,y=df[col],mode="lines+markers",showlegend=False,
                                 line=dict(color=color,width=3),marker=dict(size=4)),row=1,col=i)
        fig.update_xaxes(title_text=f"{name} ({unit})",row=1,col=i)
    fig.add_hline(y=.85,line_dash="dot",line_color="#ce695c",row=1,col=3)
    st.plotly_chart(plot_style(fig,395),use_container_width=True)
    st.caption(f"{(df.status=='OK').sum()}/25 valid cases. Invalid points retain a Status explanation.")
    st.dataframe(df.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download experiment CSV",df.to_csv(index=False),field+".csv","text/csv")
    insights={"boiler_kpa":"Boiler pressure changes heat-addition conditions and exhaust moisture.",
              "condenser_kpa":"Increasing condenser pressure generally decreases turbine work.",
              "inlet_c":"Superheat affects useful turbine work and exit moisture.",
              "turbine_eff":"Turbine irreversibility reduces useful shaft work.",
              "flow_kg_s":"Total power scales with mass flow at fixed thermodynamic states."}
    st.info("**What you learned:** "+insights[field])
    buffer=io.BytesIO()
    with ZipFile(buffer,"w",ZIP_DEFLATED) as archive:
        for _,(variable,lo,hi,_) in STUDIES.items():
            archive.writestr(variable+".csv",pd.DataFrame(sweep(base,variable,lo,hi,25)).to_csv(index=False))
    st.download_button("Export all five investigations",buffer.getvalue(),
                       "rankinelab_investigations.zip","application/zip")

else:
    st.caption("ENGINEERING VERIFICATION");st.title("Can we trust the results?")
    ideal=solve(replace(settings,turbine_eff=1.,pump_eff=1.))
    h=[s.enthalpy_kj_kg for s in result.states]
    test_t=(h[2]-h[3])/(h[2]-result.turbine_isentropic_h)
    test_p=(result.pump_isentropic_h-h[0])/(h[1]-h[0])
    checks=[("First-law energy closure",abs(result.energy_residual)<1e-7,result.energy_residual,"kJ/kg"),
            ("Turbine efficiency recovery",abs(test_t-settings.turbine_eff)<1e-7,test_t*100,"%"),
            ("Pump efficiency recovery",abs(test_p-settings.pump_eff)<1e-7,test_p*100,"%"),
            ("Below loose Carnot limit",result.efficiency<result.carnot_limit,result.carnot_limit*100,"%"),
            ("Ideal efficiency not lower",ideal.efficiency+1e-8>=result.efficiency,ideal.efficiency*100,"%")]
    st.subheader("01 / Internal consistency")
    st.dataframe(pd.DataFrame([{"Check":name,"Status":"PASS" if ok else "REVIEW","Value":v,"Unit":u}
                for name,ok,v,u in checks]).round(8),hide_index=True,use_container_width=True)
    if all(ok for _,ok,_,_ in checks):st.success("All internal checks passed for this operating point.")
    else:st.error("At least one internal check requires investigation.")
    st.subheader("02 / Published IF97 property points")
    try:
        checks_if97=pd.DataFrame(if97_reference_checks())
        st.dataframe(checks_if97.round(7),hide_index=True,use_container_width=True)
        if checks_if97["PASS"].all():st.success("IF97 property reference checks passed.")
        else:st.error("At least one reference property comparison failed.")
    except (ValueError,RuntimeError) as exc:st.error(str(exc))
    st.subheader("03 / Baseline reference")
    baseline=solve(Settings())
    a,b,c=st.columns(3)
    a.metric("Net power",f"{baseline.net_power_mw:.3f} MW")
    b.metric("Thermal efficiency",f"{baseline.efficiency:.3%}")
    c.metric("Energy residual",f"{baseline.energy_residual:.2e} kJ/kg")
    st.warning("Internal checks and property reference values do not replace full independent textbook cycle validation.")
    st.latex(r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}")
    with st.expander("Assumptions and limitations"):
        st.write("Steady-flow water Rankine cycle; IF97 properties; saturated liquid at condenser exit; "
                 "superheated turbine inlet; adiabatic pump/turbine; no boiler/condenser pressure drops; "
                 "specified isentropic efficiencies. Handwheel controls prescribed flow, not throttling. "
                 "T–s paths between calculated states are schematic guides.")

st.html('''<div style="border-top:1px solid #344354;margin-top:35px;padding-top:15px;
font-size:12px;color:#93a7b8">RANKINELAB / AME 310 / FOUR-STATE STEAM POWER LABORATORY / IAPWS-IF97</div>''')
