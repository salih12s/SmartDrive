"""Run SmartDrive UART validation against the Wokwi RFC2217 serial monitor."""

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep

STATUS_FIELDS = (
    "armed", "fault", "lf", "rf", "ticks", "timeFault", "min_us", "max_us",
    "work_us", "rpm10L", "rpm10R", "pwm1000L", "pwm1000R",
)
PHASE_TARGETS = {
    "forward": (25, 25), "reverse": (-25, -25), "opposed": (25, -25),
    "uart_load": (25, -25), "timeout_start": (25, -25), "rearmed": (25, -25),
}
KEEPALIVE_S = 0.1
BANNER = "SMARTDRIVE synthetic-encoder iwdg-off"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def fields(line, prefix, required):
    require(line.startswith(prefix + " "), f"expected {prefix}, got {line!r}")
    values = dict(item.split("=", 1) for item in line.split()[1:])
    require(set(required) <= values.keys(), f"incomplete {prefix}: {line}")
    return {key: int(values[key]) for key in required}, values


class Session:
    def __init__(self, port, transcript, telemetry):
        self.port = port
        self.transcript = transcript
        self.telemetry = telemetry
        self.start = monotonic()
        self.phase = ""
        self.boot_seen = False

    def log(self, direction, line):
        event = {
            "timestamp": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "elapsed_s": round(monotonic() - self.start, 6),
            "phase": self.phase, "direction": direction, "line": line,
        }
        self.transcript.write(json.dumps(event) + "\n")
        self.transcript.flush()
        return event

    def batch(self, *commands):
        for command in commands:
            self.log("tx", command)
        self.port.write(("\n".join(commands) + "\n").encode("ascii"))
        responses = []
        for command in commands:
            while True:
                raw = self.port.read_until(b"\n", size=384)
                if not raw.endswith(b"\n"):
                    self.log("partial_rx", raw.decode("ascii", errors="backslashreplace"))
                    raise ValueError(f"{command!r}: UART response missing or incomplete")
                line = raw.decode("ascii").rstrip("\r\n")
                event = self.log("rx", line)
                if line != BANNER:
                    break
                self.boot_seen = True
            responses.append(line)
            if line.startswith("STATUS "):
                data, labels = fields(line, "STATUS", STATUS_FIELDS)
                target = PHASE_TARGETS.get(self.phase, ("", ""))
                self.telemetry.writerow({
                    "timestamp": event["timestamp"], "elapsed_s": event["elapsed_s"],
                    "phase": self.phase, "enc": labels.get("enc"), "iwdg": labels.get("iwdg"),
                    "target_l_rpm": target[0], "target_r_rpm": target[1], **data,
                })
        return responses

    def expect(self, command, response="OK"):
        actual, = self.batch(command)
        require(actual == response, f"{command!r}: expected {response!r}, got {actual!r}")

    def status(self):
        line, = self.batch("STATUS")
        return self.parse_status(line)

    @staticmethod
    def parse_status(line):
        status, labels = fields(line, "STATUS", STATUS_FIELDS)
        require(labels.get("enc") == "synthetic" and labels.get("iwdg") == "off", line)
        return status

    def drive(self, phase, ticks, burst=1):
        self.phase = phase
        left, right = PHASE_TARGETS[phase]
        rpm = f"RPM {left} {right}"
        start = None
        samples = []
        due = monotonic()
        deadline = due + 30
        while monotonic() < deadline:
            sleep(max(0, due - monotonic()))
            due = monotonic() + KEEPALIVE_S
            replies = self.batch(*([rpm] * burst), "STATUS")
            require(replies[:-1] == ["OK"] * burst, f"RPM rejected: {replies}")
            status = self.parse_status(replies[-1])
            require(status["armed"] == 1 and status["fault"] == 0 and status["timeFault"] == 0,
                    f"{phase}: {status}")
            samples.append(status)
            if start is None:
                start = status["ticks"]
            if status["ticks"] - start >= ticks and len(samples) >= 3:
                break
        else:
            raise ValueError(f"{phase}: simulator did not advance {ticks} ticks in 30 s")
        for suffix, target in (("L", left), ("R", right)):
            for sample in samples[-3:]:
                require(abs(sample[f"rpm10{suffix}"] / 10 - target) <= 4,
                        f"{phase}: RPM {suffix} missed target {target}: {sample}")
                require(sample[f"pwm1000{suffix}"] * target > 0, f"{phase}: {sample}")
        return {"first_tick": start, "last_tick": status["ticks"], "samples": len(samples),
                "rpm10L": status["rpm10L"], "rpm10R": status["rpm10R"],
                "pwm1000L": status["pwm1000L"], "pwm1000R": status["pwm1000R"]}


def outputs_off(status):
    return status["pwm1000L"] == 0 and status["pwm1000R"] == 0


