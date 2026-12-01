"""Measure SmartDrive control, PWM, direction and shutdown from a Wokwi VCD capture."""

import argparse
from bisect import bisect_right
import csv
import json
from pathlib import Path
import re
from statistics import median

from wokwi_uart_test import BANNER, PHASE_TARGETS


SIGNALS = ("tick", "pwm_l", "pwm_r", "en_l", "en_r", "dir_l", "dir_r", "uart_tx")
UART_BIT_NS = 1e9 / 115200
SCALE_NS = {"s": 1e9, "ms": 1e6, "us": 1e3, "ns": 1, "ps": 1e-3, "fs": 1e-6}


class Signal:
    def __init__(self):
        self.times = []
        self.values = []

    def add(self, time, value):
        if not self.values or self.values[-1] != value:
            self.times.append(time)
            self.values.append(value)

    def at(self, time):
        index = bisect_right(self.times, time) - 1
        return self.values[index] if index >= 0 else "x"

    def span(self, start, end):
        first = bisect_right(self.times, start)
        last = bisect_right(self.times, end)
        return zip(self.times[first:last], self.values[first:last])


def read_vcd(path):
    signals = {name: Signal() for name in SIGNALS}
    ids = {}
    with path.open(encoding="ascii") as capture:
        header = ""
        for line in capture:
            header += line
            if "$enddefinitions" in line:
                break
        match = re.search(r"\$timescale\s+(\d+)\s*([a-z]+)\s*\$end", header)
        if not match or match[2] not in SCALE_NS:
            raise ValueError("VCD timescale missing or unsupported")
        scale = int(match[1]) * SCALE_NS[match[2]]
        for line in header.splitlines():
            parts = line.split()
            if len(parts) >= 6 and parts[0] == "$var" and re.fullmatch(r"D[0-7]", parts[4]):
                ids[parts[3]] = SIGNALS[int(parts[4][1])]
        if set(ids.values()) != set(SIGNALS):
            raise ValueError("Expected Wokwi channels D0–D7 in the VCD")
        time = 0
        for line in capture:
            line = line.strip()
            if line.startswith("#"):
                time = int(line[1:]) * scale
            elif line and line[0] in "01xXzZ" and line[1:] in ids:
                signals[ids[line[1:]]].add(time, line[0].lower())
    if any(not signal.times for signal in signals.values()):
        raise ValueError("One or more VCD channels have no recorded value")
    return signals


def uart_lines(signal):
    lines = []
    next_frame = 0
    text = bytearray()
    start = 0
    for time, value, previous in zip(signal.times[1:], signal.values[1:], signal.values):
        if time < next_frame or (previous, value) != ("1", "0"):
            continue
        bits = [signal.at(time + (1.5 + bit) * UART_BIT_NS) for bit in range(8)]
        if signal.at(time + 9.5 * UART_BIT_NS) != "1" or any(bit not in "01" for bit in bits):
            text.clear()
            continue
        byte = sum((bit == "1") << index for index, bit in enumerate(bits))
        next_frame = time + 9.75 * UART_BIT_NS
        if not text:
            start = time
        if byte == 10:
            lines.append((start, time + 10 * UART_BIT_NS,
                          text.decode("ascii", errors="replace").rstrip("\r")))
            text.clear()
        elif byte == 13 or 32 <= byte <= 126:
            text.append(byte)
        else:
            text.clear()
    return lines


def pwm_cycles(signal):
    rise = None
    fall = None
    for time, value, previous in zip(signal.times[1:], signal.values[1:], signal.values):
        if (previous, value) == ("1", "0"):
            fall = time
        elif (previous, value) == ("0", "1"):
            if rise is not None and fall is not None and fall > rise:
                yield rise, time - rise, (fall - rise) / (time - rise)
            rise = time
            fall = None


