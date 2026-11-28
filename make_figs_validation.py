import json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#999999", "xtick.color": "#666666", "ytick.color": "#666666"})
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GRAY, LGRAY, TXT, TXT2 = "#9a9a9a", "#cfcfcf", "#191919", "#666666"
PROP = "FedUGAT-RA (proposed)"


def barpanel(data, loads, algs, metric, title, fname, xlabel):
    fig, axes = plt.subplots(1, len(loads), figsize=(4 * len(loads) + 1.5, 0.45 * len(algs) + 1.6), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, L in zip(axes, loads):
        vals = [data[L][a][metric][0] for a in algs]; ci = [data[L][a][metric][1] for a in algs]
        y = np.arange(len(algs))[::-1]
        cols = [BLUE if a == PROP else (LGRAY if "Oracle" in a else GRAY) for a in algs]
        ax.barh(y, vals, xerr=ci, color=cols, height=0.62, edgecolor="white", linewidth=2,
                error_kw=dict(ecolor="#555555", lw=1, capsize=2))
        top = max(np.array(vals) + np.array(ci))
        for yi, v, c in zip(y, vals, ci):
            ax.text(v + c + top * 0.02, yi, f"{v:.0f}", va="center", fontsize=9, color=TXT)
        ax.set_xlim(0, top * 1.18); ax.set_title(f"{L.capitalize()} load", loc="left", color=TXT)
        ax.xaxis.grid(True, color="#ececec"); ax.set_axisbelow(True); ax.set_xlabel(xlabel)
    axes[0].set_yticks(np.arange(len(algs))[::-1]); axes[0].set_yticklabels(algs)
    for t in axes[0].get_yticklabels():
        if t.get_text() == PROP: t.set_fontweight("bold"); t.set_color(BLUE)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11.5, color=TXT)
    fig.tight_layout(); fig.savefig(fname, dpi=180); plt.close(fig)


# ------------------------------------------------------------------ GEANT
g = json.load(open("results_geant.json"))
galgs = ["OSPF (min-hop)", "ECMP", "Dijkstra-mean (M/M/1)", "RA-KSP (M/M/1)", "Dijkstra-mean (FedGAT)",
         "RA-KSP (GAT centralised)", PROP, "RA-KSP (Oracle bound)"]
barpanel(g, ["low", "medium", "high"], galgs, "p99",
         "GEANT (unseen topology, 40 nodes): P99 delay — GAT trained on NSFNET only; 150 flows, 20 seeds, mean ± 95% CI",
         "fig5_geant_p99.png", "P99 end-to-end delay (ms)")

# ------------------------------------------------------------------ ns-3
R = json.load(open("results_ns3.json"))
nalgs = ["OSPF (min-hop)", "ECMP", "Dijkstra-mean (M/M/1)", "RA-KSP (M/M/1)", "RA-KSP (measured stats)",
         "Dijkstra-mean (FedGAT)", PROP]
nsum = {}
for L, d in R["results"].items():
    nsum[L] = {}
    for a, lst in d.items():
        nsum[L][a] = {}
        for k in lst[0]:
            v = np.array([x[k] for x in lst], dtype=float)
            nsum[L][a][k] = (float(v.mean()), float(1.96 * v.std(ddof=1) / np.sqrt(len(v))))
    for rf in ["Dijkstra-mean (M/M/1)", "Dijkstra-mean (FedGAT)", "RA-KSP (measured stats)"]:
        for k in ["p99", "cvar95", "mean", "sla_viol"]:
            x = [r[k] for r in d[PROP]]; y = [r[k] for r in d[rf]]
            nsum[L][f"_wilcoxon_p_{k}_vs_{rf}"] = float(wilcoxon(x, y).pvalue)
    nsum[L]["_n_seeds"] = len(d[PROP])
json.dump(nsum, open("results_ns3_summary.json", "w"), indent=1)
loads = [L for L in ["medium", "high"] if L in nsum]
barpanel(nsum, loads, nalgs, "p99",
         f"ns-3 packet-level validation (NSFNET): P99 delay — {nsum[loads[0]]['_n_seeds']} seeds, mean ± 95% CI",
         "fig6_ns3_p99.png", "P99 end-to-end delay (ms)")

# CCDF of per-packet delay, ns-3 high load
fig, ax = plt.subplots(figsize=(7.5, 4.2))
for name, c, ls in [("OSPF (min-hop)", ORANGE, "-"), ("Dijkstra-mean (M/M/1)", YELLOW, "-"),
                    ("RA-KSP (measured stats)", "#6a4ce2", "-"),
                    ("Dijkstra-mean (FedGAT)", AQUA, "-"), (PROP, BLUE, "-")]:
    H = R["hist_high"][name]
    cs = np.array(sorted(float(k) for k in H)); ns_ = np.array([H[str(k)] if str(k) in H else H[k] for k in sorted(H, key=float)], dtype=float)
    p = ns_ / ns_.sum(); ccdf = 1 - np.cumsum(p)
    ax.plot(cs, np.maximum(ccdf, 1e-7), color=c, lw=2, ls=ls, label=name)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(1e-5, 1); ax.set_xlim(3, None)
