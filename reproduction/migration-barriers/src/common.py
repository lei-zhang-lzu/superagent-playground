"""Shared helpers: paths, data loading and the paper's evaluation metrics."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np

PKG_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("MB_DATA_DIR", PKG_ROOT / "data"))
RESULTS_DIR = Path(os.environ.get("MB_RESULTS_DIR", PKG_ROOT / "results"))

DATASET_JSON = "EM-COMPLETE-DATASET.json"


def ensure_dirs() -> None:
    for d in (DATA_DIR, RESULTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def paper_dir() -> Path:
    return DATA_DIR / "predicting-migration-barriers"


def dataset_dir() -> Path:
    return DATA_DIR / "migration-barrier-dataset"


def load_json(path: Path) -> Any:
    with open(path, "rb") as fh:
        return json.loads(fh.read())


def band_split(split: str) -> list[dict]:
    """Five-image migration-band structures used by MODEL-3/MODEL-4."""
    assert split in {"train", "test"}
    return load_json(
        paper_dir()
        / "DATA_FILES/MODEL-3-4/RAW"
        / f"RAW-Em-5-images-{split.upper()}.json"
    )


def pair_split(split: str) -> list[dict]:
    """Initial/final structure pairs used by MODEL-1/MODEL-2 and the scratch models."""
    assert split in {"train", "test"}
    return load_json(
        paper_dir()
        / "DATA_FILES/MODEL-1-2/RAW"
        / f"BOTH-RAW-Em-{split.upper()}.json"
    )


def single_path_split(split: str) -> list[dict]:
    """Single-pathway variant used for MODEL-1-CC-SINGLE-PATH."""
    assert split in {"train", "test"}
    return load_json(
        paper_dir()
        / "DATA_FILES/SINGLE-PATHWAY-STRUCTURES/RAW"
        / f"SINGLE-BOTH-RAW-Em-{split.upper()}.json"
    )


# ---------------------------------------------------------------- metrics
def r2_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    return 1.0 - ss_res / ss_tot


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def bootstrap_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_boot: int = 1000,
    seed: int = 123,
) -> dict[str, float]:
    """Mean/std of test metrics over bootstrap resamples of the test set.

    The paper reports test scores as ``mean +/- std`` where the spread is
    obtained from a bootstrapped test set (Table S5).  Reproducing that
    convention here keeps the comparison apples-to-apples.
    """
    rng = np.random.default_rng(seed)
    n = len(y_true)
    r2s, maes = [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        yt, yp = y_true[idx], y_pred[idx]
        if np.ptp(yt) == 0:
            continue
        r2s.append(r2_score(yt, yp))
        maes.append(mae(yt, yp))
    return {
        "r2": r2_score(y_true, y_pred),
        "r2_std": float(np.std(r2s)),
        "mae": mae(y_true, y_pred),
        "mae_std": float(np.std(maes)),
        "rmse": rmse(y_true, y_pred),
    }


def classifier_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, threshold: float = 0.65
) -> dict[str, float]:
    """Treat 'good ionic conductor' as E_m < threshold (paper's Fig. 3d/e)."""
    true_good = y_true < threshold
    pred_good = y_pred < threshold
    tp = int(np.sum(true_good & pred_good))
    fp = int(np.sum(~true_good & pred_good))
    tn = int(np.sum(~true_good & ~pred_good))
    fn = int(np.sum(true_good & ~pred_good))
    accuracy = (tp + tn) / len(y_true)
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    return {
        "threshold_eV": threshold,
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "n_good_true": int(np.sum(true_good)),
    }


# ---------------------------------------------------------------- workbook
def read_workbook(path: Path | None = None) -> dict[str, list[dict]]:
    """Read the authors' TABULATION-GIT-HUB.xlsx without extra dependencies.

    Sheets: COMPLETE-TABUATION (619 rows), TRAINING-PREDICTIONS (559),
    TEST-PREDICTIONS-BEST-MODEL (60).
    """
    import re
    import zipfile

    path = path or (paper_dir() / "TABULATION-GIT-HUB.xlsx")
    zf = zipfile.ZipFile(path)
    shared = re.findall(
        r"<si>(.*?)</si>", zf.read("xl/sharedStrings.xml").decode("utf-8"), re.S
    )
    strings = [
        "".join(re.findall(r"<t[^>]*>(.*?)</t>", s, re.S))
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        for s in shared
    ]

    sheet_names = ["COMPLETE-TABUATION", "TRAINING-PREDICTIONS", "TEST-PREDICTIONS-BEST-MODEL"]
    out: dict[str, list[dict]] = {}
    for idx, name in enumerate(sheet_names, start=1):
        xml = zf.read(f"xl/worksheets/sheet{idx}.xml").decode("utf-8")
        rows: list[dict] = []
        for row in re.findall(r"<row[^>]*>(.*?)</row>", xml, re.S):
            cells: dict[str, str] = {}
            for attrs, body in re.findall(r"<c ([^>]*)>(.*?)</c>", row, re.S):
                ref = re.search(r'r="([A-Z]+)\d+"', attrs).group(1)
                t = re.search(r't="([^"]+)"', attrs)
                v = re.search(r"<v>(.*?)</v>", body, re.S)
                if not v:
                    continue
                val = v.group(1)
                if t and t.group(1) == "s":
                    val = strings[int(val)]
                cells[ref] = val
            rows.append(cells)
        header = rows[0]
        records = []
        for row in rows[1:]:
            rec = {name: row.get(letter) for letter, name in header.items()}
            records.append(rec)
        out[name] = records
    return out
