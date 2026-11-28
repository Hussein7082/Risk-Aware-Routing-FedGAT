"""
Flow-level stochastic network simulator for risk-aware routing experiments.

Delay model per directed link e (milliseconds):
    d_e = prop_e + Q_e
    Q_e | rho_e(t) ~ Gamma(shape k_e, mean m_e(rho_e(t)))
    m_e(rho) = s0_e * rho/(1-rho) * (ca2_e + 1)/2      (Kingman G/G/1 approximation)
    k_e      = 2/(ca2_e + 1)                           (burstier link -> heavier tail)
    rho_e(t) = (bg_e(t) + f_e) / C_e
    bg_e(t)  = bg_e * exp(sbg_e * X_e(t) - sbg_e^2/2)  (log-normal background fluctuation)
    X_e(t)   = r * Z_domain(t) + sqrt(1-r^2) * Z_e(t)  (links in one domain are correlated)

Routers do NOT observe ca2_e or sbg_e. They observe: capacity, propagation delay,
mean utilization counters, and a short measurement window of delays/utilization.
"""
import numpy as np
import networkx as nx

# NSFNET (14 nodes, 21 bidirectional links, distances in km)
NSFNET_EDGES = [
    (0, 1, 2100), (0, 2, 3000), (0, 7, 4800), (1, 2, 1200), (1, 3, 1500),
    (2, 5, 3600), (3, 4, 1200), (3, 10, 3900), (4, 5, 2400), (4, 6, 1200),
    (5, 9, 2100), (5, 13, 3600), (6, 7, 1200), (7, 8, 1500), (8, 9, 1500),
    (8, 11, 600), (8, 12, 600), (10, 11, 1200), (10, 12, 1500), (11, 13, 600),
    (12, 13, 300),
]
# Three administrative domains (used for correlation and for federated clients)
DOMAIN_OF_NODE = {0: 0, 1: 0, 2: 0, 3: 0,
                  4: 1, 5: 1, 6: 1, 7: 1, 9: 1,
                  8: 2, 10: 2, 11: 2, 12: 2, 13: 2}
N_DOMAINS = 3
RHO_CAP = 0.99
CORR = 0.6          # intra-domain correlation of background fluctuations
W_MEAS = 30         # measurement window length (samples)
DELAY_SCALE = 50.0  # ms, for normalising model targets


def build_topology(edges=NSFNET_EDGES, domain_of_node=DOMAIN_OF_NODE, name="NSFNET"):
    links = []
    for u, v, km in edges:
        links.append((u, v, km))
        links.append((v, u, km))
    E = len(links)
    src = np.array([l[0] for l in links])
    dst = np.array([l[1] for l in links])
    prop = np.array([l[2] for l in links]) / 200.0  # ~200 km/ms in fibre
    G = nx.DiGraph()
    for i, (u, v, _) in enumerate(links):
        G.add_edge(u, v, idx=i)
    # line-graph adjacency: directed links sharing any endpoint (+ self loops)
    A = np.zeros((E, E), dtype=np.float32)
    for i in range(E):
        for j in range(E):
            if {src[i], dst[i]} & {src[j], dst[j]}:
                A[i, j] = 1.0
    dom = np.array([domain_of_node[s] for s in src])
    n_nodes = len(domain_of_node)
    return dict(G=G, E=E, src=src, dst=dst, prop=prop, A=A, dom=dom,
                n_nodes=n_nodes, name=name, cap=None)


TOPO = build_topology()


def set_topology(topo):
    """Switch the active topology in place (all modules share the TOPO dict)."""
    TOPO.clear()
    TOPO.update(topo)


class Scenario:
    """Random network state: capacities, hidden burstiness, background load."""

    def __init__(self, rng, load_range=(0.35, 0.6), burst_prob=None,
                 topo=None):
        topo = topo or TOPO
        self.topo = topo
        E = topo["E"]
        self.E = E
        if topo.get("cap") is not None:          # real capacities (e.g. GEANT)
            self.C = topo["cap"].astype(float).copy()
        else:
            self.C = rng.choice([10.0, 40.0], size=E, p=[0.6, 0.4])
        self.s0 = 2.0 * (10.0 / self.C)
        if burst_prob is None:
            burst_prob = 0.3
        bp = np.broadcast_to(np.asarray(burst_prob, dtype=float), (E,)) \
            if np.ndim(burst_prob) == 0 else burst_prob[topo["dom"]]
        bursty = rng.random(E) < bp
        self.bursty = bursty
        self.ca2 = np.where(bursty, rng.uniform(4, 10, E), rng.uniform(0.3, 1.0, E))
        self.sbg = np.where(bursty, rng.uniform(0.12, 0.22, E), rng.uniform(0.03, 0.08, E))
        self.u0 = rng.uniform(*load_range, E)
        self.bg = self.u0 * self.C
        self.prop = topo["prop"]
        self.dom = topo["dom"]
        self.k = 2.0 / (self.ca2 + 1.0)
        # measurement window at the current operating point (no new flows yet)
        d, rho = self.sample(np.zeros(E), W_MEAS, rng, return_rho=True)
        self.meas_mean = d.mean(0)
        self.meas_std = d.std(0)
        self.meas_util_std = rho.std(0)

    def sample(self, f, T, rng, return_rho=False):
        """Joint (correlated) link-delay samples, shape (T, E)."""
        E = self.E
        Zd = rng.standard_normal((T, N_DOMAINS))
        Ze = rng.standard_normal((T, E))
        X = CORR * Zd[:, self.dom] + np.sqrt(1 - CORR ** 2) * Ze
        bg_t = self.bg * np.exp(self.sbg * X - self.sbg ** 2 / 2)
        rho = np.minimum((bg_t + f) / self.C, RHO_CAP)
        m = self.s0 * rho / (1 - rho) * (self.ca2 + 1) / 2
        q = rng.gamma(self.k, m / self.k)
        d = self.prop + q
        return (d, rho) if return_rho else d

    def mean_util(self, f):
        return (self.bg + f) / self.C

    def true_stats(self, f, rng, T=4000):
        d = self.sample(f, T, rng)
        return d.mean(0), d.std(0)

    def features(self, f):
        """Observable per-link features for the GAT (no hidden parameters)."""
        rho = np.minimum(self.mean_util(f), 0.97)
        return np.stack([
            rho,
            np.log1p(rho / (1 - rho)),
            self.C / 40.0,
            self.prop / 20.0,
            np.log1p(self.meas_mean),
            np.log1p(self.meas_std),
            self.meas_util_std * 10,
            self.u0,                      # utilisation during measurement window
            np.log1p(self.meas_std) - np.log1p(self.meas_mean - self.prop + 1e-3),
        ], axis=1).astype(np.float32)


def path_links(path, topo=None):
    G = (topo or TOPO)["G"]
    return [G[path[i]][path[i + 1]]["idx"] for i in range(len(path) - 1)]
