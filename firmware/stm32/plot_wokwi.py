"""Plot captured SmartDrive UART telemetry and VCD measurements as PNG files."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def save(figure, path):
    figure.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def telemetry(output):
    data = rows(output / "status.csv")
    if not data:
        raise ValueError("STATUS CSV contains no measurements")
    first_tick = int(data[0]["ticks"])
    time = [(int(row["ticks"]) - first_tick) / 100 for row in data]
    fig, (rpm, pwm, timing) = plt.subplots(3, 1, sharex=True, figsize=(11, 8),
                                           layout="constrained")
    for side, color, label in (("L", "tab:blue", "Sol"), ("R", "tab:orange", "Sağ")):
        target = [float(row[f"target_{side.lower()}_rpm"]) if row[f"target_{side.lower()}_rpm"]
                  else float("nan") for row in data]
        rpm.plot(time, [int(row["rpm10" + side]) / 10 for row in data], color=color, label=label)
        rpm.step(time, target, where="post", ls="--", color=color, alpha=.5, label=label + " hedef")
        pwm.plot(time, [int(row["pwm1000" + side]) / 10 for row in data], color=color, label=label)
    for key, label in (("min_us", "En kısa periyot"), ("max_us", "En uzun periyot"),
                       ("work_us", "En uzun çalışma süresi")):
        timing.plot(time, [float(row[key]) for row in data], label=label)
    for ax, label in zip((rpm, pwm, timing), ("Hız (RPM)", "İşaretli PWM (%)", "Süre (µs)")):
        for t, row in zip(time, data):
            if row["fault"] != "0":
                ax.axvline(t, color="tab:red", alpha=.12)
        ax.set_ylabel(label)
        ax.grid(alpha=.25)
        ax.legend(loc="best", ncol=2)
    rpm.set_title("Wokwi UART telemetrisi")
    timing.set_xlabel("İlk STATUS'a göre simülasyon süresi (tick × 10 ms)")
    save(fig, output / "rpm-pwm-timing.png")


def logic(output):
    period = rows(output / "control-period.csv")
    fig, ax = plt.subplots(figsize=(10, 3.8), layout="constrained")
    ax.plot([float(row["sim_ms"]) / 1000 for row in period],
            [float(row["period_us"]) for row in period], lw=.7)
    ax.axhline(10000, color="black", linestyle="--", lw=.8)
    ax.set(xlabel="Simülasyon süresi (s)", ylabel="Ardışık PA5 kenarları (µs)",
           title="Logic analyzer · TIM14 kontrol periyodu")
    ax.grid(alpha=.25)
    save(fig, output / "control-period.png")

    data = rows(output / "pwm-period.csv")
    if data:
        fig, (frequency, duty) = plt.subplots(2, 1, sharex=True, figsize=(10, 5.6),
                                              layout="constrained")
        for side, color, label in (("l", "tab:blue", "Sol"), ("r", "tab:orange", "Sağ")):
            samples = [row for row in data if row["motor"] == side]
            t = [float(row["sim_ms"]) / 1000 for row in samples]
            frequency.scatter(t, [1000 / float(row["period_us"]) for row in samples],
                              s=4, color=color, label=label)
            duty.scatter(t, [100 * float(row["duty"]) for row in samples], s=4, color=color,
                         label=label)
        frequency.axhline(20, color="black", linestyle="--", lw=.8)
        frequency.set(ylabel="PWM (kHz)", title="Logic analyzer · PWM frekansı ve görev oranı")
        duty.set(xlabel="Simülasyon süresi (s)", ylabel="Görev oranı (%)")
        for ax in (frequency, duty):
            ax.grid(alpha=.25)
            ax.legend()
        save(fig, output / "pwm.png")

    result = json.loads((output / "vcd-results.json").read_text(encoding="utf-8"))
    cut = result["timeout_gates_and_pwm"]["detail"]
    if cut:
        changes = rows(output / "motor-gpio.csv")
        center = cut["gate_cut_ms"]
        fig, axes = plt.subplots(2, 1, figsize=(9, 4.5), sharex=True, layout="constrained")
        for ax, name, label in zip(axes, ("en_l", "en_r"), ("Sol EN", "Sağ EN")):
            samples = [(float(row["sim_ms"]) - center, int(row["value"])) for row in changes
                       if row["signal"] == name and row["value"] in ("0", "1")]
            before = next(value for t, value in reversed(samples) if t <= -25)
            window = [(-25, before)] + [(t, value) for t, value in samples if -25 < t < 25]
            window.append((25, window[-1][1]))
            ax.step(*zip(*window), where="post")
            ax.set(ylabel=label, yticks=[0, 1], ylim=(-.15, 1.15))
            ax.grid(alpha=.25)
        axes[0].set_title("Logic analyzer · Timeout'ta ortak çıkış kesimi")
        axes[-1].set_xlabel("Sol EN düşen kenarına göre süre (ms)")
        save(fig, output / "timeout-en.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory containing capture CSVs")
    args = parser.parse_args()
    telemetry(args.output)
    if (args.output / "vcd-results.json").exists():
        logic(args.output)


if __name__ == "__main__":
    main()
