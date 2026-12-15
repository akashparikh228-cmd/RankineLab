"""RankineLab — immersive Rankine-cycle engineering simulator.

Replace only app.py. Keep rankine_model.py and requirements.txt unchanged.

The 3D plant uses procedural geometry and Three.js.
The actual thermodynamic calculations remain in rankine_model.py.
"""

from dataclasses import asdict, replace
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import io
import math
import random
import tempfile

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from rankine_model import (
    Settings,
    solve,
    sweep,
    state_rows,
    prop,
    saturation_dome,
    if97_reference_checks,
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="RankineLab | Steam Power Simulator",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGES = [
    "Explore",
    "Build",
    "Operate",
    "Missions",
    "Experiments",
    "Learn",
    "Compare",
    "Validate",
]

PARTS = [
    "Pump",
    "Boiler",
    "Turbine",
    "Condenser",
]

COLORS = {
    "Pump": "#4ac8fc",
    "Boiler": "#ff9753",
    "Turbine": "#6ef7d1",
    "Condenser": "#7ca8ff",
}

STUDIES = {
    "Boiler pressure": (
        "boiler_kpa",
        3000.,
        15000.,
        "kPa",
    ),
    "Condenser pressure": (
        "condenser_kpa",
        5.,
        50.,
        "kPa",
    ),
    "Turbine inlet temperature": (
        "inlet_c",
        360.,
        600.,
        "°C",
    ),
    "Turbine efficiency": (
        "turbine_eff",
        .60,
        1.,
        "fraction",
    ),
    "Steam mass flow": (
        "flow_kg_s",
        10.,
        100.,
        "kg/s",
    ),
}

MISSIONS = [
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
]

LESSONS = {
    "Pump": (
        "1 → 2",
        r"w_p=h_2-h_1",
        "The pump pressurizes liquid water. "
        "It needs a small amount of shaft work.",
    ),
    "Boiler": (
        "2 → 3",
        r"q_{in}=h_3-h_2",
        "At high pressure the boiler heats liquid "
        "into superheated steam.",
    ),
    "Turbine": (
        "3 → 4",
        r"w_t=h_3-h_4",
        "Expansion extracts shaft work from steam. "
        "Excess moisture is undesirable.",
    ),
    "Condenser": (
        "4 → 1",
        r"q_{out}=h_4-h_1",
        "The condenser rejects heat and sends "
        "liquid back to the pump.",
    ),
}


# ============================================================
# DESIGN SYSTEM
# ============================================================

st.html("""
<style>

@import url(
'https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Inter:wght@400;500;600;700;800&display=swap'
);

.stApp {
    background:
        radial-gradient(
            ellipse at 65% -15%,
            #172e43 0%,
            #080f1b 65%
        );
    color: #eaf6fb;
    font-family: Inter, sans-serif;
}

[data-testid="stSidebar"] {
    background: #0d1828;
    border-right: 1px solid #274259;
}

.block-container {
    max-width: 1720px;
    padding: 1.1rem 2.3rem 4rem;
}

[data-testid="stHeader"] {
    background: transparent;
}

h1, h2, h3 {
    font-family: 'Barlow Condensed', sans-serif;
    letter-spacing: .015em;
    color: #effcff;
}

h1 {
    font-weight: 800;
    font-size: 3rem;
}

h2 {
    font-size: 2rem;
}

.stButton button {
    background: #142a3c;
    color: #ddf8ff;
    border: 1px solid #2e5971;
    border-radius: 9px;
    font-weight: 700;
    min-height: 2.6rem;
}

.stButton button:hover {
    color: #fff;
    border-color: #56e7d4;
    background: #1b4450;
}

.stButton button[kind="primary"] {
    color: #06202b;
    background: #52ead6;
    border-color: #52ead6;
}

[data-testid="stMetric"] {
    border: 1px solid #2f5065;
    border-radius: 10px;
    background: #102334;
    padding: 15px;
}

[data-testid="stMetricLabel"] p {
    color: #9fbed0;
    font-size: 11px;
    letter-spacing: .12em;
    text-transform: uppercase;
    font-weight: 700;
}

[data-testid="stMetricValue"] {
    color: #eafffb;
}

[data-testid="stExpander"] {
    background: #102030;
    border: 1px solid #2d4b5f;
}

[data-testid="stDataFrame"] {
    border: 1px solid #294b5f;
    border-radius: 8px;
}

.sim-hero {
    background:
        linear-gradient(
            115deg,
            #102e3b,
            #101b2e
        );
    border: 1px solid #285569;
    border-radius: 13px;
    padding: 18px 23px;
    margin-bottom: 17px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.sim-eyebrow {
    font-size: 10px;
    letter-spacing: .22em;
    font-weight: 800;
    color: #65e4d0;
}

.sim-hero h1 {
    margin: 2px 0 0;
    font-size: clamp(28px, 3.5vw, 49px);
    line-height: 1.04;
}

.sim-hero p {
    margin: 5px 0 0;
    color: #a8c4d2;
    font-size: 12px;
}

.sim-pill {
    padding: 8px 11px;
    border: 1px solid #3c876f;
    color: #7ff3c8;
    border-radius: 22px;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
}

.sim-section {
    font-size: 11px;
    letter-spacing: .18em;
    font-weight: 800;
    color: #8cbcd0;
    margin: 17px 0 9px;
    text-transform: uppercase;
}

.sim-section:before {
    content: '◆';
    font-size: 8px;
    color: #60ecd6;
    margin-right: 9px;
}

.sim-panel {
    background: #102033;
    border: 1px solid #2c4c61;
    border-radius: 12px;
    padding: 17px;
}

.sim-panel b {
    color: #f0fcff;
}

.sim-help {
    font-size: 12px;
    line-height: 1.7;
    color: #a9c4d2;
}

.sim-mission {
    padding: 12px;
    border: 1px solid #32526c;
    background: #102136;
    border-radius: 9px;
    min-height: 80px;
}

.sim-mission.done {
    border-color: #3e9d79;
    background: #11352b;
}

.sim-mission.active {
    border-color: #ffa768;
    background: #2b2527;
}

.sim-mission.locked {
    opacity: .49;
}

.sim-mission small {
    color: #67dfca;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: .12em;
}

.sim-mission strong {
    display: block;
    font-size: 13px;
    margin: 7px 0;
    color: #fff;
}

.sim-mission span {
    font-size: 10px;
    color: #abc1d1;
}

.sim-rule {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    border-bottom: 1px solid #2a475a;
    padding: 12px;
    font-size: 13px;
}

.sim-rule em {
    font-style: normal;
    font-weight: 800;
}

.sim-rule .yes {
    color: #72f1c5;
}

.sim-rule .no {
    color: #ffb47f;
}

@media(max-width:800px) {
    .block-container {
        padding-left: 11px;
        padding-right: 11px;
    }

    .sim-pill {
        display: none;
    }
}

</style>
""")


# ============================================================
# SESSION STATE
# ============================================================

if "settings" not in st.session_state:
    st.session_state.settings = Settings()

DEFAULTS = {
    "page": "Explore",
    "selected": "Boiler",
    "last_scene_event": None,
    "board": [],
    "stage": 1,
    "completed": set(),
    "shift": 0,
    "fault": 0,
    "tour": 0,
    "case_a": Settings(),
    "case_b": Settings(
        12000, 5, 600, 50, .85, .85
    ),
    "message": "",
    "control_error": "",
    "scene_nonce": 0,
    "pending_page": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


def set_controls(settings):
    """Synchronize all control widgets."""

    for key, value in asdict(settings).items():
        st.session_state["p_" + key] = float(value)


if "p_boiler_kpa" not in st.session_state:
    set_controls(
        st.session_state.settings
    )


def update_controls():
    """Validate an operating point before applying it."""

    try:
        candidate = Settings(**{
            key: st.session_state["p_" + key]
            for key in Settings.__dataclass_fields__
        })

        solve(candidate)

        st.session_state.settings = candidate
        st.session_state.control_error = ""

    except (ValueError, RuntimeError) as exc:
        st.session_state.control_error = str(exc)


def apply_preset(name):
    """Load a thermodynamically valid preset."""

    if name == "Baseline":
        settings = Settings()
    else:
        settings = Settings(
            12000,
            5,
            600,
            50,
            .85,
            .85,
        )

    st.session_state.settings = settings
    set_controls(settings)

    st.session_state.control_error = ""


def controls():
    """Six operator controls connected to the IF97 solver."""

    with st.container(border=True):

        a, b = st.columns(2)

        with a:

            st.number_input(
                "Boiler pressure (kPa)",
                3000.,
                15000.,
                step=100.,
                key="p_boiler_kpa",
                on_change=update_controls,
            )

            st.number_input(
                "Condenser pressure (kPa)",
                5.,
                50.,
                step=.5,
                key="p_condenser_kpa",
                on_change=update_controls,
            )

            st.number_input(
                "Steam flow (kg/s)",
                1.,
                200.,
                step=1.,
                key="p_flow_kg_s",
                on_change=update_controls,
            )

        with b:

            st.number_input(
                "Turbine inlet temperature (°C)",
                360.,
                600.,
                step=5.,
                key="p_inlet_c",
                on_change=update_controls,
            )

            st.slider(
                "Turbine isentropic efficiency",
                .60,
                1.,
                step=.01,
                key="p_turbine_eff",
                on_change=update_controls,
            )

            st.slider(
                "Pump isentropic efficiency",
                .60,
                1.,
                step=.01,
                key="p_pump_eff",
                on_change=update_controls,
            )

        c, d = st.columns(2)

        c.button(
            "↺ Baseline",
            on_click=apply_preset,
            args=("Baseline",),
            use_container_width=True,
        )

        d.button(
            "⚡ High-performance preset",
            on_click=apply_preset,
            args=("High-performance",),
            use_container_width=True,
        )

        if st.session_state.control_error:
            st.error(
                "New input not applied: "
                + st.session_state.control_error
            )


def finish(number, insight):
    """Complete a mission."""

    st.session_state.completed.add(number)
    st.session_state.message = insight
    st.rerun()


def replay():
    """Restart the complete Mission Academy."""

    st.session_state.completed = set()
    st.session_state.stage = 1
    st.session_state.board = []
    st.session_state.shift = 0
    st.session_state.fault = 0
    st.session_state.message = ""

    apply_preset("Baseline")

    st.session_state.page = "Missions"


def header(kicker, title, subtitle=""):
    """Display the simulator's hero panel."""

    st.html(
        f'<div class="sim-hero">'
        f'<div>'
        f'<div class="sim-eyebrow">{kicker}</div>'
        f'<h1>{title}</h1>'
        f'<p>{subtitle}</p>'
        f'</div>'
        f'<div class="sim-pill">● PHYSICS ONLINE</div>'
        f'</div>'
    )


def section(text):
    st.html(
        f'<div class="sim-section">'
        f'{text}'
        f'</div>'
    )


# ============================================================
# PROCEDURAL 3D POWER PLANT
# ============================================================

# The browser loads Three.js. The scene contains actual
# selectable 3D geometry, not a background screenshot.
#
# The complete HTML component is embedded in this app.py.
# It is written to a temporary directory at runtime.
#
# This keeps deployment compatible with your existing
# Streamlit repository and thermodynamic backend.

THREE_HTML = r'''<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8"/>
<meta name="viewport"
      content="width=device-width,initial-scale=1"/>

<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    overflow: hidden;
    font-family: system-ui;
    background: #081522;
    color: #d6f5ff;
}

#stage {
    position: absolute;
    inset: 0;
    background:
        radial-gradient(
            ellipse at center,
            #14364d 0%,
            #081522 75%
        );
}

canvas {
    display: block;
    width: 100%;
    height: 100%;
}

#hud {
    position: absolute;
    top: 14px;
    left: 16px;
    pointer-events: none;
    z-index: 2;
}

#hud .tag {
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2px;
    color: #65e7d3;
}

#hud h2 {
    font-size: 18px;
    margin: 4px 0;
}

#hud p {
    font-size: 11px;
    color: #9dbacc;
    margin: 0;
    max-width: 330px;
}

#info {
    position: absolute;
    right: 14px;
    top: 12px;
    border: 1px solid #3d677b;
    background: #0a1d2add;
    border-radius: 9px;
    padding: 10px 13px;
    z-index: 2;
    min-width: 145px;
    pointer-events: none;
}

#info .name {
    font-size: 10px;
    color: #75e8d2;
    letter-spacing: 2px;
    font-weight: 800;
}

#info .val {
    font-size: 21px;
    font-weight: 800;
    margin: 3px 0;
}

#info .sub {
    font-size: 11px;
    color: #9cbdcb;
}

#bottom {
    position: absolute;
    bottom: 12px;
    left: 50%;
    transform: translateX(-50%);
    border-radius: 25px;
    border: 1px solid #2f7185;
    background: #081a29dd;
    padding: 9px 17px;
    color: #c2e5ee;
    font-size: 11px;
    white-space: nowrap;
    pointer-events: none;
}

#labels {
    position: absolute;
    bottom: 53px;
    left: 12px;
    display: flex;
    gap: 7px;
    pointer-events: none;
    flex-wrap: wrap;
    max-width: 72%;
}

.chip {
    font-size: 10px;
    border: 1px solid #32556a;
    background: #091b2adf;
    border-radius: 7px;
    padding: 7px 9px;
    color: #d2eaf5;
}

#err {
    position: absolute;
    inset: 0;
    background: #091927;
    color: #f5ca94;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 22px;
    text-align: center;
}

</style>

<script type="importmap">
{
    "imports": {
        "three":
        "https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.module.js",

        "three/addons/":
        "https://cdn.jsdelivr.net/npm/three@0.160.1/examples/jsm/"
    }
}
</script>

</head>

<body>

<div id="stage"></div>

<div id="hud">

    <div class="tag">
        RANKINELAB / VIRTUAL PLANT
    </div>

    <h2 id="scene-title">
        STEAM POWER SIMULATOR
    </h2>

    <p>
        Drag to orbit · Scroll to zoom · Click equipment
    </p>

</div>

<div id="info">

    <div class="name" id="focusname">
        SELECT A COMPONENT
    </div>

    <div class="val" id="focusvalue">
        LIVE IF97
    </div>

    <div class="sub" id="focussub">
        Inspect the plant
    </div>

</div>

<div id="labels"></div>

<div id="bottom">
    ◉ DRAG TO ROTATE
    &nbsp; · &nbsp;
    SCROLL TO ZOOM
    &nbsp; · &nbsp;
    CLICK COMPONENTS
</div>

<div id="err"></div>

<script type="module">

import * as THREE from 'three';

import {
    OrbitControls
} from 'three/addons/controls/OrbitControls.js';


// ========================================================
// RENDERER AND CAMERA
// ========================================================

const host = document.getElementById('stage');

const scene = new THREE.Scene();

scene.background = new THREE.Color(0x081522);

scene.fog = new THREE.FogExp2(
    0x081522,
    .029
);

const camera = new THREE.PerspectiveCamera(
    43,
    1,
    .1,
    130
);

camera.position.set(
    13,
    10,
    14
);

const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance'
});

renderer.setPixelRatio(
    Math.min(devicePixelRatio, 2)
);

renderer.outputColorSpace = THREE.SRGBColorSpace;

renderer.toneMapping = THREE.ACESFilmicToneMapping;

renderer.toneMappingExposure = 1.5;

host.appendChild(renderer.domElement);


// ========================================================
// ORBIT CAMERA CONTROLS
// ========================================================

const orbit = new OrbitControls(
    camera,
    renderer.domElement
);

orbit.enableDamping = true;

orbit.dampingFactor = .075;

orbit.target.set(
    0,
    1.3,
    0
);

orbit.minDistance = 7;
orbit.maxDistance = 32;

orbit.maxPolarAngle = Math.PI * .49;


// ========================================================
// LIGHTING
// ========================================================

scene.add(
    new THREE.HemisphereLight(
        0x86cbff,
        0x1a2735,
        2.3
    )
);

const key = new THREE.DirectionalLight(
    0xbde7ff,
    3.0
);

key.position.set(
    -7,
    15,
    10
);

scene.add(key);

const warm = new THREE.PointLight(
    0xff733b,
    95,
    16
);

warm.position.set(
    -3.8,
    4,
    0
);

scene.add(warm);

const cool = new THREE.PointLight(
    0x23e0ef,
    60,
    14
);

cool.position.set(
    3,
    3,
    4
);

scene.add(cool);


// ========================================================
// INDUSTRIAL MATERIALS
// ========================================================

const M = {

    metal: new THREE.MeshStandardMaterial({
        color: 0x477085,
        metalness: .81,
        roughness: .28
    }),

    dark: new THREE.MeshStandardMaterial({
        color: 0x1b3547,
        metalness: .7,
        roughness: .35
    }),

    frame: new THREE.MeshStandardMaterial({
        color: 0x7995a6,
        metalness: .8,
        roughness: .27
    }),

    hot: new THREE.MeshStandardMaterial({
        color: 0xff642d,
        emissive: 0xd73c13,
        emissiveIntensity: 1.6,
        metalness: .45,
        roughness: .25
    }),

    cold: new THREE.MeshStandardMaterial({
        color: 0x27b9fa,
        emissive: 0x0764b8,
        emissiveIntensity: 1.3,
        metalness: .4,
        roughness: .28
    }),

    glass: new THREE.MeshPhysicalMaterial({
        color: 0x79dff2,
        metalness: .2,
        roughness: .14,
        transparent: true,
        opacity: .36,
        depthWrite: false
    }),

    gold: new THREE.MeshStandardMaterial({
        color: 0xe5ad55,
        metalness: .7,
        roughness: .32
    }),

    floor: new THREE.MeshStandardMaterial({
        color: 0x101e30,
        metalness: .5,
        roughness: .45
    })
};


// ========================================================
// 3D GEOMETRY HELPERS
// ========================================================

const root = new THREE.Group();

scene.add(root);

function mesh(
    parent,
    geometry,
    material,
    x = 0,
    y = 0,
    z = 0
) {

    const object = new THREE.Mesh(
        geometry,
        material
    );

    object.position.set(x, y, z);

    parent.add(object);

    return object;
}

function box(
    group,
    x,
    y,
    z,
    width,
    height,
    depth,
    material = M.metal
) {

    return mesh(
        group,
        new THREE.BoxGeometry(
            width,
            height,
            depth
        ),
        material,
        x,
        y,
        z
    );
}

function cyl(
    group,
    x,
    y,
    z,
    radius,
    length,
    material = M.metal,
    axis = 'y',
    segments = 32
) {

    const object = mesh(
        group,
        new THREE.CylinderGeometry(
            radius,
            radius,
            length,
            segments
        ),
        material,
        x,
        y,
        z
    );

    if (axis === 'x') {
        object.rotation.z = Math.PI / 2;
    }

    if (axis === 'z') {
        object.rotation.x = Math.PI / 2;
    }

    return object;
}

function tube(
    group,
    points,
    radius,
    material
) {

    const curve = new THREE.CatmullRomCurve3(
        points.map(
            point => new THREE.Vector3(...point)
        ),
        false,
        'centripetal'
    );

    const object = mesh(
        group,
        new THREE.TubeGeometry(
            curve,
            90,
            radius,
            10,
            false
        ),
        material
    );

    return {
        curve,
        mesh: object
    };
}

function ring(
    group,
    radius,
    thickness,
    material,
    y
) {

    const object = mesh(
        group,
        new THREE.TorusGeometry(
            radius,
            thickness,
            12,
            120
        ),
        material,
        0,
        y,
        0
    );

    object.rotation.x = Math.PI / 2;

    return object;
}


// ========================================================
// PRESENTATION PLATFORM
// ========================================================

cyl(
    root,
    0,
    -.13,
    0,
    6.85,
    .22,
    M.dark,
    'y',
    96
);

ring(
    root,
    6.83,
    .045,
    M.cold,
    0
);

ring(
    root,
    6.44,
    .018,
    M.gold,
    .02
);

const grid = new THREE.GridHelper(
    13,
    26,
    0x20546b,
    0x173044
);

grid.position.y = .018;

root.add(grid);


// ========================================================
// COMPONENT MANAGEMENT
// ========================================================

const groups = {};

const clickables = [];

const spinning = [];

function group(name, x, z) {

    const object = new THREE.Group();

    object.position.set(
        x,
        0,
        z
    );

    object.userData.part = name;

    root.add(object);

    groups[name] = object;

    return object;
}

function tag(groupObject) {

    groupObject.traverse(object => {

        if (object.isMesh) {

            object.userData.part =
                groupObject.userData.part;

            clickables.push(object);
        }

    });
}


// ========================================================
// BOILER — FIRED PRESSURE VESSEL
// ========================================================

{

    const g = group(
        'Boiler',
        -3,
        -1.5
    );

    box(
        g,
        0, .3, 0,
        3.0, .6, 2.6,
        M.dark
    );

    cyl(
        g,
        0, 2, 0,
        1.07, 3.2,
        M.metal,
        'y',
        36
    );

    cyl(
        g,
        0, 2, 0,
        1.15, .13,
        M.frame
    );

    cyl(
        g,
        0, 3.55, 0,
        1.15, .18,
        M.frame
    );

    // Glowing heating tubes.

    for (let i = 0; i < 7; i++) {

        const position = -.9 + i * .30;

        cyl(
            g,
            position,
            1.72,
            1.052,
            .10,
            2.23,
            M.hot,
            'y',
            12
        );
    }

    // Steam stack.

    cyl(
        g,
        1.07, 3.86, -.45,
        .33, 2.2,
        M.dark,
        'y'
    );

    cyl(
        g,
        1.07, 4.9, -.45,
        .4, .14,
        M.frame
    );

    // Boiler platforms.

    for (const height of [1, 3]) {

        box(
            g,
            0, height, 0,
            3.2, .10, 2.8,
            M.gold
        );
    }

    // Railings.

    for (let i = -1; i <= 1; i++) {

        box(
            g,
            i * 1.35,
            2.5,
            1.3,
            .07,
            1.0,
            .07,
            M.frame
        );
    }

    const fireLight = new THREE.PointLight(
        0xff4e1a,
        22,
        6
    );

    fireLight.position.set(
        0,
        1.2,
        1.2
    );

    g.add(fireLight);

    tag(g);
}


// ========================================================
// TURBINE AND GENERATOR
// ========================================================

{

    const g = group(
        'Turbine',
        2.5,
        -1.5
    );

    box(
        g,
        0, .4, 0,
        3, .7, 2.4,
        M.dark
    );

    // Turbine casing.

    cyl(
        g,
        -.25, 2, 0,
        .8, 2.8,
        M.metal,
        'x'
    );

    cyl(
        g,
        -.25, 2, 0,
        .88, .09,
        M.frame,
        'x'
    );

    cyl(
        g,
        1.24, 2, 0,
        .87, .09,
        M.frame,
        'x'
    );

    // Animated rotor.

    const rotor = new THREE.Group();

    rotor.position.set(
        -.3,
        2,
        0
    );

    g.add(rotor);

    for (let i = 0; i < 9; i++) {

        const blade = box(
            rotor,
            0, 0, 0,
            1.5, .13, .14,
            M.cold
        );

        blade.rotation.x =
            i * Math.PI / 9;
    }

    spinning.push({
        obj: rotor,
        speed: 3.5
    });

    // Shaft and generator.

    cyl(
        g,
        1.63, 2, 0,
        .35, 1.1,
        M.gold,
        'x'
    );

    box(
        g,
        2.3, 2, 0,
        1.25, 1.15, 1.3,
        M.dark
    );

    tag(g);
}


// ========================================================
// WATER PUMP
// ========================================================

{

    const g = group(
        'Pump',
        -3,
        2.5
    );

    box(
        g,
        0, .32, 0,
        2.1, .5, 1.6,
        M.dark
    );

    // Pump casing.

    cyl(
        g,
        -.3, 1.12, 0,
        .67, .83,
        M.metal,
        'x'
    );

    cyl(
        g,
        .1, 1.12, 0,
        .72, .14,
        M.frame,
        'x'
    );

    // Rotating pump impeller.

    const impeller = new THREE.Group();

    impeller.position.set(
        .23,
        1.12,
        0
    );

    g.add(impeller);

    for (let i = 0; i < 6; i++) {

        const blade = box(
            impeller,
            0, 0, 0,
            .12, .9, .18,
            M.cold
        );

        blade.rotation.x =
            i * Math.PI / 6;
    }

    spinning.push({
        obj: impeller,
        speed: 5
    });

    // Pump motor.

    cyl(
        g,
        .96, 1.12, 0,
        .54, 1.3,
        M.dark,
        'x'
    );

    tag(g);
}


// ========================================================
// CONDENSER — SHELL AND TUBE HEAT EXCHANGER
// ========================================================

{

    const g = group(
        'Condenser',
        2.5,
        2.5
    );

    box(
        g,
        0, .32, 0,
        2.9, .5, 2.2,
        M.dark
    );

    cyl(
        g,
        0, 1.62, 0,
        .77, 3,
        M.metal,
        'x'
    );

    // Cooling tube bank.

    for (let i = 0; i < 6; i++) {

        cyl(
            g,
            -1.2 + i * .48,
            1.62,
            .66,
            .07,
            1.25,
            M.cold,
            'x'
        );
    }

    // End caps.

    for (const x of [-1, 1]) {

        cyl(
            g,
            x,
            1.62,
            0,
            .83,
            .12,
            M.frame,
            'x'
        );
    }

    // Supports.

    for (const x of [-.8, .8]) {

        box(
            g,
            x, .77, 0,
            .25, .42, 1.2,
            M.frame
        );
    }

    tag(g);
}


// ========================================================
// ANIMATED HOT AND COLD FLUID PIPING
// ========================================================

const pipelines = [];

function pipe(
    name,
    coordinates,
    radius,
    material,
    count = 16
) {

    const result = tube(
        root,
        coordinates,
        radius,
        material
    );

    const dots = [];

    for (let i = 0; i < count; i++) {

        const dot = mesh(
            root,
            new THREE.SphereGeometry(
                radius * .43,
                8,
                8
            ),
            material
        );

        dots.push(dot);
    }

    pipelines.push({
        curve: result.curve,
        mesh: result.mesh,
        dots,
        name
    });
}

// Pump → Boiler (pressurized water)

pipe(
    'water',
    [
        [-3, 1.3, 2.5],
        [-4.8, 1.3, 2.5],
        [-4.8, 1.5, -1.5],
        [-3, 1.5, -1.5]
    ],
    .16,
    M.cold
);

// Boiler → Turbine (high-temperature steam)

pipe(
    'steam',
    [
        [-2, 3.3, -1.5],
        [-1, 4.3, -1.5],
        [.7, 4.3, -1.5],
        [2, 3.0, -1.5]
    ],
    .21,
    M.hot
);

// Turbine → Condenser (exhaust steam)

pipe(
    'steam',
    [
        [2.5, 1.6, -1.5],
        [4.6, 1.6, -1.5],
        [4.6, 1.45, 2.5],
        [3.8, 1.45, 2.5]
    ],
    .17,
    M.hot
);

// Condenser → Pump (liquid return)

pipe(
    'water',
    [
        [1, 1.4, 2.5],
        [-.5, .95, 2.5],
        [-2.1, .95, 2.5]
    ],
    .16,
    M.cold
);


// ========================================================
// SMOKE / STEAM PLUME EFFECT
// ========================================================

const plume = [];

for (let i = 0; i < 12; i++) {

    const particle = mesh(
        root,
        new THREE.SphereGeometry(
            .12 + i * .025,
            10,
            8
        ),
        new THREE.MeshBasicMaterial({
            color: 0xd2e7ed,
            transparent: true,
            opacity: .13,
            depthWrite: false
        })
    );

    plume.push(particle);
}


// ========================================================
// USER INTERACTIONS
// ========================================================

const raycaster = new THREE.Raycaster();

const pointer = new THREE.Vector2();

let selection = 'Boiler';

let data = {};

let installed = [
    'Pump',
    'Boiler',
    'Turbine',
    'Condenser'
];

let mode = 'explore';

function send(action, part) {

    window.parent.postMessage(
        {
            isStreamlitMessage: true,
            type: 'streamlit:setComponentValue',

            value: {
                action,
                part,
                event_id:
                    Date.now() + Math.random()
            },

            dataType: 'json'
        },
        '*'
    );
}


// ========================================================
// SELECT A COMPONENT
// ========================================================

function focus(name, notify = false) {

    if (!groups[name]) {
        return;
    }

    selection = name;

    document.getElementById(
        'focusname'
    ).textContent = name.toUpperCase();

    const values = {

        Boiler: [
            data.heat_in,
            'MW HEAT INPUT'
        ],

        Turbine: [
            data.turbine_power,
            'MW SHAFT OUTPUT'
        ],

        Pump: [
            data.pump_power,
            'MW SHAFT INPUT'
        ],

        Condenser: [
            data.heat_out,
            'MW HEAT REJECTED'
        ]
    };

    const value = values[name];

    const number = (
        typeof value[0] === 'number'
            ? value[0].toFixed(2)
            : '–'
    );

    document.getElementById(
        'focusvalue'
    ).textContent = number + ' MW';

    document.getElementById(
        'focussub'
    ).textContent = value[1];

    if (notify) {

        send(
            mode === 'build'
                ? 'inspect'
                : 'select',

            name
        );
    }
}


// ========================================================
// RECEIVE LIVE DATA FROM STREAMLIT
// ========================================================

function renderData(args) {

    data = args || {};

    mode = args.mode || 'explore';

    installed = args.installed || [
        'Pump',
        'Boiler',
        'Turbine',
        'Condenser'
    ];

    // Equipment is hidden until installed in Build mode.

    for (const [name, group] of Object.entries(groups)) {

        group.visible = (
            mode !== 'build'
            || installed.includes(name)
        );
    }

    // Piping becomes visible after commissioning.

    for (const pipeline of pipelines) {

        const visible = (
            mode !== 'build'
            || installed.length === 4
        );

        pipeline.mesh.visible = visible;

        pipeline.dots.forEach(
            dot => {
                dot.visible = visible;
            }
        );
    }

    document.getElementById(
        'scene-title'
    ).textContent = (
        mode === 'build'
            ? 'ASSEMBLE YOUR POWER PLANT'
            : 'INTERACTIVE RANKINE CYCLE'
    );

    const labels = [
        [
            'NET POWER',
            data.net_power,
            'MW'
        ],
        [
            'THERMAL EFFICIENCY',
            data.efficiency,
            '%'
        ],
        [
            'FLOW',
            data.flow,
            'kg/s'
        ]
    ];

    document.getElementById(
        'labels'
    ).innerHTML = labels.map(
        value => {

            const number = (
                typeof value[1] === 'number'
                    ? value[1].toFixed(2)
                    : '--'
            );

            return (
                '<div class="chip">'
                + value[0]
                + ' <b>'
                + number
                + '</b> '
                + value[2]
                + '</div>'
            );
        }
    ).join('');

    focus(
        args.selected || selection
    );
}


// ========================================================
// MOUSE CLICK EQUIPMENT SELECTION
// ========================================================

renderer.domElement.addEventListener(
    'pointerdown',
    event => {

        window.__pointerStart = {
            x: event.clientX,
            y: event.clientY
        };
    }
);

renderer.domElement.addEventListener(
    'pointerup',
    event => {

        const start = window.__pointerStart;

        if (!start) {
            return;
        }

        const movement = Math.hypot(
            start.x - event.clientX,
            start.y - event.clientY
        );

        // Ignore camera drag gestures.

        if (movement > 7) {
            return;
        }

        const bounds = (
            renderer.domElement.getBoundingClientRect()
        );

        pointer.x = (
            (event.clientX - bounds.left)
            / bounds.width
        ) * 2 - 1;

        pointer.y = -(
            (event.clientY - bounds.top)
            / bounds.height
        ) * 2 + 1;

        raycaster.setFromCamera(
            pointer,
            camera
        );

        const visibleMeshes = clickables.filter(
            object => (
                object.visible
                && object.parent?.visible
            )
        );

        const hits = raycaster.intersectObjects(
            visibleMeshes,
            false
        );

        if (hits.length) {

            const part = (
                hits[0].object.userData.part
            );

            focus(
                part,
                true
            );
        }
    }
);


// ========================================================
// STREAMLIT COMPONENT COMMUNICATION
// ========================================================

window.addEventListener(
    'message',
    event => {

        if (
            event.data?.type
            !== 'streamlit:render'
        ) {
            return;
        }

        renderData(
            event.data.args
        );

        window.parent.postMessage(
            {
                isStreamlitMessage: true,
                type: 'streamlit:setFrameHeight',
                height: 610
            },
            '*'
        );
    }
);


// ========================================================
// RESPONSIVE CAMERA RESIZING
// ========================================================

function resize() {

    const width = (
        host.clientWidth || 900
    );

    const height = (
        host.clientHeight || 610
    );

    renderer.setSize(
        width,
        height,
        false
    );

    camera.aspect = (
        width / height
    );

    camera.updateProjectionMatrix();
}

new ResizeObserver(
    resize
).observe(host);

resize();


// ========================================================
// ANIMATION LOOP
// ========================================================

const clock = new THREE.Clock();

function animate() {

    requestAnimationFrame(
        animate
    );

    const time = (
        clock.getElapsedTime()
    );

    orbit.update();

    // Rotating machinery.

    for (const machine of spinning) {

        machine.obj.rotation.x = (
            time * machine.speed
        );
    }

    // Flow particles follow the defined pipe centerlines.

    for (const pipeline of pipelines) {

        pipeline.dots.forEach(
            (dot, index) => {

                const progress = (
                    (
                        time
                        * (data.flow || 35)
                        / 700
                    )
                    + index
                    / pipeline.dots.length
                ) % 1;

                dot.position.copy(
                    pipeline.curve.getPointAt(
                        progress
                    )
                );

                const scale = (
                    .7
                    + Math.sin(
                        progress * Math.PI
                    ) * .25
                );

                dot.scale.setScalar(scale);
            }
        );
    }

    // Procedural steam plume.

    for (let i = 0; i < plume.length; i++) {

        const particle = plume[i];

        const phase = (
            time * .25
            + i / plume.length
        ) % 1;

        particle.position.set(
            -1.92 + Math.sin(i * 4) * .15,
            5 + phase * 2.8,
            -1.95 + Math.cos(i * 5) * .10
        );

        particle.material.opacity = (
            .12 * (1 - phase)
        );

        particle.scale.setScalar(
            .6 + phase * 2
        );
    }

    renderer.render(
        scene,
        camera
    );
}


// ========================================================
// COMPONENT INITIALIZATION
// ========================================================

window.addEventListener(
    'error',
    event => {

        const error = document.getElementById('err');

        error.style.display = 'flex';

        error.textContent = (
            '3D rendering error: '
            + event.message
        );
    }
);

window.parent.postMessage(
    {
        isStreamlitMessage: true,
        type: 'streamlit:componentReady',
        apiVersion: 1
    },
    '*'
);

window.parent.postMessage(
    {
        isStreamlitMessage: true,
        type: 'streamlit:setFrameHeight',
        height: 610
    },
    '*'
);

animate();

</script>

</body>
</html>'''


# ============================================================
# REGISTER THE 3D COMPONENT
# ============================================================

component_dir = (
    Path(tempfile.gettempdir())
    / "rankinelab_immersive_3d_v4"
)

component_dir.mkdir(
    exist_ok=True,
    parents=True,
)

component_html = (
    component_dir / "index.html"
)

if (
    not component_html.exists()
    or component_html.read_text(
        encoding="utf-8"
    ) != THREE_HTML
):

    component_html.write_text(
        THREE_HTML,
        encoding="utf-8",
    )

plant_3d = components.declare_component(
    "rankinelab_immersive_3d_v4",
    path=str(component_dir),
)


# ============================================================
# SHARED 3D PLANT WIDGET
# ============================================================

def scene_widget(mode="explore"):
    """Render the interactive plant and handle selections."""

    result = solve(
        st.session_state.settings
    )

    payload = {
        "mode": mode,

        "selected": (
            st.session_state.selected
        ),

        "installed": (
            st.session_state.board
            if mode == "build"
            else PARTS
        ),

        "net_power": (
            result.net_power_mw
        ),

        "efficiency": (
            100 * result.efficiency
        ),

        "flow": (
            st.session_state.settings.flow_kg_s
        ),

        "heat_in": (
            result.heat_in_mw
        ),

        "turbine_power": (
            result.turbine_power_mw
        ),

        "pump_power": (
            result.pump_power_mw
        ),

        "heat_out": (
            result.heat_out_mw
        ),
    }

    event = plant_3d(
        key="immersive_3d",
        default=None,
        **payload,
    )

    if (
        isinstance(event, dict)
        and event.get("event_id")
        != st.session_state.last_scene_event
    ):

        st.session_state.last_scene_event = (
            event.get("event_id")
        )

        name = event.get("part")

        if name in PARTS:

            st.session_state.selected = name

            st.rerun()


# ============================================================
# SATURATION DOME — CRITICAL POINT CORRECTED
# ============================================================

@st.cache_data(show_spinner=False)
def dome_points():

    points = list(
        saturation_dome(125)
    )

    temperatures = (
        371.,
        372.,
        373.,
        373.5,
        373.8,
        373.9,
        373.94,
    )

    for temperature in temperatures:

        try:

            liquid = (
                prop(
                    "S",
                    "T",
                    temperature + 273.15,
                    "Q",
                    0,
                ) / 1000
            )

            vapor = (
                prop(
                    "S",
                    "T",
                    temperature + 273.15,
                    "Q",
                    1,
                ) / 1000
            )

            points.append(
                (
                    liquid,
                    vapor,
                    temperature,
                )
            )

        except (ValueError, RuntimeError):
            pass

    points.append(
        (
            4.412,
            4.412,
            373.946,
        )
    )

    return sorted(
        points,
        key=lambda item: item[2]
    )


# ============================================================
# THERMODYNAMIC PROCESS PATHS
# ============================================================

@st.cache_data(
    show_spinner=False,
    max_entries=100,
)
def ts_processes(settings):

    result = solve(settings)

    output = {}

    for i, name in enumerate(PARTS):

        state_a = result.states[i]
        state_b = result.states[(i + 1) % 4]

        path = []

        for j in range(41):

            t = j / 40

            if j in (0, 40):

                state = (
                    state_a
                    if j == 0
                    else state_b
                )

                path.append(
                    (
                        state.entropy_kj_kgk,
                        state.temperature_c,
                    )
                )

                continue

            try:

                if name in ("Boiler", "Condenser"):

                    pressure = (
                        state_a.pressure_kpa
                        * 1000
                    )

                    enthalpy = (
                        state_a.enthalpy_kj_kg
                        + t * (
                            state_b.enthalpy_kj_kg
                            - state_a.enthalpy_kj_kg
                        )
                    ) * 1000

                    entropy = (
                        prop(
                            "S",
                            "P",
                            pressure,
                            "H",
                            enthalpy,
                        ) / 1000
                    )

                    temperature = (
                        prop(
                            "T",
                            "P",
                            pressure,
                            "H",
                            enthalpy,
                        ) - 273.15
                    )

                else:

                    pressure = (
                        1000
                        * math.exp(
                            (1 - t)
                            * math.log(
                                state_a.pressure_kpa
                            )
                            + t
                            * math.log(
                                state_b.pressure_kpa
                            )
                        )
                    )

                    entropy = (
                        state_a.entropy_kj_kgk
                        + t * (
                            state_b.entropy_kj_kgk
                            - state_a.entropy_kj_kgk
                        )
                    )

                    temperature = (
                        prop(
                            "T",
                            "P",
                            pressure,
                            "S",
                            entropy * 1000,
                        ) - 273.15
                    )

                if (
                    math.isfinite(entropy)
                    and math.isfinite(temperature)
                ):

                    path.append(
                        (
                            entropy,
                            temperature,
                        )
                    )

            except (ValueError, RuntimeError):
                pass

        output[name] = path

    return output


# ============================================================
# CHART STYLING
# ============================================================

def chart_style(fig, height=370):

    fig.update_layout(
        height=height,
        paper_bgcolor="#102033",
        plot_bgcolor="#102033",
        font=dict(
            color="#c8dfe8"
        ),
        margin=dict(
            l=42,
            r=20,
            t=45,
            b=50,
        ),
        hovermode="closest",
    )

    fig.update_xaxes(
        gridcolor="#294459",
        zeroline=False,
    )

    fig.update_yaxes(
        gridcolor="#294459",
        zeroline=False,
    )

    return fig


# ============================================================
# T-S DIAGRAM
# ============================================================

def ts_chart(settings):

    result = solve(settings)

    fig = go.Figure()

    saturation = dome_points()

    for index, label in (
        (0, "Saturated liquid"),
        (1, "Saturated vapor"),
    ):

        fig.add_scatter(
            x=[
                p[index]
                for p in saturation
            ],
            y=[
                p[2]
                for p in saturation
            ],
            mode="lines",
            name=label,
            line=dict(
                color="#8cabb9",
                width=2,
            ),
        )

    for name, points in ts_processes(
        settings
    ).items():

        fig.add_scatter(
            x=[
                p[0]
                for p in points
            ],
            y=[
                p[1]
                for p in points
            ],
            mode="lines",
            name=name,
            line=dict(
                color=COLORS[name],
                width=3,
            ),
            connectgaps=False,
        )

    fig.add_scatter(
        x=[
            state.entropy_kj_kgk
            for state in result.states
        ],
        y=[
            state.temperature_c
            for state in result.states
        ],
        mode="markers+text",
        text=[
            "1",
            "2",
            "3",
            "4",
        ],
        textposition="top right",
        name="States",
        marker=dict(
            size=10,
            color="#fff",
            line=dict(
                color="#54e6cf",
                width=3,
            ),
        ),
    )

    fig.update_xaxes(
        title="Entropy (kJ/kg·K)"
    )

    fig.update_yaxes(
        title="Temperature (°C)"
    )

    return chart_style(
        fig,
        430,
    )


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:

    st.markdown(
        "## ⚡ RANKINELAB"
    )

    st.caption(
        "VIRTUAL STEAM POWER LAB · AME 310"
    )

    st.divider()

    if st.session_state.pending_page is not None:

        st.session_state.page = (
            st.session_state.pending_page
        )

        st.session_state.pending_page = None

    page = st.radio(
        "SIMULATOR MODULES",
        PAGES,
        key="page",
    )

    st.divider()

    current_result = solve(
        st.session_state.settings
    )

    st.metric(
        "Net output",
        f"{current_result.net_power_mw:.2f} MW",
    )

    st.metric(
        "Efficiency",
        f"{current_result.efficiency*100:.2f}%",
    )

    st.progress(
        len(st.session_state.completed) / 10,
        text=(
            "Mission Academy · "
            f"{len(st.session_state.completed)}/10"
        ),
    )

    st.caption(
        "IAPWS–IF97 · steady-flow model"
    )


# ============================================================
# SOLVE CURRENT OPERATING POINT
# ============================================================

settings = (
    st.session_state.settings
)

try:

    result = solve(settings)

except (ValueError, RuntimeError) as exc:

    st.error(
        "Thermodynamic solver error: "
        + str(exc)
    )

    st.stop()


# ============================================================
# PAGE 1 — EXPLORE
# ============================================================

if page == "Explore":

    header(
        "MODULE 01 / IMMERSIVE POWER PLANT",
        "Welcome to RankineLab.",
        "Rotate the virtual plant. Click a machine. "
        "Learn how heat becomes electrical power.",
    )

    scene_widget()

    section(
        "Live power station telemetry"
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "NET POWER",
        f"{result.net_power_mw:.3f} MW",
    )

    b.metric(
        "THERMAL EFFICIENCY",
        f"{result.efficiency * 100:.3f}%",
    )

    c.metric(
        "STEAM FLOW",
        f"{settings.flow_kg_s:.1f} kg/s",
    )

    quality = (
        result.states[3].quality
    )

    d.metric(
        "TURBINE EXHAUST",
        (
            f"{quality:.4f}"
            if quality is not None
            else "Superheated"
        ),
    )

    section(
        "Click a 3D component to inspect"
    )

    selected = (
        st.session_state.selected
    )

    path, equation, note = (
        LESSONS[selected]
    )

    a, b = st.columns(
        [2, 1]
    )

    with a:

        st.html(
            f'<div class="sim-panel">'
            f'<div class="sim-eyebrow">'
            f'EQUIPMENT INSPECTION / '
            f'{selected.upper()} / STATES {path}'
            f'</div>'
            f'<h2>{selected}</h2>'
            f'<p class="sim-help">'
            f'{note}'
            f'</p>'
            f'</div>'
        )

        st.latex(equation)

    with b:

        st.selectbox(
            "Selected equipment",
            PARTS,
            key="selected",
        )

        st.caption(
            "Click the 3D equipment to change "
            "this selection."
        )

    section(
        "Explore the thermodynamic cycle"
    )

    st.plotly_chart(
        ts_chart(settings),
        use_container_width=True,
    )


# ============================================================
# PAGE 2 — BUILD
# ============================================================

elif page == "Build":

    header(
        "MODULE 02 / ASSEMBLY HANGAR",
        "Build a working power plant.",
        "Install all four pieces of machinery. "
        "The model assembles as you work.",
    )

    scene_widget("build")

    st.progress(
        len(st.session_state.board) / 4,
        text=(
            "EQUIPMENT INSTALLED · "
            f"{len(st.session_state.board)} / 4"
        ),
    )

    section(
        "Equipment installation"
    )

    columns = st.columns(4)

    for column, name in zip(
        columns,
        PARTS,
    ):

        installed = (
            name in st.session_state.board
        )

        label = (
            "✓ INSTALLED: "
            if installed
            else "+ INSTALL: "
        ) + name

        if column.button(
            label,
            disabled=installed,
            key="install_" + name,
            use_container_width=True,
        ):

            st.session_state.board.append(name)

            st.session_state.selected = name

            st.rerun()

    a, b = st.columns(
        [3, 1]
    )

    if a.button(
        "COMMISSION THE STEAM PLANT",
        type="primary",
        use_container_width=True,
    ):

        if set(
            st.session_state.board
        ) == set(PARTS):

            st.success(
                "Plant commissioned. All four devices "
                "are connected in a closed cycle."
            )

            if st.session_state.stage == 4:

                finish(
                    4,
                    "All four steam-cycle devices "
                    "installed and commissioned.",
                )

        else:

            st.warning(
                "Install all four components "
                "before commissioning."
            )

    if b.button(
        "↺ Remove all",
        use_container_width=True,
    ):

        st.session_state.board = []

        st.rerun()

    st.caption(
        "Cycle order: Pump → Boiler → Turbine "
        "→ Condenser → Pump. The 3D layout is "
        "schematic, not fabrication geometry."
    )


# ============================================================
# PAGE 3 — OPERATE
# ============================================================

elif page == "Operate":

    header(
        "MODULE 03 / OPERATIONS CONSOLE",
        "Run the power station.",
        "Every control is connected to the same "
        "tested IAPWS–IF97 solver.",
    )

    left, right = st.columns(
        [1.75, 1],
        gap="large",
    )

    with left:

        scene_widget()

        section(
            "Temperature–entropy path"
        )

        st.plotly_chart(
            ts_chart(settings),
            use_container_width=True,
        )

    with right:

        controls()

        result = solve(
            st.session_state.settings
        )

        a, b = st.columns(2)

        a.metric(
            "NET MW",
            f"{result.net_power_mw:.2f}",
        )

        b.metric(
            "EFFICIENCY",
            f"{100*result.efficiency:.2f}%",
        )

        for warning in result.warnings:

            st.warning(warning)

    section(
        "Four measured states"
    )

    state_table = pd.DataFrame(
        state_rows(result)
    ).rename(
        columns={
            "P (kPa)": "Pressure (kPa)",
            "T (°C)": "Temperature (°C)",
            "h (kJ/kg)": "Enthalpy (kJ/kg)",
            "s (kJ/kg·K)": "Entropy (kJ/kg·K)",
        }
    )

    st.dataframe(
        state_table.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Export state table · CSV",
        state_table.to_csv(index=False),
        "rankinelab_states.csv",
        "text/csv",
    )


# ============================================================
# PAGE 4 — TEN MISSIONS
# ============================================================

elif page == "Missions":

    number = (
        st.session_state.stage
    )

    header(
        "MODULE 04 / OPERATOR CAMPAIGN",
        "Ten engineering missions.",
        "Operate, diagnose, optimize and commission "
        "your Rankine cycle.",
    )

    st.progress(
        len(st.session_state.completed) / 10,
        text=(
            "ACADEMY · "
            f"{len(st.session_state.completed)}/10 "
            "COMPLETE"
        ),
    )

    for start in (0, 5):

        for column, index in zip(
            st.columns(5),
            range(start, start + 5),
        ):

            stage = index + 1

            if stage in st.session_state.completed:
                status = "done"

            elif stage == number:
                status = "active"

            else:
                status = "locked"

            if status == "done":
                caption = "✓ COMPLETE"

            elif status == "active":
                caption = "● CURRENT"

            else:
                caption = "LOCKED"

            column.html(
                f'<div class="sim-mission {status}">'
                f'<small>STAGE {stage:02d}</small>'
                f'<strong>{MISSIONS[index]}</strong>'
                f'<span>{caption}</span>'
                f'</div>'
            )

    section(
        f"Active scenario / "
        f"{number:02d} "
        f"{MISSIONS[number-1]}"
    )

    # --------------------------------------------------------
    # COMPLETED MISSION SCREEN
    # --------------------------------------------------------

    if number in st.session_state.completed:

        st.success(
            "MISSION COMPLETE · "
            + st.session_state.message
        )

        if number < 10:

            if st.button(
                f"CONTINUE TO STAGE {number+1:02d} →",
                type="primary",
                use_container_width=True,
            ):

                st.session_state.stage = number + 1

                st.session_state.message = ""

                st.rerun()

        else:

            st.success(
                "ALL TEN MISSIONS COMPLETE — "
                "CHIEF ENGINEER CERTIFIED"
            )

            st.button(
                "↺ REPLAY ALL TEN MISSIONS",
                on_click=replay,
                type="primary",
                use_container_width=True,
            )

    # --------------------------------------------------------
    # ACTIVE MISSION
    # --------------------------------------------------------

    else:

        if number != 4:

            with st.expander(
                "OPERATING CONDITIONS / MISSION CONTROLS",
                expanded=True,
            ):

                controls()

        settings = st.session_state.settings
        result = solve(settings)

        quality = result.states[3].quality

        dry = (
            quality is None
            or quality >= .85
        )

        # ----------------------------------------------------
        # PERFORMANCE MISSIONS
        # ----------------------------------------------------

        if number in (
            1, 2, 3, 7, 8, 9, 10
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
                        "Efficiency ≥ 36%",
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
                        "Flow ≤ 60 kg/s",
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
                        "Acceptable exhaust moisture",
                        dry,
                    ),
                ],

                8: [
                    (
                        "Inlet temperature ≤ 500°C",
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
                        "Flow ≤ 50 kg/s",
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
                        "Acceptable exhaust moisture",
                        dry,
                    ),
                    (
                        "Flow ≤ 50 kg/s",
                        settings.flow_kg_s <= 50,
                    ),
                ],

                10: [
                    (
                        "Net power ≥ 55 MW",
                        result.net_power_mw >= 55,
                    ),
                    (
                        "Efficiency ≥ 36%",
                        result.efficiency >= .36,
                    ),
                    (
                        "Condenser pressure ≤ 10 kPa",
                        settings.condenser_kpa <= 10,
                    ),
                    (
                        "Acceptable exhaust moisture",
                        dry,
                    ),
                    (
                        "Flow ≤ 60 kg/s",
                        settings.flow_kg_s <= 60,
                    ),
                ],
            }

            rules = all_rules[number]

            for label, passed in rules:

                status = (
                    "yes"
                    if passed
                    else "no"
                )

                caption = (
                    "PASS ✓"
                    if passed
                    else "ADJUST"
                )

                st.html(
                    f'<div class="sim-rule">'
                    f'<span>{label}</span>'
                    f'<em class="{status}">'
                    f'{caption}'
                    f'</em>'
                    f'</div>'
                )

            if st.button(
                "CHECK ENGINEERING DESIGN →",
                type="primary",
                use_container_width=True,
            ):

                if all(
                    passed
                    for _, passed in rules
                ):

                    finish(
                        number,
                        "All current engineering targets "
                        "satisfied.",
                    )

                else:

                    st.error(
                        "One or more targets "
                        "are still unmet."
                    )

        # ----------------------------------------------------
        # MISSION 4 — BUILD
        # ----------------------------------------------------

        elif number == 4:

            st.info(
                "Open Build and install all four "
                "components; then commission the plant."
            )

            if st.button(
                "OPEN ASSEMBLY HANGAR →",
                type="primary",
            ):

                st.session_state.pending_page = "Build"

                st.rerun()

        # ----------------------------------------------------
        # MISSION 5 — FAULT DETECTIVE
        # ----------------------------------------------------

        elif number == 5:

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

            damaged, answer = cases[
                st.session_state.fault
            ]

            reference = solve(
                Settings()
            )

            faulty = solve(
                damaged
            )

            fault_table = pd.DataFrame(
                {
                    "Sensor": [
                        "Condenser pressure (kPa)",
                        "Inlet temperature (°C)",
                        "Turbine efficiency (%)",
                        "Net power (MW)",
                    ],

                    "Healthy": [
                        10,
                        480,
                        85,
                        reference.net_power_mw,
                    ],

                    "Faulty": [
                        damaged.condenser_kpa,
                        damaged.inlet_c,
                        damaged.turbine_eff * 100,
                        faulty.net_power_mw,
                    ],
                }
            )

            st.dataframe(
                fault_table.round(3),
                hide_index=True,
                use_container_width=True,
            )

            guess = st.radio(
                "Diagnose the faulty equipment",
                [
                    case[1]
                    for case in cases
                ],
            )

            if st.button(
                "SUBMIT DIAGNOSIS",
                type="primary",
            ):

                if guess == answer:

                    finish(
                        5,
                        "Correct diagnosis using "
                        "instrument measurements.",
                    )

                else:

                    st.error(
                        "Compare the healthy and faulty "
                        "instrument readouts."
                    )

        # ----------------------------------------------------
        # MISSION 6 — OPERATOR SHIFT
        # ----------------------------------------------------

        elif number == 6:

            shifts = [
                (
                    "Morning demand",
                    40,
                    45,
                    None,
                ),
                (
                    "Peak demand",
                    55,
                    60,
                    None,
                ),
                (
                    "Efficiency shift",
                    None,
                    70,
                    .36,
                ),
            ]

            index = (
                st.session_state.shift
            )

            if index >= 3:

                finish(
                    6,
                    "Three operating shifts "
                    "successfully completed.",
                )

            title, power, flow, eta = (
                shifts[index]
            )

            st.progress(
                index / 3,
                text=(
                    f"SHIFT CHECKPOINT {index+1}/3 "
                    f"· {title}"
                ),
            )

            if power is not None:

                passed = (
                    result.net_power_mw >= power
                    and settings.flow_kg_s <= flow
                )

                requirement = (
                    f"Power ≥ {power} MW"
                )

            else:

                passed = (
                    result.efficiency >= eta
                    and settings.flow_kg_s <= flow
                    and dry
                )

                requirement = (
                    "Efficiency ≥ 36% "
                    "and quality ≥ 0.85"
                )

            st.write(
                f"Required: {requirement}, "
                f"flow ≤ {flow} kg/s."
            )

            if st.button(
                "APPROVE CHECKPOINT",
                type="primary",
            ):

                if passed:

                    st.session_state.shift += 1

                    if st.session_state.shift >= 3:

                        finish(
                            6,
                            "All three operating-shift "
                            "constraints satisfied.",
                        )

                    st.rerun()

                else:

                    st.warning(
                        "Operating conditions do not "
                        "meet the current checkpoint."
                    )


