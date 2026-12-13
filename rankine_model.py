"""RankineLab thermodynamic engine. SI inputs, kJ/kg outputs. Pure-water IAPWS-IF97."""
from dataclasses import dataclass, replace
from functools import lru_cache
from math import isfinite
from CoolProp.CoolProp import PropsSI

FLUID = "IF97::Water"

@dataclass(frozen=True)
class Settings:
    boiler_kpa: float = 8000.0
    condenser_kpa: float = 10.0
    inlet_c: float = 480.0
    flow_kg_s: float = 35.0
    turbine_eff: float = .85
    pump_eff: float = .85

@dataclass(frozen=True)
class State:
    number: int
    pressure_kpa: float
    temperature_c: float
    enthalpy_kj_kg: float
    entropy_kj_kgk: float
    quality: float | None
    phase: str

@dataclass(frozen=True)
class Result:
    settings: Settings
    states: tuple
    pump_isentropic_h: float
    turbine_isentropic_h: float
    pump_work: float
    turbine_work: float
    net_work: float
    heat_in: float
    heat_out: float
    efficiency: float
    back_work_ratio: float
    net_power_mw: float
    turbine_power_mw: float
    pump_power_mw: float
    heat_in_mw: float
    heat_out_mw: float
    energy_residual: float
    carnot_limit: float
    warnings: tuple

@lru_cache(maxsize=40000)
def prop(output, input1, val1, input2, val2):
    return float(PropsSI(output, input1, float(val1), input2, float(val2), FLUID))

def validate_settings(x):
    vals = (x.boiler_kpa, x.condenser_kpa, x.inlet_c, x.flow_kg_s, x.turbine_eff, x.pump_eff)
    if not all(isfinite(float(v)) for v in vals):
        raise ValueError("All operating inputs must be finite numbers.")
    if not 3000 <= x.boiler_kpa <= 15000:
        raise ValueError("Boiler pressure must be 3,000–15,000 kPa.")
    if not 5 <= x.condenser_kpa <= 50:
        raise ValueError("Condenser pressure must be 5–50 kPa.")
    if x.boiler_kpa <= x.condenser_kpa:
        raise ValueError("Boiler pressure must exceed condenser pressure.")
    if not 360 <= x.inlet_c <= 600:
        raise ValueError("Inlet temperature must be 360–600 °C.")
    if not 1 <= x.flow_kg_s <= 200:
        raise ValueError("Steam flow must be 1–200 kg/s.")
    if not (.60 <= x.turbine_eff <= 1 and .60 <= x.pump_eff <= 1):
        raise ValueError("Component efficiencies must be 60–100%.")
    tsat = prop("T", "P", x.boiler_kpa * 1000, "Q", 0) - 273.15
    if x.inlet_c <= tsat + 1:
        raise ValueError("Turbine inlet must be superheated above the boiler saturation temperature.")


def state(number, p_kpa, h):
    p = p_kpa * 1000
    hf = prop("H", "P", p, "Q", 0) / 1000
    hg = prop("H", "P", p, "Q", 1) / 1000
    tol = .002
    if h < hf - tol:
        phase, quality = "Compressed liquid", None
    elif h > hg + tol:
        phase, quality = "Superheated vapor", None
    else:
        quality = max(0., min(1., (h - hf) / (hg - hf)))
        phase = "Saturated liquid" if quality < 1e-5 else ("Saturated vapor" if quality > 1-1e-5 else "Two-phase mixture")
    t = prop("T", "P", p, "H", h * 1000) - 273.15
    s = prop("S", "P", p, "H", h * 1000) / 1000
    return State(number, p_kpa, t, h, s, quality, phase)

@lru_cache(maxsize=2048)
def solve(x=Settings()):
    validate_settings(x)
    pc, pb = x.condenser_kpa * 1000, x.boiler_kpa * 1000
    h1 = prop("H", "P", pc, "Q", 0) / 1000
    s1 = prop("S", "P", pc, "Q", 0)
    h2s = prop("H", "P", pb, "S", s1) / 1000
    h2 = h1 + (h2s - h1) / x.pump_eff
    h3 = prop("H", "P", pb, "T", x.inlet_c + 273.15) / 1000
    s3 = prop("S", "P", pb, "T", x.inlet_c + 273.15)
    h4s = prop("H", "P", pc, "S", s3) / 1000
    h4 = h3 - x.turbine_eff * (h3 - h4s)
    states = (state(1,x.condenser_kpa,h1), state(2,x.boiler_kpa,h2),
              state(3,x.boiler_kpa,h3), state(4,x.condenser_kpa,h4))
    wp, wt = h2-h1, h3-h4
    qi, qo = h3-h2, h4-h1
    wn = wt-wp
    if not all(isfinite(v) for v in (wp,wt,qi,qo,wn)) or min(wp,wt,qi,qo,wn) <= 0:
        raise ValueError("The selected conditions do not form a physically meaningful power cycle.")
    eta = wn / qi
    cold = prop("T", "P", pc, "Q", 0)
    carnot = 1 - cold / (x.inlet_c + 273.15)
    warnings = []
    q4 = states[3].quality
    if q4 is not None and q4 < .85:
        warnings.append(f"Turbine exhaust quality is {q4:.3f} (below educational 0.85 guideline).")
    if x.inlet_c > 540:
        warnings.append("Turbine inlet exceeds 540 °C: check material suitability in real equipment.")
    if x.condenser_kpa < 10:
        warnings.append("Condenser pressure below 10 kPa: check cooling-water feasibility.")
    mass = x.flow_kg_s
    return Result(x, states, h2s, h4s, wp, wt, wn, qi, qo, eta, wp/wt,
                  mass*wn/1000, mass*wt/1000, mass*wp/1000,
                  mass*qi/1000, mass*qo/1000,
                  qi-qo-wn, carnot, tuple(warnings))

