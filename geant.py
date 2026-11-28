"""GEANT (Topology Zoo, Geant2012: 40 PoPs, 61 links) for unseen-topology testing.

Node positions: capital (or main PoP) city of each country; propagation delay from
great-circle distance x 1.25 fibre-route factor at 200 km/ms.
Capacities from the Topology Zoo link labels: >= 10 Gbps -> C=40 units, otherwise C=10.
Domains: 3 communities from greedy modularity (used for correlation and FL clients).
"""
import os
import numpy as np
import networkx as nx
from sim_core import build_topology

CITY = {  # lat, lon
    "IS": (64.15, -21.94), "IE": (53.35, -6.26), "UK": (51.51, -0.13), "NO": (59.91, 10.75),
    "SE": (59.33, 18.07), "FI": (60.17, 24.94), "EE": (59.44, 24.75), "LV": (56.95, 24.11),
    "LT": (54.69, 25.28), "RU": (55.76, 37.62), "DK": (55.68, 12.57), "PL": (52.23, 21.01),
    "NL": (52.37, 4.90), "BE": (50.85, 4.35), "LU": (49.61, 6.13), "FR": (48.86, 2.35),
    "DE": (50.11, 8.68), "CZ": (50.08, 14.44), "CH": (46.20, 6.14), "IT": (45.46, 9.19),
    "ES": (40.42, -3.70), "PT": (38.72, -9.14), "SK": (48.15, 17.11), "HU": (47.50, 19.04),
    "AT": (48.21, 16.37), "SL": (46.06, 14.51), "HR": (45.81, 15.98), "RS": (44.79, 20.45),
    "ME": (42.44, 19.26), "MK": (42.00, 21.43), "BG": (42.70, 23.32), "RO": (44.43, 26.10),
    "TR": (41.01, 28.98), "GR": (37.98, 23.73), "CY": (35.19, 33.38), "IL": (32.09, 34.78),
    "MT": (35.90, 14.51), "BY": (53.90, 27.57), "UA": (50.45, 30.52), "MD": (47.01, 28.86),
}


def haversine(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (*a, *b))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(h))


def load_geant(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "Geant2012.graphml")):
    D = nx.read_graphml(path)
    labels = {n: d["label"] for n, d in D.nodes(data=True)}
    order = sorted(labels, key=lambda n: int(n[1:]))
    idx = {n: i for i, n in enumerate(order)}
    U = nx.Graph()
    caps = {}
    for u, v, d in D.edges(data=True):
        a, b = sorted((idx[u], idx[v]))
        lab = d.get("label", "")
        gbps = float(lab.split()[0]) if lab and lab.split()[0].replace(".", "").isdigit() else 10.0
        if "Mbps" in lab:
            gbps /= 1000
        caps[(a, b)] = max(caps.get((a, b), 0), gbps)
        U.add_edge(a, b)
    edges = []
    for (a, b), g in sorted(caps.items()):
        km = 1.25 * haversine(CITY[labels[order[a]]], CITY[labels[order[b]]])
        edges.append((a, b, max(km, 100.0)))
    comms = nx.community.greedy_modularity_communities(U, cutoff=3, best_n=3)
    dom = {n: k for k, c in enumerate(comms) for n in c}
    topo = build_topology(edges, dom, name="GEANT")
    cap = []
    for u, v in zip(topo["src"], topo["dst"]):
        g = caps[tuple(sorted((u, v)))]
        cap.append(40.0 if g >= 10 else 10.0)
    topo["cap"] = np.array(cap)
    topo["labels"] = [labels[order[i]] for i in range(len(order))]
    topo["gbps"] = caps
    return topo


if __name__ == "__main__":
    t = load_geant()
    print(t["n_nodes"], "nodes", t["E"] // 2, "links", "domains", np.bincount(t["dom"]) // 1,
          "prop ms", t["prop"].min().round(1), t["prop"].max().round(1),
          "cap40 frac", (t["cap"] == 40).mean().round(2))
    print(sorted(set(t["gbps"].values())))