ax.axhline(0.01, color="#bbbbbb", lw=1, ls=":"); ax.text(3.3, 0.0115, "P99", color=TXT2, fontsize=9)
ax.set_xlabel("Per-packet end-to-end delay (ms, log scale)"); ax.set_ylabel("P(delay > x)  (log scale)")
ax.grid(True, color="#ececec"); ax.set_axisbelow(True); ax.legend(frameon=False, fontsize=9, loc="lower left")
ax.set_title("ns-3, high load: per-packet delay tail (CCDF)", loc="left", color=TXT)
fig.tight_layout(); fig.savefig("fig7_ns3_ccdf_high.png", dpi=180); plt.close(fig)

# sim-to-real calibration: predicted vs ns-3-measured link-delay std
ms, gs, mm = [], [], []
for c in R["calib"]:
    a = np.array(c["meas_sd"], dtype=float); ok = ~np.isnan(a)
    ms += a[ok].tolist(); gs += np.array(c["gat_sd"])[ok].tolist(); mm += np.array(c["mm1_sd"])[ok].tolist()
ms, gs, mm = map(np.array, (ms, gs, mm))
sel = ms > 0.3          # below one 0.5-ms histogram bin the measured std is quantisation noise
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharex=True, sharey=True)
calib_ns3 = {}
for ax, pred, title, col in [(axes[0], mm, "M/M/1 model", YELLOW), (axes[1], gs, "FedGAT (trained on flow-level sim only)", BLUE)]:
    rr = np.corrcoef(np.log(ms[sel]), np.log(pred[sel] + 1e-3))[0, 1]
    mape = np.median(np.abs(pred[sel] - ms[sel]) / ms[sel]) * 100
    calib_ns3[title] = dict(log_corr=float(rr), median_ape_pct=float(mape), n=int(sel.sum()))
    ax.scatter(ms[sel], pred[sel], s=10, alpha=0.4, color=col, linewidths=0)
    ax.plot([0.1, 1000], [0.1, 1000], color="#555555", lw=1, ls="--")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.2, 300); ax.set_ylim(0.02, 300)
    ax.set_title(f"{title}\nlog-corr {rr:.2f} · median abs. error {mape:.0f}%", loc="left", fontsize=10, color=TXT)
    ax.set_xlabel("ns-3 measured link-delay std (ms)"); ax.grid(True, color="#ececec"); ax.set_axisbelow(True)
axes[0].set_ylabel("Predicted std (ms)")
fig.tight_layout(); fig.savefig("fig8_ns3_uncertainty_calibration.png", dpi=180); plt.close(fig)
json.dump(calib_ns3, open("calibration_ns3.json", "w"), indent=1)

# ------------------------------------------------------------------ tables
with open("results_validation.md", "w") as f:
    f.write("# Validation results\n\n## A. GEANT (unseen topology, zero-shot)\n")
    f.write(f"Zero-shot link-delay prediction quality on GEANT: {json.dumps(g['_calibration'])}\n")
    for L in ["low", "medium", "high"]:
        f.write(f"\n### GEANT — {L} load\n\n| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) |\n|---|---|---|---|---|\n")
        for a in galgs:
            v = g[L][a]
            f.write(f"| {a} | {v['mean'][0]:.1f} ± {v['mean'][1]:.1f} | {v['p99'][0]:.1f} ± {v['p99'][1]:.1f} | {v['cvar95'][0]:.1f} | {v['sla_viol'][0]:.1f} |\n")
        f.write("\nWilcoxon p (proposed vs ...): " + ", ".join(f"{k[12:]}={v:.4f}" for k, v in g[L].items() if k.startswith("_wilcoxon")) + "\n")
    f.write("\n## B. ns-3 packet-level validation (NSFNET)\n")
    f.write(f"Sim-to-real link-std prediction: {json.dumps(calib_ns3)}\n")
    for L in loads:
        f.write(f"\n### ns-3 — {L} load ({nsum[L]['_n_seeds']} seeds)\n\n| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Loss (%) |\n|---|---|---|---|---|---|\n")
        for a in nalgs:
            v = nsum[L][a]
            f.write(f"| {a} | {v['mean'][0]:.1f} ± {v['mean'][1]:.1f} | {v['p99'][0]:.1f} ± {v['p99'][1]:.1f} | {v['cvar95'][0]:.1f} | {v['sla_viol'][0]:.1f} | {v['loss'][0]:.2f} |\n")
        f.write("\nWilcoxon p (proposed vs ...): " + ", ".join(f"{k[12:]}={v:.4f}" for k, v in nsum[L].items() if k.startswith("_wilcoxon")) + "\n")
print("ok")
