import json, numpy as np, torch, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import gat
from sim_core import TOPO

r = json.load(open("results.json"))
cal = json.load(open("calibration.json"))
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#999999", "axes.labelcolor": "#191919",
                     "xtick.color": "#666666", "ytick.color": "#666666",
                     "font.family": "DejaVu Sans"})
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GRAY, LGRAY, TXT, TXT2 = "#9a9a9a", "#cfcfcf", "#191919", "#666666"
PROP = "FedUGAT-RA (proposed)"

# ------------------------------------------------ Fig 1: P99 by load
algs = ["OSPF (min-hop)", "ECMP", "Dijkstra-mean (M/M/1)", "RA-KSP (M/M/1)",
        "Dijkstra-mean (FedGAT)", PROP, "RA-KSP (Oracle bound)"]
fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
for ax, L in zip(axes, ["low", "medium", "high"]):
    vals = [r[L][a]["p99"][0] for a in algs]; ci = [r[L][a]["p99"][1] for a in algs]
    y = np.arange(len(algs))[::-1]
    colors = [BLUE if a == PROP else (LGRAY if "Oracle" in a else GRAY) for a in algs]
    ax.barh(y, vals, xerr=ci, color=colors, height=0.62, edgecolor="white", linewidth=2,
            error_kw=dict(ecolor="#555555", lw=1, capsize=2))
    for yi, v, c in zip(y, vals, ci):
        ax.text(v + c + max(vals) * 0.02, yi, f"{v:.0f}", va="center", fontsize=9, color=TXT)
    ax.set_title(f"{L.capitalize()} load", color=TXT, fontsize=11, loc="left")
    ax.set_xlim(0, max(np.array(vals) + np.array(ci)) * 1.18)
    ax.xaxis.grid(True, color="#ececec"); ax.set_axisbelow(True)
    ax.set_xlabel("P99 end-to-end delay (ms)")
axes[0].set_yticks(np.arange(len(algs))[::-1]); axes[0].set_yticklabels(algs)
for t in axes[0].get_yticklabels():
    if t.get_text() == PROP: t.set_fontweight("bold"); t.set_color(BLUE)
fig.suptitle("Tail latency (P99) by routing scheme — NSFNET, 60 flows, 25 seeds, mean ± 95% CI",
             x=0.01, ha="left", fontsize=11.5, color=TXT)
fig.tight_layout(); fig.savefig("fig1_p99_by_load.png", dpi=180); plt.close(fig)

# ------------------------------------------------ Fig 2: CDF at high load
S = np.load("samples_high.npz")
series = [("OSPF (min-hop)", ORANGE, "-"), ("Dijkstra-mean (M/M/1)", YELLOW, "-"),
          ("Dijkstra-mean (FedGAT)", AQUA, "-"), (PROP, BLUE, "-"),
          ("RA-KSP (Oracle bound)", "#666666", "--")]
fig, ax = plt.subplots(figsize=(7.5, 4.2))
for name, c, ls in series:
    x = np.sort(S[name]); ccdf = 1 - np.arange(1, len(x) + 1) / len(x)
    n = len(x); idx = np.unique(np.r_[np.linspace(0, n - 1, 400), n - np.geomspace(1, n, 800)].astype(int).clip(0, n - 1))
    ax.plot(x[idx], ccdf[idx], color=c, lw=2, ls=ls, label=name)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(1e-4, 1)
ax.set_xlim(5, 2000)
ax.set_xlabel("End-to-end delay (ms, log scale)"); ax.set_ylabel("P(delay > x)  (log scale)")
ax.axhline(0.01, color="#bbbbbb", lw=1, ls=":"); ax.text(5.5, 0.0115, "P99", color=TXT2, fontsize=9)
ax.grid(True, which="major", color="#ececec"); ax.set_axisbelow(True)
ax.legend(frameon=False, fontsize=9, loc="lower left")
ax.set_title("Delay tail distribution, high load (CCDF)", loc="left", color=TXT)
fig.tight_layout(); fig.savefig("fig2_ccdf_high.png", dpi=180); plt.close(fig)

# ------------------------------------------------ Fig 3: ablation trade-off
abl = [("Ablation: RA-KSP basic", "Basic RA-KSP"), ("Ablation: + stretch bound", "+ stretch bound (β)"),
       ("Ablation: + externality", "+ externality (γ)"), (PROP, "Full (β + γ) — proposed"),
       ("Dijkstra-mean (FedGAT)", "Dijkstra-mean (FedGAT)"),
       ("Dijkstra-mean (M/M/1)", "Dijkstra-mean (M/M/1)"), ("RA-KSP (Oracle bound)", "Oracle bound")]
