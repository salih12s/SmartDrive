"""Calculate SmartDrive 3A sizing estimates from TOML inputs using Python 3.11+."""

import argparse
import csv
from dataclasses import asdict, dataclass, fields
import json
import math
from pathlib import Path
import tomllib

G = 9.80665
HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Geometry:
    wheel_radius_m: float
    wheel_track_m: float
    wheel_width_m: float
    wheel_x_m: float
    support_x_m: float
    support_radius_m: float
    body_length_m: float
    body_width_m: float
    body_height_m: float
    body_center_height_m: float
    deck_length_m: float
    deck_width_m: float
    deck_x_m: float
    deck_center_height_m: float


@dataclass(frozen=True)
class Controller:
    max_wheel_rpm: int
    control_hz: int
    encoder_counts_per_rev: int
    max_encoder_delta_counts: int
    pwm_hz: int
    timeout_ticks: int


@dataclass(frozen=True)
class Vehicle:
    empty_mass_kg: float
    empty_com_x_m: float
    empty_com_y_m: float
    empty_com_height_m: float
    deck_payload_limit_kg: float
    min_contact_fraction: float


@dataclass(frozen=True)
class Drive:
    motor_rated_v: float
    motor_rated_a: float
    wheel_continuous_torque_nm: float
    loaded_wheel_speed_rpm: float
    torque_margin: float
    motor_and_transmission_efficiency: float
    bridge_efficiency: float
    traction_regulator_efficiency: float
    traction_overhead_w: float


@dataclass(frozen=True)
class Power:
    pack_nominal_v: float
    pack_energy_ah: float
    pack_standard_discharge_a: float
    pack_design_min_v: float
    usable_fraction: float
    age_capacity_fraction: float
    logic_load_w: float
    logic_converter_efficiency: float
    safety_load_w: float
    safety_converter_efficiency: float


@dataclass(frozen=True)
class Scenario:
    payload_kg: float
    payload_x_m: float
    payload_y_m: float
    payload_height_m: float
    linear_m_s: float
    yaw_rad_s: float
    accel_m_s2: float
    grade_deg: float
    rolling_coefficient: float
    grip_coefficient: float
    drive_fraction: float
    desired_hours: float


@dataclass(frozen=True)
class Design:
    geometry: Geometry
    controller: Controller
    vehicle: Vehicle
    drive: Drive
    power: Power


def numeric(values):
    for field in fields(values):
        value = getattr(values, field.name)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{field.name} must be a finite number")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_design(path):
    with path.open("rb") as source:
        data = tomllib.load(source)
    design = Design(Geometry(**data["geometry"]), Controller(**data["controller"]),
                    Vehicle(**data["vehicle"]), Drive(**data["drive"]), Power(**data["power"]))
    geo, ctrl, veh, drive, power = (design.geometry, design.controller, design.vehicle,
                                    design.drive, design.power)
    for section in (geo, ctrl, veh, drive, power):
        numeric(section)
    require(all(getattr(geo, field.name) > 0 for field in fields(geo)
                if field.name not in {"wheel_x_m", "support_x_m", "deck_x_m"})
            and geo.wheel_x_m > geo.support_x_m, "invalid dimensions or support span")
    require(all(type(n) is int and n > 0 for n in asdict(ctrl).values()),
            "controller constants must be positive integers")
    require(veh.empty_mass_kg > 0 and veh.deck_payload_limit_kg >= 0 and
            veh.empty_com_height_m >= 0 and 0 <= veh.min_contact_fraction < 1/3,
            "invalid vehicle mass, deck limit or contact margin")
    require(drive.motor_rated_v > 0 and drive.motor_rated_a > 0
            and drive.wheel_continuous_torque_nm > 0 and drive.loaded_wheel_speed_rpm > 0
            and drive.torque_margin >= 1 and drive.traction_overhead_w >= 0,
            "invalid traction ratings or margin")
    require(power.pack_nominal_v >= power.pack_design_min_v > 0 and power.pack_energy_ah > 0
            and power.pack_standard_discharge_a > 0 and power.logic_load_w >= 0 and power.safety_load_w >= 0,
            "invalid pack voltage, capacity or auxiliary loads")
    for fraction in (drive.motor_and_transmission_efficiency, drive.bridge_efficiency,
                     drive.traction_regulator_efficiency, power.usable_fraction,
                     power.age_capacity_fraction, power.logic_converter_efficiency,
                     power.safety_converter_efficiency):
        require(0 < fraction <= 1, "efficiencies and battery fractions must be in (0, 1]")
    return design


def validate_scenario(case):
    numeric(case)
    require(case.payload_kg >= 0 and case.payload_height_m >= 0 and case.desired_hours > 0,
            "invalid payload mass, height or desired hours")
    require(abs(case.grade_deg) < 90 and 0 <= case.rolling_coefficient
            and 0 <= case.grip_coefficient and 0 <= case.drive_fraction <= 1,
            "invalid grade, resistance, grip or duty fraction")


