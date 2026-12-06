#!/usr/bin/env python3
"""s7_plots.py - figures from results_s3.json, results_s4.json, results_s5.json (no new computation)."""
from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


def fig_success(s3):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, which in zip(axes, ("ml", "tau_ok")):
        for key, d in sorted(s3.items(), key=lambda kv: (kv[1]["r"], kv[1]["m"])):
            sd = d["success_dstar"]
            ls = "-" if d["m"] == 4 else "--"
            ax.plot(sd["N"], sd[which], ls, label=f"r={d['r']} m={d['m']}")
        ax.set_xscale("log")
        ax.set_xlabel("shots N (joint (u,v) samples, noiseless)")
        ax.set_title({"ml": "ML argmax success, key d*", "tau_ok": "tau_cert rule: declared and correct, key d*"}[which])
        ax.axhline(0.9, color="gray", lw=0.5)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("success probability (200 trials)")
    axes[1].legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "fig_success_vs_shots.png"), dpi=130)


def fig_noise(s4):
    fig, ax = plt.subplots(figsize=(7, 5))
    for key, d in sorted(((k, v) for k, v in s4.items() if k.startswith("r")), key=lambda kv: (kv[1]["r"], kv[1]["m"])):
        if not key.startswith("r"):
            continue
        rows = [x for x in d["rows"] if x["N90_gauss_union_upper"] != float("inf") and x["N90_gauss_union_upper"] < 1e30]
        if not rows:
            continue
        F = [x["F"] for x in rows]
        N = [x["N90_gauss_union_upper"] for x in rows]
        ax.plot(F, N, "o-" if d["m"] == 4 else "s--", ms=3, label=f"r={d['r']} m={d['m']}")
    ax.axhline(35328, color="k", lw=0.8, ls=":")
    ax.text(0.0035, 35328 * 1.3, "JOB-10 shots per curve (35,328)", fontsize=7)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("global depolarising visibility F")
    ax.set_ylabel("N90 (tau_cert rule, CLT union bound)")
    ax.legend(fontsize=6, ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "fig_n90_vs_F.png"), dpi=130)


def fig_dark(s5):
    rs, frac, c1, c2, c3 = [], [], [], [], []
    for k, v in s5["symmetric_m4_and_mc"].items():
        if v["m"] != 4:
            continue
        rs.append(v["r"]); frac.append(v["frac_dark"])
        c1.append(v.get("ceiling_1run_s=(1)=#signatures/(r-1)", None))
        c2.append(v.get("ceiling_2run_s=(1,16)=#signatures/(r-1)", None))
        c3.append(v.get("ceiling_3run_s=(1,8,64)=#signatures/(r-1)", None))
    fig, ax = plt.subplots(figsize=(7, 4.5))
    x = range(len(rs))
    ax.bar([i - 0.3 for i in x], frac, 0.2, label="dark keys (P uniform), 1 run")
    ax.bar([i - 0.1 for i in x], c1, 0.2, label="ceiling 1 run")
    ax.bar([i + 0.1 for i in x], c2, 0.2, label="ceiling 2 runs s=(1,16)")
    ax.bar([i + 0.3 for i in x], c3, 0.2, label="ceiling 3 runs s=(1,8,64)")
    ax.set_xticks(list(x)); ax.set_xticklabels([f"r={r}" for r in rs])
    ax.set_ylabel("fraction of keys")
    ax.set_title("4-bit registers (16 bins), joint (u,v) data, N -> infinity, noiseless")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "fig_dark_keys_m4.png"), dpi=130)


if __name__ == "__main__":
    fig_success(load("results_s3.json"))
    fig_noise(load("results_s4.json"))
    fig_dark(load("results_s5.json"))
    print("wrote fig_success_vs_shots.png, fig_n90_vs_F.png, fig_dark_keys_m4.png")
