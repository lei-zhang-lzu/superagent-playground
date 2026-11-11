"""Reconstruct the released ALIGNN-derived models and run them on released data.

The authors ship, for every architecture, the model source (``alignn_multi.py``),
a ``graphs_multi.py`` copy of the JARVIS graph featurizer and a bz2-compressed
checkpoint.  We import each directory's own source file (the architectures are
subtly different, so mixing them would silently corrupt the weights) and build
graphs with that directory's featurizer.
"""
from __future__ import annotations

import bz2
import importlib.util
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import torch

from common import paper_dir


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_checkpoint(path: Path) -> dict:
    with bz2.open(path, "rb") as fh:
        raw = fh.read()
    ckpt = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=False)
    if isinstance(ckpt, dict) and "model" in ckpt:
        return ckpt["model"]
    return ckpt


def pymatgen_atoms_to_jarvis(atoms_dict: dict):
    """Convert the released legacy pymatgen dict into a JARVIS ``Atoms`` object.

    The released files use the old ``{"lattice_mat", "coords", "elements",
    "cartesian"}`` layout that ``Structure.from_dict`` no longer accepts in
    current pymatgen, so build the ``Structure`` explicitly.  This is exactly
    what the authors' helper did on their pymatgen version.
    """
    import numpy as np
    from pymatgen.core import Lattice, Structure
    from pymatgen.io.jarvis import JarvisAtomsAdaptor

    lattice = Lattice(np.array(atoms_dict["lattice_mat"], dtype=float))
    structure = Structure(
        lattice,
        atoms_dict["elements"],
        atoms_dict["coords"],
        coords_are_cartesian=bool(atoms_dict.get("cartesian", False)),
        validate_proximity=False,
    )
    return JarvisAtomsAdaptor.get_atoms(structure)


class BandGraphBuilder:
    """Builds (graph, line-graph) pairs for the 5-image migration band."""

    def __init__(self, model_dir: Path, cutoff: float = 6.0, max_neighbors: int = 12):
        self.graphs_mod = load_module(model_dir / "graphs_multi.py", f"gm_{model_dir.name}")
        self.cutoff = cutoff
        self.max_neighbors = max_neighbors

    def build(self, atoms_dict: dict):
        atoms = pymatgen_atoms_to_jarvis(atoms_dict)
        return self.graphs_mod.Graph.atom_dgl_multigraph(
            atoms,
            neighbor_strategy="k-nearest",
            cutoff=self.cutoff,
            max_neighbors=self.max_neighbors,
            atom_features="cgcnn",
            compute_line_graph=True,
            use_canonize=True,
        )


class SubgraphBandGraphBuilder(BandGraphBuilder):
    """MODEL-4: full band graph plus the local sub-graph around the 5 images."""

    def build(self, atoms_dict: dict):
        atoms = pymatgen_atoms_to_jarvis(atoms_dict)
        g, sub = self.graphs_mod.Graph.atom_dgl_multigraph(
            atoms,
            neighbor_strategy="k-nearest",
            cutoff=self.cutoff,
            max_neighbors=self.max_neighbors,
            atom_features="cgcnn",
            compute_line_graph=False,
            use_canonize=True,
        )
        # graphs_multi returns the sub-graph without a line graph; the attention
        # head consumes one, built exactly like Graph.atom_dgl_multigraph does.
        lg = g.line_graph(shared=True)
        lg.apply_edges(self.graphs_mod.compute_bond_cosines)
        sub_lg = sub.line_graph(shared=True)
        sub_lg.apply_edges(self.graphs_mod.compute_bond_cosines)
        return (g, lg), (sub, sub_lg)


def predict_band(model, graphs, batch_size: int = 32):
    preds = []
    with torch.no_grad(), redirect_stdout(io.StringIO()):
        for i in range(0, len(graphs), batch_size):
            chunk = graphs[i : i + batch_size]
            g = batch_graph_pairs(chunk)
            # Band models take the (g, lg) tuple directly.
            out = model(g)
            preds.extend(out.detach().reshape(-1).tolist())
    return preds


def batch_graph_pairs(chunk):
    """dgl.batch of (graph, line-graph) tuples, keeping the graph/line graph split."""
    import dgl

    gs = dgl.batch([c[0] for c in chunk])
    lgs = dgl.batch([c[1] for c in chunk])
    return gs, lgs


def predict_pairs(model, pairs, batch_size: int = 32, delta: bool = False):
    import dgl

    preds = []
    with torch.no_grad(), redirect_stdout(io.StringIO()):
        for i in range(0, len(pairs), batch_size):
            chunk = pairs[i : i + batch_size]
            gi = dgl.batch([c[0][0] for c in chunk])
            lgi = dgl.batch([c[0][1] for c in chunk])
            gf = dgl.batch([c[1][0] for c in chunk])
            lgf = dgl.batch([c[1][1] for c in chunk])
            out = model([(gi, lgi), (gf, lgf)])
            preds.extend(out.detach().reshape(-1).tolist())
    return preds
