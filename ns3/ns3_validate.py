"""
Packet-level validation in ns-3 (NSFNET).

Per (load, seed):
  1. build the scenario (capacities, background load, which links are bursty)
  2. measurement run in ns-3 with background traffic only -> per-link delay mean/std
     (these REPLACE the simulator-generated measurement features fed to the GAT)
  3. every algorithm routes the same 60 flows using only measured/observable inputs
  4. one ns-3 run per algorithm with background + routed flows -> per-packet delays
The GAT is the one trained on the flow-level simulator (no retraining on ns-3 data).
"""
import json, os, sys, time
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.chdir(os.path.dirname(HERE))

LOADS = {"medium": (0.25, 0.5), "high": (0.35, 0.6)}
MODE = os.environ.get("NS3_MODE", "all")
SIM_TIME = 10.0
N_FLOWS = 60


class MeasuredEstimator:
    """Non-learning practical baseline: use the measured per-link mean/std as-is."""
    name = "measured"

    def __call__(self, sc, f):
        return sc.meas_mean, np.maximum(sc.meas_std, 0.05)


def job(args):
    L, seed = args
    import torch
    torch.set_num_threads(1)
    from sim_core import Scenario, TOPO, path_links
    from routing import (MinHop, ECMP, DelaySP, RAKSP, MM1Estimator, random_flows, run_online)
    from gat import GATEstimator
    import networkx as nx
    import ns3_driver as D
    models = torch.load("models.pt", weights_only=False)
    GF = GATEstimator(models["fedprox"], "FedGAT")
    MM1 = MM1Estimator()
    FULL = dict(beta=1.2, gamma=1.0)
    algs = [MinHop(), ECMP(), DelaySP(MM1), RAKSP(MM1, **FULL, name="RA-KSP (M/M/1)"),
            RAKSP(MeasuredEstimator(), **FULL, name="RA-KSP (measured stats)"),
            DelaySP(GF, name="Dijkstra-mean (FedGAT)"),
            RAKSP(GF, **FULL, name="FedUGAT-RA (proposed)")]
    if MODE == "reroute":
        prop = RAKSP(GF, **FULL, name="FedUGAT-RA (proposed)")
        algs = [prop, "REROUTE"]
    rng = np.random.default_rng(70_000 + seed + (1000 if L == "high" else 0))
    sc = Scenario(rng, LOADS[L])
    flows = random_flows(rng, N_FLOWS)
    meas = D.run(D.spec(sc, [], seed, SIM_TIME))
    D.apply_measurement(sc, meas, rng)
    G = TOPO["G"]
    res, hists, calib = {}, {}, None
    from routing import reroute
    prev = None
    for a in algs:
        if a == "REROUTE":
            pa, fa, ta = prev
            paths, f, trace = reroute(pa, sc, fa, flows, delta=0.5)
            tm = np.array([0.0])

            class _N: name = "FedUGAT-RA + rerouting"
            a = _N()
        else:
            f, paths, tm = run_online(a, sc, flows, np.random.default_rng(seed))
            prev = (a, paths, tm)
        out = D.run(D.spec(sc, list(zip(paths, [b for *_, b in flows])), seed, SIM_TIME))
        kept = [(p, b) for p, (_, _, b) in zip(paths, flows) if p is not None]
        means, p99s, cvars, viol, lost, tx = [], [], [], [], 0, 0
        H = {}
        for fi, (p, b) in enumerate(kept):
            rec = out["flow"].get(str(fi))
            if rec is None:
                continue
            m, s, p99, cv, c, pr = D.hist_stats(rec)
            means.append(m); p99s.append(p99); cvars.append(cv)
            best = nx.shortest_path_length(G, p[0], p[-1], weight=lambda u, v, dd: sc.prop[dd["idx"]])
            viol.append(pr[c > best + 40].sum())
            lost += rec["lost"]; tx += rec["tx"]
            for ci, ni in zip(rec["c"], rec["n"]):
                H[ci] = H.get(ci, 0) + ni
        res[a.name] = dict(mean=float(np.mean(means)), p99=float(np.mean(p99s)),
                           cvar95=float(np.mean(cvars)), sla_viol=float(np.mean(viol) * 100),
                           loss=float(lost / max(tx, 1) * 100), blocked=int(sum(p is None for p in paths)),
                           decision_ms=float(tm.mean() * 1e3))
        hists[a.name] = H
        if a.name == "FedUGAT-RA (proposed)":
            # sim-to-real check: predicted vs ns-3-measured per-link delay under the routed load
            mu_g, sd_g = GF(sc, f); mu_m, sd_m = MM1(sc, f)
            meas_mu, meas_sd = [], []
            for e in range(sc.E):
                rec = out["bg"].get(str(e))
                if rec:
                    m, s, *_ = D.hist_stats(rec); meas_mu.append(m); meas_sd.append(s)
                else:
                    meas_mu.append(np.nan); meas_sd.append(np.nan)
            calib = dict(meas_mu=meas_mu, meas_sd=meas_sd, gat_mu=mu_g.tolist(), gat_sd=sd_g.tolist(),
                         mm1_mu=mu_m.tolist(), mm1_sd=sd_m.tolist(), bursty=sc.bursty.astype(int).tolist())
    return L, seed, res, hists, calib


if __name__ == "__main__":
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    jobs = [(L, s) for L in LOADS for s in range(seeds)]
    t0 = time.time()
    allres = {L: {} for L in LOADS}
    hist_high, calibs = {}, []
    with Pool(procs) as pool:
        for L, seed, res, hists, calib in pool.imap_unordered(job, jobs):
            for k, v in res.items():
                allres[L].setdefault(k, []).append(v)
            if L == "high":
                for k, H in hists.items():
                    T = hist_high.setdefault(k, {})
                    for c, n in H.items():
                        T[c] = T.get(c, 0) + n
            calibs.append(dict(load=L, **calib))
            print(L, seed, "done", round(time.time() - t0), "s", flush=True)
    json.dump(dict(results=allres, hist_high=hist_high, calib=calibs),
              open("results_ns3.json" if MODE == "all" else "results_ns3_reroute.json", "w"))
    print("saved", flush=True)
