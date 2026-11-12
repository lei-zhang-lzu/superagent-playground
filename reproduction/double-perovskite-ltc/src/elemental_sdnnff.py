"""Elemental spatial-density neural network force field.

Architecture as published by Rodriguez, Lin, Yang et al., npj Comput. Mater.
9, 20 (2023), and used for the double-perovskite screen in Anam et al.,
Adv. Sci. 13, e15766 (2026):

* a Cartesian grid of side 2 Rc, divided into k points along each axis
* a spatial density phi0 and an atomic-number-weighted density phi1
* the central atomic number concatenated with both grids
* hidden layers, a 3-vector pseudo-force, then multiplication by M^{-1}
  so a rotated neighborhood still predicts Cartesian forces

The published weights and the 16,396 DFT configurations are not released.
"""
from __future__ import annotations

import math

import torch
from torch import nn

# Atomic numbers for the species that appear in the double-perovskite screen.
ATOMIC_NUMBER = {
    "H": 1, "Li": 3, "Be": 4, "B": 5, "C": 6, "N": 7, "O": 8, "F": 9,
    "Na": 11, "Mg": 12, "Al": 13, "Si": 14, "P": 15, "S": 16, "Cl": 17,
    "K": 19, "Ca": 20, "Sc": 21, "Ti": 22, "V": 23, "Cr": 24, "Mn": 25,
    "Fe": 26, "Co": 27, "Ni": 28, "Cu": 29, "Zn": 30, "Ga": 31, "Ge": 32,
    "As": 33, "Se": 34, "Br": 35, "Rb": 37, "Sr": 38, "Y": 39, "Zr": 40,
    "Nb": 41, "Mo": 42, "Ru": 44, "Rh": 45, "Pd": 46, "Ag": 47, "Cd": 48,
    "In": 49, "Sn": 50, "Sb": 51, "Te": 52, "I": 53, "Cs": 55, "Ba": 56,
    "Hf": 72, "Ta": 73, "W": 74, "Re": 75, "Os": 76, "Ir": 77, "Pt": 78,
    "Au": 79, "Hg": 80, "Tl": 81, "Pb": 82, "Bi": 83,
}


def cosine_cutoff(distance: torch.Tensor, cutoff: float) -> torch.Tensor:
    """Smooth decay from 1 at the origin to 0 at the cutoff."""
    values = 0.5 * (torch.cos(math.pi * distance / cutoff) + 1.0)
    return torch.where(distance < cutoff, values, torch.zeros_like(values))


def grid_axes(cutoff: float, resolution: int, device, dtype) -> torch.Tensor:
    """k coordinates from -Rc to Rc. Spacing is L = 2 Rc / (k - 1)."""
    return torch.linspace(-cutoff, cutoff, resolution, device=device, dtype=dtype)


class ElementalSDNNFF(nn.Module):
    """One network for every species. Input size is 1 + 2 k^3."""

    def __init__(
        self,
        resolution: int = 8,
        cutoff: float = 6.0,
        hidden: int = 500,
        n_hidden: int = 2,
    ) -> None:
        super().__init__()
        if resolution < 2:
            raise ValueError("resolution k must be at least 2")
        self.resolution = resolution
        self.cutoff = cutoff
        self.spacing = 2.0 * cutoff / (resolution - 1)
        self.density_width = math.sqrt(3.0)  # D in the published descriptor
        n_grid = resolution ** 3
        layers: list[nn.Module] = [nn.Linear(1 + 2 * n_grid, hidden), nn.Tanh()]
        for _ in range(n_hidden - 1):
            layers.extend([nn.Linear(hidden, hidden), nn.Tanh()])
        layers.append(nn.Linear(hidden, 3))
        self.network = nn.Sequential(*layers)

    def descriptor(
        self,
        positions: torch.Tensor,
        numbers: torch.Tensor,
        center: int,
    ) -> torch.Tensor:
        """Density vector for one atom. positions is (N, 3), numbers is (N,)."""
        origin = positions[center]
        delta = positions - origin
        distance = torch.linalg.norm(delta, dim=-1)
        keep = (distance < self.cutoff) & (torch.arange(positions.shape[0], device=positions.device) != center)
        neigh_pos = positions[keep]
        neigh_z = numbers[keep].to(positions.dtype)
        neigh_r = distance[keep]
        axes = grid_axes(self.cutoff, self.resolution, positions.device, positions.dtype)
        gx, gy, gz = torch.meshgrid(axes, axes, axes, indexing="ij")
        grid = torch.stack([gx, gy, gz], dim=-1).reshape(-1, 3) + origin
        if neigh_pos.numel() == 0:
            phi0 = torch.zeros(grid.shape[0], device=positions.device, dtype=positions.dtype)
            phi1 = phi0
        else:
            # (G, M, 3) distance from each grid point to each neighbor.
            pair = torch.linalg.norm(grid[:, None, :] - neigh_pos[None, :, :], dim=-1)
            width = self.density_width * self.spacing
            lobe = 0.5 * (torch.cos(math.pi * pair / width) + 1.0)
            lobe = torch.where(pair < width, lobe, torch.zeros_like(lobe))
            weight = cosine_cutoff(neigh_r, self.cutoff)
            phi0 = torch.sum(lobe * weight[None, :], dim=-1)
            phi1 = torch.sum(lobe * weight[None, :] * neigh_z[None, :], dim=-1)
        central = numbers[center].to(positions.dtype).reshape(1)
        return torch.cat([central, phi0, phi1], dim=0)

    def forward(
        self,
        positions: torch.Tensor,
        numbers: torch.Tensor,
        center: int,
        rotation_inverse: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Cartesian force on one atom. rotation_inverse is M^{-1}, shape (3, 3)."""
        if rotation_inverse is None:
            rotation_inverse = torch.eye(3, device=positions.device, dtype=positions.dtype)
        # The neighborhood is rotated by M. The network predicts the force in
        # that frame, and the published dot layer multiplies by M^{-1}.
        rotation = torch.linalg.inv(rotation_inverse)
        origin = positions[center]
        rotated = (positions - origin) @ rotation.T + origin
        density = self.descriptor(rotated, numbers, center)
        pseudo_force = self.network(density)
        return pseudo_force @ rotation_inverse.T


def committee_uncertainty(forces: torch.Tensor) -> torch.Tensor:
    """Equation (4) of the double-perovskite paper.

    forces has shape (models, atoms, 3). The return value is the maximum,
    over atoms, of the root-mean-square deviation across the committee.
    """
    deviation = forces - forces.mean(dim=0, keepdim=True)
    per_atom = torch.sqrt(torch.mean(torch.sum(deviation ** 2, dim=-1), dim=0))
    return per_atom.max()
