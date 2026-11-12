# Reproduction: literature-derived migration-barrier dataset

Reproduction of the dataset paper

> R. Devi, A. Balasubramanian, K. T. Butler, G. Sai Gautam,
> *A literature-derived dataset of migration barriers for quantifying ionic
> transport in battery materials*, **Scientific Data** (2025),
> doi:[10.1038/s41597-025-06196-x](https://doi.org/10.1038/s41597-025-06196-x).
> Preprint: [arXiv:2508.06459](https://arxiv.org/abs/2508.06459).

The paper curates 619 DFT-NEB migration barriers and releases them as
`EM-COMPLETE-DATASET.json`. This check recomputes the counts, distributions,
and intercalant statistics quoted in the paper from that file. It does not
repeat the VASP relaxations or NEB calculations. The paper states that no
analysis code was released.

The companion model paper is already reproduced in
`../migration-barriers/`.

## Running

```bash
python src/verify_dataset.py
```

The script uses the JSON already downloaded by `../migration-barriers/` when
that file is present. Otherwise it clones
[sai-mat-group/migration-barrier-dataset](https://github.com/sai-mat-group/migration-barrier-dataset)
into `data/`. Results are written to `results/verification.json` and `REPORT.md`.
