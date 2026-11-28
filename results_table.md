
### Low load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Decision (ms) |
|---|---|---|---|---|---|
| OSPF (min-hop) | 30.1 ± 1.5 | 76.8 ± 10.5 | 68.4 | 4.2 | 0.06 |
| ECMP | 28.9 ± 1.5 | 72.0 ± 10.5 | 64.7 | 3.3 | 0.07 |
| Dijkstra-mean (M/M/1) | 28.3 ± 1.8 | 82.7 ± 16.7 | 72.5 | 3.6 | 0.10 |
| RA-KSP (M/M/1) | 27.1 ± 1.5 | 70.5 ± 13.5 | 62.1 | 2.8 | 1.87 |
| Dijkstra-mean (FedGAT) | 27.0 ± 1.3 | 65.5 ± 11.1 | 58.5 | 2.4 | 1.02 |
| Mean-var SP λ=1 (FedGAT) | 27.2 ± 1.0 | 48.9 ± 4.7 | 44.8 | 1.7 | 1.03 |
| Ablation: RA-KSP basic | 27.3 ± 1.0 | 47.4 ± 4.5 | 43.6 | 1.3 | 3.11 |
| Ablation: + stretch bound | 26.6 ± 1.1 | 53.3 ± 6.0 | 48.4 | 1.7 | 3.18 |
| Ablation: + externality | 27.0 ± 1.0 | 46.6 ± 4.5 | 42.9 | 1.1 | 4.17 |
| RA-KSP (GAT local-only) | 26.4 ± 1.0 | 52.1 ± 5.8 | 47.2 | 1.6 | 7.19 |
| RA-KSP (GAT centralised) | 26.4 ± 1.0 | 50.4 ± 4.9 | 45.9 | 1.4 | 4.14 |
| FedUGAT-RA (proposed) | 26.5 ± 1.1 | 52.9 ± 6.2 | 48.0 | 1.6 | 4.19 |
| RA-KSP (Oracle bound) | 26.3 ± 1.0 | 49.6 ± 4.7 | 45.3 | 1.3 | 22.20 |

### Medium load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Decision (ms) |
|---|---|---|---|---|---|
| OSPF (min-hop) | 38.1 ± 3.7 | 175.4 ± 52.8 | 149.3 | 7.6 | 0.06 |
| ECMP | 36.3 ± 3.7 | 165.9 ± 55.6 | 137.6 | 6.2 | 0.07 |
| Dijkstra-mean (M/M/1) | 34.9 ± 4.3 | 167.2 ± 68.9 | 138.2 | 5.7 | 0.10 |
| RA-KSP (M/M/1) | 32.4 ± 3.2 | 132.4 ± 49.4 | 110.5 | 4.7 | 1.87 |
| Dijkstra-mean (FedGAT) | 30.8 ± 1.9 | 92.6 ± 18.7 | 81.4 | 4.4 | 1.02 |
| Mean-var SP λ=1 (FedGAT) | 32.6 ± 1.8 | 63.6 ± 6.9 | 58.0 | 6.5 | 1.03 |
| Ablation: RA-KSP basic | 32.0 ± 1.6 | 63.9 ± 7.3 | 58.2 | 5.4 | 3.11 |
| Ablation: + stretch bound | 30.2 ± 1.6 | 74.5 ± 10.9 | 66.5 | 3.6 | 3.18 |
| Ablation: + externality | 30.9 ± 1.3 | 60.0 ± 6.4 | 54.7 | 4.0 | 4.17 |
| RA-KSP (GAT local-only) | 29.7 ± 1.4 | 68.1 ± 8.3 | 61.7 | 3.3 | 7.19 |
| RA-KSP (GAT centralised) | 29.5 ± 1.3 | 65.2 ± 7.6 | 58.9 | 3.0 | 4.14 |
| FedUGAT-RA (proposed) | 29.9 ± 1.5 | 71.7 ± 10.2 | 64.2 | 3.2 | 4.19 |
| RA-KSP (Oracle bound) | 29.4 ± 1.4 | 64.5 ± 7.5 | 58.5 | 2.8 | 22.20 |

### High load

| Algorithm | Mean (ms) | P99 (ms) | CVaR95 (ms) | SLA viol. (%) | Decision (ms) |
|---|---|---|---|---|---|
| OSPF (min-hop) | 57.5 ± 9.0 | 458.7 ± 139.4 | 362.1 | 13.5 | 0.06 |
| ECMP | 52.0 ± 8.3 | 382.5 ± 126.7 | 309.3 | 11.1 | 0.07 |
| Dijkstra-mean (M/M/1) | 47.8 ± 8.1 | 333.2 ± 117.6 | 274.9 | 9.7 | 0.10 |
| RA-KSP (M/M/1) | 41.5 ± 4.8 | 235.3 ± 66.9 | 203.8 | 8.0 | 1.87 |
| Dijkstra-mean (FedGAT) | 38.9 ± 3.7 | 167.6 ± 53.8 | 146.4 | 8.5 | 1.02 |
| Mean-var SP λ=1 (FedGAT) | 46.4 ± 4.7 | 132.7 ± 26.6 | 117.3 | 20.1 | 1.03 |
| Ablation: RA-KSP basic | 42.9 ± 3.8 | 117.8 ± 23.1 | 106.1 | 16.8 | 3.11 |
| Ablation: + stretch bound | 38.7 ± 3.1 | 139.9 ± 33.1 | 123.8 | 9.3 | 3.18 |
| Ablation: + externality | 41.2 ± 3.8 | 110.0 ± 23.7 | 99.6 | 14.6 | 4.17 |
| RA-KSP (GAT local-only) | 37.7 ± 3.1 | 127.5 ± 33.1 | 113.9 | 8.7 | 7.19 |
| RA-KSP (GAT centralised) | 36.9 ± 2.6 | 115.3 ± 24.0 | 103.9 | 8.4 | 4.14 |
| FedUGAT-RA (proposed) | 37.5 ± 2.8 | 129.3 ± 28.7 | 115.8 | 8.4 | 4.19 |
| RA-KSP (Oracle bound) | 36.0 ± 2.6 | 102.8 ± 17.8 | 93.2 | 8.1 | 22.20 |
