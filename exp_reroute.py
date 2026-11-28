"""Convergence of the rerouting phase and its effect on delay (flow-level)."""
import json, sys, time
import numpy as np, torch
from sim_core import Scenario, set_topology
from routing import *
from gat import GATEstimator

topo = sys.argv[1] if len(sys.argv) > 1 else "nsfnet"
seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 25
if topo == "geant":
    from geant import load_geant
    set_topology(load_geant())
torch.set_num_threads(1)
models = torch.load("models.pt", weights_only=False)
GF = GATEstimator(models["fedprox"], "FedGAT")
alg = RAKSP(GF, beta=1.2, gamma=1.0, name="FedUGAT-RA (proposed)")
LOADS = {"low": (0.15, 0.4), "medium": (0.25, 0.5), "high": (0.35, 0.6)}
NF = 60 if topo == "nsfnet" else 150
SEED0 = 10_000 if topo == "nsfnet" else 50_000
out = {L: [] for L in LOADS}
t0 = time.time()
for L, lr in LOADS.items():
    for seed in range(seeds):
        rng = np.random.default_rng(SEED0 + seed)
        sc = Scenario(rng, lr); flows = random_flows(rng, NF)
        f1, p1, _ = run_online(alg, sc, flows, np.random.default_rng(seed))
        e1 = evaluate(sc, f1, p1, np.random.default_rng(77 + seed))
        t1 = time.perf_counter()
        p2, f2, trace = reroute(alg, sc, p1, flows, delta=0.5)
        rt = time.perf_counter() - t1
        e2 = evaluate(sc, f2, p2, np.random.default_rng(77 + seed))
        out[L].append(dict(seed=seed, phase1=e1, phase2=e2, trace=trace, time_s=rt,
                           bound_moves=trace[0][2] / 0.5))
    print(topo, L, round(time.time() - t0), "s", flush=True)
json.dump(out, open(f"reroute_{topo}.json", "w"))
for L in LOADS:
    r = out[L]
    print(L, "sweeps", np.mean([len(x["trace"]) - 1 for x in r]), "max", max(len(x["trace"]) - 1 for x in r),
          "moves", np.mean([x["trace"][-1][1] for x in r]),
          "p99 %.1f -> %.1f" % (np.mean([x["phase1"]["p99"] for x in r]), np.mean([x["phase2"]["p99"] for x in r])),
          "mean %.1f -> %.1f" % (np.mean([x["phase1"]["mean"] for x in r]), np.mean([x["phase2"]["mean"] for x in r])),
          "time %.1fs" % np.mean([x["time_s"] for x in r]))
