# Validation results

## A. GEANT (unseen topology, zero-shot)
Zero-shot link-delay prediction quality on GEANT: {"central": {"sd_logcorr": 0.983017965578973, "PICP90": 94.02296789617486, "mu_MAE": 0.44362062534461927}, "fedprox": {"sd_logcorr": 0.9781794474431812, "PICP90": 92.57650273224044, "mu_MAE": 0.5345022934975185}, "M/M/1": {"sd_logcorr": 0.5934493208373027, "PICP90": 88.24368169398907, "mu_MAE": 1.1501187911037514}}

### GEANT — low load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) |
|---|---|---|---|---|
| OSPF (min-hop) | 21.5 ± 1.1 | 65.5 ± 14.3 | 57.3 | 2.5 |
| ECMP | 21.9 ± 1.3 | 62.5 ± 15.4 | 55.1 | 3.1 |
| Dijkstra-mean (M/M/1) | 18.4 ± 0.9 | 51.2 ± 10.1 | 45.2 | 1.5 |
| RA-KSP (M/M/1) | 18.3 ± 0.9 | 49.8 ± 10.2 | 44.0 | 1.4 |
| Dijkstra-mean (FedGAT) | 18.2 ± 0.9 | 48.2 ± 10.1 | 42.8 | 1.3 |
| RA-KSP (GAT centralised) | 18.2 ± 0.8 | 44.8 ± 9.9 | 40.0 | 1.1 |
| FedUGAT-RA (proposed) | 18.3 ± 0.8 | 44.7 ± 9.9 | 40.0 | 1.1 |
| RA-KSP (Oracle bound) | 18.2 ± 0.8 | 44.2 ± 9.9 | 39.5 | 1.1 |

Wilcoxon p (proposed vs ...): p99_vs_Dijkstra-mean (M/M/1)=0.0000, cvar95_vs_Dijkstra-mean (M/M/1)=0.0000, mean_vs_Dijkstra-mean (M/M/1)=0.0532, sla_viol_vs_Dijkstra-mean (M/M/1)=0.0000, p99_vs_Dijkstra-mean (FedGAT)=0.0000, cvar95_vs_Dijkstra-mean (FedGAT)=0.0000, mean_vs_Dijkstra-mean (FedGAT)=0.0583, sla_viol_vs_Dijkstra-mean (FedGAT)=0.0000

### GEANT — medium load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) |
|---|---|---|---|---|
| OSPF (min-hop) | 28.2 ± 2.7 | 153.3 ± 41.7 | 126.2 | 4.5 |
| ECMP | 28.4 ± 2.9 | 148.1 ± 47.1 | 122.0 | 5.6 |
| Dijkstra-mean (M/M/1) | 23.3 ± 2.3 | 107.6 ± 35.3 | 90.7 | 3.1 |
| RA-KSP (M/M/1) | 22.8 ± 2.3 | 102.7 ± 35.4 | 85.6 | 2.8 |
| Dijkstra-mean (FedGAT) | 22.6 ± 2.2 | 99.3 ± 35.4 | 82.9 | 2.6 |
| RA-KSP (GAT centralised) | 22.6 ± 2.2 | 93.8 ± 35.2 | 78.1 | 2.2 |
| FedUGAT-RA (proposed) | 22.7 ± 2.2 | 93.9 ± 35.3 | 78.3 | 2.2 |
| RA-KSP (Oracle bound) | 22.6 ± 2.2 | 93.1 ± 35.3 | 77.6 | 2.1 |

Wilcoxon p (proposed vs ...): p99_vs_Dijkstra-mean (M/M/1)=0.0000, cvar95_vs_Dijkstra-mean (M/M/1)=0.0000, mean_vs_Dijkstra-mean (M/M/1)=0.0014, sla_viol_vs_Dijkstra-mean (M/M/1)=0.0000, p99_vs_Dijkstra-mean (FedGAT)=0.0000, cvar95_vs_Dijkstra-mean (FedGAT)=0.0000, mean_vs_Dijkstra-mean (FedGAT)=0.2943, sla_viol_vs_Dijkstra-mean (FedGAT)=0.0000

### GEANT — high load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) |
|---|---|---|---|---|
| OSPF (min-hop) | 40.4 ± 3.5 | 317.1 ± 52.1 | 253.9 | 8.6 |
| ECMP | 40.8 ± 3.3 | 321.2 ± 55.6 | 253.8 | 9.5 |
| Dijkstra-mean (M/M/1) | 31.7 ± 3.1 | 223.9 ± 48.6 | 181.0 | 6.0 |
| RA-KSP (M/M/1) | 30.2 ± 2.9 | 197.2 ± 46.5 | 162.0 | 5.3 |
| Dijkstra-mean (FedGAT) | 29.4 ± 2.8 | 183.8 ± 45.8 | 148.5 | 4.5 |
| RA-KSP (GAT centralised) | 29.3 ± 2.8 | 172.2 ± 46.5 | 138.4 | 3.9 |
| FedUGAT-RA (proposed) | 29.4 ± 2.8 | 175.0 ± 45.7 | 140.3 | 4.0 |
| RA-KSP (Oracle bound) | 29.2 ± 2.8 | 171.0 ± 46.5 | 137.5 | 3.9 |

