"""Column-width figures for the IEEE conference paper (3.5 in single column)."""
import json, os, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": 0.6, "lines.linewidth": 1.3,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6, "legend.fontsize": 7,
                     "pdf.fonttype": 42})
BLUE, ORANGE, AQUA, YELLOW, PURPLE, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2", "#555555"

# ---------------------------------------------------------- Fig. convergence
fig, axes = plt.subplots(1, 2, figsize=(3.5, 1.55))
ax = axes[0]
if os.path.exists("convergence_fl.json"):
    c = json.load(open("convergence_fl.json"))
    for k, lab, col, ls in [("fedprox", "FedProx", BLUE, "-"), ("central", "Centralized", GRAY, "--")]:
        x = [a[0] for a in c[k]]; y = [a[1] for a in c[k]]
        ax.plot(x, y, color=col, ls=ls, label=lab)
    ax.legend(frameon=False, loc="upper right")
ax.set_xlabel("Round / epoch"); ax.set_ylabel("Validation NLL")
ax.set_title("(a) GAT training", fontsize=8)
ax = axes[1]
for topo, lab, col, mk in [("nsfnet", "NSFNET", BLUE, "o"), ("geant", "GÉANT", ORANGE, "s")]:
    r = json.load(open(f"reroute_{topo}.json"))["high"]
    S = max(len(a["trace"]) for a in r)
    M = np.full((len(r), S), np.nan)
    for i, a in enumerate(r):
        v = np.array([t[2] for t in a["trace"]]) / a["trace"][0][2]
        M[i, :len(v)] = v; M[i, len(v):] = v[-1]
    m = M.mean(0)
    ax.plot(range(S), m, color=col, marker=mk, ms=3, label=lab)
    ax.fill_between(range(S), M.min(0), M.max(0), color=col, alpha=0.15, lw=0)
ax.set_xlabel("Sweep"); ax.set_ylabel(r"$\Psi/\Psi(\mathbf{P}^0)$")
ax.set_ylim(0.55, 1.03); ax.set_xticks(range(0, 9, 2))
ax.legend(frameon=False, loc="lower right")
ax.set_title("(b) Rerouting phase", fontsize=8)
fig.tight_layout(pad=0.3, w_pad=0.8)
fig.savefig(f"{OUT}/fig_convergence.pdf"); plt.close(fig)

# ---------------------------------------------------------- Fig. ns-3 CCDF
R = json.load(open("results_ns3.json"))
H2 = None
if os.path.exists("results_ns3_reroute.json"):
    H2 = json.load(open("results_ns3_reroute.json"))["hist_high"].get("FedUGAT-RA + rerouting")
fig, ax = plt.subplots(figsize=(3.5, 1.7))
series = [("OSPF (min-hop)", "OSPF", ORANGE, "-"), ("Dijkstra-mean (M/M/1)", "Delay-SP (M/M/1)", YELLOW, "-"),
          ("Dijkstra-mean (FedGAT)", "Delay-SP (GAT)", AQUA, "-"), ("FedUGAT-RA (proposed)", "FedUGAT-RA", BLUE, "-")]
curves = [(R["hist_high"][k], lab, c, ls) for k, lab, c, ls in series]
if H2:
    curves.append((H2, "FedUGAT-RA + rerouting", PURPLE, "--"))
for H, lab, c, ls in curves:
    ks = sorted(H, key=float)
    cs = np.array([float(k) for k in ks]); n = np.array([H[k] for k in ks], float)
    ccdf = 1 - np.cumsum(n / n.sum())
    ax.plot(cs, np.maximum(ccdf, 1e-7), color=c, ls=ls, label=lab)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(1e-5, 1); ax.set_xlim(8, 600)
ax.axhline(0.01, color="#bbbbbb", lw=0.6, ls=":")
ax.set_xlabel("End-to-end packet delay (ms)"); ax.set_ylabel("P(delay > x)")
ax.legend(frameon=False, loc="lower left", fontsize=6.5)
fig.tight_layout(pad=0.3)
fig.savefig(f"{OUT}/fig_ns3_ccdf.pdf"); plt.close(fig)
print("ok")

# ---------------------------------------------------------- Fig. P99 vs load
import numpy as _np
LOADS = ["low", "medium", "high"]
res = {"nsfnet": json.load(open("results.json")), "geant": json.load(open("results_geant.json"))}
rer = {t: json.load(open(f"reroute_{t}.json")) for t in ["nsfnet", "geant"]}
series = [("OSPF (min-hop)", "OSPF", ORANGE, "-", "v"),
          ("Dijkstra-mean (M/M/1)", "Delay-SP (M/M/1)", YELLOW, "-", "^"),
          ("Dijkstra-mean (FedGAT)", "Delay-SP (GAT)", AQUA, "-", "D"),
          ("FedUGAT-RA (proposed)", "FedUGAT-RA", BLUE, "-", "o"),
          ("REROUTE", "FedUGAT-RA + rerouting", PURPLE, "--", "s"),
          ("RA-KSP (Oracle bound)", "Oracle (Alg. 1)", GRAY, ":", None)]
fig, axes = plt.subplots(1, 2, figsize=(3.5, 2.15), sharey=False)
for ax, t, title in [(axes[0], "nsfnet", "(a) NSFNET"), (axes[1], "geant", "(b) GÉANT (unseen)")]:
    for key, lab, col, ls, mk in series:
        if key == "REROUTE":
            y = [_np.mean([a["phase2"]["p99"] for a in rer[t][L]]) for L in LOADS]
        else:
            y = [res[t][L][key]["p99"][0] for L in LOADS]
        ax.plot(range(3), y, color=col, ls=ls, marker=mk, ms=3, label=lab, lw=1.1)
    ax.set_yscale("log"); ax.set_xticks(range(3)); ax.set_xticklabels(["Low", "Medium", "High"])
    from matplotlib.ticker import FixedLocator, NullLocator, FuncFormatter
    ax.yaxis.set_major_locator(FixedLocator([50, 100, 200, 400]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.0f}"))
    ax.set_title(title, fontsize=8); ax.set_xlabel("Load level")
    ax.grid(True, which="major", color="#e6e6e6", lw=0.5); ax.set_axisbelow(True)
axes[0].set_ylabel("P99 delay (ms)")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=6.3, bbox_to_anchor=(0.5, 1.0),
           columnspacing=1.0, handlelength=2.2)
fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0, 1, 0.72))
fig.savefig(f"{OUT}/fig_p99_load.pdf"); plt.close(fig)
print("p99 fig ok")
