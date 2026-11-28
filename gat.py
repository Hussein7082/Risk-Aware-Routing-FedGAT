"""
Uncertainty-aware GATv2 on the line graph (nodes = directed links).
Outputs per-link mean delay mu and log-variance; trained with Gaussian NLL
on raw delay measurements (no access to true statistics).

Training modes:
  - central : pooled data from all domains
  - fedprox : FedProx across 3 domain clients (non-IID), only weights shared
  - local   : each domain trains alone on its own data
"""
import copy
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sim_core import TOPO, Scenario, DELAY_SCALE, N_DOMAINS
from sim_core import path_links

torch.set_num_threads(2)
_A_CACHE = {}


def adj():
    key = TOPO.get("name", "")
    if key not in _A_CACHE:
        _A_CACHE[key] = torch.tensor(TOPO["A"])
    return _A_CACHE[key]
N_SAMPLES = 64


class GATv2Layer(nn.Module):
    def __init__(self, din, dout, heads=4):
        super().__init__()
        self.h, self.d = heads, dout // heads
        self.Wl = nn.Linear(din, dout)
        self.Wr = nn.Linear(din, dout)
        self.att = nn.Parameter(torch.randn(heads, self.d) * 0.1)
        self.proj = nn.Linear(dout, dout)
        self.norm = nn.LayerNorm(dout)
        self.res = nn.Linear(din, dout) if din != dout else nn.Identity()

    def forward(self, x, A, return_att=False):
        B, N, _ = x.shape
        xl = self.Wl(x).view(B, N, self.h, self.d)          # source j
        xr = self.Wr(x).view(B, N, self.h, self.d)          # target i
        e = F.leaky_relu(xr.unsqueeze(2) + xl.unsqueeze(1), 0.2)  # B,i,j,h,d
        e = (e * self.att).sum(-1)                           # B,i,j,h
        e = e.masked_fill(A.unsqueeze(0).unsqueeze(-1) == 0, -1e9)
        a = torch.softmax(e, dim=2)
        out = torch.einsum("bijh,bjhd->bihd", a, xl).reshape(B, N, -1)
        out = self.norm(F.elu(self.proj(out)) + self.res(x))
        return (out, a) if return_att else out


class UGAT(nn.Module):
    def __init__(self, din, hidden=32, layers=2, heads=4):
        super().__init__()
        dims = [din] + [hidden] * layers
        self.layers = nn.ModuleList(
            [GATv2Layer(dims[i], dims[i + 1], heads) for i in range(layers)])
        self.head = nn.Sequential(nn.Linear(hidden + din, hidden), nn.ELU(),
                                  nn.Linear(hidden, 2))
        self.register_buffer("xm", torch.zeros(din))
        self.register_buffer("xs", torch.ones(din))
        self.register_buffer("sig_scale", torch.ones(1))

    def forward(self, x):
        x = (x - self.xm) / self.xs
        h = x
        for l in self.layers:
            h = l(h, adj())
        o = self.head(torch.cat([h, x], -1))
        mu = F.softplus(o[..., 0]) + 1e-3
        logvar = o[..., 1].clamp(-12, 8)
        return mu, logvar


def gaussian_nll(mu, logvar, y, mask):
    # y: B,S,N   mu/logvar: B,N   mask: B,N
    nll = 0.5 * (logvar.unsqueeze(1) + (y - mu.unsqueeze(1)) ** 2
                 / logvar.exp().unsqueeze(1))
    nll = nll.mean(1)
    return (nll * mask).sum() / mask.sum()


# ------------------------------------------------------------------ data
_KPATHS = None


def _kpaths():
    import networkx as nx, itertools
    global _KPATHS
    if _KPATHS is None:
        G = TOPO["G"]
        _KPATHS = {}
        nn_ = TOPO["n_nodes"]
        for s in range(nn_):
            for d in range(nn_):
                if s != d:
                    _KPATHS[(s, d)] = [path_links(p) for p in itertools.islice(
                        nx.shortest_simple_paths(G, s, d), 3)]
    return _KPATHS


def make_dataset(n, rng, burst_prob=0.3, domain_mask=None, true_stats=False):
    """Random scenarios + random flow loads. Labels are raw delay samples."""
    kp = _kpaths()
    X, Y, M, TS = [], [], [], []
    for _ in range(n):
        lo = rng.uniform(0.1, 0.45)
        sc = Scenario(rng, (lo, lo + 0.25), burst_prob=burst_prob)
        f = np.zeros(sc.E)
        for _ in range(rng.integers(0, 90)):
            s, d = rng.choice(TOPO["n_nodes"], 2, replace=False)
            L = kp[(s, d)][rng.integers(len(kp[(s, d)]))]
            f[L] += rng.uniform(0.2, 1.0)
        f = np.minimum(f, np.maximum(0.97 * sc.C - sc.bg, 0))
        X.append(sc.features(f))
        Y.append(sc.sample(f, N_SAMPLES, rng) / DELAY_SCALE)
        m = np.ones(sc.E) if domain_mask is None else (TOPO["dom"] == domain_mask)
        M.append(m.astype(np.float32))
        if true_stats:
            mu, sd = sc.true_stats(f, rng, T=4000)
            TS.append(np.stack([mu, sd]))
    out = [torch.tensor(np.array(X)), torch.tensor(np.array(Y), dtype=torch.float32),
           torch.tensor(np.array(M))]
    if true_stats:
        out.append(np.array(TS))
    return out


