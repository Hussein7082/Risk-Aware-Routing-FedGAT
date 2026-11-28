"""
Routing algorithms: baselines and the proposed RA-KSP heuristic.

Every algorithm routes flows one at a time (online), with load feedback:
after each flow is placed, link estimates are refreshed by the estimator.

Estimators return per-link (mu, sigma) in ms given current assigned load f:
  - MM1Estimator   : model-based (assumes Poisson/M/M/1, ignores burstiness)
  - GATEstimator   : learned uncertainty-aware GAT (proposed)
  - OracleEstimator: true marginal stats via Monte Carlo (upper bound)
"""
import itertools
import time
import numpy as np
import networkx as nx
from scipy.stats import norm
from sim_core import TOPO, path_links

ALPHA = 0.95
CVAR_K = norm.pdf(norm.ppf(ALPHA)) / (1 - ALPHA)   # ~2.063
LAMBDAS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
K_PATHS = 4
SIG_REF = 10.0   # ms, makes lambda dimensionless in w = mu + lambda*sigma^2/SIG_REF
UTIL_LIMIT = 0.95
MEAN_DEMAND = 0.6   # average flow demand, used to estimate flows per link


# ---------------------------------------------------------------- estimators
class MM1Estimator:
    name = "M/M/1"

    def __call__(self, sc, f):
        rho = np.minimum(sc.mean_util(f), 0.97)
        q = sc.s0 * rho / (1 - rho)
        return sc.prop + q, q          # exponential sojourn: sd = mean


class OracleEstimator:
    name = "Oracle"

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)

    def __call__(self, sc, f):
        return sc.true_stats(f, self.rng, T=3000)


# ------------------------------------------------------------- path helpers
def feasible_graph(sc, f, b):
    G = TOPO["G"]
    util_after = (sc.bg + f + b) / sc.C
    H = nx.DiGraph()
    for u, v, d in G.edges(data=True):
        if util_after[d["idx"]] <= UTIL_LIMIT:
            H.add_edge(u, v, idx=d["idx"])
    return H


def set_weights(H, w):
    for u, v, d in H.edges(data=True):
        d["w"] = float(w[d["idx"]])


def path_cvar(links, mu, sd):
    m = mu[links].sum()
    s = np.sqrt((sd[links] ** 2).sum())
    return m + CVAR_K * s


# ------------------------------------------------------------ algorithms
class MinHop:
    """OSPF with unit weights (hop count)."""
    name = "OSPF (min-hop)"
    estimator = None

    def route(self, sc, f, s, d, b, rng):
        H = feasible_graph(sc, f, b)
        try:
            return nx.shortest_path(H, s, d)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None


class ECMP:
    """Random choice among equal-cost (min-hop) paths."""
    name = "ECMP"
    estimator = None

    def route(self, sc, f, s, d, b, rng):
        H = feasible_graph(sc, f, b)
        try:
            paths = list(nx.all_shortest_paths(H, s, d))
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None
        return paths[rng.integers(len(paths))]


class DelaySP:
    """Load-aware Dijkstra on estimated mean delay (delay-based OSPF-TE)."""

    def __init__(self, estimator, name=None):
        self.estimator = estimator
        self.name = name or f"Dijkstra-mean ({estimator.name})"

    def route(self, sc, f, s, d, b, rng):
        mu, _ = self.estimator(sc, f + b)      # look-ahead: include this flow
        H = feasible_graph(sc, f, b)
        set_weights(H, mu)
        try:
            return nx.shortest_path(H, s, d, weight="w")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None


class MeanVarSP:
    """Single-lambda mean-variance shortest path (classic risk-averse SP)."""

    def __init__(self, estimator, lam=1.0, name=None):
        self.estimator, self.lam = estimator, lam
        self.name = name or f"Mean-var SP ({estimator.name})"

    def route(self, sc, f, s, d, b, rng):
        mu, sd = self.estimator(sc, f + b)     # look-ahead: include this flow
        H = feasible_graph(sc, f, b)
        set_weights(H, mu + self.lam * sd ** 2 / SIG_REF)
        try:
            return nx.shortest_path(H, s, d, weight="w")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None


class RAKSP:
    """Proposed Risk-Aware K-Shortest-Paths heuristic.

    1. surrogate weights w(lambda) = mu + lambda*sigma^2/SIG_REF for lambda in LAMBDAS
    2. Yen's K shortest paths for each lambda -> merged candidate set
    3. capacity-feasibility filter (graph pruning)
    4. score each candidate by Gaussian CVaR_alpha of end-to-end delay
    5. return argmin CVaR (ties -> fewer hops)
    """

    """
    Optional refinements (used by the full proposed method):
      beta  : mean-delay stretch bound — discard candidates whose expected delay
              exceeds beta x the best candidate's expected delay
      gamma : congestion-externality weight — add gamma * sum_e n_e*(mu_e(f+b)-mu_e(f)),
              the extra expected delay imposed on the ~n_e flows already on link e
    """

    def __init__(self, estimator, lambdas=LAMBDAS, K=K_PATHS, beta=None,
                 gamma=0.0, name=None):
        self.estimator, self.lambdas, self.K = estimator, lambdas, K
        self.beta, self.gamma = beta, gamma
        self.name = name or f"RA-KSP ({estimator.name})"

    def candidates(self, H, mu, sd, s, d):
        cands = {}
        for lam in self.lambdas:
            set_weights(H, mu + lam * sd ** 2 / SIG_REF)
            try:
                gen = nx.shortest_simple_paths(H, s, d, weight="w")
                for p in itertools.islice(gen, self.K):
                    cands[tuple(p)] = True
            except (nx.NetworkXNoPath, nx.NodeNotFound):
                return []
        return [list(p) for p in cands]

    def route(self, sc, f, s, d, b, rng):
        mu, sd = self.estimator(sc, f + b)     # look-ahead: include this flow
        H = feasible_graph(sc, f, b)
        cands = self.candidates(H, mu, sd, s, d)
        if not cands:
            return None
        if self.gamma > 0:
            mu0, _ = self.estimator(sc, f)
            ext = (f / MEAN_DEMAND) * np.maximum(mu - mu0, 0)
        scores = []
        for p in cands:
            L = path_links(p)
            score = path_cvar(L, mu, sd)
            if self.gamma > 0:
                score += self.gamma * ext[L].sum()
            scores.append((score, mu[L].sum(), len(p), p))
        if self.beta:
            best_mean = min(x[1] for x in scores)
            scores = [x for x in scores if x[1] <= self.beta * best_mean]
        return min(scores, key=lambda x: (x[0], x[2]))[3]