def run(session, results, short_capture):
    def check(name, condition, detail):
        results[name] = {"result": "PASS" if condition else "FAIL", "detail": detail}
        require(condition, f"{name}: {detail}")

    session.phase = "startup"
    status = session.status()
    check("startup_idle", status["armed"] == 0 and status["fault"] == 0 and outputs_off(status),
          status)
    session.expect("RPM 20 20", "ERR state")
    session.phase = "parser"
    invalid = ("GARBAGE", "RPM 2", "RPM 1 2 trailing", "RPM 0 0" + "9" * 32,
               "RPM 81 0", "RPM -81 0", "RPM 0 81", "RPM 0 -81")
    for command in invalid:
        session.expect(command, "ERR command")

    session.phase = "enable"
    ack, line, upper, lower = session.batch("ENABLE", "STATUS", "RPM +80 -80", "RPM -80 +80")
    status = session.parse_status(line)
    check("enable", ack == "OK" and status["armed"] == 1 and status["fault"] == 0
          and outputs_off(status), status)
    require(upper == lower == "OK", f"±80 RPM rejected: {upper}, {lower}")
    check("uart_and_rpm_limits", True, {"invalid": invalid, "limits_applied": [-80, 80]})

    for phase, full_ticks, capture_ticks, burst in (
        ("forward", 250, 140, 1), ("reverse", 300, 180, 1),
        ("opposed", 300, 180, 1), ("uart_load", 800, 200, 8),
    ):
        duration = capture_ticks if short_capture else full_ticks
        results[phase] = {"result": "PASS", "detail": session.drive(phase, duration, burst)}

    session.phase = "timeout_start"
    ack, line = session.batch("RPM 25 -25", "STATUS")
    require(ack == "OK", ack)
    last = session.parse_status(line)
    session.phase = "timeout_wait"
    deadline = monotonic() + 10
    healthy_ticks = []
    while monotonic() < deadline:
        sleep(0.035)
        status = session.status()
        if status["fault"]:
            break
        require(status["armed"] == 1, status)
        healthy_ticks.append(status["ticks"] - last["ticks"])
    delay_ticks = status["ticks"] - last["ticks"]
    check("timeout_and_zero_output",
          status["armed"] == 0 and status["fault"] == 3 and status["lf"] == status["rf"] == 16
          and outputs_off(status) and 45 <= delay_ticks <= 65 and max(healthy_ticks, default=0) >= 35,
          {"after_status_ticks": delay_ticks, "last_healthy_delta_ticks": max(healthy_ticks, default=0),
           "status": status})

    session.phase = "fault_latched"
    session.expect("RPM 25 -25", "ERR state")
    session.expect("ENABLE", "ERR state")
    check("fault_rejection", True, "RPM and ENABLE rejected")
    session.phase = "reset"
    session.expect("RESET")
    status = session.status()
    require(status["armed"] == 0 and status["fault"] == 0 and outputs_off(status), status)
    ack, line = session.batch("ENABLE", "STATUS")
    status = session.parse_status(line)
    require(ack == "OK" and status["armed"] == 1 and outputs_off(status), status)
    results["reset_rearm"] = {"result": "PASS", "detail":
                              session.drive("rearmed", 140 if short_capture else 250)}

    session.phase = "disable"
    session.expect("DISABLE")
    status = session.status()
    check("disable", status["armed"] == 0 and status["fault"] == 0 and outputs_off(status), status)
    session.phase = "timing"
    timing, = session.batch("TIMING")
    diagnostics, _ = fields(timing, "TIMING",
                            ("period", "budget", "pending", "missing", "lastTick", "lastCycles", "lastFlags"))
    check("control_timing", status["timeFault"] == 0 and 9500 <= status["min_us"] <= status["max_us"] <= 10500
          and 0 < status["work_us"] <= 8000 and not any(diagnostics.values()),
          {"status": status, "diagnostics": diagnostics})


def main():
    import serial

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="rfc2217://127.0.0.1:4000")
    parser.add_argument("--output", type=Path, required=True, help="Directory for UART evidence")
    parser.add_argument("--short-capture", action="store_true",
                        help="Run the same cases with shorter motion phases for the VCD buffer")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"port": args.port, "short_capture": args.short_capture, "checks": {}}
    try:
        with (args.output / "uart.jsonl").open("w", encoding="utf-8") as transcript, \
             (args.output / "status.csv").open("w", newline="", encoding="utf-8") as telemetry:
            writer = csv.DictWriter(telemetry, fieldnames=(
                "timestamp", "elapsed_s", "phase", "enc", "iwdg", "target_l_rpm", "target_r_rpm",
                *STATUS_FIELDS,
            ))
            writer.writeheader()
            with serial.serial_for_url(args.port, baudrate=115200, timeout=1) as port:
                session = Session(port, transcript, writer)
                try:
                    run(session, report["checks"], args.short_capture)
                except (ValueError, OSError) as error:
                    report["checks"].setdefault(session.phase, {"result": "FAIL", "detail": str(error)})
                    try:
                        report["failure_diagnostics"] = session.batch("STATUS", "TIMING")
                    except (ValueError, OSError) as diagnostic_error:
                        report["diagnostics_error"] = str(diagnostic_error)
                    raise
                finally:
                    report["banner_on_rfc2217"] = session.boot_seen
                    report["last_phase"] = session.phase
                    session.phase = "cleanup"
                    try:
                        session.expect("DISABLE")
                    except (ValueError, OSError) as error:
                        report["cleanup_error"] = str(error)
    except (ValueError, OSError) as error:
        report["error"] = str(error)
    finally:
        (args.output / "uart-results.json").write_text(json.dumps(report, indent=2) + "\n",
                                                       encoding="utf-8")
    print(json.dumps(report, indent=2))
    return int("error" in report or "cleanup_error" in report)


if __name__ == "__main__":
    raise SystemExit(main())
