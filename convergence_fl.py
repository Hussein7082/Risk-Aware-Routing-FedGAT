"""Re-run central and FedProx training with the same seeds as train.py and log the
validation Gaussian NLL after every epoch / communication round (training convergence)."""
import json, time
import numpy as np, torch
import gat

rng = np.random.default_rng(1)
N_PER_CLIENT, EPOCHS = 2500, 50
CLIENT_BURST = [0.15, 0.3, 0.5]
clients = [gat.make_dataset(N_PER_CLIENT, rng, burst_prob=p, domain_mask=c)
           for c, p in enumerate(CLIENT_BURST)]
val = gat.make_dataset(300, rng, burst_prob=0.3)


@torch.no_grad()
def val_nll(model):
    model.eval()
    mu, lv = model(val[0])
    out = gat.gaussian_nll(mu, lv, val[1], val[2]).item()
    model.train()
    return out


@torch.no_grad()
def train_nll(model):
    model.eval()
    tot, n = 0.0, 0.0
    for X, Y, M in clients:
        mu, lv = model(X[:500]); m = M[:500]
        tot += gat.gaussian_nll(mu, lv, Y[:500], m).item() * m.sum().item(); n += m.sum().item()
    model.train()
    return tot / n


log = {"central": [], "fedprox": []}
t0 = time.time()
m_c = gat.train_central(clients, EPOCHS, callback=lambda e, m: (log["central"].append((e + 1, val_nll(m), train_nll(m))), print("c", e + 1, round(log["central"][-1][1], 4), round(time.time() - t0), flush=True)))
print("central", round(time.time() - t0), flush=True)
m_f = gat.train_fedprox(clients, rounds=EPOCHS, mu=0.01, callback=lambda r, m: (log["fedprox"].append((r + 1, val_nll(m), train_nll(m))), print("f", r + 1, round(log["fedprox"][-1][1], 4), round(time.time() - t0), flush=True)))
print("fedprox", round(time.time() - t0), flush=True)
ref = torch.load("models.pt", weights_only=False)
same = {k: all(torch.allclose(a, b, atol=1e-5) for a, b in zip(m.parameters(), ref[k].parameters()))
        for k, m in [("central", m_c), ("fedprox", m_f)]}
log["identical_to_models_pt"] = same
log["comm_MB_fedprox"] = m_f.comm_mb
json.dump(log, open("convergence_fl.json", "w"), indent=1)
print("same weights as models.pt:", same, flush=True)
