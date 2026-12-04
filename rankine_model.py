from dataclasses import dataclass, asdict, replace
from functools import lru_cache
import math
from CoolProp.CoolProp import PropsSI

FLUID = "IF97::Water"


@dataclass(frozen=True)
class Settings:
    boiler_kpa: float = 8000.0
    condenser_kpa: float = 10.0
    inlet_c: float = 480.0
    flow_kg_s: float = 35.0
    turbine_eff: float = 0.85
    pump_eff: float = 0.85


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
    states: tuple[State, ...]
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
    warnings: tuple[str, ...]


def prop(output, key1, a, key2, b):
    value = float(
        PropsSI(
            output,
            key1,
            float(a),
            key2,
            float(b),
            FLUID,
        )
    )

    if not math.isfinite(value):
        raise ValueError("Invalid CoolProp property.")

    return value


def state(number, pressure, enthalpy):
    p = pressure * 1000
    h = enthalpy * 1000

    temp = prop("T", "P", p, "H", h) - 273.15
    entropy = prop("S", "P", p, "H", h) / 1000

    hf = prop("H", "P", p, "Q", 0)
    hg = prop("H", "P", p, "Q", 1)

    tolerance = 5.0

    if hf - tolerance <= h <= hg + tolerance:
        quality = max(
            0.0,
            min(1.0, (h - hf) / (hg - hf)),
        )

        if quality <= 1e-7:
            phase = "Saturated liquid"
        elif quality >= 1 - 1e-7:
            phase = "Saturated vapor"
        else:
            phase = "Two-phase"
    else:
        quality = None
        phase = (
            "Superheated"
            if h > hg
            else "Compressed liquid"
        )

    return State(
        number,
        pressure,
        temp,
        enthalpy,
        entropy,
        quality,
        phase,
    )


def validate_settings(x):
    if not 3000 <= x.boiler_kpa <= 15000:
        raise ValueError("Boiler pressure must be 3000-15000 kPa.")

    if not 5 <= x.condenser_kpa <= 50:
        raise ValueError("Condenser pressure must be 5-50 kPa.")

    if x.boiler_kpa <= x.condenser_kpa:
        raise ValueError("Boiler pressure must exceed condenser pressure.")

    if not 360 <= x.inlet_c <= 600:
        raise ValueError("Turbine inlet temperature must be 360-600 C.")

    if not 0.60 <= x.turbine_eff <= 1:
        raise ValueError("Turbine efficiency must be 60-100%.")

    if not 0.60 <= x.pump_eff <= 1:
        raise ValueError("Pump efficiency must be 60-100%.")

    if not 0 < x.flow_kg_s <= 200:
        raise ValueError("Mass flow must be between 0 and 200 kg/s.")


@lru_cache(maxsize=10000)
def solve(x=Settings()):
    validate_settings(x)

    pb = x.boiler_kpa * 1000
    pc = x.condenser_kpa * 1000
    t3 = x.inlet_c + 273.15

    if t3 <= prop("T", "P", pb, "Q", 1) + 1:
        raise ValueError("Turbine inlet must be superheated.")

    # State 1: condenser exit, saturated liquid
    h1 = prop("H", "P", pc, "Q", 0) / 1000
    s1 = prop("S", "P", pc, "Q", 0)

    # State 2: actual pump exit
    h2s = prop("H", "P", pb, "S", s1) / 1000
    h2 = h1 + (h2s - h1) / x.pump_eff

    # State 3: boiler exit, turbine inlet
    h3 = prop("H", "P", pb, "T", t3) / 1000
    s3 = prop("S", "P", pb, "T", t3)

    # State 4: actual turbine exit
    h4s = prop("H", "P", pc, "S", s3) / 1000
    h4 = h3 - x.turbine_eff * (h3 - h4s)

    states = (
        state(1, x.condenser_kpa, h1),
        state(2, x.boiler_kpa, h2),
        state(3, x.boiler_kpa, h3),
        state(4, x.condenser_kpa, h4),
    )

    wt = h3 - h4
    wp = h2 - h1

    qin = h3 - h2
    qout = h4 - h1

    wn = wt - wp

    if min(wt, wp, wn, qin, qout) <= 0:
        raise ValueError("Nonphysical Rankine cycle.")

    if wn >= qin:
        raise ValueError("Net work cannot exceed heat input.")

    eta = wn / qin

    t_cold = prop("T", "P", pc, "Q", 0)
    carnot = 1 - t_cold / t3

    notes = []

    quality = states[3].quality

    if quality is not None and quality < 0.85:
        notes.append(
            f"Turbine exhaust quality is {quality:.3f}, "
            "below the illustrative 0.85 threshold."
        )

    if x.inlet_c > 540:
        notes.append(
            "High turbine inlet temperature. "
            "Verify materials and design limits."
        )

    if x.condenser_kpa < 10:
        notes.append(
            "Low condenser pressure. "
            "Check cooling-water feasibility."
        )

    if eta >= carnot + 1e-8:
        notes.append(
            "Efficiency exceeds the calculated Carnot bound."
        )

    return Result(
        settings=x,
        states=states,
        pump_isentropic_h=h2s,
        turbine_isentropic_h=h4s,
        pump_work=wp,
        turbine_work=wt,
        net_work=wn,
        heat_in=qin,
        heat_out=qout,
        efficiency=eta,
        back_work_ratio=wp / wt,
        net_power_mw=wn * x.flow_kg_s / 1000,
        turbine_power_mw=wt * x.flow_kg_s / 1000,
        pump_power_mw=wp * x.flow_kg_s / 1000,
        heat_in_mw=qin * x.flow_kg_s / 1000,
        heat_out_mw=qout * x.flow_kg_s / 1000,
        energy_residual=qin - qout - wn,
        carnot_limit=carnot,
        warnings=tuple(notes),
    )