def required_flow(target_mw, x):
    if target_mw <= 0:
        raise ValueError("Target power must be positive.")
    return 1000 * target_mw / solve(x).net_work

def state_rows(r):
    return [{"State": z.number, "P (kPa)": z.pressure_kpa, "T (°C)": z.temperature_c,
             "h (kJ/kg)": z.enthalpy_kj_kg, "s (kJ/kg·K)": z.entropy_kj_kgk,
             "Quality": z.quality, "Phase": z.phase} for z in r.states]

def sweep(base, field, low, high, points=25):
    if field not in Settings.__dataclass_fields__:
        raise ValueError("Unknown input field.")
    rows = []
    for i in range(points):
        value = low + (high-low)*i/(points-1)
        try:
            x = replace(base, **{field: value})
            r = solve(x)
            rows.append({"input":value,"efficiency_pct":r.efficiency*100,
                         "net_power_mw":r.net_power_mw,"net_work_kj_kg":r.net_work,
                         "exit_quality":r.states[3].quality,
                         "heat_in_mw":r.heat_in_mw,"energy_residual":r.energy_residual,
                         "status":"OK"})
        except (ValueError, RuntimeError) as exc:
            rows.append({"input":value,"efficiency_pct":None,"net_power_mw":None,
                         "net_work_kj_kg":None,"exit_quality":None,
                         "heat_in_mw":None,"energy_residual":None,"status":str(exc)[:90]})
    return rows
def saturation_dome(n=110):
    """Generate the water saturation dome through the critical point."""

    data = []

    # Original saturation curve plus extra near-critical points.
    temperatures = [
        2 + 368 * i / (n - 1)
        for i in range(n)
    ]

    temperatures += [
        371.0,
        372.0,
        373.0,
        373.5,
        373.8,
        373.9,
        373.94
    ]

    for tc in temperatures:
        T = tc + 273.15

        try:
            sl = prop("S", "T", T, "Q", 0) / 1000
            sg = prop("S", "T", T, "Q", 1) / 1000

            data.append((sl, sg, tc))

        except (ValueError, RuntimeError):
            continue

    # Published approximate critical-point properties of water:
    # Tcrit = 373.946°C, scrit ≈ 4.412 kJ/(kg·K).
    # At the critical point, saturated-liquid and vapor branches meet.
    data.append((4.412, 4.412, 373.946))

    return data
def cycle_paths(x, n=20):
    """Straight guides connecting calculated endpoints, NOT exact process trajectories."""
    r=solve(x)
    result={}
    for i,name in enumerate(("Pump","Boiler","Turbine","Condenser")):
        a,b=r.states[i],r.states[(i+1)%4]
        result[name]=[(a.entropy_kj_kgk+(b.entropy_kj_kgk-a.entropy_kj_kgk)*j/(n-1),
                       a.temperature_c+(b.temperature_c-a.temperature_c)*j/(n-1)) for j in range(n)]
    return result

def if97_reference_checks():
    """Published IAPWS-IF97 region-1 reference points, independent numerical constants."""
    examples=[(3e6,300.,115.331273,0.392294792),
              (3e6,500.,975.542239,2.58041912)]
    out=[]
    for p,t,h_ref,s_ref in examples:
        h=prop("H","P",p,"T",t)/1000
        s=prop("S","P",p,"T",t)/1000
        out.append({"Pressure (MPa)":p/1e6,"Temperature (K)":t,
                    "h reference":h_ref,"h computed":h,"h error (%)":100*(h-h_ref)/h_ref,
                    "s reference":s_ref,"s computed":s,"s error (%)":100*(s-s_ref)/s_ref,
                    "PASS":abs(h-h_ref)<.05 and abs(s-s_ref)<.0005})
    return out
