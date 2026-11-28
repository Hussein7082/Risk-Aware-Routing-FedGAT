"""Bridge between the routing code and the ns-3 packet-level simulator."""
import json, os, subprocess, tempfile, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim_core import TOPO, path_links

HERE = os.path.dirname(os.path.abspath(__file__))
ON_OFF = {1: (0.01, 0.02), 0: (0.002, 0.002)}


def spec(sc, flows_paths, seed, sim_time, warmup=1.0):
    links = [[int(TOPO["src"][e]), int(TOPO["dst"][e]), float(sc.C[e]), float(TOPO["prop"][e])]
             for e in range(TOPO["E"])]
    bg = [[e, float(sc.bg[e]), int(sc.bursty[e])] for e in range(TOPO["E"])]
    fl = [[list(map(int, p)), float(b)] for p, b in flows_paths if p is not None]
    return dict(links=links, bg=bg, flows=fl, seed=int(seed), sim_time=sim_time,
                warmup=warmup, n_nodes=TOPO["n_nodes"])


def run(sp, timeout=900):
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "in.json"), os.path.join(d, "out.json")
        json.dump(sp, open(a, "w"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "ns3sim.py"), a, b],
                           capture_output=True, text=True, timeout=timeout)
        if not os.path.exists(b):
            raise RuntimeError(r.stderr[-2000:])
        return json.load(open(b))


def hist_stats(rec):
    c, n = np.array(rec["c"]), np.array(rec["n"], dtype=float)
    p = n / n.sum()
    mean = (c * p).sum(); std = np.sqrt(((c - mean) ** 2 * p).sum())
    cdf = np.cumsum(p)
    q = lambda a: c[np.searchsorted(cdf, a)]
    q95 = q(0.95)
    tail = c >= q95
    cvar = (c[tail] * p[tail]).sum() / p[tail].sum()
    return mean, std, q(0.99), cvar, c, p


def util_std(sc, rng, window=1.0, horizon=60.0):
    """Std of 1-s link utilisation produced by the on-off background (counter-based measurement)."""
    out = np.zeros(sc.E)
    for e in range(sc.E):
        on, off = ON_OFF[int(sc.bursty[e])]
        duty = on / (on + off)
        t, busy = 0.0, np.zeros(int(horizon / window))
        state_on = rng.random() < duty
        while t < horizon:
            dur = rng.exponential(on if state_on else off)
            if state_on:
                a, b = t, min(t + dur, horizon)
                i0, i1 = int(a // window), int(min(b, horizon - 1e-9) // window)
                for i in range(i0, i1 + 1):
                    busy[i] += max(0.0, min(b, (i + 1) * window) - max(a, i * window))
            t += dur; state_on = not state_on
        out[e] = (busy / window / duty * sc.u0[e]).std()
    return out


def apply_measurement(sc, meas, rng):
    """Overwrite the scenario's 'measured' features with values measured in ns-3."""
    mm, ms = sc.meas_mean.copy(), sc.meas_std.copy()
    for e in range(sc.E):
        rec = meas["bg"].get(str(e))
        if rec:
            m, s, *_ = hist_stats(rec)
            mm[e], ms[e] = m, s
    sc.meas_mean, sc.meas_std = mm, ms
    sc.meas_util_std = util_std(sc, rng)
    sc.s0 = 8.0 / sc.C          # real ns-3 service time of a 1000-byte packet (ms) for M/M/1