Wilcoxon p (proposed vs ...): p99_vs_Dijkstra-mean (M/M/1)=0.0000, cvar95_vs_Dijkstra-mean (M/M/1)=0.0000, mean_vs_Dijkstra-mean (M/M/1)=0.0000, sla_viol_vs_Dijkstra-mean (M/M/1)=0.0000, p99_vs_Dijkstra-mean (FedGAT)=0.0004, cvar95_vs_Dijkstra-mean (FedGAT)=0.0000, mean_vs_Dijkstra-mean (FedGAT)=0.9273, sla_viol_vs_Dijkstra-mean (FedGAT)=0.0000

## B. ns-3 packet-level validation (NSFNET)
Sim-to-real link-std prediction: {"M/M/1 model": {"log_corr": 0.11284186778308354, "median_ape_pct": 89.50141381757739, "n": 449}, "FedGAT (trained on flow-level sim only)": {"log_corr": 0.9144146264721396, "median_ape_pct": 110.52549645803771, "n": 449}}

### ns-3 — medium load (8 seeds)

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Loss (%) |
|---|---|---|---|---|---|
| OSPF (min-hop) | 27.6 ± 1.1 | 40.3 ± 3.6 | 37.8 | 1.4 | 0.00 |
| ECMP | 26.1 ± 0.7 | 37.2 ± 3.2 | 35.0 | 0.5 | 0.00 |
| Dijkstra-mean (M/M/1) | 25.5 ± 1.0 | 40.4 ± 3.2 | 37.6 | 1.3 | 0.00 |
| RA-KSP (M/M/1) | 24.9 ± 0.9 | 37.3 ± 2.2 | 34.8 | 0.5 | 0.00 |
| RA-KSP (measured stats) | 28.0 ± 1.9 | 44.6 ± 6.8 | 41.9 | 2.6 | 0.00 |
| Dijkstra-mean (FedGAT) | 25.1 ± 1.1 | 37.6 ± 2.6 | 35.1 | 0.8 | 0.00 |
| FedUGAT-RA (proposed) | 24.9 ± 0.8 | 34.2 ± 1.6 | 32.3 | 0.3 | 0.00 |

Wilcoxon p (proposed vs ...): p99_vs_Dijkstra-mean (M/M/1)=0.0078, cvar95_vs_Dijkstra-mean (M/M/1)=0.0078, mean_vs_Dijkstra-mean (M/M/1)=0.0078, sla_viol_vs_Dijkstra-mean (M/M/1)=0.0078, p99_vs_Dijkstra-mean (FedGAT)=0.0078, cvar95_vs_Dijkstra-mean (FedGAT)=0.0078, mean_vs_Dijkstra-mean (FedGAT)=0.5469, sla_viol_vs_Dijkstra-mean (FedGAT)=0.0156, p99_vs_RA-KSP (measured stats)=0.0078, cvar95_vs_RA-KSP (measured stats)=0.0078, mean_vs_RA-KSP (measured stats)=0.0078, sla_viol_vs_RA-KSP (measured stats)=0.0156

### ns-3 — high load (8 seeds)

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Loss (%) |
|---|---|---|---|---|---|
| OSPF (min-hop) | 40.4 ± 6.1 | 78.9 ± 13.5 | 73.7 | 13.9 | 0.00 |
| ECMP | 38.6 ± 7.3 | 74.1 ± 14.8 | 69.0 | 12.1 | 0.00 |
| Dijkstra-mean (M/M/1) | 34.2 ± 3.8 | 67.6 ± 6.3 | 62.4 | 9.4 | 0.00 |
| RA-KSP (M/M/1) | 32.8 ± 4.1 | 64.9 ± 6.7 | 59.8 | 8.1 | 0.00 |
| RA-KSP (measured stats) | 34.0 ± 4.1 | 59.7 ± 7.8 | 55.7 | 8.5 | 0.00 |
| Dijkstra-mean (FedGAT) | 30.1 ± 3.1 | 54.6 ± 7.4 | 50.5 | 5.3 | 0.00 |
| FedUGAT-RA (proposed) | 29.6 ± 2.9 | 50.7 ± 7.5 | 47.0 | 3.9 | 0.00 |

Wilcoxon p (proposed vs ...): p99_vs_Dijkstra-mean (M/M/1)=0.0078, cvar95_vs_Dijkstra-mean (M/M/1)=0.0078, mean_vs_Dijkstra-mean (M/M/1)=0.0078, sla_viol_vs_Dijkstra-mean (M/M/1)=0.0078, p99_vs_Dijkstra-mean (FedGAT)=0.0391, cvar95_vs_Dijkstra-mean (FedGAT)=0.0391, mean_vs_Dijkstra-mean (FedGAT)=0.4609, sla_viol_vs_Dijkstra-mean (FedGAT)=0.0781, p99_vs_RA-KSP (measured stats)=0.0078, cvar95_vs_RA-KSP (measured stats)=0.0078, mean_vs_RA-KSP (measured stats)=0.0078, sla_viol_vs_RA-KSP (measured stats)=0.0078
