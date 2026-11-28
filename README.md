# Risk-Aware Routing with Federated Uncertainty-Aware Graph Attention Networks (FedUGAT-RA)

This repository contains the simulation code of FedUGAT-RA, a risk-aware routing scheme that controls the tail of the end-to-end delay.

## Method

1. A graph attention network (GATv2 on the line graph) predicts the mean and the standard deviation of the delay of each link.
   The model is trained with federated learning (FedProx) across three network domains, so no domain shares its raw data.
2. The risk-aware K-shortest-paths heuristic (RA-KSP) uses these predictions.
   It builds a small set of candidate paths with Yen's algorithm and selects the path with the lowest conditional value-at-risk (CVaR) of the delay.
3. A rerouting phase moves flows one by one, and only when the total CVaR decreases.
   This phase converges in a finite number of moves.

The scheme is compared with min-hop routing, ECMP, delay-based shortest-path routing and mean-variance shortest-path routing.
It is evaluated on NSFNET, on the GEANT topology (not seen during training) and with packet-level ns-3 simulations.

## Repository structure

| File or folder | Content |
|---|---|
| `sim_core.py` | NSFNET topology, domains and stochastic link delay model |
| `geant.py` | GEANT topology builder (Topology Zoo data in `data/`) |
| `routing.py` | Baselines, RA-KSP and the rerouting phase |
| `gat.py` | Uncertainty-aware GAT, centralized, FedProx and local training, calibration |
| `train.py` | Trains the GAT models (output: `models.pt`, `calibration.json`) |
| `experiments.py` | Experiments on NSFNET (output: `results.json`) |
| `experiments_geant.py` | Experiments on GEANT (output: `results_geant.json`) |
| `exp_reroute.py` | Rerouting experiments (output: `reroute_*.json`) |
| `convergence_fl.py` | Federated learning convergence (output: `convergence_fl.json`) |
| `ns3/` | ns-3 network builder, driver and validation runs |
| `make_figs.py`, `make_figs_validation.py`, `paper_figs.py` | Figures and result tables |
| `figures/` | Generated figures |
| `*.json`, `results_*.md`, `results_table.csv` | Saved results |

## Requirements

- Python 3.10 or later
- `pip install -r requirements.txt`
- ns-3 3.44 with Python bindings for the packet-level runs (`pip install ns3`)

## How to run

```
python train.py
python experiments.py 25
python experiments_geant.py 20 150
python exp_reroute.py nsfnet
python exp_reroute.py geant
python convergence_fl.py
cd ns3 && python ns3_validate.py 8 2 && cd ..
NS3_MODE=reroute python ns3/ns3_validate.py 8 2
python make_figs.py
python make_figs_validation.py
python paper_figs.py
```

Training takes about 15 minutes on 2 CPU cores.
The ns-3 validation takes about 45 minutes.

## Main settings

- RA-KSP: K = 4 candidate paths, λ ∈ {0, 0.25, 0.5, 1, 2, 4}, α = 0.95, β = 1.2, γ = 1.
- Rerouting threshold: δ = 0.5 ms.
- GAT: hidden size 32, 2 layers, 4 attention heads.
- Federated learning: 3 non-IID domain clients, 2,500 scenarios each, 50 rounds, FedProx with μ = 0.01.
- Evaluation: 4,000 correlated Monte Carlo samples per scenario, paired Wilcoxon signed-rank tests over the seeds.

## Note on data

`samples_high.npz` (raw delay samples, about 110 MB) is not stored here because it exceeds the GitHub file size limit.
`experiments.py` regenerates it.

## Authors

Hussein Taleb, Ali Ballout, Ali Medlej and Kamil Badereldine.
Faculty of Science, Lebanese International University (LIU), Lebanon.
