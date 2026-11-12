# Elemental-SDNNFF for double-perovskite lattice thermal conductivity

Reproduction of the force field used in

> M. Z. Anam, A. Rodriguez, R. Rurali, M. Hu,
> *Machine learning discovery of record-low lattice thermal conductivity
> in double perovskites*, **Advanced Science 13, e15766 (2026)**,
> doi:[10.1002/advs.202515766](https://doi.org/10.1002/advs.202515766).

The network is the Elemental-SDNNFF of Rodriguez et al., npj Comput.
Mater. **9**, 20 (2023). Each atom is described by a Cartesian density
grid. One channel is the neighbor density and the other is that density
multiplied by atomic number. The central atomic number is concatenated,
two hidden layers produce a three-component pseudo-force, and
multiplication by the inverse rotation puts the force back in Cartesian
coordinates. The double-perovskite paper trains six copies and ranks
unseen 80-atom supercells by the committee uncertainty in its Equation (4).

## What is not in the paper's release

The run that produced the reported force RMSE of 55.1 meV/Å used
16,396 DFT configurations (1,311,680 force vectors) drawn from
970,900 displaced supercells, then about 670 more configurations
chosen by active learning. The authors point to the supplementary
Word file for supporting data and, in the earlier Elemental-SDNNFF
papers, say the weights are available from the corresponding author.
Those DFT forces and weights are not in this repository, so this
code does not reproduce the published 0.071 W m⁻¹ K⁻¹ result.

`src/train_demo.py` trains the same architecture on a 10-atom
Cs2HgPtCl6 cell whose forces are a harmonic spring. That only checks
that the network and the committee uncertainty can be trained and
evaluated. The hidden width in the demo is 64 rather than the
published 500, so the demo fits in a short CPU run.

`src/check_claims.py` only checks arithmetic printed in the main text.
It is not a reproduction of the potential.

## Running

```bash
python src/train_demo.py
python src/check_claims.py
```
