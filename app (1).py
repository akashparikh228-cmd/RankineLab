"""RankineLab 5 — immersive AME 310 steam power engineering laboratory.
Replace ONLY app.py; leave rankine_model.py and requirements.txt intact.
Three.js requires an internet connection in the browser.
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
import streamlit as st
import streamlit.components.v1 as components
from rankine_model import Settings, solve, sweep, state_rows, prop, saturation_dome, if97_reference_checks

st.set_page_config(page_title="RankineLab | AME 310", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")
PARTS = ("Pump", "Boiler", "Turbine", "Condenser")
PAGES = ("Plant Simulator", "Assembly Hangar", "Operator Console", "Mission Academy", "Investigations", "Engineering Lessons", "Scenario Lab", "History: Steam Age", "Verification")
COLORS = {"Pump":"#56bffd", "Boiler":"#ff9b57", "Turbine":"#69efd1", "Condenser":"#96aaff"}
STUDIES = {
    "Boiler pressure": ("boiler_kpa",3000.,15000.,"kPa"),
    "Condenser pressure": ("condenser_kpa",5.,50.,"kPa"),
    "Turbine inlet temperature": ("inlet_c",360.,600.,"°C"),
    "Turbine efficiency": ("turbine_eff",.60,1.,"fraction"),
    "Steam mass flow": ("flow_kg_s",10.,100.,"kg/s"),
}
MISSIONS = ("Power Dispatch", "Efficiency Challenge", "Balanced Optimization", "Build the Cycle", "Fault Detective", "Operator Shift", "Condenser Rescue", "Superheat Safeguard", "Turbine Rehabilitation", "Chief Engineer Certification")
LESSONS = {
    "Pump": ("1 → 2",r"w_p=h_2-h_1", "The pump raises water pressure. Because water is a liquid, its required shaft work is comparatively small."),
    "Boiler": ("2 → 3",r"q_{in}=h_3-h_2", "The boiler adds heat at high pressure to produce superheated steam."),
    "Turbine": ("3 → 4",r"w_t=h_3-h_4", "Steam expands through the turbine and supplies shaft work. Exhaust wetness matters."),
    "Condenser": ("4 → 1",r"q_{out}=h_4-h_1", "The condenser rejects heat and returns the working fluid to saturated liquid."),
}

st.html('''<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');
.stApp{background:radial-gradient(ellipse at 65% -10%,#16324c,#070e19 66%);color:#edf8ff;font-family:Inter,sans-serif}
[data-testid="stSidebar"]{background:#0a1827;border-right:1px solid #2a5364}
.block-container{max-width:1740px;padding-top:1.2rem;padding-bottom:4rem}
h1,h2,h3{font-family:'Barlow Condensed',sans-serif;letter-spacing:.005em;color:#f0faff}
h1{font-size:clamp(36px,4vw,60px);font-weight:800}
.stButton button{background:#162d41;color:#e4f7ff;border:1px solid #365c71;border-radius:8px;font-weight:700}
.stButton button:hover{background:#21465c;color:#fff;border-color:#63eed5}
.stButton button[kind="primary"]{background:#54dfc7;color:#07252e;border-color:#54dfc7}
[data-testid="stMetric"]{background:#102739;border:1px solid #2d5669;border-radius:10px;padding:14px}
[data-testid="stMetricLabel"] p{font-size:11px;font-weight:800;letter-spacing:.08em;color:#a4c3d1}
[data-testid="stMetricValue"]{color:#eefcff}
[data-testid="stExpander"]{background:#102234;border:1px solid #345267}
.kicker{color:#76efdb;letter-spacing:.22em;font-weight:800;font-size:11px}
.hero{border:1px solid #32627b;background:linear-gradient(110deg,#153d4a,#101b30);border-radius:13px;padding:18px 23px;margin-bottom:15px}
.hero h1{margin:4px 0;line-height:1.05}.hero p{color:#afcbd8;font-size:13px;margin:0}
.section{font-size:11px;letter-spacing:.19em;color:#87c4d6;font-weight:800;margin:18px 0 9px}
.tile{border:1px solid #35566b;background:#12273b;border-radius:10px;padding:12px;min-height:91px}
.tile b{color:#f0fbff}.tile small{color:#7fe6d0;letter-spacing:.12em}
.tile.done{border-color:#55a789;background:#133229}.tile.current{border-color:#ffae76;background:#332a26}.tile.locked{opacity:.45}
.rule{display:flex;justify-content:space-between;gap:15px;border-bottom:1px solid #2b4d61;padding:11px 13px;font-size:13px}
.ok{color:#76edc0;font-weight:800}.no{color:#ffb87c;font-weight:800}
.info-card{background:#102537;border:1px solid #35566b;border-radius:11px;padding:18px;margin:8px 0;color:#b9d5e0}
.info-card strong{color:#fff}
@media(max-width:800px){.block-container{padding-left:10px;padding-right:10px}}
</style>''')

if "settings" not in st.session_state: st.session_state.settings=Settings()
for k,v in {"page":PAGES[0],"selected":"Boiler","last_3d":None,"board":[],"stage":1,"completed":set(),"shift":0,"fault":0,"message":"","story_step":0,"case_a":Settings(),"case_b":Settings(12000,5,600,50,.85,.85),"control_error":"","next_page":None}.items():
    if k not in st.session_state: st.session_state[k]=v

def sync_controls(x):
    for k,v in asdict(x).items(): st.session_state["v_"+k]=float(v)
if "v_boiler_kpa" not in st.session_state: sync_controls(st.session_state.settings)

def update_controls():
    try:
        x=Settings(**{k:st.session_state["v_"+k] for k in Settings.__dataclass_fields__})
        solve(x)
        st.session_state.settings=x
        st.session_state.control_error=""
    except (ValueError,RuntimeError) as e: st.session_state.control_error=str(e)

def preset(high=False):
    x=Settings(12000,5,600,50,.85,.85) if high else Settings()
    st.session_state.settings=x
    sync_controls(x)
    st.session_state.control_error=""

def replay():
    st.session_state.completed=set()
    st.session_state.stage=1
    st.session_state.board=[]
    st.session_state.shift=0
    st.session_state.fault=0
    st.session_state.message=""
    preset(False)
    st.session_state.page="Mission Academy"

def finish(n,message):
    st.session_state.completed.add(n)
    st.session_state.message=message
    st.rerun()

def jump(p):
    st.session_state.next_page=p
    st.rerun()

def heading(tag,title,description=""):
    st.html(f'<div class="hero"><div class="kicker">{tag}</div><h1>{title}</h1><p>{description}</p></div>')

def section(title): st.html(f'<div class="section">◆ &nbsp;{title.upper()}</div>')

def controls():
    a,b=st.columns(2)
    with a:
        st.number_input("Boiler pressure (kPa)",3000.,15000.,step=100.,key="v_boiler_kpa",on_change=update_controls)
        st.number_input("Condenser pressure (kPa)",5.,50.,step=.5,key="v_condenser_kpa",on_change=update_controls)
        st.number_input("Steam flow (kg/s)",1.,200.,step=1.,key="v_flow_kg_s",on_change=update_controls)
    with b:
        st.number_input("Turbine inlet (°C)",360.,600.,step=5.,key="v_inlet_c",on_change=update_controls)
        st.slider("Turbine efficiency",.60,1.,step=.01,key="v_turbine_eff",on_change=update_controls)
        st.slider("Pump efficiency",.60,1.,step=.01,key="v_pump_eff",on_change=update_controls)
    a,b=st.columns(2)
    a.button("↺ BASELINE",on_click=preset,args=(False,),use_container_width=True)
    b.button("⚡ HIGH-PERFORMANCE",on_click=preset,args=(True,),use_container_width=True)
    if st.session_state.control_error: st.warning("Settings not applied: "+st.session_state.control_error)

# A procedural, interactive Three.js plant. Geometry is schematic and illustrative.
# The AME 310 badge is an actual mesh texture anchored to the front of the boiler.
THREE_HTML=r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;font-family:system-ui;color:#e8f9ff;background:#091624}
#canvas{position:absolute;inset:0;width:100%;height:100%;overflow:hidden}#canvas>canvas{display:block!important;position:absolute!important;inset:0!important;width:100%!important;height:100%!important;max-width:none!important;max-height:none!important}#top{position:absolute;left:18px;top:15px;pointer-events:none}
.micro{font-size:10px;letter-spacing:2px;color:#73e8d1;font-weight:850}#top h2{font-size:20px;margin:5px 0}#top p{font-size:11px;color:#abc8d9;margin:0}
#inspector{position:absolute;right:16px;top:16px;background:#071c2cdd;border:1px solid #40798a;border-radius:10px;min-width:157px;padding:12px;pointer-events:none}
#inspector strong{display:block;font-size:13px;letter-spacing:1px;color:#75f4ce}#inspector b{display:block;font-size:25px;margin-top:5px}#inspector span{font-size:11px;color:#adc6d6}
#footer{position:absolute;bottom:12px;left:50%;transform:translateX(-50%);background:#091928e8;border:1px solid #326678;border-radius:26px;padding:9px 17px;white-space:nowrap;font-size:10px;color:#bfdee8;pointer-events:none}
#stats{position:absolute;left:14px;bottom:54px;display:flex;flex-wrap:wrap;gap:8px;pointer-events:none}#stats span{background:#0c2131d9;border:1px solid #31576b;border-radius:7px;padding:7px 9px;font-size:11px}
#error{display:none;position:absolute;inset:0;background:#0b1827;color:#ffc28f;align-items:center;justify-content:center;text-align:center;padding:30px}
</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.1/examples/jsm/"}}</script>
</head><body>
<div id="canvas"></div><div id="top"><div class="micro">AME 310 · USC / DIGITAL POWER LABORATORY</div><h2 id="title">RANKINE CYCLE · LIVE MODEL</h2><p>Drag to orbit · Scroll to zoom · Click a component</p></div>
<div id="inspector"><strong id="partname">BOILER</strong><b id="reading">-- MW</b><span id="readingunit">HEAT INPUT</span></div>
<div id="stats"></div><div id="footer">◉ ROTATE 360° &nbsp; · &nbsp; SELECT EQUIPMENT &nbsp; · &nbsp; LIVE IF97 DATA</div><div id="error"></div>
<script type="module">
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const host=document.getElementById('canvas');
let renderer,scene,camera,orbit,root,groups={},parts=[],rotors=[],pipes=[],plume=[];
let live={},mode='explore',installed=['Pump','Boiler','Turbine','Condenser'],selected='Boiler';
const mats={steel:mat(0x49738d,.72),dark:mat(0x1c3548,.65),silver:mat(0x8aa6b4,.9),orange:mat(0xff8c48,.4,0x9a370d,1.35),blue:mat(0x34bafb,.45,0x075797,.65),teal:mat(0x54d7bd,.45,0x136858,.6),gold:mat(0xe2ae63,.7)};
function mat(c,metal=0,em=0,intensity=0){return new T.MeshStandardMaterial({color:c,metalness:metal,roughness:.32,emissive:em,emissiveIntensity:intensity});}
function shape(g,geo,m,x=0,y=0,z=0){let o=new T.Mesh(geo,m);o.position.set(x,y,z);g.add(o);return o;}
function box(g,x,y,z,w,h,d,m){return shape(g,new T.BoxGeometry(w,h,d),m,x,y,z);}
function cyl(g,x,y,z,r,h,m,axis='y',s=32){let o=shape(g,new T.CylinderGeometry(r,r,h,s),m,x,y,z);if(axis==='x')o.rotation.z=Math.PI/2;if(axis==='z')o.rotation.x=Math.PI/2;return o;}
function pipe(points,m,r=.13,n=14){let curve=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)));let mesh=shape(root,new T.TubeGeometry(curve,100,r,9),m);let dots=[];for(let i=0;i<n;i++)dots.push(shape(root,new T.SphereGeometry(r*.56,9,9),m));pipes.push({curve,mesh,dots});}
function group(name,x,z){let g=new T.Group();g.position.set(x,0,z);g.userData.part=name;root.add(g);groups[name]=g;return g;}
function selectable(g){g.traverse(o=>{if(o.isMesh){o.userData.part=g.userData.part;parts.push(o)}})}
function torus(g,r,t,m,y){let o=shape(g,new T.TorusGeometry(r,t,12,100),m,0,y,0);o.rotation.x=Math.PI/2;return o}
function plaque(text){const c=document.createElement('canvas');c.width=512;c.height=210;const ctx=c.getContext('2d');ctx.fillStyle='#0b2331';ctx.fillRect(0,0,512,210);ctx.strokeStyle='#ffbd81';ctx.lineWidth=12;ctx.strokeRect(12,12,488,186);ctx.fillStyle='#ffb071';ctx.font='bold 95px system-ui';ctx.textAlign='center';ctx.fillText(text,256,132);ctx.font='bold 26px system-ui';ctx.fillStyle='#b7e4f0';ctx.fillText('USC · THERMODYNAMICS',256,174);const tx=new T.CanvasTexture(c);tx.colorSpace=T.SRGBColorSpace;return new T.MeshBasicMaterial({map:tx,side:T.DoubleSide});}
function build(){
 scene=new T.Scene();scene.background=new T.Color(0x081522);scene.fog=new T.FogExp2(0x081522,.023);
 camera=new T.PerspectiveCamera(43,1,.1,110);camera.position.set(12,9,13);
 renderer=new T.WebGLRenderer({antialias:true,powerPreference:'high-performance'});renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.55;host.appendChild(renderer.domElement);renderer.domElement.style.width="100%";renderer.domElement.style.height="100%";renderer.domElement.style.display="block";
 orbit=new OrbitControls(camera,renderer.domElement);orbit.enableDamping=true;orbit.target.set(0,1.5,0);orbit.minDistance=7;orbit.maxDistance=30;orbit.maxPolarAngle=Math.PI*.49;orbit.update();
 scene.add(new T.HemisphereLight(0x90c9ff,0x152535,2.8));let light=new T.DirectionalLight(0xffffff,2.5);light.position.set(-7,13,9);scene.add(light);
 for(const [color,x,y,z,power] of [[0xff7e3d,-3,4,0,80],[0x37d9f1,3,3,3,65],[0x63efce,1,3,-2,30]]){let l=new T.PointLight(color,power,13);l.position.set(x,y,z);scene.add(l)}
 root=new T.Group();scene.add(root);cyl(root,0,-.12,0,6.7,.25,mats.dark,'y',96);torus(root,6.65,.045,mats.blue,.04);torus(root,6.2,.018,mats.gold,.055);
 let grid=new T.GridHelper(12,24,0x315c73,0x173446);grid.position.y=.01;root.add(grid);
 // BOILER: vertical vessel, furnace, heating coils, catwalks, and course badge.
 {let g=group('Boiler',-2.9,-1.6);box(g,0,.32,0,3,.55,2.5,mats.dark);cyl(g,0,2.1,0,1.0,3.4,mats.steel);cyl(g,0,3.8,0,1.09,.18,mats.silver);cyl(g,0,.51,0,1.1,.2,mats.silver);
 for(let i=0;i<7;i++)cyl(g,-.79+i*.26,1.95,1.005,.084,2.45,mats.orange);
 cyl(g,.85,4.55,-.48,.24,2.05,mats.dark);cyl(g,.85,5.57,-.48,.32,.11,mats.silver);
 for(let h of [1.05,3.22])box(g,0,h,0,3.05,.08,2.7,mats.gold);
 for(let x of [-1.25,1.25])for(let z of [-1.07,1.07])cyl(g,x,3.7,z,.035,.86,mats.silver);
 let p=shape(g,new T.PlaneGeometry(2.0,.82),plaque('AME 310'),0,2.25,1.04);p.rotation.y=0;
 // Secondary course branding on the floor-facing front panel
 box(g,0,.68,1.26,1.9,.18,.09,mats.gold);selectable(g);}
 // TURBINE: transparent casing, visible rotating shaft/blades and generator.
 {let g=group('Turbine',2.65,-1.7);box(g,0,.32,0,3.1,.55,2.6,mats.dark);cyl(g,-.28,2.05,0,.83,2.7,mats.steel,'x');
 let rotor=new T.Group();rotor.position.set(-.3,2.05,0);g.add(rotor);cyl(rotor,0,0,0,.22,2.6,mats.gold,'x');for(let i=0;i<10;i++){let blade=box(rotor,0,0,0,1.8,.12,.16,mats.blue);blade.rotation.x=i*Math.PI/10;}rotors.push({o:rotor,v:2.1});
 cyl(g,1.4,2.05,0,.33,1.0,mats.gold,'x');box(g,2.22,2.05,0,1.27,1.15,1.34,mats.dark);
 cyl(g,-.28,2.05,0,.86,.06,mats.silver,'x');selectable(g);}
 // PUMP with impeller and motor.
 {let g=group('Pump',-2.95,2.7);box(g,0,.28,0,2.2,.46,1.7,mats.dark);cyl(g,-.38,1.13,0,.63,.86,mats.steel,'x');let imp=new T.Group();imp.position.set(.16,1.13,0);g.add(imp);for(let i=0;i<6;i++){let blade=box(imp,0,0,0,.13,.96,.18,mats.blue);blade.rotation.x=i*Math.PI/6;}rotors.push({o:imp,v:4.0});cyl(g,.89,1.13,0,.49,1.2,mats.dark,'x');selectable(g);}
 // CONDENSER with multiple cooling-water tubes.
 {let g=group('Condenser',2.65,2.7);box(g,0,.27,0,2.85,.46,2.0,mats.dark);cyl(g,0,1.53,0,.77,2.95,mats.steel,'x');for(let i=0;i<6;i++)cyl(g,-1.15+i*.43,1.55,.66,.075,1.10,mats.blue,'x');for(let x of [-1.13,1.13])cyl(g,x,1.53,0,.85,.12,mats.silver,'x');for(let x of [-.8,.8])box(g,x,.81,0,.25,.46,1.1,mats.silver);selectable(g);}
 pipe([[-2.85,1.2,2.7],[-4.8,1.2,2.7],[-4.8,1.4,-1.6],[-2.9,1.4,-1.6]],mats.blue,.14);
 pipe([[-1.8,3.3,-1.6],[-1,4.2,-1.6],[.65,4.2,-1.6],[2,3.0,-1.6]],mats.orange,.19);
 pipe([[2.65,1.7,-1.7],[4.8,1.7,-1.7],[4.8,1.55,2.7],[3.75,1.55,2.7]],mats.orange,.17);
 pipe([[1.2,1.4,2.7],[-.3,.96,2.7],[-2,.96,2.7]],mats.blue,.14);
 for(let i=0;i<13;i++){let p=shape(root,new T.SphereGeometry(.12,9,8),new T.MeshBasicMaterial({color:0xc6dde4,transparent:true,opacity:.1,depthWrite:false}));plume.push(p)}
 renderer.domElement.addEventListener('pointerdown',e=>{renderer.domElement._start={x:e.clientX,y:e.clientY}});
 renderer.domElement.addEventListener('pointerup',e=>{let p=renderer.domElement._start;if(!p||Math.hypot(p.x-e.clientX,p.y-e.clientY)>7)return;let b=renderer.domElement.getBoundingClientRect();let pt=new T.Vector2((e.clientX-b.left)/b.width*2-1,-(e.clientY-b.top)/b.height*2+1);let ray=new T.Raycaster();ray.setFromCamera(pt,camera);let hit=ray.intersectObjects(parts.filter(o=>o.visible&&o.parent?.visible),false);if(hit.length){let name=hit[0].object.userData.part;if(name){focus(name);send('select',name)}}});
 new ResizeObserver(resize).observe(host);resize();animate();}
function send(action,part){window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setComponentValue',value:{action,part,event_id:Date.now()+Math.random()},dataType:'json'},'*')}
function focus(name){selected=name;const lookup={Boiler:[live.heat_in,'MW HEAT INPUT'],Turbine:[live.turbine_power,'MW SHAFT OUTPUT'],Pump:[live.pump_power,'MW SHAFT INPUT'],Condenser:[live.heat_out,'MW HEAT REJECTED']};let v=lookup[name]||[];document.getElementById('partname').textContent=name.toUpperCase();document.getElementById('reading').textContent=(Number.isFinite(Number(v[0]))?Number(v[0]).toFixed(2):'--')+' MW';document.getElementById('readingunit').textContent=v[1]||'';}
function update(args){live=args||{};mode=args.mode||'explore';installed=args.installed||['Pump','Boiler','Turbine','Condenser'];for(let [name,g] of Object.entries(groups))g.visible=mode!=='build'||installed.includes(name);for(let p of pipes){let ok=mode!=='build'||installed.length===4;p.mesh.visible=ok;for(let d of p.dots)d.visible=ok;}document.getElementById('title').textContent=mode==='build'?'BUILD THE STEAM POWER PLANT':'RANKINE CYCLE · LIVE MODEL';document.getElementById('stats').innerHTML=[['NET POWER',live.net_power,'MW'],['EFFICIENCY',live.efficiency,'%'],['STEAM FLOW',live.flow,'kg/s']].map(([n,v,u])=>`<span>${n}: <b>${Number(v||0).toFixed(2)} ${u}</b></span>`).join('');focus(args.selected||selected);}
function resize(){const box=host.getBoundingClientRect();let w=Math.max(320,Math.round(box.width||900)),h=Math.max(300,Math.round(box.height||610));camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);renderer.setViewport(0,0,w,h);renderer.domElement.style.width="100%";renderer.domElement.style.height="100%";}
const clock=new T.Clock();function animate(){requestAnimationFrame(animate);let t=clock.getElapsedTime();orbit.update();for(let r of rotors)r.o.rotation.x=t*r.v;for(let p of pipes)p.dots.forEach((d,i)=>{d.position.copy(p.curve.getPointAt((t*Math.max(1,live.flow||35)/760+i/p.dots.length)%1))});for(let i=0;i<plume.length;i++){let phase=(t*.23+i/plume.length)%1;plume[i].position.set(-2.1+Math.sin(i*4)*.14,5.1+phase*2.5,-2.08+Math.cos(i*3)*.12);plume[i].material.opacity=.12*(1-phase);plume[i].scale.setScalar(.6+phase*2)}renderer.render(scene,camera)}
window.addEventListener('message',e=>{if(e.data?.type!=='streamlit:render')return;update(e.data.args);window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setFrameHeight',height:610},'*')});
try{build();window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:componentReady',apiVersion:1},'*');window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setFrameHeight',height:610},'*')}catch(e){let el=document.getElementById('error');el.style.display='flex';el.textContent='3D renderer failed: '+e.message;}
</script></body></html>'''

component_dir=Path(tempfile.gettempdir())/"rankinelab_ame310_3d_v5_canvas_fix"
component_dir.mkdir(parents=True,exist_ok=True)
html_file=component_dir/"index.html"
if not html_file.exists() or html_file.read_text(encoding="utf-8")!=THREE_HTML: html_file.write_text(THREE_HTML,encoding="utf-8")
plant_3d=components.declare_component("rankinelab_ame310_3d_v5_canvas_fix",path=str(component_dir))

def scene_widget(mode="explore"):
    r=solve(st.session_state.settings)
    event=plant_3d(key="three_"+mode,default=None,mode=mode,installed=st.session_state.board if mode=="build" else PARTS,selected=st.session_state.selected,net_power=r.net_power_mw,efficiency=100*r.efficiency,flow=st.session_state.settings.flow_kg_s,heat_in=r.heat_in_mw,heat_out=r.heat_out_mw,turbine_power=r.turbine_power_mw,pump_power=r.pump_power_mw)
    if isinstance(event,dict) and event.get("event_id")!=st.session_state.last_3d:
        st.session_state.last_3d=event.get("event_id")
        if event.get("part") in PARTS:
            st.session_state.selected=event["part"]
            st.rerun()

@st.cache_data(show_spinner=False)
def dome():
    p=list(saturation_dome(120))
    for tc in (371.,372.,373.,373.5,373.8,373.9,373.94):
        try:
            a=prop("S","T",tc+273.15,"Q",0)/1000
            b=prop("S","T",tc+273.15,"Q",1)/1000
            if math.isfinite(a) and math.isfinite(b):p.append((a,b,tc))
        except (ValueError,RuntimeError):pass
    p.append((4.412,4.412,373.946))
    return sorted(p,key=lambda x:x[2])

@st.cache_data(show_spinner=False,max_entries=128)
def process_paths(x):
    r=solve(x); out={}
    for i,name in enumerate(PARTS):
        a,b=r.states[i],r.states[(i+1)%4]; pts=[]
        for j in range(45):
            t=j/44
            if j in (0,44):
                z=a if j==0 else b;pts.append((z.entropy_kj_kgk,z.temperature_c));continue
            try:
                if name in ("Boiler","Condenser"):
                    p=a.pressure_kpa*1000;h=(a.enthalpy_kj_kg+t*(b.enthalpy_kj_kg-a.enthalpy_kj_kg))*1000
                    s=prop("S","P",p,"H",h)/1000;tc=prop("T","P",p,"H",h)-273.15
                else:
                    p=1000*math.exp((1-t)*math.log(a.pressure_kpa)+t*math.log(b.pressure_kpa));s=a.entropy_kj_kgk+t*(b.entropy_kj_kgk-a.entropy_kj_kgk);tc=prop("T","P",p,"S",s*1000)-273.15
                if math.isfinite(s) and math.isfinite(tc):pts.append((s,tc))
            except (ValueError,RuntimeError):continue
        out[name]=pts
    return out

def plot_style(fig,height=375):
    fig.update_layout(height=height,paper_bgcolor="#102236",plot_bgcolor="#102236",font=dict(color="#cfe5ef"),margin=dict(l=48,r=20,t=45,b=58),legend=dict(orientation="h",y=-.3))
    fig.update_xaxes(gridcolor="#2e4a5b",zeroline=False);fig.update_yaxes(gridcolor="#2e4a5b",zeroline=False)
    return fig

def ts_chart(x):
    r=solve(x);fig=go.Figure();d=dome()
    for j,label in ((0,"Saturated liquid"),(1,"Saturated vapor")):
        fig.add_scatter(x=[v[j] for v in d],y=[v[2] for v in d],name=label,mode="lines",line=dict(color="#8aa6b4",width=2))
    for part,pts in process_paths(x).items():fig.add_scatter(x=[p[0] for p in pts],y=[p[1] for p in pts],mode="lines",name=part,connectgaps=False,line=dict(color=COLORS[part],width=3))
    fig.add_scatter(x=[z.entropy_kj_kgk for z in r.states],y=[z.temperature_c for z in r.states],mode="markers+text",text=["1","2","3","4"],name="Calculated states",textposition="top right",marker=dict(size=11,color="#fff",line=dict(color="#65edce",width=3)))
    fig.update_xaxes(title="Specific entropy (kJ/kg·K)");fig.update_yaxes(title="Temperature (°C)")
    return plot_style(fig,420)

with st.sidebar:
    st.html('<div style="padding:12px 0 16px"><div class="kicker">UNIVERSITY OF SOUTHERN CALIFORNIA</div><h2 style="margin:7px 0 2px">⚡ RANKINELAB</h2><div style="color:#80c7d7;font-size:12px">AME 310 · VIRTUAL STEAM POWER LAB</div></div>')
    if st.session_state.next_page is not None:
        st.session_state.page=st.session_state.next_page
        st.session_state.next_page=None
    page=st.radio("SIMULATOR MODULES",PAGES,key="page")
    st.divider()
    rside=solve(st.session_state.settings)
    st.metric("Live net power",f"{rside.net_power_mw:.2f} MW")
    st.metric("Thermal efficiency",f"{100*rside.efficiency:.2f}%")
    st.progress(len(st.session_state.completed)/10,text=f"Mission certification · {len(st.session_state.completed)}/10")
    st.caption("Property model: IAPWS-IF97")

x=st.session_state.settings
try:r=solve(x)
except (ValueError,RuntimeError) as exc:st.error("Thermodynamic solver: "+str(exc));st.stop()

# ============================================================
# PLANT SIMULATOR — new hero experience
# ============================================================
if page=="Plant Simulator":
    heading("UNIT 01 / IMMERSIVE CONTROL CENTER","ENGINEERING THE POWER OF STEAM","Rotate the plant, inspect equipment, and observe how the Rankine cycle works.")
    scene_widget()
    a,b,c,d=st.columns(4)
    a.metric("NET POWER",f"{r.net_power_mw:.2f} MW");b.metric("THERMAL EFFICIENCY",f"{100*r.efficiency:.2f}%");c.metric("STEAM FLOW",f"{x.flow_kg_s:.1f} kg/s");d.metric("EXHAUST QUALITY",f"{r.states[3].quality:.3f}" if r.states[3].quality is not None else "Superheated")
    section("Selected equipment · live inspector")
    name=st.session_state.selected;path,eq,desc=LESSONS[name]
    a,b=st.columns([2,1]);a.html(f'<div class="info-card"><strong>{name.upper()} / {path}</strong><p>{desc}</p></div>');a.latex(eq)
    with b:st.selectbox("Equipment",PARTS,key="selected");st.caption("You can also click a component in the 3D scene.")
    section("Thermodynamic diagram")
    st.plotly_chart(ts_chart(x),use_container_width=True)

# ============================================================
# BUILD — physically reveals 3D components
# ============================================================
elif page=="Assembly Hangar":
    heading("UNIT 02 / EQUIPMENT ASSEMBLY","BUILD THE RANKINE MACHINE","Install each machine to bring the 3D plant to life. Commission it after all four are installed.")
    scene_widget("build")
    st.progress(len(st.session_state.board)/4,text=f"EQUIPMENT INSTALLED · {len(st.session_state.board)}/4")
    for col,name in zip(st.columns(4),PARTS):
        if col.button(("✓ INSTALLED · " if name in st.session_state.board else "+ INSTALL · ")+name,key="add_"+name,disabled=name in st.session_state.board,use_container_width=True):
            st.session_state.board.append(name);st.session_state.selected=name;st.rerun()
    a,b=st.columns([3,1])
    if a.button("COMMISSION PLANT →",type="primary",use_container_width=True):
        if len(st.session_state.board)==4:
            st.success("Assembly complete: Pump → Boiler → Turbine → Condenser → Pump")
            if st.session_state.stage==4:finish(4,"Four essential energy-transfer devices assembled into a closed cycle.")
        else:st.warning("Install all four machines before commissioning.")
    if b.button("↺ DISASSEMBLE",use_container_width=True):st.session_state.board=[];st.rerun()
    st.caption("The 3D build demonstrates component selection and assembly, not detailed fabrication or pipe-joint design.")

# ============================================================
# LIVE OPERATIONS
# ============================================================
elif page=="Operator Console":
    heading("UNIT 03 / LIVE CONTROL DECK","OPERATE YOUR PLANT","Change physical operating parameters and watch the same IF97 engine update the plant.")
    a,b=st.columns([1.55,1],gap="large")
    with a:scene_widget();st.plotly_chart(ts_chart(st.session_state.settings),use_container_width=True)
    with b:
        controls();now=solve(st.session_state.settings)
        st.metric("Net output",f"{now.net_power_mw:.2f} MW");st.metric("Cycle efficiency",f"{now.efficiency*100:.2f}%")
        for w in now.warnings:st.warning(w)
    section("Actual state properties")
    table=pd.DataFrame(state_rows(now)).rename(columns={"P (kPa)":"Pressure (kPa)","T (°C)":"Temperature (°C)","h (kJ/kg)":"Enthalpy (kJ/kg)","s (kJ/kg·K)":"Entropy (kJ/kg·K)"})
    st.dataframe(table.round(4),hide_index=True,use_container_width=True)
    st.download_button("Export state data CSV",table.to_csv(index=False),"rankinelab_states.csv","text/csv")

# ============================================================
# TEN EXISTING MISSIONS — targets unchanged
# ============================================================
elif page=="Mission Academy":
    n=st.session_state.stage
    heading("UNIT 04 / TEN-MISSION CERTIFICATION","BECOME THE CHIEF ENGINEER","Operate, optimize, diagnose, assemble, and commission a steam power plant.")
    st.progress(len(st.session_state.completed)/10,text=f"{len(st.session_state.completed)}/10 VERIFIED")
    for start in (0,5):
        for col,i in zip(st.columns(5),range(start,start+5)):
            num=i+1;state="done" if num in st.session_state.completed else "current" if num==n else "locked"
            col.html(f'<div class="tile {state}"><small>MISSION {num:02d}</small><br><b>{MISSIONS[i]}</b><br><small>{"✓ COMPLETED" if state=="done" else "● ACTIVE" if state=="current" else "LOCKED"}</small></div>')
    section(f"Mission {n:02d}: {MISSIONS[n-1]}")
    if n in st.session_state.completed:
        st.success(st.session_state.message)
        if n<10:
            if st.button(f"CONTINUE TO MISSION {n+1:02d} →",type="primary",use_container_width=True):st.session_state.stage=n+1;st.session_state.message="";st.rerun()
        else:
            st.success("ALL TEN MISSIONS COMPLETE · AME 310 CHIEF ENGINEER")
            st.button("↺ REPLAY ALL MISSIONS",on_click=replay,type="primary",use_container_width=True)
    else:
        if n!=4:
            with st.expander("MISSION CONTROL / OPERATING SETPOINTS",expanded=True):controls()
        x=st.session_state.settings;r=solve(x);q=r.states[3].quality;dry=(q is None or q>=.85)
        if n in (1,2,3,7,8,9,10):
            rulebook={
                1:[("Net power ≥ 45 MW",r.net_power_mw>=45),("Flow ≤ 55 kg/s",x.flow_kg_s<=55)],
                2:[("Efficiency ≥ 36%",r.efficiency>=.36),("Acceptable exhaust quality",dry)],
                3:[("Power ≥ 45 MW",r.net_power_mw>=45),("Efficiency ≥ 36%",r.efficiency>=.36),("Dry enough exhaust",dry),("Flow ≤ 60 kg/s",x.flow_kg_s<=60)],
                7:[("Condenser pressure ≤ 8 kPa",x.condenser_kpa<=8),("Power ≥ 35 MW",r.net_power_mw>=35),("Dry enough exhaust",dry)],
                8:[("Inlet temperature ≤ 500°C",x.inlet_c<=500),("Exhaust quality ≥ 0.90 or superheated",q is None or q>=.90),("Power ≥ 38 MW",r.net_power_mw>=38),("Flow ≤ 50 kg/s",x.flow_kg_s<=50)],
                9:[("Turbine efficiency ≥ 92%",x.turbine_eff>=.92),("Power ≥ 40 MW",r.net_power_mw>=40),("Dry enough exhaust",dry),("Flow ≤ 50 kg/s",x.flow_kg_s<=50)],
                10:[("Power ≥ 55 MW",r.net_power_mw>=55),("Efficiency ≥ 36%",r.efficiency>=.36),("Condenser pressure ≤ 10 kPa",x.condenser_kpa<=10),("Dry enough exhaust",dry),("Flow ≤ 60 kg/s",x.flow_kg_s<=60)],
            }
            checks=rulebook[n]
            for label,ok in checks:st.html(f'<div class="rule"><span>{label}</span><span class="{"ok" if ok else "no"}">{"PASS ✓" if ok else "ADJUST"}</span></div>')
            if st.button("VERIFY DESIGN →",type="primary",use_container_width=True):
                if all(ok for _,ok in checks):finish(n,"All engineering targets met at the current operating point.")
                else:st.error("Some targets are still unmet.")
        elif n==4:
            st.info("Build and commission your machine in the Assembly Hangar.")
            if st.button("OPEN ASSEMBLY HANGAR →",type="primary"):jump("Assembly Hangar")
        elif n==5:
            cases=[(replace(Settings(),turbine_eff=.65),"Turbine efficiency decreased"),(replace(Settings(),condenser_kpa=40),"Condenser pressure increased"),(replace(Settings(),inlet_c=390),"Turbine inlet temperature decreased")]
            if st.button("Generate another fault"):st.session_state.fault=random.randrange(3);st.rerun()
            faulty,answer=cases[st.session_state.fault];normal=solve(Settings());bad=solve(faulty)
            st.dataframe(pd.DataFrame({"Sensor":["Condenser pressure (kPa)","Inlet temperature (°C)","Turbine efficiency (%)","Net power (MW)"],"Healthy":[10,480,85,normal.net_power_mw],"Faulty":[faulty.condenser_kpa,faulty.inlet_c,100*faulty.turbine_eff,bad.net_power_mw]}).round(3),hide_index=True,use_container_width=True)
            guess=st.radio("Identify the fault",[item[1] for item in cases])
            if st.button("SUBMIT DIAGNOSIS",type="primary"):
                if guess==answer:finish(5,"Sensor readings correctly identified the faulty operating parameter.")
                else:st.error("Compare each faulty sensor with its healthy reference.")
        elif n==6:
            phases=[("Morning",40,45,None),("Peak",55,60,None),("Efficiency",None,70,.36)];i=st.session_state.shift
            if i>=3:finish(6,"All three operating-shift checkpoints passed.")
            title,power,flow,eff=phases[i];st.progress(i/3,text=f"SHIFT {i+1}/3 · {title.upper()}")
            passed=(r.net_power_mw>=power and x.flow_kg_s<=flow) if power is not None else (r.efficiency>=eff and x.flow_kg_s<=flow and dry)
            st.write(f"{title}: "+(f"Power ≥ {power} MW" if power is not None else "Efficiency ≥ 36% and acceptable exhaust")+f"; steam flow ≤ {flow} kg/s.")
            if st.button("APPROVE SHIFT",type="primary"):
                if passed:
                    st.session_state.shift+=1
                    if st.session_state.shift==3:finish(6,"All three operator shifts completed.")
                    st.rerun()
                else:st.error("The current settings do not pass.")

# ============================================================
# FIVE INVESTIGATIONS
# ============================================================
elif page=="Investigations":
    heading("UNIT 05 / PARAMETRIC INVESTIGATIONS","EXPERIMENT WITH STEAM","Five operating studies, full thermodynamic curves, and downloadable datasets.")
    with st.expander("Adjust Current Plant reference",expanded=False):controls()
    basis=st.radio("Reference",("Baseline","Current Plant"),horizontal=True)
    name=st.selectbox("Investigation",list(STUDIES));field,low,high,unit=STUDIES[name]
    base=Settings() if basis=="Baseline" else st.session_state.settings
    df=pd.DataFrame(sweep(base,field,low,high,25))
    for c in ("input","efficiency_pct","net_power_mw","exit_quality"):df[c]=pd.to_numeric(df[c],errors="coerce")
    valid=df["status"].eq("OK");n=int((valid & df["efficiency_pct"].notna() & df["net_power_mw"].notna()).sum())
    st.metric("VALID OPERATING POINTS",f"{n}/25")
    if n<25:st.warning("Invalid points are excluded from curves; see Calculation Status.")
    if (valid & df["exit_quality"].isna()).any():st.info("Exhaust quality is undefined in superheated states; the quality plot omits those points.")
    def graph(y,label,color,axis):
        fig=go.Figure();fig.add_scatter(x=df["input"],y=df[y].where(valid),mode="lines+markers",connectgaps=False,line=dict(color=color,width=3),marker=dict(size=7))
        if y=="exit_quality":fig.add_hline(y=.85,line_dash="dash",line_color="#ffbd81",annotation_text="Quality caution = 0.85")
        fig.update_layout(title=label,showlegend=False);fig.update_xaxes(title=f"{name} ({unit})");fig.update_yaxes(title=axis)
        return plot_style(fig,360)
    a,b=st.columns(2)
    a.plotly_chart(graph("efficiency_pct","Thermal efficiency","#ff9f65","Efficiency (%)"),use_container_width=True)
    b.plotly_chart(graph("net_power_mw","Net power","#5bc6fb","Power (MW)"),use_container_width=True)
    st.plotly_chart(graph("exit_quality","Turbine exhaust quality","#69efd1","Vapor quality"),use_container_width=True)
    readable=df.rename(columns={"input":name+" ("+unit+")","efficiency_pct":"Thermal Efficiency (%)","net_power_mw":"Net Power (MW)","exit_quality":"Turbine Exhaust Quality","net_work_kj_kg":"Specific Net Work (kJ/kg)","heat_in_mw":"Boiler Heat Input (MW)","energy_residual":"Energy Residual (kJ/kg)","status":"Calculation Status"})
    st.dataframe(readable.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download this study CSV",readable.to_csv(index=False),field+"_study.csv","text/csv")
    zbuf=io.BytesIO()
    with ZipFile(zbuf,"w",ZIP_DEFLATED) as zipfile:
        for lab,(f,lo,hi,u) in STUDIES.items():zipfile.writestr(f+"_study.csv",pd.DataFrame(sweep(base,f,lo,hi,25)).to_csv(index=False))
    st.download_button("Download all five studies ZIP",zbuf.getvalue(),"rankinelab_5_studies.zip","application/zip")

# ============================================================
# COMPONENT LESSONS
# ============================================================
elif page=="Engineering Lessons":
    heading("UNIT 06 / COMPONENT TRAINING","WHAT HAPPENS INSIDE?","Inspect the four components, then connect their behavior to the first law.")
    scene_widget()
    name=st.selectbox("Choose the machine",PARTS,key="selected")
    path,formula,desc=LESSONS[name]
    st.subheader(f"{name.upper()} · STATES {path}")
    st.write(desc);st.latex(formula)
    st.info("Thermodynamic model: actual machinery efficiency is applied at the pump and turbine. The animation is educational, not a transient fluid simulation.")

# ============================================================
# COMPARE TWO OPERATING POINTS
# ============================================================
elif page=="Scenario Lab":
    heading("UNIT 07 / STRATEGY STUDIO","COMPARE TWO POWER PLANTS","Separate changes in throughput from changes in thermodynamic efficiency.")
    a,b=st.columns(2)
    if a.button("Save Current as A"):st.session_state.case_a=x;st.rerun()
    if b.button("Save Current as B"):st.session_state.case_b=x;st.rerun()
    opts={"Saved A":st.session_state.case_a,"Saved B":st.session_state.case_b,"Baseline":Settings(),"High Performance":Settings(12000,5,600,50,.85,.85),"Ideal Components":replace(Settings(),turbine_eff=1.,pump_eff=1.)}
    case_a=a.selectbox("Scenario A",list(opts),index=0);case_b=b.selectbox("Scenario B",list(opts),index=1)
    sa,sb=opts[case_a],opts[case_b];ra,rb=solve(sa),solve(sb)
    rows=[("Net Power (MW)",ra.net_power_mw,rb.net_power_mw),("Thermal Efficiency (%)",ra.efficiency*100,rb.efficiency*100),("Specific Net Work (kJ/kg)",ra.net_work,rb.net_work),("Steam Flow (kg/s)",sa.flow_kg_s,sb.flow_kg_s),("Heat Input (MW)",ra.heat_in_mw,rb.heat_in_mw)]
    st.dataframe(pd.DataFrame([{"Metric":label,"Case A":v1,"Case B":v2,"Change (%)":100*(v2-v1)/v1 if v1 else None} for label,v1,v2 in rows]).round(3),hide_index=True,use_container_width=True)
    for label,y in (("Net Power (MW)",[ra.net_power_mw,rb.net_power_mw]),("Efficiency (%)",[ra.efficiency*100,rb.efficiency*100])):
        fig=go.Figure(go.Bar(x=["A","B"],y=y,marker_color=["#54baf4","#ffac6e"],text=[f"{v:.2f}" for v in y],textposition="outside"));fig.update_layout(title=label)
        st.plotly_chart(plot_style(fig,300),use_container_width=True)

# ============================================================
# HISTORICAL STORY MODE — FIRST TURBINE POWER STATIONS
# ============================================================
elif page=="History: Steam Age":
    heading("HISTORY MODE / NEWCASTLE · 1890","THE CITY THAT RAN ON STEAM","Follow the real engineering transition from steam engines to electric-generating turbines.")
    chapters=[
        ("1884 · A NEW KIND OF MACHINE","Charles Parsons developed an experimental steam turbine-generator in 1884. Compared with reciprocating engines, rotating turbines offered another approach to converting steam energy into mechanical and electrical output.","TURBINE"),
        ("1889 · BRING ELECTRICITY TO THE CITY","Parsons helped establish the Newcastle and District Electric Lighting Company in 1889. Commercial electric service required a reliable system: heat supply, steam expansion, and heat rejection had to work together.","BOILER"),
        ("1890 · FORTH BANKS POWER STATION","Forth Banks Power Station opened in Newcastle in 1890 and is recognized as an early landmark in using steam-turbine generators for public electricity supply. Imagine commissioning that equipment and watching a new urban electricity system come online.","GENERATOR"),
        ("WHAT THE RANKINE CYCLE EXPLAINS","Our modern four-state model follows the same fundamental energy path: pump → boiler → turbine → condenser. But its 8 MPa, 480°C reference conditions are modern teaching parameters, NOT documented operating conditions at Forth Banks.","RANKINE CYCLE"),
        ("YOUR TURN · A MODERN ENGINEER","Return to the simulator to change pressure, superheat, or flow, then inspect the turbine. Engineers still balance power, efficiency and operating constraints—a problem rooted in the earliest steam-electric systems.","SIMULATE"),
    ]
    index=st.session_state.story_step
    st.progress((index+1)/len(chapters),text=f"CHAPTER {index+1} / {len(chapters)}")
    title,description,topic=chapters[index]
    st.html(f'<div class="info-card" style="padding:26px"><div class="kicker">THE STEAM AGE / INTERACTIVE STORY</div><h2 style="font-size:38px;margin:12px 0">{title}</h2><p style="font-size:16px;line-height:1.9;max-width:870px">{description}</p></div>')
    if index==3:
        st.latex(r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}")
        b=solve(Settings());a,c=st.columns(2);a.metric("MODERN TEACHING MODEL",f"{b.net_power_mw:.3f} MW");c.metric("MODERN THERMAL EFFICIENCY",f"{100*b.efficiency:.3f}%")
    if index==4:
        if st.button("OPEN THE INTERACTIVE PLANT →",type="primary",use_container_width=True):jump("Plant Simulator")
    left,right=st.columns(2)
    if left.button("← PREVIOUS CHAPTER",disabled=index==0,use_container_width=True):st.session_state.story_step-=1;st.rerun()
    if right.button("NEXT CHAPTER →",disabled=index==len(chapters)-1,use_container_width=True):st.session_state.story_step+=1;st.rerun()
    st.caption("Historical references: Newcastle City Council's Sitelines (Forth Banks); Co-Curate / Newcastle University (Forth Banks Power Station); Science Museum Group (Parsons' 1884 experimental turbine-generator). Historical illustration is a narrative interpretation, not a reconstruction of Forth Banks equipment.")
    st.markdown("[Newcastle Forth Banks history](https://co-curate.ncl.ac.uk/forth-banks-power-station/) · [Parsons' steam turbine, Science Museum](https://collection.sciencemuseumgroup.org.uk/objects/co51109/parsons-steam-turbine-generator-1884-engines-steam-engines-generators-turbines)")

# ============================================================
# ENGINEERING VERIFICATION
# ============================================================
else:
    heading("UNIT 09 / MODEL VALIDATION","TRUST THE PHYSICS","Numerical checks distinguish the verified thermodynamic engine from the illustrative 3D display.")
    h=[v.enthalpy_kj_kg for v in r.states]
    ideal=solve(replace(x,turbine_eff=1.,pump_eff=1.))
    trec=(h[2]-h[3])/(h[2]-r.turbine_isentropic_h)
    prec=(r.pump_isentropic_h-h[0])/(h[1]-h[0])
    checks=[("First-law energy closure",abs(r.energy_residual)<1e-7,r.energy_residual),("Turbine efficiency recovery",abs(trec-x.turbine_eff)<1e-7,trec),("Pump efficiency recovery",abs(prec-x.pump_eff)<1e-7,prec),("Below Carnot bound",r.efficiency<r.carnot_limit,r.carnot_limit),("Ideal machine efficiency no worse",ideal.efficiency+1e-8>=r.efficiency,ideal.efficiency)]
    st.dataframe(pd.DataFrame([{"Check":name,"Status":"PASS" if ok else "REVIEW","Value":value} for name,ok,value in checks]).round(9),hide_index=True,use_container_width=True)
    st.success("Internal checks passed") if all(ok for _,ok,_ in checks) else st.error("Review a failed internal check")
    refs=pd.DataFrame(if97_reference_checks());st.subheader("Published IF97 property points");st.dataframe(refs.round(7),hide_index=True,use_container_width=True)
    if refs["PASS"].all():st.success("Published property-point comparisons passed")
    base=solve(Settings());a,b=st.columns(2);a.metric("Baseline power",f"{base.net_power_mw:.3f} MW");b.metric("Baseline efficiency",f"{100*base.efficiency:.3f}%")
    st.info("Assumptions: steady flow, water working fluid, no pressure losses in heat exchangers, idealized energy transfers except prescribed pump/turbine efficiencies. Three.js equipment and particles are illustrative rather than CFD or calibrated machinery geometry.")

st.html('<div style="padding:17px 0 0;border-top:1px solid #2b5265;margin-top:28px;font-size:11px;color:#88b5c8">RANKINELAB 5 · AME 310 · USC · IMMERSIVE STEAM POWER ENGINEERING</div>')