fig, ax = plt.subplots(figsize=(7.5, 4.4))
for key, lab in abl:
    m, p = r["high"][key]["mean"][0], r["high"][key]["p99"][0]
    col = BLUE if key == PROP else (GRAY if "Dijkstra" in key else ("#666666" if "Oracle" in key else AQUA))
    ax.scatter(m, p, s=70, color=col, edgecolor="white", linewidth=2, zorder=3)
    off = {"Ablation: RA-KSP basic": (8, 4), "Ablation: + stretch bound": (8, 2),
           "Ablation: + externality": (8, -12), PROP: (-10, -16),
           "Dijkstra-mean (FedGAT)": (8, 4), "Dijkstra-mean (M/M/1)": (-10, -14),
           "RA-KSP (Oracle bound)": (8, -4)}[key]
    ax.annotate(lab, (m, p), xytext=off, textcoords="offset points", fontsize=9,
                color=BLUE if key == PROP else TXT, ha="right" if off[0] < 0 else "left",
                fontweight="bold" if key == PROP else "normal")
ax.set_xlabel("Mean end-to-end delay (ms)"); ax.set_ylabel("P99 delay (ms)")
ax.set_yscale("log"); ax.set_xlim(34, 52)
ax.grid(True, color="#ececec"); ax.set_axisbelow(True)
ax.set_title("Ablation at high load: mean vs. tail (lower-left is better)", loc="left", color=TXT)
fig.tight_layout(); fig.savefig("fig3_ablation_tradeoff.png", dpi=180); plt.close(fig)

# ------------------------------------------------ Fig 4: sigma calibration
models = torch.load("models.pt", weights_only=False)
rng = np.random.default_rng(321)
Xt, Yt, Mt, TS = gat.make_dataset(250, rng, burst_prob=0.3, true_stats=True)
_, sd_f = gat.predict(models["fedprox"], Xt)
rho = Xt.numpy()[..., 0]; C = Xt.numpy()[..., 2] * 40
sd_m = 2.0 * 10 / C * rho / (1 - rho)
true_sd = TS[:, 1]
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharex=True, sharey=True)
for ax, pred, title, c, key in [(axes[0], sd_m, "M/M/1 model", YELLOW, "M/M/1"),
                                 (axes[1], sd_f, "FedGAT (federated, uncertainty-aware)", BLUE, "fedprox")]:
    ax.scatter(true_sd.ravel(), pred.ravel(), s=5, alpha=0.25, color=c, linewidths=0)
    ax.plot([0.05, 2000], [0.05, 2000], color="#555555", lw=1, ls="--")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.1, 1000); ax.set_ylim(0.1, 1000)
    ax.set_title(f"{title}\nlog-corr {cal[key]['sd_corr']:.2f} · 90% interval coverage {cal[key]['PICP90']:.0f}%",
                 loc="left", fontsize=10, color=TXT)
    ax.set_xlabel("True link-delay std (ms)"); ax.grid(True, color="#ececec"); ax.set_axisbelow(True)
axes[0].set_ylabel("Predicted std (ms)")
fig.tight_layout(); fig.savefig("fig4_uncertainty_calibration.png", dpi=180); plt.close(fig)

# ------------------------------------------------ results table (markdown + csv)
rows = ["OSPF (min-hop)", "ECMP", "Dijkstra-mean (M/M/1)", "RA-KSP (M/M/1)", "Dijkstra-mean (FedGAT)",
        "Mean-var SP λ=1 (FedGAT)", "Ablation: RA-KSP basic", "Ablation: + stretch bound",
        "Ablation: + externality", "RA-KSP (GAT local-only)", "RA-KSP (GAT centralised)", PROP,
        "RA-KSP (Oracle bound)"]
with open("results_table.csv", "w") as fcsv, open("results_table.md", "w") as fmd:
    fcsv.write("load,algorithm,mean_ms,mean_ci,p99_ms,p99_ci,cvar95_ms,cvar95_ci,sla_violation_pct,max_util,decision_ms\n")
    for L in ["low", "medium", "high"]:
        fmd.write(f"\n### {L.capitalize()} load\n\n| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Decision (ms) |\n|---|---|---|---|---|---|\n")
        for a in rows:
            v = r[L][a]; rt = r["_runtime_ms"][a][0]
            fcsv.write(f"{L},{a},{v['mean'][0]:.2f},{v['mean'][1]:.2f},{v['p99'][0]:.2f},{v['p99'][1]:.2f},"
                       f"{v['cvar95'][0]:.2f},{v['cvar95'][1]:.2f},{v['sla_viol'][0]:.2f},{v['max_util'][0]:.3f},{rt:.2f}\n")
            fmd.write(f"| {a} | {v['mean'][0]:.1f} ± {v['mean'][1]:.1f} | {v['p99'][0]:.1f} ± {v['p99'][1]:.1f} | "
                      f"{v['cvar95'][0]:.1f} | {v['sla_viol'][0]:.1f} | {rt:.2f} |\n")
print("figs done")