def load_scenarios(path):
    with path.open("rb") as source:
        data = tomllib.load(source)
    scenarios = {name: Scenario(**(data["defaults"] | overrides))
                 for name, overrides in data["scenario"].items()}
    for case in scenarios.values():
        validate_scenario(case)
    return scenarios


def wheel_rpm(linear_m_s, yaw_rad_s, geometry):
    half_difference = yaw_rad_s * geometry.wheel_track_m / 2
    factor = 60 / (math.tau * geometry.wheel_radius_m)
    return ((linear_m_s - half_difference) * factor,
            (linear_m_s + half_difference) * factor)


def body_velocity(left_rpm, right_rpm, geometry):
    left_m_s, right_m_s = (rpm * math.tau * geometry.wheel_radius_m / 60
                           for rpm in (left_rpm, right_rpm))
    return ((left_m_s + right_m_s) / 2, (right_m_s - left_m_s) / geometry.wheel_track_m)


def limited_rpm(left, right, limit):
    largest = max(abs(left), abs(right))
    scale = limit / largest if largest > limit else 1.0
    return left * scale, right * scale, scale


def axle_loads(vehicle, geometry, case, payload, speed, yaw):
    grade = math.radians(case.grade_deg)
    normal_per_kg = G * math.cos(grade)
    gravity_long = G * math.sin(grade)
    mass = vehicle.empty_mass_kg + payload
    com_x = (vehicle.empty_mass_kg * vehicle.empty_com_x_m + payload * case.payload_x_m) / mass
    com_y = (vehicle.empty_mass_kg * vehicle.empty_com_y_m + payload * case.payload_y_m) / mass
    height = (vehicle.empty_mass_kg * vehicle.empty_com_height_m + payload * case.payload_height_m) / mass
    projection_x = com_x - height * (case.accel_m_s2 + gravity_long) / normal_per_kg
    projection_y = com_y - height * speed * yaw / normal_per_kg
    front_fraction = (projection_x - geometry.support_x_m) / (geometry.wheel_x_m - geometry.support_x_m)
    lateral_fraction = projection_y / geometry.wheel_track_m
    normal = mass * normal_per_kg
    loads = (normal * (front_fraction / 2 + lateral_fraction),
             normal * (front_fraction / 2 - lateral_fraction), normal * (1 - front_fraction))
    travel = speed if speed else case.accel_m_s2
    rolling = math.copysign(case.rolling_coefficient * normal_per_kg, travel) if travel else 0.0
    force = mass * (case.accel_m_s2 + gravity_long + rolling)
    return force, loads, (com_x, com_y, height), (projection_x, projection_y)


def feasible_payload(cap, empty_margins, unit_margins):
    """Intersect affine constraints over the design deck interval."""
    lower, upper = 0.0, cap
    for at_zero, at_one in zip(empty_margins, unit_margins, strict=True):
        slope = at_one - at_zero
        if slope > 0:
            lower = max(lower, -at_zero / slope)
        elif slope < 0:
            upper = min(upper, -at_zero / slope)
        elif at_zero < 0:
            return None
    return (lower, upper) if lower <= upper else None


