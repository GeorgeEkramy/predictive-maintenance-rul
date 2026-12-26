"""Draw the figures in docs/figures from the real data and the measured results in artifacts/.

python -m foresight_ml.figures --cmapss data/raw/cmapss --fleet data/raw/fleet \
    --tools data/raw/ai4i/ai4i2020.csv --cwru data/raw/cwru --metro data/raw/metropt

Every data folder is optional: the figures that need a missing one are left as they are.
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[2]
# Blue and red pass the colour-blindness checks together; grey carries everything that is context.
BLUE, RED, GREY, INK, MUTED, GRID = "#257de0", "#d93a3f", "#b9c0cc", "#161b26", "#545e70", "#e4e7ee"
DIVERGING = LinearSegmentedColormap.from_list("blue_grey_red", [BLUE, "#f1f1ef", RED])


def style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "figure.facecolor": "white",
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": GRID,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "legend.frameon": False,
            "lines.linewidth": 2,
        }
    )


def save(figure, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / f"{name}.png", metadata={"Software": None})
    plt.close(figure)


def metrics(name: str, file: str = "meta.json") -> dict:
    values = json.loads((ROOT / "artifacts" / name / file).read_text(encoding="utf-8"))
    return values.get("metrics", values)


def heatmap(axes, frame: pd.DataFrame, title: str) -> None:
    table = frame.corr(numeric_only=True)
    axes.imshow(table, cmap=DIVERGING, vmin=-1, vmax=1)
    axes.set_xticks(range(len(table)), table.columns, rotation=45, ha="right")
    axes.set_yticks(range(len(table)), table.columns)
    axes.set_title(title)
    for (row, column), value in np.ndenumerate(table.to_numpy()):
        if abs(value) >= 0.1:
            colour = "white" if abs(value) > 0.6 else INK
            axes.text(column, row, f"{value:.1f}", ha="center", va="center", fontsize=8, color=colour)


def bars(axes, names: list[str], series: dict, title: str, top: float = 1.0, form="{:.0%}") -> None:
    """Grouped bars with the value on each, so the colour is never the only way to read them."""
    width = 0.8 / len(series)
    for place, ((label, values), colour) in enumerate(zip(series.items(), (BLUE, GREY, RED), strict=False)):
        x = np.arange(len(names)) + (place - (len(series) - 1) / 2) * width
        drawn = axes.bar(x, values, width * 0.92, label=label, color=colour)
        axes.bar_label(drawn, [form.format(v) for v in values], padding=2, fontsize=8, color=INK)
    axes.set_xticks(range(len(names)), names)
    axes.set_ylim(0, top * 1.15)
    axes.set_yticks([])
    axes.spines.left.set_visible(False)
    axes.set_title(title)
    if len(series) > 1:
        axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncols=len(series))


def disks(folder: Path) -> None:
    found = metrics("disks")
    figure, (left, right) = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained")
    model, rule = found["model"], found["rule_of_thumb"]
    rows = {
        "rule of thumb": rule,
        "model: watch": model["watch"],
        "model: high": model["high"],
    }
    bars(
        left,
        list(rows),
        {
            "failing readings caught": [r["failing_readings_flagged"] for r in rows.values()],
            "healthy readings flagged": [r["healthy_readings_flagged"] for r in rows.values()],
        },
        "Hard disks: what is caught, and at what cost",
    )
    calibration = found["calibration"]
    said, happened = [c["said"] for c in calibration], [c["happened"] for c in calibration]
    right.plot([1e-4, 0.3], [1e-4, 0.3], color=GREY, linestyle="--", label="a true percentage")
    right.plot(said, happened, color=BLUE, marker="o", markersize=8, label="the model, on unseen months")
    right.set(xscale="log", yscale="log", xlabel="chance the model gave", ylabel="share that did fail")
    for axis in (right.xaxis, right.yaxis):
        axis.set_major_formatter(lambda v, _: f"{v:.2%}".rstrip("%").rstrip("0").rstrip(".") + "%")
    right.set_title("Are the percentages true?")
    right.legend()
    save(figure, folder, "disks")


def bearings_measured(folder: Path) -> None:
    held = metrics("bearings")["held_out_fault_size"]
    figure, axes = plt.subplots(figsize=(7, 4), layout="constrained")
    bars(
        axes,
        [f"{h['fault_size_mils'] / 1000:.3f} inch" for h in held],
        {
            "damaged or healthy": [h["faulty_or_not"] for h in held],
            "which part": [h["which_part"] for h in held],
        },
        "Bearings: tested on a damage size it never saw",
    )
    save(figure, folder, "bearings")


def machines(folder: Path) -> None:
    fleet, tools = metrics("fleet"), metrics("tools")
    figure, (left, right) = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained")
    bars(
        left,
        [f"component {i}" for i in range(1, 5)],
        {
            "warned a day or less ahead": [v["failures_warned"] / v["failures"] for v in fleet.values()],
            "alarms that were right": [v["precision"] for v in fleet.values()],
        },
        "Machine fleet (simulated data)",
    )
    kinds = ("failure", "heat", "power", "overstrain")
    bars(
        right,
        ["any failure", "heat", "power", "overstrain"],
        {
            "failures caught": [tools[k]["recall"] for k in kinds],
            "alarms that were right": [tools[k]["precision"] for k in kinds],
        },
        "Machine tool (synthetic data)",
    )
    save(figure, folder, "fleet-and-tools")


def anomalies(folder: Path) -> None:
    each = metrics("anomaly", "metrics.json")["each"]
    figure, axes = plt.subplots(figsize=(8, 3.8), layout="constrained")
    names = [f"failure {i + 1}" for i in range(len(each))]
    hours = [e["warning_hours"] for e in each]
    drawn = axes.barh(names, hours, color=[BLUE if h > 0 else RED for h in hours])
    labels = [f"{h:.1f} h early" if h > 0 else f"{-h:.1f} h late" for h in hours]
    axes.bar_label(drawn, labels, padding=4, fontsize=8)
    axes.axvline(0, color=INK, linewidth=1)
    axes.invert_yaxis()
    axes.set_xlim(min(hours) - 7, max(hours) + 6)
    axes.set_xlabel("alarm already on for this many hours when the failure began (red: it came after)")
    axes.set_title("Any machine log: six failures it was never shown")
    save(figure, folder, "anomalies")


def engines(folder: Path) -> None:
    found = metrics("engines")["test"]["mixture"]
    names = list(found)
    figure, axes = plt.subplots(figsize=(8, 4), layout="constrained")
    values = {n: [found[s][n] for s in names] for n in ("rmse", "rmse_clipped")}
    bars(
        axes,
        names,
        {"against the true life": values["rmse"], "against the capped life": values["rmse_clipped"]},
        "Jet engines: typical error in flights, on NASA's test engines",
        top=max(values["rmse"]),
        form="{:.1f}",
    )
    save(figure, folder, "engines")


def engine_models(folder: Path) -> None:
    """Why the engine answer is a blend: each model alone against the three together."""
    found = metrics("engines")
    names = {
        "trees": "trees",
        "cnn": "convolution net",
        "gru": "recurrent net",
        "mixture": "blend of the three",
    }
    test = found["test"]
    mean = [float(np.mean([part["rmse_clipped"] for part in test[n].values()])) for n in names]
    figure, axes = plt.subplots(figsize=(8, 4), layout="constrained")
    cross = [found["cv_rmse"][n] for n in names]
    bars(
        axes,
        list(names.values()),
        {"cross-validation": cross, "NASA's test engines": mean},
        "Jet engines: error in flights, lower is better",
        top=max(cross + mean),
        form="{:.1f}",
    )
    save(figure, folder, "engine-models")


def planner(folder: Path) -> None:
    """The example record a visitor tries: how many parts survive, and what each replacement age costs."""
    from foresight_ml.lifetimes import weibull

    record = pd.read_csv(ROOT / "frontend" / "public" / "examples" / "parts.csv")
    life = weibull.fit(record.age.to_numpy(float), (record.failed == "yes").to_numpy())
    planned, failure = 200, 1500  # the costs the example page fills in
    ages = np.linspace(1, life.age_when(0.99), 600)
    alive = life.survival(ages)
    used = np.cumsum(alive) * (ages[1] - ages[0]) + ages[0]
    rate = (planned * alive + failure * (1 - alive)) / used
    best = weibull.plan(life, planned, failure).replace_at
    figure, (left, right) = plt.subplots(1, 2, figsize=(9, 3.4))
    left.plot(ages, alive * 100, color=BLUE)
    left.set_title("Parts still working, %")
    right.plot(ages, rate, color=BLUE)
    right.axhline(failure / life.mean(), color=GREY, linestyle="--", label="waiting for the failure")
    right.set_title("Cost per hour by replacement age")
    right.set_ylim(0, failure / life.mean() * 2)
    right.legend()
    for axes in (left, right):
        axes.axvline(best, color=RED, linestyle=":", linewidth=1.5)
        axes.set_xlabel("age, hours")
    right.annotate(f"cheapest: {best:,.0f} h", (best, rate.min()), (8, -14), textcoords="offset points")
    save(figure, folder, "planner")


def engine_data(data: Path, folder: Path) -> None:
    from .engines.data import SENSORS, Regimes, load

    train, _, _ = load(data, 125)
    _, scores = (regimes := Regimes.fit(train)).apply(train)
    frame = pd.DataFrame(scores, columns=regimes.sensors)
    frame["life left"] = train.groupby("engine").cycle.transform("max") - train.cycle
    figure, axes = plt.subplots(figsize=(10, 8.4), layout="constrained")
    heatmap(axes, frame, "Jet engines: how the sensors move together and with the life left")
    save(figure, folder, "engine-correlation")

    moving = frame.corr()["life left"].drop("life left").abs().sort_values(ascending=False).index[:3]
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.4), layout="constrained")
    for axis, sensor in zip(axes, moving, strict=True):
        by_life = frame.groupby("life left")[sensor]
        middle, low, high = by_life.median(), by_life.quantile(0.1), by_life.quantile(0.9)
        near = middle.index <= 250
        axis.fill_between(middle.index[near], low[near], high[near], color=BLUE, alpha=0.2, linewidth=0)
        axis.plot(middle.index[near], middle[near], color=BLUE)
        axis.invert_xaxis()
        axis.set(title=f"sensor {SENSORS.index(sensor) + 1}", xlabel="flights left")
    axes[0].set_ylabel("distance from normal")
    save(figure, folder, "engine-wear")


def fleet_data(data: Path, folder: Path) -> None:
    from .fleet.features import COMPONENTS, FEATURES
    from .fleet.train import labelled

    table = labelled(data, 24)
    frame = table[[*FEATURES, *COMPONENTS]] if set(COMPONENTS) <= set(table) else table[FEATURES]
    figure, axes = plt.subplots(figsize=(12, 10.5), layout="constrained")
    heatmap(axes, frame, "Machine fleet: the model's inputs")
    save(figure, folder, "fleet-correlation")


def tool_data(path: Path, folder: Path) -> None:
    from .tools.train import load

    frame = load(path)
    figure, axes = plt.subplots(figsize=(8, 7), layout="constrained")
    heatmap(axes, frame, "Machine tool: readings and failures")
    save(figure, folder, "tool-correlation")


def vibration(data: Path, folder: Path) -> None:
    from .bearings.data import read
    from .bearings.features import RATE, envelope_spectrum

    figure, axes = plt.subplots(2, 2, figsize=(12, 5.6), layout="constrained")
    for row, (number, name, colour) in enumerate(((97, "healthy", BLUE), (105, "damaged inner ring", RED))):
        signal, rpm = read(data, number)
        part = signal[: RATE // 5]
        axes[row, 0].plot(np.arange(len(part)) / RATE, part, color=colour, linewidth=0.6)
        axes[row, 0].set_title(f"{name}: the vibration")
        hz, level = envelope_spectrum(signal[: RATE * 5])
        shown = hz <= 400
        axes[row, 1].plot(hz[shown], level[shown], color=colour, linewidth=0.9)
        axes[row, 1].set_title(f"{name}: how often it knocks ({rpm:.0f} rpm)")
    top = max(axes[r, 1].get_ylim()[1] for r in (0, 1))
    swing = max(abs(v) for r in (0, 1) for v in axes[r, 0].get_ylim())
    for r in (0, 1):
        axes[r, 1].set_ylim(0, top)
        axes[r, 0].set_ylim(-swing, swing)
    axes[1, 0].set_xlabel("seconds")
    axes[1, 1].set_xlabel("knocks per second (Hz)")
    save(figure, folder, "vibration")


def log_data(data: Path, folder: Path) -> None:
    from .anomaly.detect import detect
    from .anomaly.evaluate import SECONDS_PER_ROW, warning_hours

    path = sorted(data.glob("*.csv"))[3]
    log = pd.read_csv(path)
    truth = log.pop("Label").to_numpy().astype(bool)
    healthy = int(path.stem.split("_tr_")[1].split("_")[0])
    found = detect(log, healthy)
    start = int(np.argmax(truth))
    hours = (np.arange(len(truth)) - start) * SECONDS_PER_ROW / 3600
    figure, axes = plt.subplots(figsize=(12, 3.6), layout="constrained")
    tested = np.arange(len(truth)) >= healthy
    axes.plot(hours[tested], found.score[tested], color=BLUE, linewidth=0.8, label="distance from normal")
    axes.axhline(found.level, color=MUTED, linestyle=":", linewidth=1, label="alarm level")
    axes.axvspan(0, hours[truth][-1], color=RED, alpha=0.15, label="the failure")
    lead = warning_hours(found.alarm, start)
    axes.axvline(-lead, color=INK, linestyle="--", linewidth=1, label=f"the alarm comes on, {lead} h before")
    axes.set(yscale="log", xlabel="hours from the start of the failure")
    axes.set_title("A compressor's air leak, as the detector saw it")
    axes.legend(loc="upper left", ncols=4, fontsize=8)
    save(figure, folder, "log-example")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("cmapss", "fleet", "tools", "cwru", "metro"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures")
    args = parser.parse_args()
    style()
    for draw in (disks, bearings_measured, machines, anomalies, planner):
        draw(args.out)
    if (ROOT / "artifacts" / "engines" / "meta.json").exists():
        engines(args.out)
        engine_models(args.out)
    for data, draw in (
        (args.cmapss, engine_data),
        (args.fleet, fleet_data),
        (args.tools, tool_data),
        (args.cwru, vibration),
        (args.metro, log_data),
    ):
        if data:
            draw(data, args.out)


if __name__ == "__main__":
    main()
