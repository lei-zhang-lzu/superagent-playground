# Reproduction report

**Paper:** R. Devi, K. T. Butler, G. Sai Gautam, *Leveraging transfer learning for accurate estimation of ionic migration barriers in solids*, npj Comput. Mater. **12**, 88 (2026), doi:10.1038/s41524-026-01972-8

Generated 2026-11-11 09:48 UTC on Linux-6.18.40.1-microsoft-standard-WSL2-x86_64-with-glibc2.43 (CPU-only).

## 1. Summary

Using the models, data and tabulated predictions released by the authors, the headline test-set numbers of MODEL-3 are reproduced: **R² = 0.699 ± 0.096** (paper 0.703 ± 0.109) and **MAE = 0.263 ± 0.034 eV** (paper 0.261 ± 0.034 eV) on the same 60-structure test split. The classifier at E_m < 0.65 eV reaches accuracy 0.783 and precision 0.821 (paper: 80% accuracy, 82.8% precision).

Per-datapoint agreement with the authors' released predictions is r = 0.9997 (mean |Δ| = 0.0153 eV) on the training split, which validates the graph-construction and inference pipeline before the test metrics are computed.

Not reproduced here: re-training the four architectures for 500 epochs (GPU-scale workload, CPU-only environment) and re-running MACE-MP-0 NEB calculations. The MACE comparison is instead re-derived from the released tabulation. See Section 8.

## 2. Data and split verification

| quantity | paper | measured | verdict |
|---|---|---|---|
| migration pathways | 619 | 619 | match |
| E_m range (eV) | 0.03 – 8.77 | 0.0035 – 8.77 | max matches; min differs (0.0035 vs 0.03 eV) |
| GGA fraction (%) | 88.12 | 88.05 | match within rounding |
| Li-containing (%) | 28.3 | 28.27 | match |
| train / test split | 559 / 60 | 559 / 60 | match |
| space groups | 58 | 67 raw symbols | paper likely normalises settings; not reproduced |
| structural groups | 27 | 36 | paper merges variants; not reproduced |
| structural groups in test | 21 | 25 | paper merges variants; not reproduced |

The five-image migration bands used by MODEL-3/MODEL-4 were verified to be the initial configuration plus four linearly interpolated copies of the migrating ion: {'4': 559} for train and {'4': 60} for test.

## 3. Released-model evaluation (Table S5)

| model | test R² (paper) | test R² (reproduced) | test MAE (paper) | test MAE (reproduced) | agreement with tabulated train predictions |
|---|---|---|---|---|---|
| MODEL-3 | 0.703 | 0.699 ± 0.096 | 0.261 | 0.263 ± 0.034 eV | r=0.9997, mean|Δ|=0.0153 eV |
| MODEL-4 | 0.634 | 0.632 ± 0.089 | 0.277 | 0.277 ± 0.039 eV | r=0.9999, mean|Δ|=0.0047 eV |
| MODEL-1-CC | 0.219 | 0.227 ± 0.146 | 0.379 | 0.379 ± 0.059 eV | r=0.9998, mean|Δ|=0.0073 eV |
| MODEL-2 | 0.261 | 0.240 ± 0.347 | 0.382 | 0.384 ± 0.058 eV | r=0.9978, mean|Δ|=0.0147 eV |

Test errors are recomputed with the paper's convention: the mean ± std over 1000 bootstrap resamples of the 60-point test set.

## 4. Scratch (no pre-training) baselines

The released from-scratch checkpoints are evaluated with the same pipeline.  Test scores match Table S5 closely, reproducing the paper's finding that models trained without the MPT pre-training fail to generalise.  Train scores differ more than test scores, indicating the released epoch-500 weights are not exactly the snapshot used for the paper's training-set numbers.  `SCRATCH-SUB` is not evaluated: its additive-subtraction architecture is not in the released code (only the concatenation/add variants are).

| model | train R² (paper) | train R² (reproduced) | test R² (paper) | test R² (reproduced) | test MAE (paper) | test MAE (reproduced) |
|---|---|---|---|---|---|---|
| SCRATCH-CC | 0.777 | 0.840 | -1.241 | -1.241 ± 1.255 | 0.536 | 0.535 ± 0.109 eV |
| SCRATCH-ADD | 0.575 | 0.805 | -0.035 | -0.035 ± 0.324 | 0.451 | 0.451 ± 0.067 eV |

## 5. MACE-MP-0 baseline and the paper's comparison

Re-derived from `TABULATION-GIT-HUB.xlsx` (60 test structures):

| predictor | test R² | test MAE (eV) | classification accuracy |
|---|---|---|---|
| MACE-NEB-RELAX (paper's MLIP) | 0.185 | 0.340 | 0.800 |
| MACE-NEB-NO-RELAX | -60.273 | 1.716 | 0.772 |
| MODEL-3 (paper's predictions) | 0.703 | 0.261 | 0.800 |

Paper states MODEL-3 improves on MACE-RELAX by 280% in test R² and 23.24% in test MAE; from the released table we obtain 280.1% and 23.26%.

## 6. Classical ML baselines

Feature set: 67 selected features (paper: 75).

| model | train R² | train MAE | test R² | test MAE | paper test R² / MAE |
|---|---|---|---|---|---|
| RFR | 0.910 | 0.135 | 0.234 ± 0.450 | 0.329 ± 0.062 | 0.396 / 0.318 |
| GBR | 0.944 | 0.151 | -0.217 ± 0.912 | 0.356 ± 0.083 | 0.097 / 0.299 |

The feature table is not released, so these baselines are an independent rebuild rather than an exact replication: the ranking (RFR > GBR, both clearly below MODEL-3) and the MAE scale are consistent with the paper, while RFR's test R² is lower than the published 0.396.  Two of the 75 published features (chemical ordering) are omitted because of their cost on 600-atom cells.

## 7. Figures

![MODEL-3 parity](results/fig_model3_parity.png)

![Reported vs reproduced test scores](results/fig_model_comparison.png)

![Dataset distribution](results/fig_dataset_distribution.png)

![MODEL-3 classifier](results/fig_classifier.png)

## 8. Deviations and limitations

- **Training was not re-run.** The released checkpoints are evaluated on the released structures; all reported test scores are recomputed from raw structures, not copied from the paper. Full 500-epoch fine-tuning of four architectures is not feasible on the available CPU-only machine.
- **Checkpoint selection.** MODEL-3's `checkpoint_500.pt.bz2` matches the released per-datapoint test predictions (r = 0.999); `best_model.pt.bz2` is slightly worse (r = 0.983), so the epoch-500 checkpoint is used.
- **Target scaling.** The released checkpoints regress min-max normalised targets in [-1, 1] (training E_m range 0.0035–8.77 eV); this transform was inferred from the released predictions and verified per architecture.
- **Space-group / structural-group counts** quoted in the paper (58 and 27) could not be reproduced from the raw dataset labels (67 symbols and 36 crystal classes); the paper most likely normalises space-group settings and merges structural sub-classes.
- **Classical feature set.** The exact 277 features are not released; our rebuild keeps 67 features after the same correlation filter, so RFR/GBR scores are indicative rather than exact.
- **MACE-NEB** calculations were not re-run (MACE-MP-0 on 60 NEB paths is a large GPU workload); the baseline numbers are re-derived from the released table instead.
