"""Train central / FedProx / local-only uncertainty-aware GATs and report calibration."""
import json, time
import numpy as np, torch
import gat
from sim_core import TOPO, DELAY_SCALE, Scenario
from routing import MM1Estimator

rng = np.random.default_rng(1)
N_PER_CLIENT, EPOCHS = 2500, 50
CLIENT_BURST = [0.15, 0.3, 0.5]       # non-IID: domains differ in burstiness

t0 = time.time()
clients = [gat.make_dataset(N_PER_CLIENT, rng, burst_prob=p, domain_mask=c)
           for c, p in enumerate(CLIENT_BURST)]
val = gat.make_dataset(300, rng, burst_prob=0.3)
test = gat.make_dataset(400, rng, burst_prob=0.3, true_stats=True)
print("data", round(time.time() - t0, 1), "s", flush=True)

models = {}
t0 = time.time(); models["central"] = gat.train_central(clients, EPOCHS)
print("central", round(time.time() - t0), "s", flush=True)
t0 = time.time(); models["fedprox"] = gat.train_fedprox(clients, rounds=EPOCHS, mu=0.01)
print("fedprox", round(time.time() - t0), "s", flush=True)
t0 = time.time(); models["local"] = gat.train_local(clients, EPOCHS)
print("local", round(time.time() - t0), "s", flush=True)

scales = {}
for k, m in models.items():
    if isinstance(m, list):
        scales[k] = [gat.calibrate(mm, *val) for mm in m]
    else:
        scales[k] = gat.calibrate(m, *val)
print("sigma scales", scales, flush=True)


def stats_for(name, X):
    m = models[name]
    if isinstance(m, list):
        mu = np.zeros((len(X), TOPO["E"])); sd = np.zeros_like(mu)
        for d, mm in enumerate(m):
            a, b = gat.predict(mm, X)
            sel = TOPO["dom"] == d
            mu[:, sel], sd[:, sel] = a[:, sel], b[:, sel]
        return mu, sd
    return gat.predict(m, X)


Xt, Yt, Mt, TS = test
Yms = Yt.numpy() * DELAY_SCALE              # B,S,E
true_mu, true_sd = TS[:, 0], TS[:, 1]
report = {}


def metrics(mu, sd):
    lo, hi = mu - 1.645 * sd, mu + 1.645 * sd
    cover = ((Yms >= lo[:, None]) & (Yms <= hi[:, None])).mean()
    q = true_mu - TOPO["prop"]
    return dict(
        mu_MAE_ms=float(np.abs(mu - true_mu).mean()),
        queue_MAPE=float(np.median(np.abs((mu - TOPO["prop"]) - q) / (q + 1e-3)) * 100),
        sd_MAE_ms=float(np.abs(sd - true_sd).mean()),
        sd_corr=float(np.corrcoef(np.log(sd.ravel() + 1e-3), np.log(true_sd.ravel() + 1e-3))[0, 1]),
        PICP90=float(cover * 100))


for k in models:
    report[k] = metrics(*stats_for(k, Xt))

# M/M/1 analytic baseline on the same test scenarios (reconstruct from features)
rho = Xt.numpy()[..., 0]; C = Xt.numpy()[..., 2] * 40
s0 = 2.0 * 10 / C
q = s0 * rho / (1 - rho)
report["M/M/1"] = metrics(TOPO["prop"] + q, q)
for k, v in report.items():
    print(k, {a: round(b, 3) for a, b in v.items()}, flush=True)

report["_meta"] = dict(comm_MB_fedprox=models["fedprox"].comm_mb,
                       sigma_scales=scales,
                       params=sum(p.numel() for p in models["central"].parameters()))
torch.save({k: (m if not isinstance(m, list) else m) for k, m in models.items()},
           "models.pt")
json.dump(report, open("calibration.json", "w"), indent=1)
print("done", flush=True)