# ============================================================
# PAGE 5 — EXPERIMENTS
# ============================================================

elif page == "Experiments":

    header(
        "MODULE 05 / THERMODYNAMIC EXPERIMENTS",
        "Investigate the cycle.",
        "Five parameter sweeps with separate "
        "efficiency, power and quality graphs.",
    )

    with st.expander(
        "Change Current Plant settings",
        expanded=False,
    ):

        controls()

    reference = st.radio(
        "Reference",
        [
            "Baseline",
            "Current Plant",
        ],
        horizontal=True,
    )

    name = st.selectbox(
        "Investigation",
        list(STUDIES),
    )

    field, low, high, unit = (
        STUDIES[name]
    )

    base = (
        Settings()
        if reference == "Baseline"
        else st.session_state.settings
    )

    data = pd.DataFrame(
        sweep(
            base,
            field,
            low,
            high,
            25,
        )
    )

    for column in (
        "input",
        "efficiency_pct",
        "net_power_mw",
        "exit_quality",
    ):

        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        )

    good = (
        data["status"].eq("OK")
    )

    count = int(
        (
            good
            & data["net_power_mw"].notna()
            & data["efficiency_pct"].notna()
        ).sum()
    )

    st.metric(
        "VALID OPERATING POINTS",
        f"{count} / 25",
    )

    if count < 25:

        st.warning(
            "Invalid operating points are omitted "
            "rather than fabricated; inspect the "
            "status column below."
        )

    superheated = int(
        (
            good
            & data["exit_quality"].isna()
        ).sum()
    )

    if superheated:

        st.info(
            "Superheated exhaust has undefined "
            "vapor quality. Those points appear "
            "as gaps, not zero quality."
        )

    def sweep_plot(
        column,
        title,
        color,
        axis,
    ):

        fig = go.Figure()

        fig.add_scatter(
            x=data["input"],
            y=data[column].where(good),
            mode="lines+markers",
            name=title,
            connectgaps=False,
            line=dict(
                color=color,
                width=3,
            ),
            marker=dict(
                size=6,
            ),
        )

        if column == "exit_quality":

            fig.add_hline(
                y=.85,
                line_dash="dash",
                line_color="#e8ad73",
                annotation_text=(
                    "Moisture caution: x = 0.85"
                ),
            )

        fig.update_layout(
            title=title,
            showlegend=False,
        )

        fig.update_xaxes(
            title=f"{name} ({unit})"
        )

        fig.update_yaxes(
            title=axis
        )

        return chart_style(
            fig,
            365,
        )

    a, b = st.columns(2)

    a.plotly_chart(
        sweep_plot(
            "efficiency_pct",
            "Thermal efficiency",
            "#ff9f65",
            "Efficiency (%)",
        ),
        use_container_width=True,
    )

    b.plotly_chart(
        sweep_plot(
            "net_power_mw",
            "Net shaft power",
            "#61c9f7",
            "MW",
        ),
        use_container_width=True,
    )

    st.plotly_chart(
        sweep_plot(
            "exit_quality",
            "Turbine exhaust quality",
            "#6defcf",
            "Vapor quality (0–1)",
        ),
        use_container_width=True,
    )

    clean = data.rename(
        columns={
            "input": f"{name} ({unit})",
            "efficiency_pct": "Thermal Efficiency (%)",
            "net_power_mw": "Net Power (MW)",
            "exit_quality": "Exhaust Quality",
            "heat_in_mw": "Boiler Heat Input (MW)",
            "net_work_kj_kg": (
                "Specific Net Work (kJ/kg)"
            ),
            "energy_residual": (
                "Energy Residual (kJ/kg)"
            ),
            "status": "Calculation Status",
        }
    )

    st.dataframe(
        clean.round(4),
        hide_index=True,
        use_container_width=True,
    )

    st.download_button(
        "Download investigation CSV",
        clean.to_csv(index=False),
        f"{field}_investigation.csv",
        "text/csv",
    )

    buffer = io.BytesIO()

    with ZipFile(
        buffer,
        "w",
        ZIP_DEFLATED,
    ) as archive:

        for study, (
            variable,
            minimum,
            maximum,
            units,
        ) in STUDIES.items():

            archive.writestr(
                variable + "_investigation.csv",
                pd.DataFrame(
                    sweep(
                        base,
                        variable,
                        minimum,
                        maximum,
                        25,
                    )
                ).to_csv(
                    index=False
                ),
            )

    st.download_button(
        "Download all five experiments · ZIP",
        buffer.getvalue(),
        "rankinelab_investigations.zip",
        "application/zip",
    )


