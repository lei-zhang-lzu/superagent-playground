# Reproduction report

**Paper:** R. Devi, K. T. Butler, G. Sai Gautam, *Optimal pre-train/fine-tune strategies for accurate material property predictions*, npj Computational Materials **10**, 300 (2024), doi:10.1038/s41524-024-01486-1.

The training result of the paper is that pair-wise pre-train/fine-tune ALIGNN models beat models trained from scratch on the target property, and that a model pre-trained on the other six properties at once (MPT) has a lower MAE than pair-wise transfer on 5 of the 7 targets, including a JARVIS-DFT 2D band-gap set that was not part of pre-training. Those model runs are not repeated. Checkpoints and `prediction_results_*.csv` files are distributed from the authors' OneDrive link, not from the git tree.

The cumulative multi-property table is quoted as 132,270 structures. Fine-tuning used a learning rate of 10^-3, a 90:10 train/test split, and a further 90:10 train/validation split of the training portion.

| code | paper N | matminer dataset | measured N | verdict |
|---|---:|---|---:|---|
| GV | 10987 | — | — | not re-downloaded |
| PH | 1265 | phonon_dielectric_mp | 1296 | different snapshot |
| FE | 132752 | — | — | not re-downloaded |
| BG | 106113 | — | — | not re-downloaded |
| PZ | 941 | piezoelectric_tensor | 941 | match |
| DC | 1056 | dielectric_constant | 1056 | match |
| EBG | 4604 | expt_gap | 6354 | different snapshot |

- **GV.** DFT shear moduli from a Materials Project snapshot; matminer elastic_tensor_2015 has 1,181 rows and is an older subset.
- **PH.** Petretto phonon set. matminer distributes 1,296 compounds; the paper uses 1,265.
- **FE.** Materials Project formation energies. The full snapshot is not re-downloaded.
- **BG.** Materials Project PBE band gaps. The full snapshot is not re-downloaded.
- **PZ.** de Jong piezoelectric tensor set.
- **DC.** Petousis dielectric tensor set.
- **EBG.** Kingsbury experimental gaps. Current matminer expt_gap is larger than the filtered 4,604-row table used in the paper.
