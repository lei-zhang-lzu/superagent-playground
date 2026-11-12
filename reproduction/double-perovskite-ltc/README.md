# Reproduction: record-low lattice thermal conductivity in double perovskites

Reproduction of

> M. Z. Anam, A. Rodriguez, R. Rurali, M. Hu,
> *Machine learning discovery of record-low lattice thermal conductivity
> in double perovskites*, **Advanced Science 13, e15766 (2026)**,
> doi:[10.1002/advs.202515766](https://doi.org/10.1002/advs.202515766).

The paper trains Elemental-SDNNFF on DFT forces for 9709 cubic
double perovskites from the Open Quantum Materials Database, keeps
1597 dynamically stable compounds, and reports
Cs<sub>2</sub>HgPtCl<sub>6</sub> at 0.071 W m<sup>−1</sup> K<sup>−1</sup>
(300 K) after three-phonon, four-phonon, and off-diagonal contributions.

The trained potential, the per-structure conductivities, and Table S1
are not in a public code repository. The data-availability statement
points only at the supplementary Word file. Retraining the potential
and rerunning ShengBTE on 9709 structures is a DFT-scale workload and
is not done here. `src/check_claims.py` recomputes every arithmetic
relation stated in the main text and records where those relations
disagree with each other.

## Running

```bash
python src/check_claims.py
```

`REPORT.md` is rewritten from the checks.