# --------------------------------------------------------------- training
def _train_epochs(model, X, Y, M, epochs, lr, rng, prox_ref=None, prox_mu=0.0,
                  bs=64, opt=None):
    opt = opt or torch.optim.Adam(model.parameters(), lr=lr)
    n = len(X)
    for _ in range(epochs):
        perm = torch.tensor(rng.permutation(n))
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            mu, lv = model(X[idx])
            loss = gaussian_nll(mu, lv, Y[idx], M[idx])
            if prox_ref is not None:
                loss = loss + prox_mu / 2 * sum(
                    ((p - q.detach()) ** 2).sum()
                    for p, q in zip(model.parameters(), prox_ref.parameters()))
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
    return opt


def init_model(Xall, seed=0):
    torch.manual_seed(seed)
    m = UGAT(Xall.shape[-1])
    m.xm.copy_(Xall.reshape(-1, Xall.shape[-1]).mean(0))
    m.xs.copy_(Xall.reshape(-1, Xall.shape[-1]).std(0) + 1e-6)
    return m


def train_central(clients, epochs=40, lr=2e-3, seed=0, callback=None):
    X = torch.cat([c[0] for c in clients]); Y = torch.cat([c[1] for c in clients])
    M = torch.cat([c[2] for c in clients])
    model = init_model(X, seed)
    rng = np.random.default_rng(seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    for ep in range(epochs):
        _train_epochs(model, X, Y, M, 1, lr, rng, opt=opt)
        sched.step()
        if callback is not None:
            callback(ep, model)
    return model


def train_fedprox(clients, rounds=40, local_epochs=1, lr=2e-3, mu=0.01, seed=0,
                  log=None, callback=None):
    Xall = torch.cat([c[0] for c in clients])
    glob = init_model(Xall, seed)
    rng = np.random.default_rng(seed)
    sizes = np.array([c[2].sum().item() for c in clients])
    w = sizes / sizes.sum()
    comm_floats = 0
    for r in range(rounds):
        lr_r = lr * 0.5 * (1 + np.cos(np.pi * r / rounds))
        states = []
        for (X, Y, M) in clients:
            loc = copy.deepcopy(glob)
            _train_epochs(loc, X, Y, M, local_epochs, lr_r, rng,
                          prox_ref=glob, prox_mu=mu)
            states.append(loc.state_dict())
        new = {}
        for k in states[0]:
            if k in ("xm", "xs", "sig_scale"):
                new[k] = states[0][k]
            else:
                new[k] = sum(wi * s[k] for wi, s in zip(w, states))
        glob.load_state_dict(new)
        comm_floats += 2 * len(clients) * sum(p.numel() for p in glob.parameters())
        if log is not None:
            log.append(r)
        if callback is not None:
            callback(r, glob)
    glob.comm_mb = comm_floats * 4 / 1e6
    return glob


def train_local(clients, epochs=40, lr=2e-3, seed=0):
    models = []
    for c in clients:
        models.append(train_central([c], epochs, lr, seed))
    return models


# ------------------------------------------------------------ calibration
@torch.no_grad()
def predict(model, X):
    model.eval()
    mu, lv = model(X)
    sd = (0.5 * lv).exp() * model.sig_scale
    return mu.numpy() * DELAY_SCALE, sd.numpy() * DELAY_SCALE


@torch.no_grad()
def calibrate(model, X, Y, M):
    """Post-hoc scalar sigma scaling minimising validation NLL."""
    model.eval()
    mu, lv = model(X)
    best, bs = 1e9, 1.0
    for s in np.linspace(0.5, 2.5, 81):
        nll = gaussian_nll(mu, lv + 2 * np.log(s), Y, M).item()
        if nll < best:
            best, bs = nll, s
    model.sig_scale.fill_(bs)
    return bs


class GATEstimator:
    """Plugs a trained model (or per-domain local models) into routing."""

    def __init__(self, model, name="GAT"):
        self.model, self.name = model, name

    def __call__(self, sc, f):
        x = torch.tensor(sc.features(f)).unsqueeze(0)
        if isinstance(self.model, list):          # local-only: own domain's model
            mu = np.zeros(sc.E); sd = np.zeros(sc.E)
            for dom, m in enumerate(self.model):
                a, b = predict(m, x)
                sel = TOPO["dom"] == dom
                mu[sel], sd[sel] = a[0][sel], b[0][sel]
            return mu, sd
        mu, sd = predict(self.model, x)
        return mu[0], sd[0]
