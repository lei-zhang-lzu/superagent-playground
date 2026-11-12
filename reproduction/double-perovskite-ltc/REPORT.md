# Reproduction report

**Paper:** M. Z. Anam, A. Rodriguez, R. Rurali, M. Hu, *Machine learning discovery of record-low lattice thermal conductivity in double perovskites*, Advanced Science **13**, e15766 (2026), doi:10.1002/advs.202515766.

Elemental-SDNNFF was not retrained, and ShengBTE was not rerun. The authors state that the supporting data are in the supplementary Word file (`advs73904-sup-0001-SuppMat.docx`), including Table S1 for the 47 ultralow-conductivity structures. That file is not a versioned dataset, so the checks below use only numbers printed in the main text.

## Screening counts stated in the text

- 9709 cubic Fm-3m double perovskites from OQMD, 1597 dynamically stable (16.4%), imaginary-frequency cutoff −0.01 THz.
- Force test on 6157 unseen configurations: RMSE 55.1 meV/Å, R² 0.98.
- Second- and third-order IFC RMSE on 118 structures: 0.13 eV/Å² and 0.95 eV/Å³.
- log κ total MAE on 100 structures versus DFT: 0.204 log(W m⁻¹ K⁻¹).
- 47 ML structures had κ total < 0.1 W m⁻¹ K⁻¹ with three-phonon scattering; the paper says none of those stayed below 0.1 after a three-phonon DFT recalculation.
- Cs2HgPtCl6 band gap 0.35 eV in this work, 0.418 eV in OQMD.

## Relations recomputed from the printed Cs2HgPtCl6 numbers

| check | result | detail |
|---|---|---|
| kappa_p + kappa_c equals the reported total | holds | 0.018 + 0.053 = 0.071; paper total 0.071 |
| off-diagonal share is about 70 percent | holds | 0.053 / 0.071 = 74.6% (paper: approximately 70% at 300 K) |
| 300 K total is about three times dry air | holds | 0.071 / 0.026 = 2.73 (paper: just 3 times air) |
| DynaPhoPy total matches the ShengBTE total | holds | |0.072 - 0.071| = 0.001 W m^-1 K^-1 |
| 6x6x6 primitive supercell has 2160 atoms | holds | 6^3 x 10 = 2160 |
| 700 K total is below the paper's air value | holds | 0.035 < 0.05 W m^-1 K^-1 |
| Cs2HgPtCl6 is strictly the lowest quoted 4-phonon total | does not hold | Cs2HgPtCl6 0.071 vs Cs2AgOsBr6 0.063 |
| printed DynaPhoPy kappa_c is 70 percent of the printed total | does not hold | paper prints kappa_c ~ 0.5 and ~70% of the total; 70% of 0.072 is 0.050 |

## Where the main text disagrees with itself

The abstract and the conclusion call 0.071 W m⁻¹ K⁻¹ the record-low room-temperature conductivity and say Cs2HgPtCl6 is the lowest of the 47 four-phonon calculations. The same section also prints Cs2AgOsBr6 at 0.063 W m⁻¹ K⁻¹. Those two statements cannot both be true. Table S1 is the place that would resolve the ordering, and it is not in a form this script can read.

The DynaPhoPy paragraph says κc ∼ 0.5 W m⁻¹ K⁻¹ is almost 70% of the total, and then gives the total as 0.072 W m⁻¹ K⁻¹. Seventy percent of 0.072 is 0.050, not 0.5. The ShengBTE split 0.018 + 0.053 = 0.071 does make the off-diagonal part 74.6% of the total, which is the “approximately 70%” stated for the four-phonon ShengBTE result.

Dry air near 300 K is about 0.026 W m⁻¹ K⁻¹, so 0.071 is 2.73 times that value. The paper describes this as just 3 times the conductivity of air. At 700 K the paper's own air figure is about 0.05 W m⁻¹ K⁻¹, and 0.035 is below it.
