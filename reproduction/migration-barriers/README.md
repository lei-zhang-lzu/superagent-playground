# Reproduction: transfer learning for ionic migration barriers

Reproduction of

> R. Devi, K. T. Butler, G. Sai Gautam,
> *Leveraging transfer learning for accurate estimation of ionic migration
> barriers in solids*, **npj Computational Materials 12, 88 (2026)**,
> doi:[10.1038/s41524-026-01972-8](https://doi.org/10.1038/s41524-026-01972-8)

The paper fine-tunes a multi-property-pretrained ALIGNN model (MPT) on a
literature-curated dataset of 619 DFT-NEB migration barriers, proposes four
architectures to inject the migration-pathway direction (MODEL-1 ... MODEL-4),
and reports MODEL-3 as the best model (test R² = 0.703 ± 0.109, MAE =
0.261 ± 0.034 eV).

All artefacts used here are public: the
[migration-barrier dataset](https://github.com/sai-mat-group/migration-barrier-dataset)
and the paper's
[model/data repository](https://github.com/sai-mat-group/predicting-migration-barriers).

## What is checked

| # | Step | Script |
|---|------|--------|
| 0 | download dataset, train/test structures, checkpoints, tabulation workbook | `src/download_data.py` |
| 1 | dataset and split verification (619 pathways, 559/60 split, five-image construction) | `src/dataset_checks.py` |
| 2 | re-run the released checkpoints and recompute Table S5 test scores | `src/evaluate_released_models.py` |
| 2b | re-run the released from-scratch checkpoints (no pre-training) | `src/evaluate_scratch.py` |
| 3 | rebuild the classical RFR/GBR baselines from matminer features | `src/classical_ml.py` |
| 4 | parity/classification figures | `src/make_figures.py` |
| 5 | assemble `REPORT.md` from the recorded results | `src/make_report.py` |

`REPORT.md` contains the full comparison with the published numbers, including
the discrepancies we found.

## Environment

Python 3.11 with CPU PyTorch.  See `requirements.txt`.  The versions that were
actually used for the results in `REPORT.md`:

```
torch 2.2.1+cpu, dgl 2.1.0, torchdata 0.7.1, alignn 2026.11.1,
pymatgen, jarvis-tools, matminer 0.10.1, scikit-learn
```

## Running

```bash
python src/download_data.py            # ~1 GB sparse clone of the model repo
python src/dataset_checks.py
python src/evaluate_released_models.py --models MODEL-3
python src/evaluate_released_models.py \
    --models MODEL-4 MODEL-1-CC MODEL-2 --train-limit 64 \
    --out released_model_metrics_others.json
python src/classical_ml.py
python src/make_figures.py
python src/make_report.py
```

Data are downloaded to `data/` and results are written to `results/`
(both are git-ignored; only code, figures and the report are committed).

## Scope and caveats

* The released checkpoints are used for the quantitative model reproduction.
  Re-training the four architectures for 500 epochs each is a GPU workload and
  was out of scope for this CPU-only environment; the report separates what was
  reproduced from what was not.
* The MACE-MP-0 NEB baseline (`MACE-RELAX`, Table S5) is not re-run; its numbers
  are re-derived from the released tabulation to check the paper's comparison.
* The authors do not release the exact 277-feature table used for RFR/GBR, so
  those baselines are rebuilt from the SI feature descriptions.