# --------------------------------------------------------------- simulation
def run_online(alg, sc, flows, rng):
    """Route flows sequentially; return assigned load, paths, decision times."""
    f = np.zeros(sc.E)
    paths, times = [], []
    for (s, d, b) in flows:
        t0 = time.perf_counter()
        p = alg.route(sc, f, s, d, b, rng)
        times.append(time.perf_counter() - t0)
        if p is not None:
            f[path_links(p)] += b
        paths.append(p)
    return f, paths, np.array(times)


def evaluate(sc, f, paths, rng, T=4000, sla_slack=40.0):
    """Monte Carlo evaluation with correlated joint link delays."""
    D = sc.sample(f, T, rng)               # (T, E)
    G = TOPO["G"]
    means, p99s, cvars, viol = [], [], [], []
    blocked = 0
    for p in paths:
        if p is None:
            blocked += 1
            continue
        L = path_links(p)
        x = D[:, L].sum(1)
        q95 = np.quantile(x, ALPHA)
        means.append(x.mean())
        p99s.append(np.quantile(x, 0.99))
        cvars.append(x[x >= q95].mean())
        # SLA: min-propagation path delay + slack
        best_prop = nx.shortest_path_length(
            G, p[0], p[-1], weight=lambda u, v, dd: sc.prop[dd["idx"]])
        viol.append((x > best_prop + sla_slack).mean())
    util = sc.mean_util(f)
    return dict(mean=np.mean(means), p99=np.mean(p99s), cvar95=np.mean(cvars),
                sla_viol=np.mean(viol) * 100, max_util=util.max(),
                blocked=blocked / len(paths) * 100)


def random_flows(rng, n=60, b_range=(0.2, 1.0), n_nodes=None):
    n_nodes = n_nodes or TOPO["n_nodes"]
    flows = []
    for _ in range(n):
        s, d = rng.choice(n_nodes, 2, replace=False)
        flows.append((int(s), int(d), float(rng.uniform(*b_range))))
    return flows


# ------------------------------------------------- Phase 2: iterative rerouting
def total_cvar(estimator, sc, paths, flows):
    """Phi: sum over routed flows of the Gaussian CVaR of their end-to-end delay,
    with link statistics evaluated at the current total load."""
    f = np.zeros(sc.E)
    for p, (_, _, b) in zip(paths, flows):
        if p is not None:
            f[path_links(p)] += b
    mu, sd = estimator(sc, f)
    phi = 0.0
    for p in paths:
        if p is not None:
            phi += path_cvar(path_links(p), mu, sd)
    return phi, f


def reroute(alg, sc, paths, flows, delta=0.5, max_sweeps=50):
    """Best-improvement rerouting (Algorithm 2).

    In each sweep, every flow g in turn evaluates the RA-KSP candidate paths
    (computed with g removed from the network) and moves to the candidate that
    minimises Phi, only if Phi decreases by at least delta (ms).
    Stops after a sweep with no accepted move.  Phi > 0, so the number of
    accepted moves is at most Phi_0 / delta (finite termination).
    Returns new paths and a trace of (sweep, moves, Phi).
    """
    est = alg.estimator
    paths = [None if p is None else list(p) for p in paths]
    phi, f = total_cvar(est, sc, paths, flows)
    trace = [(0, 0, phi)]
    moves_total = 0
    for sweep in range(1, max_sweeps + 1):
        moves = 0
        for g, (s, d, b) in enumerate(flows):
            pg = paths[g]
            if pg is None:
                continue
            f_minus = f.copy(); f_minus[path_links(pg)] -= b
            mu, sd = est(sc, f_minus + b)
            H = feasible_graph(sc, f_minus, b)
            cands = alg.candidates(H, mu, sd, s, d)
            best_phi, best_p = phi, None
            for c in cands:
                if c == pg:
                    continue
                trial = list(paths); trial[g] = c
                ph, _ = total_cvar(est, sc, trial, flows)
                if ph < best_phi:
                    best_phi, best_p = ph, c
            if best_p is not None and best_phi <= phi - delta:
                paths[g] = best_p
                f = f_minus.copy(); f[path_links(best_p)] += b
                phi = best_phi
                moves += 1
        moves_total += moves
        trace.append((sweep, moves_total, phi))
        if moves == 0:
            break
    return paths, f, trace
