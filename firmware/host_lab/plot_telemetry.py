"""Plot SmartDrive host lab telemetry and print experiment metrics."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

TITLES = {
    "step_load": "Açık çevrim ve PI · 50 RPM adımı ve yük değişimi",
    "modes": "P, PI ve PID · aynı 50 RPM hedefi",
    "reverse": "İki bağımsız motor · sol motor yön değiştiriyor",
    "saturation": "PWM doyumu · erişilemeyen 80 RPM hedefi",
    "encoder_fault": "Encoder arızası · reset, enable ve yeni komut",
    "timeout": "Komut kesintisi · 500 ms timeout ve yeniden etkinleştirme",
}
LABELS = {"open": "Açık çevrim", "left": "Sol", "right": "Sağ"}
NUMERIC_FIELDS = ("time_s", "reference_rpm", "target_rpm", "measured_rpm", "model_rpm", "pwm")


def read_channels(path):
    """Group ordered CSV rows by motor or control mode."""
    channels = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            row.update({field: float(row[field]) for field in NUMERIC_FIELDS})
            channels[row["channel"]].append(row)
    return channels


def speed_metrics(rows, end):
    """Compute 10–90% rise, overshoot and late error against the 50 RPM target."""
    active = [row for row in rows if 0.5 <= row["time_s"] < end]
    t10 = next((row["time_s"] for row in active if row["model_rpm"] >= 5), None)
    t90 = next((row["time_s"] for row in active if row["model_rpm"] >= 45), None)
    rise = "—" if t10 is None or t90 is None else f"{t90 - t10:.2f} s"
    overshoot = max(0, max(row["model_rpm"] for row in active) - 50)
    tail = mean(row["model_rpm"] for row in active if row["time_s"] >= end - 0.4)
    return f"rise {rise}, overshoot {overshoot:.2f} RPM, late error {50 - tail:.2f} RPM"


def print_metrics(scenario, channels):
    """Print metrics for the behavior emphasized by the scenario."""
    for name, rows in channels.items():
        prefix = f"{scenario}/{name}"
        if scenario in ("step_load", "modes"):
            print(prefix, speed_metrics(rows, 3.0 if scenario == "step_load" else 5.5))
        if scenario == "step_load":
            tail = mean(row["model_rpm"] for row in rows if 5.1 <= row["time_s"] < 5.5)
            print(prefix, f"loaded late speed {tail:.2f} RPM")
        elif scenario == "reverse":
            reversed_at = next((row["time_s"] for row in rows
                                if row["time_s"] >= 2.5 and row["pwm"] < 0), None)
            print(prefix, f"first negative PWM at or after 2.5 s: {reversed_at}")
        elif scenario == "saturation":
            saturated = sum(abs(row["pwm"]) == 1.0 for row in rows)
            print(prefix, f"{saturated * .01:.2f} s at 100% duty")
        elif scenario in ("encoder_fault", "timeout"):
            fault = next(row for row in rows if row["state"] == "fault")
            stopped = next(row for row in rows if row["time_s"] >= fault["time_s"]
                           and abs(row["model_rpm"]) < 1)
            print(prefix, f"fault at {fault['time_s']:.2f} s, PWM {fault['pwm']:+.2f}, "
                          f"|RPM| < 1 after {stopped['time_s'] - fault['time_s']:.2f} s")


def draw(scenario, channels, output):
    """Save one figure with speed and signed PWM on the same time axis."""
    from matplotlib import pyplot as plt

    fig, (speed_ax, pwm_ax) = plt.subplots(2, 1, sharex=True, figsize=(8.4, 4.8),
                                          layout="constrained")
    fig.suptitle(TITLES[scenario], fontsize=13, fontweight="bold")
    for index, (channel, rows) in enumerate(channels.items()):
        label = LABELS.get(channel, channel.upper())
        color = ("#006b77", "#bc5300", "#6448a7")[index]
        t = [row["time_s"] for row in rows]
        if index == 0 or scenario == "reverse":
            ref_label = f"{label} hedefi" if scenario == "reverse" else "Deney hedefi"
            speed_ax.step(t, [row["reference_rpm"] for row in rows], where="post",
                          color=color if scenario == "reverse" else "#59616c",
                          linestyle="--", alpha=.6, linewidth=1.2, label=ref_label)
        speed_ax.plot(t, [row["model_rpm"] for row in rows], color=color,
                      linewidth=1.8, label=label)
        if len(channels) == 1 or scenario == "step_load" and channel == "pi":
            speed_ax.plot(t, [row["measured_rpm"] if row["feedback_valid"] == "1" else float("nan")
                              for row in rows], color=color, alpha=.56, linewidth=.7,
                          linestyle=":", label="Encoder ölçümü")
        pwm_ax.step(t, [100 * row["pwm"] for row in rows], where="post", color=color, label=label)
        faults = [row["time_s"] for row in rows if row["state"] == "fault"]
        if faults:
            for ax in (speed_ax, pwm_ax):
                ax.axvspan(faults[0], faults[-1] + 0.01, color="#c02b45", alpha=.12)
            speed_ax.text((faults[0] + faults[-1]) / 2, .07, "FAULT",
                          ha="center", transform=speed_ax.get_xaxis_transform(), color="#a51632")
    if scenario in ("step_load", "saturation"):
        event_at = 3.0 if scenario == "step_load" else 4.0
        for ax in (speed_ax, pwm_ax):
            ax.axvline(event_at, color="#59616c", linestyle=":", linewidth=1.1)
    speed_ax.set_ylabel("Hız (RPM)")
    pwm_ax.set(ylabel="İşaretli PWM (%)", xlabel="Simülasyon zamanı (s)", ylim=(-108, 108))
    speed_ax.legend(loc="best", fontsize=8, ncols=2)
    for ax in (speed_ax, pwm_ax):
        ax.grid(True, color="#e2e7eb", linewidth=.75)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(output / f"{scenario}.png", dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("telemetry", type=Path)
    parser.add_argument("figures", type=Path)
    args = parser.parse_args()
    args.figures.mkdir(parents=True, exist_ok=True)
    for scenario in TITLES:
        channels = read_channels(args.telemetry / f"{scenario}.csv")
        print_metrics(scenario, channels)
        draw(scenario, channels, args.figures)


if __name__ == "__main__":
    main()