def evaluate(design, case):
    validate_scenario(case)
    geo, ctrl, veh, drv, power = (design.geometry, design.controller, design.vehicle,
                                   design.drive, design.power)
    requested = wheel_rpm(case.linear_m_s, case.yaw_rad_s, geo)
    left, right, scale = limited_rpm(*requested, ctrl.max_wheel_rpm)
    speed, yaw = body_velocity(left, right, geo)
    force, loads, com, projection = axle_loads(veh, geo, case, case.payload_kg, speed, yaw)
    nominal_torque = abs(force) * geo.wheel_radius_m / 2
    design_torque = nominal_torque * drv.torque_margin
    max_force = 2 * drv.wheel_continuous_torque_nm / (geo.wheel_radius_m * drv.torque_margin)
    grip = max(0.0, 2 * case.grip_coefficient * min(loads[:2]))

    def margins(payload):
        demand, reactions, _, _ = axle_loads(veh, geo, case, payload, speed, yaw)
        reserve = sum(reactions) * veh.min_contact_fraction
        return (max_force - abs(demand), *(normal - reserve for normal in reactions),
                *(2 * case.grip_coefficient * normal - abs(demand) for normal in reactions[:2]))

    payload_range = feasible_payload(veh.deck_payload_limit_kg, margins(0), margins(1))
    aux_logic = power.logic_load_w / power.logic_converter_efficiency
    aux_safety = power.safety_load_w / power.safety_converter_efficiency
    idle = aux_logic + aux_safety
    mechanical_w = force * speed
    traction_w = (max(0.0, mechanical_w) / (drv.motor_and_transmission_efficiency
                  * drv.bridge_efficiency * drv.traction_regulator_efficiency)
                  + drv.traction_overhead_w)
    active = idle + traction_w
    average = idle + case.drive_fraction * traction_w
    nominal_wh = power.pack_nominal_v * power.pack_energy_ah
    capacity_fraction = power.usable_fraction * power.age_capacity_fraction
    usable_wh = nominal_wh * capacity_fraction
    required_wh = average * case.desired_hours / capacity_fraction
    rated_rail_w = 2 * drv.motor_rated_v * drv.motor_rated_a / drv.bridge_efficiency
    rated_pack_w = idle + drv.traction_overhead_w + rated_rail_w / drv.traction_regulator_efficiency
    rated_pack_a = rated_pack_w / power.pack_design_min_v

    return {
        "evidence": "model_estimate",
        "inputs": asdict(case),
        "kinematics": {
            "requested_left_rpm": requested[0], "requested_right_rpm": requested[1],
            "left_motor_output_rpm": left, "right_motor_output_rpm": right,
            "applied_scale": scale, "linear_m_s": speed, "yaw_rad_s": yaw,
            "firmware_straight_limit_m_s": math.tau * geo.wheel_radius_m * ctrl.max_wheel_rpm / 60,
            "encoder_rpm_per_count_per_sample": 60 * ctrl.control_hz / ctrl.encoder_counts_per_rev,
            "max_command_counts_per_sample": ctrl.max_wheel_rpm * ctrl.encoder_counts_per_rev
                                             / (60 * ctrl.control_hz),
        },
        "mechanical": {
            "gross_mass_kg": veh.empty_mass_kg + case.payload_kg,
            "com_x_m": com[0], "com_y_m": com[1], "com_height_m": com[2],
            "effective_x_m": projection[0], "effective_y_m": projection[1],
            "left_normal_n": loads[0], "right_normal_n": loads[1], "rear_normal_n": loads[2],
            "longitudinal_force_n": force, "traction_limit_n": grip,
            "wheel_torque_nm_each": nominal_torque, "design_wheel_torque_nm_each": design_torque,
            "minimum_model_payload_kg": payload_range[0] if payload_range is not None else None,
            "maximum_model_payload_kg": payload_range[1] if payload_range is not None else None,
        },
        "energy": {
            "wheel_mechanical_power_w": mechanical_w, "traction_pack_power_w": traction_w,
            "logic_pack_power_w": aux_logic, "safety_pack_power_w": aux_safety,
            "idle_pack_power_w": idle, "active_pack_power_w": active, "average_pack_power_w": average,
            "active_pack_current_at_design_min_a": active / power.pack_design_min_v,
            "two_motors_rated_traction_rail_w": rated_rail_w,
            "two_motors_rated_pack_power_w": rated_pack_w,
            "two_motors_rated_pack_current_at_design_min_a": rated_pack_a,
            "rated_standard_discharge_headroom_a": power.pack_standard_discharge_a - rated_pack_a,
            "pack_nominal_wh": nominal_wh, "usable_wh": usable_wh,
            "required_nominal_wh": required_wh,
            "required_nominal_ah": required_wh / power.pack_nominal_v,
            "runtime_h": usable_wh / average if average else None,
        },
        "checks": {
            "loaded_speed_envelope": max(abs(left), abs(right)) <= drv.loaded_wheel_speed_rpm,
            "torque_margin": design_torque <= drv.wheel_continuous_torque_nm,
            "contact_margin": min(loads) >= sum(loads) * veh.min_contact_fraction,
            "longitudinal_grip": abs(force) <= grip,
            "deck_payload_limit": case.payload_kg <= veh.deck_payload_limit_kg,
            "energy_target": required_wh <= nominal_wh,
        },
    }


def flat_columns(row, prefix=""):
    for key, value in row.items():
        column = prefix + key
        if isinstance(value, dict):
            yield from flat_columns(value, column + ".")
        else:
            yield column, value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", type=Path, default=HERE / "design.toml")
    parser.add_argument("--scenarios", type=Path, default=HERE / "scenarios.toml")
    parser.add_argument("--scenario", help="Evaluate only this named scenario")
    parser.add_argument("--output", type=Path, required=True, help="Output directory for JSON and CSV")
    args = parser.parse_args(argv)
    try:
        design = load_design(args.design)
        cases = load_scenarios(args.scenarios)
        require(bool(cases), "no scenarios defined")
        if args.scenario:
            cases = {args.scenario: cases[args.scenario]}
        results = {name: evaluate(design, case) for name, case in cases.items()}
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "scenarios.json").write_text(
            json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        rows = [dict(scenario=name, **dict(flat_columns(result))) for name, result in results.items()]
        with (args.output / "scenarios.csv").open("w", newline="", encoding="utf-8") as report:
            writer = csv.DictWriter(report, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    except (KeyError, TypeError, ValueError, OSError, OverflowError) as error:
        parser.error(str(error))
    for name, result in results.items():
        unmet = ", ".join(key for key, ok in result["checks"].items() if not ok)
        print(f"{name}: model {'criteria met' if not unmet else 'criteria unmet: ' + unmet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