def csv_file(output, name, columns, data):
    with (output / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(data)


def stats(values):
    return {"min": min(values), "median": median(values), "max": max(values), "count": len(values)}


def analyse(signals, uart, output):
    lines = uart_lines(signals["uart_tx"])
    by_text = {line: index for index, (_, _, line) in enumerate(lines) if line.startswith("STATUS ")}
    t_edges = [t for t in signals["tick"].times if t > 0]
    periods = [(b - a) / 1000 for a, b in zip(t_edges, t_edges[1:])]
    if not periods:
        raise ValueError("No control periods found on D0")

    csv_file(output, "vcd-uart.csv", ("start_ms", "end_ms", "response"),
             ((start / 1e6, end / 1e6, line) for start, end, line in lines))
    csv_file(output, "control-period.csv", ("edge_index", "sim_ms", "period_us"),
             ((i, t / 1e6, period) for i, (t, period) in enumerate(zip(t_edges[1:], periods), 2)))
    changes = sorted((t, name, signal.at(t)) for name, signal in signals.items()
                     if name.startswith(("en_", "dir_")) for t in signal.times)
    csv_file(output, "motor-gpio.csv", ("sim_ms", "signal", "value"),
             ((t / 1e6, name, value) for t, name, value in changes))

    with uart.open(encoding="utf-8") as transcript:
        events = [json.loads(line) for line in transcript]
    status_events = [event for event in events if event["direction"] == "rx" and
                     event["line"].startswith("STATUS ")]
    matched = [(event, by_text[event["line"]]) for event in status_events if event["line"] in by_text]
    results = {}

    def check(name, passed, detail):
        results[name] = {"result": "PASS" if passed else "FAIL", "detail": detail}

    boot = any(line == BANNER for _, _, line in lines)
    startup_en = all(signals["en_" + side].at(t_edges[0]) == "0" for side in ("l", "r"))
    check("boot_banner_and_safe_gates", boot and startup_en,
          {"boot_banner": boot, "initial_en_low": startup_en})
    check("uart_to_vcd", bool(status_events) and len(matched) == len(status_events),
          {"status_responses_matched": len(matched), "serial_status_responses": len(status_events)})
    check("control_period", min(periods) >= 9500 and max(periods) <= 10500, stats(periods))

    wave_rows = []
    pwm = {side: list(pwm_cycles(signals["pwm_" + side])) for side in ("l", "r")}
    starts = {side: [row[0] for row in cycles] for side, cycles in pwm.items()}
    for phase in ("forward", "reverse", "opposed", "uart_load", "rearmed"):
        samples = [(event, lines[index][0]) for event, index in matched if event["phase"] == phase][-3:]
        for side, target in zip(("l", "r"), PHASE_TARGETS[phase]):
            expected_dir = "1" if target > 0 else "0"
            valid = []
            en = signals["en_" + side]
            direction = signals["dir_" + side]
            for event, sample in samples:
                value = int(re.search(r"pwm1000" + side.upper() + r"=(-?\d+)", event["line"])[1])
                expected = abs(value) / 1000
                # STATUS is formatted after snapshotting, and CCR1 is preloaded.
                begin, end = sample - 1e6, sample + 0.5e6
                first = bisect_right(starts[side], begin)
                last = bisect_right(starts[side], end)
                observed = pwm[side][first:last]
                matching = [row for row in observed if abs(row[2] - expected) <= 0.003 and
                            en.at(row[0]) == "1" and direction.at(row[0]) == expected_dir]
                if matching:
                    valid.append((expected, matching))
                    wave_rows.extend((phase, side, t / 1e6, period / 1000, duty, expected)
                                     for t, period, duty in matching)
            all_cycles = [row for _, matching in valid for row in matching]
            frequency = [1e9 / period for _, period, _ in all_cycles]
            check(f"{phase}_{side}_pwm_dir",
                  len(valid) == len(samples) == 3 and all(19800 <= hz <= 20200 for hz in frequency),
                  {"samples_matched": len(valid), "samples": len(samples), "direction": expected_dir,
                   "frequency_hz": stats(frequency) if frequency else None,
                   "duty": stats([row[2] for row in all_cycles]) if all_cycles else None})
    csv_file(output, "pwm-period.csv",
             ("phase", "motor", "sim_ms", "period_us", "duty", "status_duty"), wave_rows)

    pre = [i for event, i in matched if event["phase"] == "timeout_start"]
    post = [i for event, i in matched if event["phase"] == "timeout_wait" and " fault=3 " in event["line"]]
    shut = {}
    if pre and post and pre[-1] > 0 and lines[pre[-1] - 1][2] == "OK":
        ack = lines[pre[-1] - 1][0]
        end = lines[post[0]][0]
        drops = []
        pwm_stopped = []
        for side in ("l", "r"):
            gate = signals["en_" + side]
            edges = list(gate.span(ack, end))
            if gate.at(ack) == "1" and len(edges) == 1 and edges[0][1] == "0":
                cut = edges[0][0]
                drops.append(cut)
                pwm = signals["pwm_" + side]
                pwm_stopped.append(pwm.at(cut + 50_000) == "0" and not
                                   any(value == "1" for _, value in pwm.span(cut + 50_000, end)))
        if len(drops) == 2:
            shut = {"ack_to_gate_ms": [(t - ack) / 1e6 for t in drops],
                    "gate_skew_us": abs(drops[0] - drops[1]) / 1000,
                    "gate_cut_ms": drops[0] / 1e6, "pwm_stopped": all(pwm_stopped)}
    passed = bool(shut) and all(498 <= ms <= 513 for ms in shut["ack_to_gate_ms"]) and \
        shut["gate_skew_us"] <= 1 and shut["pwm_stopped"]
    check("timeout_gates_and_pwm", passed, shut)
    disabled = [lines[i][0] for event, i in matched if event["phase"] == "disable"]
    stops = [signals[name].at(disabled[-1]) for name in SIGNALS[1:5]] if disabled else []
    check("disable_gates_and_pwm", stops == ["0"] * 4, dict(zip(SIGNALS[1:5], stops)))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vcd", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="Directory containing uart.jsonl")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    results = analyse(read_vcd(args.vcd), args.output / "uart.jsonl", args.output)
    report = json.dumps(results, indent=2) + "\n"
    (args.output / "vcd-results.json").write_text(report, encoding="utf-8")
    print(report, end="")
    return int(any(item["result"] == "FAIL" for item in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
