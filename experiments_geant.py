"""Zero-shot test on GEANT: GAT models trained on NSFNET only, applied to an unseen topology."""
import json, sys, time
import numpy as np, torch
from scipy.stats import wilcoxon
from sim_core import Scenario, set_topology
from geant import load_geant
from routing import *
from gat import GATEstimator, predict
import gat

set_topology(load_geant())
torch.set_num_threads(2)
models = torch.load("models.pt", weights_only=False)
G_C, G_F = GATEstimator(models["central"], "GAT-central"), GATEstimator(models["fedprox"], "FedGAT")
MM1, ORA = MM1Estimator(), OracleEstimator(7)
FULL = dict(beta=1.2, gamma=1.0)
ALGS = [MinHop(), ECMP(), DelaySP(MM1), DelaySP(G_F, name="Dijkstra-mean (FedGAT)"),
        RAKSP(MM1, **FULL, name="RA-KSP (M/M/1)"),
        RAKSP(G_C, **FULL, name="RA-KSP (GAT centralised)"),
        RAKSP(G_F, **FULL, name="FedUGAT-RA (proposed)"),
        RAKSP(ORA, **FULL, name="RA-KSP (Oracle bound)")]
LOADS = {"low": (0.15, 0.4), "medium": (0.25, 0.5), "high": (0.35, 0.6)}
SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
N_FLOWS = int(sys.argv[2]) if len(sys.argv) > 2 else 150

results = {L: {a.name: [] for a in ALGS} for L in LOADS}
times = {a.name: [] for a in ALGS}
t0 = time.time()
for L, lr in LOADS.items():
    for seed in range(SEEDS):
        rng = np.random.default_rng(50_000 + seed)
        sc = Scenario(rng, lr); flows = random_flows(rng, N_FLOWS)
        for a in ALGS:
            f, paths, tm = run_online(a, sc, flows, np.random.default_rng(seed))
            results[L][a.name].append(evaluate(sc, f, paths, np.random.default_rng(77 + seed)))
            times[a.name].extend(tm.tolist())
    print(L, round(time.time() - t0), "s", flush=True)

# zero-shot prediction quality on GEANT
rng = np.random.default_rng(9)
Xt, Yt, Mt, TS = gat.make_dataset(150, rng, burst_prob=0.3, true_stats=True)
cal = {}
for k in ["central", "fedprox"]:
    mu, sd = predict(models[k], Xt)
    Y = Yt.numpy() * 50
    cover = ((Y >= (mu - 1.645 * sd)[:, None]) & (Y <= (mu + 1.645 * sd)[:, None])).mean()
    cal[k] = dict(sd_logcorr=float(np.corrcoef(np.log(sd.ravel() + 1e-3), np.log(TS[:, 1].ravel() + 1e-3))[0, 1]),
                  PICP90=float(cover * 100), mu_MAE=float(np.abs(mu - TS[:, 0]).mean()))
rho = Xt.numpy()[..., 0]; C = Xt.numpy()[..., 2] * 40
q = 2.0 * 10 / C * rho / (1 - rho)
Y = Yt.numpy() * 50; mu = TOPO["prop"] + q
cal["M/M/1"] = dict(sd_logcorr=float(np.corrcoef(np.log(q.ravel() + 1e-3), np.log(TS[:, 1].ravel() + 1e-3))[0, 1]),
                    PICP90=float((((Y >= (mu - 1.645 * q)[:, None]) & (Y <= (mu + 1.645 * q)[:, None])).mean()) * 100),
                    mu_MAE=float(np.abs(mu - TS[:, 0]).mean()))
print("zero-shot calibration", cal, flush=True)


def agg(lst, k):
    v = np.array([x[k] for x in lst]); return float(v.mean()), float(1.96 * v.std(ddof=1) / np.sqrt(len(v)))


summary = {"_calibration": cal, "_runtime_ms": {k: float(np.mean(v) * 1e3) for k, v in times.items()}}
for L in LOADS:
    summary[L] = {a: {k: agg(results[L][a], k) for k in ["mean", "p99", "cvar95", "sla_viol", "max_util", "blocked"]}
                  for a in results[L]}
    for rf in ["Dijkstra-mean (M/M/1)", "Dijkstra-mean (FedGAT)"]:
        for k in ["p99", "cvar95", "mean", "sla_viol"]:
            x = [r[k] for r in results[L]["FedUGAT-RA (proposed)"]]; y = [r[k] for r in results[L][rf]]
            summary[L][f"_wilcoxon_p_{k}_vs_{rf}"] = float(wilcoxon(x, y).pvalue)
json.dump(summary, open("results_geant.json", "w"), indent=1)
print("saved")
