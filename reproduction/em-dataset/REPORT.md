# Reproduction report

**Paper:** R. Devi, A. Balasubramanian, K. T. Butler, G. Sai Gautam, *A literature-derived dataset of migration barriers for quantifying ionic transport in battery materials*, Scientific Data, doi:10.1038/s41597-025-06196-x.

Counts below are recomputed from `EM-COMPLETE-DATASET.json`. DFT-NEB calculations were not repeated. The released JSON has no column for electrode versus electrolyte, charged versus discharged, or whether a barrier was recalculated by the authors, so the paper's 528/91, 71.4/23.6/5, and 15.8/84.2 splits are not re-derived.

| quantity | paper | measured | verdict |
|---|---:|---:|---|
| pathways | 619 | 619 | match |
| distinct reduced formulas | 443 | 435 | differs |
| structural-group labels | 27 | 36 | differs |
| space-group symbols | 58 | 67 | differs |
| parsed space-group numbers | 58 | 53 | differs |
| GGA fraction (%) | 88.05 | 88.05 | match |
| GGA+U fraction (%) | 7.27 | 7.27 | match |
| SCAN fraction (%) | 3.07 | 3.07 | match |
| LDA fraction (%) | 1.61 | 1.62 | differs |
| minimum Em (eV) | 0.03 | 0.0035 | differs |
| maximum Em (eV) | 8.77 | 8.77 | match |
| mean Em (eV) | 0.848 | 0.849 | differs |
| std Em (eV) | 0.824 | 0.826 | differs |
| fraction Em < 1 eV (%) | 73.4 | 72.9 | differs |
| fraction 1–2 eV (%) | 19.4 | 19.9 | differs |
| fraction Em > 2 eV (%) | 7.2 | 7.3 | match |
| Li pathways (%) | 28.27 | 28.27 | match |
| Sr pathways | 2 | 2 | match |
| Al pathways | 7 | 7 | match |
| Rb pathways | 8 | 8 | match |
| layered pathways | 98 | 98 | match |
| orthorhombic pathways (parsed symbols) | 205 | 206 | differs |
| hexagonal pathways (parsed symbols) | 6 | 6 | match |
| Fd-3m pathways (raw symbol) | 94 | 95 | differs |
| systems with more than one pathway | 99 | 100 | differs |
| entries in those systems | 275 | 284 | differs |

## Endpoints

The smallest stored barrier is 0.0035 eV (b-Li3PS4_9, Pnma). The paper's quoted floor of 0.03 eV is the next value: TiO2_Li (P42/mnm, RUTILE), which is the charged rutile TiO2 entry the paper calls charged-LiTiO2.

The maximum is 8.77 eV for LiRuO2_1 (Pnnm, RUTILE), matching discharged LiRuO2 in Pnnm.

## Labels the file does not reproduce directly

Crystal-class strings in the file: 36 (paper: 27 structural groups). Raw space-group symbols: 67; 597 entries resolve to an international number, giving 53 distinct numbers (paper: 58). Parsed crystal systems: {'triclinic': 72, 'cubic': 117, 'monoclinic': 95, 'orthorhombic': 206, 'trigonal': 55, 'tetragonal': 52, 'hexagonal': 6}. Hexagonal matches the paper's 6 entries. Orthorhombic is 206 against the paper's 205. 22 entries use a symbol that does not map to a space-group number (including the words Triclinic, Trigonal, and Monoclinic) and are left out of that count.

Intercalant counts treat the mobile ion as the Li/Na/K/Rb/Mg/Ca/Sr/Zn/Al species with the largest fractional displacement between the stored endpoints. Li, Sr, Al, and Rb match the paper. Multiple-pathway systems are reduced formulas that occur more than once (100 formulas, 284 entries; paper: 99 systems, 275 entries).

JSON keys: XC, bibtex, crystal_class, formula, jid, space_group, structure_fin, structure_ini, sys_name, target. The dataset README on GitHub lists an eleventh `calc_metadata` field. That field is not in `EM-COMPLETE-DATASET.json`. LDA is 10/619 = 1.616%, which the paper prints as 1.61%.
