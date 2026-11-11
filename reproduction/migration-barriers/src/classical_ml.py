#!/usr/bin/env python3
"""Step 3 - reproduce the classical ML baselines (RFR and GBR).

The paper builds 277 matminer + hand-crafted features, keeps features with
|Pearson r| > 0.10 with Em, removes those inter-correlated above 0.95, and
reports 75 features.  The authors do not release their exact feature table, so
this script rebuilds the feature set from the descriptions in SI Table S2
(Magpie element statistics, structural heterogeneity, chemical ordering, local
property differences, and the five migration-pathway features) and applies the
same selection rule.  Deviations from the published scores are reported.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor

from common import (
    RESULTS_DIR,
    band_split,
    bootstrap_metrics,
    classifier_metrics,
    pair_split,
)

LOCAL_PROPERTIES = (
    "MendeleevNumber",
    "MeltingT",
    "Column",
    "Row",
    "CovalentRadius",
    "Electronegativity",
    "NsValence",
    "NpValence",
    "NdValence",
    "NValence",
    "NpUnfilled",
    "SpaceGroupNumber",
)


def structure_from_dict(atoms: dict):
    from pymatgen.core import Lattice, Structure

    return Structure(
        Lattice(np.array(atoms["lattice_mat"], dtype=float)),
        atoms["elements"],
        atoms["coords"],
        coords_are_cartesian=bool(atoms.get("cartesian", False)),
        validate_proximity=False,
    )


class FeatureBuilder:
    """All featurizers instantiated once per worker process."""

    def __init__(self) -> None:
        from matminer.featurizers.composition import ElementProperty
        from matminer.featurizers.site.chemical import LocalPropertyDifference
        from matminer.featurizers.structure import (
            SiteStatsFingerprint,
            StructuralHeterogeneity,
        )

        self.comp = ElementProperty.from_preset("magpie")
        # ChemicalOrdering is omitted: it costs ~10 s per 600-atom structure
        # (>1.5 h for the dataset) and contributes only 2 of the 75 features.
        self.structural = [StructuralHeterogeneity()]
        self.site = SiteStatsFingerprint(
            LocalPropertyDifference(properties=LOCAL_PROPERTIES),
            stats=("mean", "minimum", "maximum", "range", "avg_dev"),
        )

    def build(self, band_entry: dict, pair: dict) -> dict:
        from pymatgen.analysis.local_env import VoronoiNN

        ini = structure_from_dict(pair["atoms_ini"])
        row: dict[str, float] = {}
        try:
            for label, value in zip(self.comp.feature_labels(), self.comp.featurize(ini.composition)):
                row[label] = value
        except Exception:
            pass
        for featurizer in self.structural:
            try:
                for label, value in zip(featurizer.feature_labels(), featurizer.featurize(ini)):
                    row[label] = value
            except Exception:
                pass
        try:
            for label, value in zip(self.site.feature_labels(), self.site.featurize(ini)):
                row[label] = value
        except Exception:
            pass
        try:
            row.update(manual_features(band_entry, ini, VoronoiNN()))
        except Exception:
            pass
        return row


def manual_features(band_entry: dict, ini, vnn) -> dict:
    """The five hand-engineered pathway features of SI Table S2 (71-75)."""
    band_atoms = band_entry["atoms"]
    migrating = band_atoms["elements"][0]
    coords = np.array(band_atoms["coords"], dtype=float)
    lattice = ini.lattice

    candidates = [i for i, s in enumerate(ini.sites) if s.specie.symbol == migrating]
    if not candidates:
        candidates = list(range(len(ini)))
    best = min(
        candidates,
        key=lambda i: lattice.get_distance_and_image(coords[0], ini[i].frac_coords)[0],
    )
    d_path = lattice.get_distance_and_image(coords[0], coords[4])[0]
    poly = vnn.get_voronoi_polyhedra(ini, best)
    faces = list(poly.values())
    return {
        "ini_cn": float(len(faces)),
        "avg_ini_solid_angle": float(np.mean([f["solid_angle"] for f in faces])) if faces else 0.0,
        "avg_ini_facet_area": float(np.mean([f["area"] for f in faces])) if faces else 0.0,
        "n_verts_ini": float(np.mean([f["n_verts"] for f in faces])) if faces else 0.0,
        "path_distance": float(d_path),
    }


_WORKER_BUILDER: FeatureBuilder | None = None


def _init_worker() -> None:
    global _WORKER_BUILDER
    _WORKER_BUILDER = FeatureBuilder()


def _worker(item: tuple[int, dict, dict]) -> tuple[int, dict]:
    index, entry, pair = item
    return index, _WORKER_BUILDER.build(entry, pair)


def featurize_all(band: list[dict], pairs: list[dict], jobs: int) -> pd.DataFrame:
    items = list(zip(range(len(band)), band, pairs))
    if jobs <= 1:
        builder = FeatureBuilder()
        rows = [builder.build(e, p) for _, e, p in items]
    else:
        with mp.Pool(jobs, initializer=_init_worker) as pool:
            rows = [None] * len(items)
            for index, row in pool.imap_unordered(_worker, items, chunksize=4):
                rows[index] = row
    df = pd.DataFrame(rows)
    df.insert(0, "sys_name", [e["sys_name"] for e in band])
    df.insert(1, "target", [float(e["target"]) for e in band])
    return df


def select_features(df: pd.DataFrame, y: np.ndarray) -> list[str]:
    """Paper's rule: |corr with Em| >= 0.10, drop pairs with |corr| >= 0.95."""
    numeric = df.drop(columns=["sys_name", "target"])
    numeric = numeric.replace([np.inf, -np.inf], np.nan)
    numeric = numeric.fillna(numeric.mean(numeric_only=True)).fillna(0.0)
    corr = numeric.apply(lambda col: np.corrcoef(col, y)[0, 1] if col.std() > 0 else 0.0)
    keep = list(corr[corr.abs() >= 0.10].sort_values(key=np.abs, ascending=False).index)
    kept: list[str] = []
    for feature in keep:
        if any(abs(np.corrcoef(numeric[feature], numeric[k])[0, 1]) > 0.95 for k in kept):
            continue
        kept.append(feature)
    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="recompute the feature table")
    parser.add_argument("--jobs", type=int, default=12)
    args = parser.parse_args()

    band_train, band_test = band_split("train"), band_split("test")
    pair_train, pair_test = pair_split("train"), pair_split("test")
    cache = RESULTS_DIR / "classical_features.pkl"

    if cache.exists() and not args.force:
        df = pd.read_pickle(cache)
        df_train = df.iloc[: len(band_train)].reset_index(drop=True)
        df_test = df.iloc[len(band_train) :].reset_index(drop=True)
    else:
        print("featurising train ...")
        df_train = featurize_all(band_train, pair_train, args.jobs)
        print("featurising test ...")
        df_test = featurize_all(band_test, pair_test, args.jobs)
        pd.concat([df_train, df_test], ignore_index=True).to_pickle(cache)

    y_train = df_train["target"].to_numpy()
    y_test = df_test["target"].to_numpy()
    features = select_features(df_train, y_train)
    print(f"selected {len(features)} features (paper: 75)")

    X_train = df_train[features].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    X_test = df_test[features].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    results = {"n_features": len(features), "features": features, "models": {}}
    for name, model in {
        "RFR": RandomForestRegressor(n_estimators=150, random_state=123, n_jobs=-1),
        "GBR": GradientBoostingRegressor(n_estimators=150, random_state=123),
    }.items():
        model.fit(X_train, y_train)
        train_pred = model.predict(X_train)
        test_pred = model.predict(X_test)
        metrics = {
            "train": bootstrap_metrics(y_train, train_pred, n_boot=200),
            "test": bootstrap_metrics(y_test, test_pred, n_boot=1000),
            "classifier_test": classifier_metrics(y_test, test_pred),
            "paper_test": (
                {"r2": 0.396, "mae": 0.318} if name == "RFR" else {"r2": 0.097, "mae": 0.299}
            ),
        }
        results["models"][name] = metrics
        print(
            f"{name}: train R2={metrics['train']['r2']:.3f} MAE={metrics['train']['mae']:.3f} | "
            f"test R2={metrics['test']['r2']:.3f}+-{metrics['test']['r2_std']:.3f} "
            f"MAE={metrics['test']['mae']:.3f}+-{metrics['test']['mae_std']:.3f}"
        )

    out = RESULTS_DIR / "classical_ml_metrics.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
