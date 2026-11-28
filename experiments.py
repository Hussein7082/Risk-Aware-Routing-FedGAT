"""Main comparison: proposed FedUGAT-RA (RA-KSP + FedProx GAT) vs baselines."""
import json, time, itertools, sys
import numpy as np, torch, networkx as nx
from scipy.stats import wilcoxon
from sim_core import Scenario, TOPO, path_links
from routing import *
import gat
from gat import GATEstimator

torch.set_num_threads(2)
models = torch.load("models.pt", weights_only=False)
G_C = GATEstimator(models["central"], "GAT-central")
G_F = GATEstimator(models["fedprox"], "FedGAT")
G_L = GATEstimator(models["local"], "GAT-local")
MM1, ORA = MM1Estimator(), OracleEstimator(7)

FULL = dict(beta=1.2, gamma=1.0)
ALGS = [
    MinHop(), ECMP(),
    DelaySP(MM1),
    DelaySP(G_F, name="Dijkstra-mean (FedGAT)"),
    MeanVarSP(G_F, 1.0, name="Mean-var SP λ=1 (FedGAT)"),
    RAKSP(MM1, **FULL, name="RA-KSP (M/M/1)"),
    RAKSP(G_F, name="Ablation: RA-KSP basic"),
    RAKSP(G_F, beta=1.2, name="Ablation: + stretch bound"),
    RAKSP(G_F, gamma=1.0, name="Ablation: + externality"),
    RAKSP(G_L, **FULL, name="RA-KSP (GAT local-only)"),
    RAKSP(G_C, **FULL, name="RA-KSP (GAT centralised)"),
    RAKSP(G_F, **FULL, name="FedUGAT-RA (proposed)"),
    RAKSP(ORA, **FULL, name="RA-KSP (Oracle bound)"),
]
LOADS = {"low": (0.15, 0.4), "medium": (0.25, 0.5), "high": (0.35, 0.6)}
SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
N_FLOWS = 60

results = {L: {a.name: [] for a in ALGS} for L in LOADS}
times = {a.name: [] for a in ALGS}
samples_high = {}
t0 = time.time()
for L, lr in LOADS.items():
    for seed in range(SEEDS):
        rng = np.random.default_rng(10_000 + seed)
        sc = Scenario(rng, lr)
        flows = random_flows(rng, N_FLOWS)
        for a in ALGS:
            f, paths, tm = run_online(a, sc, flows, np.random.default_rng(seed))
            ev = evaluate(sc, f, paths, np.random.default_rng(77 + seed))
            results[L][a.name].append(ev)
            times[a.name].extend(tm.tolist())
            if L == "high" and seed < 5:
                D = sc.sample(f, 4000, np.random.default_rng(55 + seed))
                xs = [D[:, path_links(p)].sum(1) for p in paths if p is not None]
                samples_high.setdefault(a.name, []).append(np.concatenate(xs))
    print(L, "done", round(time.time() - t0), "s", flush=True)

# ---------------------------------------------- lambda sensitivity (medium)
lam_res = {}
for lam in [0.0, 0.25, 1.0, 4.0, 16.0]:
    alg = MeanVarSP(G_F, lam)
    vals = []
    for seed in range(SEEDS):
        rng = np.random.default_rng(10_000 + seed)
        sc = Scenario(rng, LOADS["high"]); flows = random_flows(rng, N_FLOWS)
        f, paths, _ = run_online(alg, sc, flows, np.random.default_rng(seed))
        vals.append(evaluate(sc, f, paths, np.random.default_rng(77 + seed)))
    lam_res[f"MV λ={lam}"] = vals
lam_res["RA-KSP basic (multi-λ)"] = results["high"]["Ablation: RA-KSP basic"]
print("lambda done", flush=True)

# --------------------------------------- optimality gap vs exhaustive search
rng = np.random.default_rng(4242)
gaps, hits, n_cand, n_all = [], 0, [], []
algK = RAKSP(ORA)
for i in range(150):
    sc = Scenario(rng, LOADS["high"])
    f = np.zeros(sc.E)
    for (s, d, b) in random_flows(rng, 40):        # pre-load network
        p = MinHop().route(sc, f, s, d, b, rng)
        if p: f[path_links(p)] += b
    s, d = map(int, rng.choice(14, 2, replace=False)); b = 0.5
    mu, sd = ORA(sc, f + b)
    H = feasible_graph(sc, f, b)
    if not (H.has_node(s) and H.has_node(d)) or not nx.has_path(H, s, d):
        continue
    allp = list(nx.all_simple_paths(H, s, d))
    exact = min(path_cvar(path_links(p), mu, sd) for p in allp)
    cands = algK.candidates(H, mu, sd, s, d)
    heur = min(path_cvar(path_links(p), mu, sd) for p in cands)
    gaps.append((heur - exact) / exact * 100); hits += heur <= exact + 1e-9
    n_cand.append(len(cands)); n_all.append(len(allp))
opt = dict(instances=len(gaps), mean_gap_pct=float(np.mean(gaps)),
           max_gap_pct=float(np.max(gaps)), optimal_pct=hits / len(gaps) * 100,
           mean_candidates=float(np.mean(n_cand)), mean_all_paths=float(np.mean(n_all)))
print("optgap", opt, flush=True)


# -------------------------------------------------------------- summarise
def agg(lst, k):
    v = np.array([x[k] for x in lst]); h = 1.96 * v.std(ddof=1) / np.sqrt(len(v))
    return float(v.mean()), float(h)


summary = {}
ref, prop = "Dijkstra-mean (M/M/1)", "FedUGAT-RA (proposed)"
for L in LOADS:
    summary[L] = {}
    for a in results[L]:
        summary[L][a] = {k: agg(results[L][a], k) for k in
                         ["mean", "p99", "cvar95", "sla_viol", "max_util", "blocked"]}
    for rf in [ref, "Dijkstra-mean (FedGAT)"]:
        for k in ["p99", "cvar95", "mean", "sla_viol"]:
            x = [r[k] for r in results[L][prop]]; y = [r[k] for r in results[L][rf]]
            summary[L][f"_wilcoxon_p_{k}_vs_{rf}"] = float(wilcoxon(x, y).pvalue)
summary["_lambda"] = {k: {m: agg(v, m) for m in ["mean", "p99", "cvar95", "sla_viol"]}
                      for k, v in lam_res.items()}
summary["_optgap"] = opt
summary["_runtime_ms"] = {k: [float(np.mean(v) * 1e3), float(np.percentile(v, 95) * 1e3)]
                          for k, v in times.items()}
json.dump(summary, open("results.json", "w"), indent=1)
np.savez_compressed("samples_high.npz", **{k: np.concatenate(v) for k, v in samples_high.items()})
print("saved", flush=True)