def required_flow(target_mw, x):
    if target_mw <= 0:
        raise ValueError("Target power must be positive.")

    return 1000 * target_mw / solve(x).net_work


def state_rows(result):
    return [asdict(s) for s in result.states]


def sweep(base, field, low, high, count=25):
    if field not in Settings.__dataclass_fields__:
        raise ValueError("Unknown parameter.")

    rows = []

    for i in range(count):
        value = low + (high - low) * i / (count - 1)

        try:
            r = solve(replace(base, **{field: value}))

            rows.append({
                "input": value,
                "efficiency_pct": r.efficiency * 100,
                "net_power_mw": r.net_power_mw,
                "exit_quality": r.states[3].quality,
                "back_work_pct": r.back_work_ratio * 100,
                "status": "OK",
            })

        except (ValueError, RuntimeError) as exc:
            rows.append({
                "input": value,
                "efficiency_pct": None,
                "net_power_mw": None,
                "exit_quality": None,
                "back_work_pct": None,
                "status": str(exc),
            })

    return rows


def saturation_dome(count=110):
    rows = []

    for i in range(count):
        temperature = (
            278.15
            + (640.0 - 278.15) * i / (count - 1)
        )

        try:
            sf = prop(
                "S", "T", temperature, "Q", 0
            ) / 1000

            sg = prop(
                "S", "T", temperature, "Q", 1
            ) / 1000

            rows.append((
                sf,
                sg,
                temperature - 273.15,
            ))

        except (ValueError, RuntimeError):
            continue

    return rows


def cycle_paths(x, count=40):
    r = solve(x)

    p1 = x.condenser_kpa * 1000
    p2 = x.boiler_kpa * 1000

    s1 = r.states[0].entropy_kj_kgk * 1000
    s3 = r.states[2].entropy_kj_kgk * 1000

    h = [
        s.enthalpy_kj_kg * 1000
        for s in r.states
    ]

    def calculate_points(pressures, enthalpies):
        return [
            (
                prop("S", "P", p, "H", hh) / 1000,
                prop("T", "P", p, "H", hh) - 273.15,
            )
            for p, hh in zip(pressures, enthalpies)
        ]

    pump_pressures = [
        p1 + (p2 - p1) * i / (count - 1)
        for i in range(count)
    ]

    pump_enthalpies = [
        h[0] + (
            prop("H", "P", p, "S", s1) - h[0]
        ) / x.pump_eff
        for p in pump_pressures
    ]

    boiler_enthalpies = [
        h[1] + (h[2] - h[1]) * i / (count - 1)
        for i in range(count)
    ]

    turbine_pressures = [
        p2 * (p1 / p2) ** (i / (count - 1))
        for i in range(count)
    ]

    turbine_enthalpies = [
        h[2] - x.turbine_eff * (
            h[2] - prop("H", "P", p, "S", s3)
        )
        for p in turbine_pressures
    ]

    condenser_enthalpies = [
        h[3] + (h[0] - h[3]) * i / (count - 1)
        for i in range(count)
    ]

    return {
        "Pump": calculate_points(
            pump_pressures,
            pump_enthalpies,
        ),
        "Boiler": calculate_points(
            [p2] * count,
            boiler_enthalpies,
        ),
        "Turbine": calculate_points(
            turbine_pressures,
            turbine_enthalpies,
        ),
        "Condenser": calculate_points(
            [p1] * count,
            condenser_enthalpies,
        ),
    }
