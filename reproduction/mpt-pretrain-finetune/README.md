# Reproduction: pre-train / fine-tune strategies for material properties

Reproduction of

> R. Devi, K. T. Butler, G. Sai Gautam,
> *Optimal pre-train/fine-tune strategies for accurate material property
> predictions*, **npj Computational Materials 10, 300 (2024)**,
> doi:[10.1038/s41524-024-01486-1](https://doi.org/10.1038/s41524-024-01486-1).
> Preprint: [arXiv:2406.13142](https://arxiv.org/abs/2406.13142).

The paper pre-trains and fine-tunes ALIGNN on seven materials datasets
(941 to 132,752 entries) and reports that pair-wise transfer learning beats
training from scratch, and that a multi-property pre-trained model beats
pair-wise transfer on 5 of 7 properties. Checkpoints and per-trial prediction
tables are not in the git repository; the authors host them on OneDrive.
Re-training those models is a GPU workload and is not run here.

What is checked is the public matminer sources for the dataset sizes quoted
in Section 2.2, where a current matminer dataset is the same collection the
paper cites.

## Running

```bash
python src/check_sources.py
```

`REPORT.md` records the size comparison and the limits of this check.
