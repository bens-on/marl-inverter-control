"""Figures for the report notebook; reads frozen results, never trains or tests."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

LABELS = {
    "unity": "Unity PF",
    "volt_var": "Volt–VAR",
    "volt_watt": "Volt–Watt",
    "combined": "Combined",
    "tuned_combined": "Tuned combined",
    **{f"fixed_q_{q:+.1f}": f"Fixed Q {q:+.1f}" for q in (-1.0, -0.5, 0.0, 0.5, 1.0)},
    **{f"learned_{s}": f"Learned {s}" for s in (469, 470, 471)},
}


def save(fig, root, name):
    plt.show()
    plt.close(fig)


def profiles(root, manifest):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for ax, family in zip(
        axes.flat, ("sunny", "cloudy", "high_demand", "uneven_households")
    ):
        day = next(
            d
            for d in manifest["days"]
            if d["family"] == family and d["id"] in manifest["splits"]["training"]
        )
        samples = day["samples"]
        hours = np.arange(len(samples)) * 0.5
        ax.plot(
            hours,
            [sum(x["load_kw"]) for x in samples],
            color="#334155",
            label="Total demand",
        )
        other = ax.twinx()
        other.plot(
            hours,
            [np.mean(x["irradiance_kw_m2"]) for x in samples],
            color="#b45309",
            label="Mean irradiance",
        )
        ax.set(
            title=day["id"],
            xlabel="Local hour (h)",
            ylabel="Total household demand (kW)",
        )
        other.set_ylabel("Mean irradiance (kW/m²)")
        other.set_ylim(0, 1.2)
        ax.set_ylim(0, 75)
        if ax is axes[0, 0]:
            handles = ax.get_lines() + other.get_lines()
            ax.legend(
                handles, [h.get_label() for h in handles], fontsize=8, loc="upper left"
            )
    fig.suptitle(
        "Figure 1. Synthetic input examples: first training day in each family"
    )
    save(fig, root, "01_profiles")


def architecture(root):
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.set(xlim=(0, 12), ylim=(0, 8))
    ax.axis("off")

    def box(x, y, w, h, text, color="#f1f5f9"):
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=.12",
                facecolor=color,
                edgecolor="#475569",
            )
        )
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=10)

    def arrow(a, b, style="-"):
        ax.annotate(
            "",
            xy=b,
            xytext=a,
            arrowprops=dict(arrowstyle="->", color="#334155", linestyle=style, lw=1.5),
        )

    box(
        0.3,
        6.4,
        3,
        1,
        "Synthetic day inputs\nHousehold demand [kW]\nIrradiance [kW/m²], clock",
    )
    box(
        4.4,
        6.4,
        3.2,
        1,
        "OpenDSS feeder\nApply current inputs with\npreceding inverter settings",
    )
    box(
        8.7,
        6.4,
        3,
        1,
        "Local observations × 12\nVoltage, available AC, load,\nprevious P/Q, clock, identity",
    )
    box(
        8.7,
        3.9,
        3,
        1.2,
        "Shared local actor\n19 → 64 → 64 → 2\nP fraction / Q fraction\nNo remote measurements",
        "#e0e7ff",
    )
    box(
        4.4,
        3.9,
        3.2,
        1.2,
        "Inverter capability mapping\nRequested P [kW], Q [kvar]\nAC solve and measured delivery",
    )
    box(
        0.3,
        3.9,
        3,
        1.2,
        "Engineering evaluation\nVoltage [pu], loading [pu]\nCurtailment and losses [kWh]",
    )
    box(
        4.4,
        0.6,
        3.2,
        1.4,
        "Centralized critic: training only\nAll observations + loading\n229 → 96 → 64 → 1\nValue → shared advantage",
        "#fef3c7",
    )
    box(
        8.7,
        0.6,
        3,
        1.4,
        "PPO policy update\nShared reward and advantage\nClipped per-agent likelihood\nNo critic needed at execution",
        "#fef3c7",
    )
    arrow((3.45, 6.9), (4.25, 6.9))
    arrow((7.75, 6.9), (8.55, 6.9))
    arrow((10.2, 6.25), (10.2, 5.25))
    arrow((8.55, 4.5), (7.75, 4.5))
    arrow((4.25, 4.5), (3.45, 4.5))
    arrow((6, 5.25), (6, 6.25))
    ax.text(5.9, 5.72, "next interval", ha="right", fontsize=9)
    ax.plot([8.1, 8.1, 6], [6.9, 2.65, 2.65], ls="--", color="#334155", lw=1.5)
    arrow((6, 2.65), (6, 2.15), "--")
    ax.text(6.7, 2.82, "Stored global state", fontsize=9)
    arrow((3.45, 3.75), (4.25, 1.7), "--")
    ax.text(3.25, 2.55, "Reward", fontsize=9)
    arrow((7.75, 1.3), (8.55, 1.3), "--")
    arrow((10.2, 2.15), (10.2, 3.75), "--")
    ax.text(
        0.35,
        1.3,
        "Solid arrows: execution flow\nDashed arrows: training only\nDiagram is a control workflow,\nnot the electrical feeder topology.",
        fontsize=10,
        va="center",
    )
    ax.set_title(
        "Figure 2. Mapping centralized training and local execution to inverter control",
        pad=12,
    )
    fig.tight_layout()
    save(fig, root, "02_architecture")


def result_table(summary):
    rows = []
    for key, r in summary["summaries"].items():
        rows.append(
            {
                "Controller": LABELS[key],
                "Voltage violations (h)": r["violation_hours"],
                "Transformer overload (h)": r["overload_hours"],
                "Either violation (h)": r["constraint_violation_hours"],
                "Failed coverage (h)": r["failed_hours"],
                "Curtailment (kWh)": r["curtailed_kwh"],
                "Losses (kWh)": r["losses_kwh"],
            }
        )
    return pd.DataFrame(rows).set_index("Controller")


def results_figures(root, data):
    keys = [
        "unity",
        "volt_var",
        "volt_watt",
        "combined",
        "tuned_combined",
        data["baseline_selection"]["selected_fixed"]["policy"],
    ] + [f"learned_{s}" for s in (469, 470, 471)]
    summaries = data["summaries"]
    labels = [LABELS[k] for k in keys]
    y = np.arange(len(keys))
    fig, ax = plt.subplots(figsize=(11, 6), layout="constrained")
    ax.barh(
        y - 0.18,
        [summaries[k]["violation_hours"] for k in keys],
        height=0.35,
        label="Voltage violations",
        color="#334155",
    )
    ax.barh(
        y + 0.18,
        [summaries[k]["overload_hours"] for k in keys],
        height=0.35,
        label="Transformer overload",
        color="#b45309",
    )
    ax.set(
        yticks=y,
        yticklabels=labels,
        xlabel="Interval duration with violation (h)",
        title="Figure 3. Final electrical violations across eight days",
    )
    ax.invert_yaxis()
    ax.legend()
    save(fig, root, "03_violations")
    keys = ["tuned_combined"] + [f"learned_{s}" for s in (469, 470, 471)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    for ax, metric, title in zip(
        axes,
        ["curtailed_kwh", "losses_kwh"],
        ["Curtailed solar energy", "Network losses"],
    ):
        values = [summaries[k][metric] for k in keys]
        bars = ax.bar(np.arange(4), values, color=["#0f766e"] + ["#4338ca"] * 3)
        ax.bar_label(bars, fmt="%.2f", padding=3)
        ax.set(
            xticks=np.arange(4),
            xticklabels=[LABELS[k] for k in keys],
            ylabel="Energy (kWh)",
            title=title,
            ylim=(0, max(values) * 1.18),
        )
        ax.tick_params(axis="x", rotation=20)
    fig.suptitle(
        "Figure 4. Energy comparison; electrical feasibility must be read alongside Figure 3"
    )
    save(fig, root, "04_energy")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    for seed, color in zip(("469", "470", "471"), ("#4338ca", "#0f766e", "#b45309")):
        h = data["training_diagnostics"][seed]["validation"]
        x = [r["update"] for r in h]
        axes[0].plot(
            x,
            [r["selection_score"][0] + r["selection_score"][1] for r in h],
            color=color,
            label=seed,
        )
        axes[1].plot(
            x,
            [
                (
                    r["selection_score"][3]
                    if sum(r["selection_score"][:2]) == 0
                    else np.nan
                )
                for r in h
            ],
            color=color,
            label=seed,
        )
        chosen = summaries[f"learned_{seed}"]["selected_update"]
        row = next(r for r in h if r["update"] == chosen)
        axes[1].scatter(
            [chosen],
            [row["selection_score"][3]],
            color=color,
            s=55,
            edgecolor="black",
            zorder=5,
        )
    axes[1].axhline(
        data["baseline_selection"]["selected_combined"]["summary"]["curtailed_kwh"],
        ls="--",
        color="black",
        label="Tuned local baseline",
    )
    axes[0].set(
        title="Validation failure or violation hours",
        ylabel="Duration across four days (h)",
        xlabel="PPO update",
    )
    axes[1].set(
        title="Curtailment at feasible validation checkpoints",
        ylabel="Curtailed energy across four days (kWh)",
        xlabel="PPO update",
    )
    for ax in axes:
        ax.legend(fontsize=8)
    fig.suptitle(
        "Figure 5. Validation curves; dots mark selected checkpoints; gaps omit unsafe energy results"
    )
    save(fig, root, "05_learning")
    keys = ["tuned_combined", "learned_469", "learned_470", "learned_471"]
    ids = data["final_day_ids"]
    values = np.array(
        [
            [
                next(r for r in data["day_summaries"][key] if r["day_id"] == day)[
                    "constraint_violation_hours"
                ]
                for day in ids
            ]
            for key in keys
        ]
    )
    fig, ax = plt.subplots(figsize=(12, 4.7), layout="constrained")
    im = ax.imshow(
        values, cmap="YlOrBr", vmin=0, vmax=max(values.max(), 1), aspect="auto"
    )
    ax.set(
        xticks=np.arange(len(ids)),
        xticklabels=ids,
        yticks=np.arange(4),
        yticklabels=[LABELS[k] for k in keys],
        xlabel="Held-out synthetic day",
        ylabel="Controller",
        title="Figure 6. Daily voltage-or-transformer violation duration",
    )
    ax.tick_params(axis="x", rotation=25)
    for i in range(4):
        for j in range(len(ids)):
            ax.text(
                j,
                i,
                f"{values[i,j]:g}",
                ha="center",
                va="center",
                color="white" if values[i, j] > values.max() * 0.6 else "black",
            )
    fig.colorbar(im, ax=ax, label="Violation duration (h)")
    save(fig, root, "06_daily")
