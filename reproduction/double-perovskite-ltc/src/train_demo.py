#!/usr/bin/env python3
"""Train Elemental-SDNNFF on a synthetic force law.

The published double-perovskite run used 16,396 DFT configurations
(1,311,680 force vectors) and a committee of six networks. Those DFT
forces are not released. This demo checks that the published architecture
can be trained: a 10-atom ABC2D6 cell with forces F = -k (r - r0).
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from elemental_sdnnff import ATOMIC_NUMBER, ElementalSDNNFF, committee_uncertainty

# Cs2HgPtCl6 in a 10-atom primitive cell, slightly rattled.
SPECIES = ["Cs", "Cs", "Hg", "Pt", "Cl", "Cl", "Cl", "Cl", "Cl", "Cl"]
LATTICE = 10.6


def reference_positions(generator: torch.Generator) -> torch.Tensor:
    base = torch.tensor(
        [
            [0.00, 0.00, 0.00],
            [0.50, 0.50, 0.50],
            [0.25, 0.25, 0.25],
            [0.75, 0.75, 0.75],
            [0.25, 0.25, 0.00],
            [0.25, 0.75, 0.00],
            [0.75, 0.25, 0.00],
            [0.75, 0.75, 0.00],
            [0.00, 0.25, 0.25],
            [0.00, 0.75, 0.25],
        ],
        dtype=torch.float32,
    )
    return base * LATTICE + 0.03 * torch.randn(base.shape, generator=generator)


def harmonic_forces(positions: torch.Tensor, rest: torch.Tensor, spring: float = 2.0) -> torch.Tensor:
    return -spring * (positions - rest)


def main() -> int:
    generator = torch.Generator().manual_seed(0)
    numbers = torch.tensor([ATOMIC_NUMBER[name] for name in SPECIES], dtype=torch.long)
    rest = reference_positions(generator)
    frames = [reference_positions(generator) for _ in range(24)]
    model = ElementalSDNNFF(resolution=4, cutoff=6.0, hidden=64, n_hidden=2)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    def loss_on(frame: torch.Tensor) -> torch.Tensor:
        target = harmonic_forces(frame, rest)
        predicted = torch.stack([model(frame, numbers, i) for i in range(frame.shape[0])])
        return torch.mean((predicted - target) ** 2)

    before = torch.stack([loss_on(frame) for frame in frames]).mean().item()
    model.train()
    for step in range(40):
        frame = frames[step % len(frames)]
        optimizer.zero_grad()
        loss = loss_on(frame)
        loss.backward()
        optimizer.step()
        if step % 10 == 0:
            print(f"step {step:02d}  mse {loss.item():.5f}")
    model.eval()
    with torch.no_grad():
        after = torch.stack([loss_on(frame) for frame in frames]).mean().item()
    print(f"mean mse {before:.5f} -> {after:.5f}")
    if not after < before:
        print("training did not reduce the synthetic force error", file=sys.stderr)
        return 1

    committee = [
        ElementalSDNNFF(resolution=4, cutoff=6.0, hidden=32, n_hidden=2) for _ in range(6)
    ]
    frame = frames[0]
    with torch.no_grad():
        stacked = torch.stack(
            [
                torch.stack([member(frame, numbers, i) for i in range(frame.shape[0])])
                for member in committee
            ]
        )
    epsilon = committee_uncertainty(stacked)
    print(f"untrained committee of 6: max force uncertainty {epsilon.item():.4f} eV/A")
    print("synthetic training loop finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())