# ============================================================
# PAGE 6 — LEARN
# ============================================================

elif page == "Learn":

    header(
        "MODULE 06 / ENGINEERING ACADEMY",
        "Learn by inspecting equipment.",
        "Explore each machine in the actual "
        "three-dimensional plant.",
    )

    scene_widget()

    name = st.selectbox(
        "Inspect a component",
        PARTS,
        key="selected",
    )

    path, formula, description = (
        LESSONS[name]
    )

    st.subheader(
        f"{name} · States {path}"
    )

    st.write(description)

    st.latex(formula)

    index = PARTS.index(name)

    a, b = st.columns(2)

    if a.button(
        "← Previous",
        disabled=index == 0,
    ):

        st.session_state.selected = (
            PARTS[index - 1]
        )

        st.rerun()

    if b.button(
        "Next →",
        disabled=index == 3,
    ):

        st.session_state.selected = (
            PARTS[index + 1]
        )

        st.rerun()

    st.caption(
        "Selecting equipment highlights its "
        "energy-transfer role. Values come "
        "from the live solver."
    )


# ============================================================
# PAGE 7 — COMPARE
# ============================================================

elif page == "Compare":

    header(
        "MODULE 07 / OPERATING STRATEGY",
        "Compare two power plants.",
        "Use preset and saved scenarios to understand "
        "the efficiency–power tradeoff.",
    )

    a, b = st.columns(2)

    if a.button(
        "Save current as A"
    ):

        st.session_state.case_a = settings

        st.rerun()

    if b.button(
        "Save current as B"
    ):

        st.session_state.case_b = settings

        st.rerun()

    options = {
        "Saved A": st.session_state.case_a,
        "Saved B": st.session_state.case_b,
        "Baseline": Settings(),

        "High-performance": Settings(
            12000, 5, 600, 50, .85, .85
        ),

        "Ideal equipment": replace(
            Settings(),
            turbine_eff=1.,
            pump_eff=1.,
        ),

        "Hotter inlet": replace(
            Settings(),
            inlet_c=550,
        ),
    }

    case_a = a.selectbox(
        "Scenario A",
        list(options),
        index=0,
    )

    case_b = b.selectbox(
        "Scenario B",
        list(options),
        index=1,
    )

    settings_a = options[case_a]
    settings_b = options[case_b]

    result_a = solve(settings_a)
    result_b = solve(settings_b)

    comparison_rows = [
        (
            "Net power (MW)",
            result_a.net_power_mw,
            result_b.net_power_mw,
        ),
        (
            "Thermal efficiency (%)",
            result_a.efficiency * 100,
            result_b.efficiency * 100,
        ),
        (
            "Specific net work (kJ/kg)",
            result_a.net_work,
            result_b.net_work,
        ),
        (
            "Boiler heat input (MW)",
            result_a.heat_in_mw,
            result_b.heat_in_mw,
        ),
        (
            "Mass flow (kg/s)",
            settings_a.flow_kg_s,
            settings_b.flow_kg_s,
        ),
    ]

    comparison = pd.DataFrame(
        [
            {
                "Metric": title,
                "Scenario A": value_a,
                "Scenario B": value_b,
                "Difference (%)": (
                    100 * (value_b - value_a) / value_a
                    if value_a
                    else None
                ),
            }

            for (
                title,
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

    chart_sets = [
        (
            "Net power (MW)",
            [
                result_a.net_power_mw,
                result_b.net_power_mw,
            ],
        ),
        (
            "Efficiency (%)",
            [
                result_a.efficiency * 100,
                result_b.efficiency * 100,
            ],
        ),
    ]

    for label, values in chart_sets:

        fig = go.Figure(
            go.Bar(
                x=["A", "B"],
                y=values,
                marker_color=[
                    "#58c0f3",
                    "#ff9f65",
                ],
                text=[
                    f"{value:.2f}"
                    for value in values
                ],
                textposition="outside",
            )
        )

        fig.update_layout(
            title=label
        )

        st.plotly_chart(
            chart_style(fig, 300),
            use_container_width=True,
        )


# ============================================================
# PAGE 8 — VALIDATE
# ============================================================

elif page == "Validate":

    header(
        "MODULE 08 / ASSURANCE LAB",
        "Physics checked.",
        "First-law consistency, equipment efficiency, "
        "Carnot bound, and published IF97 property points.",
    )

    h = [
        state.enthalpy_kj_kg
        for state in result.states
    ]

    ideal = solve(
        replace(
            settings,
            turbine_eff=1.,
            pump_eff=1.,
        )
    )

    turbine_recovered = (
        (h[2] - h[3])
        / (
            h[2]
            - result.turbine_isentropic_h
        )
    )

    pump_recovered = (
        (
            result.pump_isentropic_h
            - h[0]
        )
        / (
            h[1]
            - h[0]
        )
    )

    checks = [
        (
            "Energy closure",
            abs(result.energy_residual) < 1e-7,
            result.energy_residual,
            "kJ/kg",
        ),
        (
            "Turbine efficiency recovery",
            abs(
                turbine_recovered
                - settings.turbine_eff
            ) < 1e-7,
            settings.turbine_eff,
            "fraction",
        ),
        (
            "Pump efficiency recovery",
            abs(
                pump_recovered
                - settings.pump_eff
            ) < 1e-7,
            settings.pump_eff,
            "fraction",
        ),
        (
            "Below Carnot upper bound",
            result.efficiency < result.carnot_limit,
            result.carnot_limit,
            "fraction",
        ),
        (
            "Ideal equipment no worse",
            (
                ideal.efficiency + 1e-8
                >= result.efficiency
            ),
            ideal.efficiency,
            "fraction",
        ),
    ]

    validation = pd.DataFrame(
        [
            {
                "Test": name,
                "Status": (
                    "PASS"
                    if passed
                    else "REVIEW"
                ),
                "Value": value,
                "Units": unit,
            }

            for (
                name,
                passed,
                value,
                unit,
            ) in checks
        ]
    )

    st.dataframe(
        validation,
        hide_index=True,
        use_container_width=True,
    )

    if all(
        check[1]
        for check in checks
    ):

        st.success(
            "All consistency tests passed"
        )

    references = pd.DataFrame(
        if97_reference_checks()
    )

    st.subheader(
        "Published IAPWS–IF97 comparisons"
    )

    st.dataframe(
        references.round(7),
        hide_index=True,
        use_container_width=True,
    )

    if references["PASS"].all():

        st.success(
            "Reference property checks passed"
        )

    baseline = solve(
        Settings()
    )

    a, b = st.columns(2)

    a.metric(
        "Baseline net power",
        f"{baseline.net_power_mw:.3f} MW",
    )

    b.metric(
        "Baseline efficiency",
        f"{baseline.efficiency * 100:.3f}%",
    )

    st.caption(
        "Steady-state teaching model. "
        "The animated 3D geometry does not "
        "represent CFD, measured dimensions, "
        "or transient equipment dynamics."
    )


# ============================================================
# FOOTER
# ============================================================

st.html("""
<div style="
    border-top:1px solid #29485b;
    padding-top:13px;
    margin-top:30px;
    color:#84a8b8;
    font-size:11px
">
    RANKINELAB / IMMERSIVE STEAM POWER SIMULATOR
    · AME 310 · IAPWS–IF97
</div>
""")
