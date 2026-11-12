"""电荷补偿 δ 上的无序萤石：相对缺氧烧绿石样有序，以及萤石骨架 + C 型 RE₂O₃ 分相。

阅读顺序
--------
1. 工作点钉在电荷补偿 δ=½(n−n_F)/n（n_F=3 → 0.20，n_F=2 → 0.30，n_F=1 → 0.40），
   使无序萤石与「骨架 AO₂ + C 型 RE₂O₃」氧含量一致。不是成分硬门。
2. 无序参考：萤石 SQS（可复用 compete 全胞表）。
3. 有序：烧绿石样（阳离子 A/B 分居 + 空位靠 Zr/Hf/Ce）。默认不做 δ 样。
4. 分相：x_host E(host 萤石 AO₂) + x_RE E(RE C 型)，x_host = n_F/n。
5. 正值 = 无序萤石更高。过关 ΔE_pyro 与 ΔE_unmix 均 ≤ k_B T。不写回 pass_gate。

    python scripts/he_ceramic_order_unmix.py --queue outputs/he_ceramic_screen/fluorite_ao2_order_unmix/queue.csv --skip-delta-like
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.core.periodic_table import DummySpecies
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import (  # noqa: E402
    apply_delta_fluorite,
    build_fluorite_host,
    cart_of,
    charge_compensating_delta,
    drop_sites,
    n_vac_for_delta,
    site_symbol,
    stable_seed,
)
from he_ceramic_ctype_sqs import decorate_ctype  # noqa: E402
from he_ceramic_fluorite_sqs import (  # noqa: E402
    DEFAULT_QUEUE,
    cation_bonds_from_structure,
    farthest_vacancies,
    get_mace,
    load_queue,
    pair_mismatch,
    parse_metals_token,
    resolve_device,
    slug,
    structure_energy,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    DEFAULT_PITIKE,
    FLUORITE_FORMERS,
    T_SINTER_K,
    experimental_label,
    kT_sinter_meV,
    load_data,
)

DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "order_unmix"
DEFAULT_COMPETE = ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs"
DELTA = 0.20
X_SP = DummySpecies("X")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--compete", type=Path, default=DEFAULT_COMPETE)
    p.add_argument("--pitike", type=Path, default=DEFAULT_PITIKE)
    p.add_argument("--formulas", type=str, default="")
    p.add_argument(
        "--delta",
        type=float,
        default=None,
        help="Vacancy fraction relative to AO2. Default: 0.5*(n-n_F)/n per formula "
        "(n=5 n_F=3 → 0.20, n=5 n_F=2 → 0.30).",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument(
        "--reuse-compete",
        action="store_true",
        help="Reuse full-cell compete fluorite SQS at this delta (same seed). "
        "Do not point --compete at the old hydrostatic table.",
    )
    p.add_argument(
        "--skip-delta-like",
        action="store_true",
        help="Only pyrochlore-like order and C-type unmix (default for the live layer).",
    )
    p.add_argument(
        "--cache-from",
        action="append",
        default=[],
        type=Path,
        help="Seed energies.json from prior order_unmix directories. Repeatable.",
    )
    p.add_argument("--t-sinter", type=float, default=T_SINTER_K)
    return p.parse_args()


def resolve_out(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def split_host_re(metals: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    host = tuple(m for m in metals if m in FLUORITE_FORMERS)
    re = tuple(m for m in metals if m not in FLUORITE_FORMERS)
    if len(host) < 1 or len(re) < 1:
        raise ValueError(f"Need ≥1 fluorite-former and ≥1 RE, got host={host} re={re}")
    return host, re


def unlike_host_re_pairs(
    labels: list[str], pairs: list[tuple[int, int]], host_m: set[str]
) -> int:
    n = 0
    for i, j in pairs:
        a_h = labels[i] in host_m
        b_h = labels[j] in host_m
        if a_h != b_h:
            n += 1
    return n


def sample_pyrochlore_labels(
    metals: tuple[str, ...],
    n_sites: int,
    pairs: list[tuple[int, int]],
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[list[str], int]:
    """Maximize host–RE nearest-neighbour pairs (pyrochlore A–B like)."""
    host_m = [m for m in metals if m in FLUORITE_FORMERS]
    re_m = [m for m in metals if m not in FLUORITE_FORMERS]
    k = n_sites // len(metals)
    if k * len(metals) != n_sites:
        raise ValueError(f"{n_sites} sites not divisible by {len(metals)}")
    n_re_sites = k * len(re_m)
    host_set = set(host_m)
    best: list[str] | None = None
    best_unlike = -1
    best_miss = float("inf")
    for _ in range(n_trials):
        ids = np.arange(n_sites)
        rng.shuffle(ids)
        re_sites = {int(i) for i in ids[:n_re_sites]}
        re_pool: list[str] = []
        for m in re_m:
            re_pool.extend([m] * k)
        rng.shuffle(re_pool)
        h_pool: list[str] = []
        for m in host_m:
            h_pool.extend([m] * k)
        rng.shuffle(h_pool)
        labels = [""] * n_sites
        ri = hi = 0
        for i in range(n_sites):
            if i in re_sites:
                labels[i] = re_pool[ri]
                ri += 1
            else:
                labels[i] = h_pool[hi]
                hi += 1
        unlike = unlike_host_re_pairs(labels, pairs, host_set)
        miss = pair_mismatch(labels, pairs, metals)
        if unlike > best_unlike or (unlike == best_unlike and miss < best_miss):
            best_unlike = unlike
            best_miss = miss
            best = labels
    assert best is not None
    return best, best_unlike


def relabel_cations(host: Structure, labels: list[str]) -> Structure:
    cat_idx = [i for i, s in enumerate(host) if site_symbol(s) not in {"O", "X"}]
    if len(cat_idx) != len(labels):
        raise RuntimeError(f"label/site mismatch {len(labels)} vs {len(cat_idx)}")
    species = [site_symbol(s) for s in host]
    for i, lab in zip(cat_idx, labels):
        species[i] = lab
    return Structure(host.lattice, species, [s.frac_coords for s in host])


def oxygen_host_neighbor_count(
    structure: Structure, ox_idx: list[int], host_set: set[str], cutoff: float = 2.8
) -> np.ndarray:
    scores = np.zeros(len(ox_idx), dtype=float)
    for n, oi in enumerate(ox_idx):
        n_host = 0
        for neigh in structure.get_neighbors(structure[oi], cutoff):
            sym = getattr(neigh, "specie", None)
            symbol = getattr(sym, "symbol", None) if sym is not None else None
            if symbol in {None, "O", "X"}:
                continue
            if symbol in host_set:
                n_host += 1
        scores[n] = n_host
    return scores


def greedy_scored_vacancies(
    coords: np.ndarray, scores: np.ndarray, n_vac: int, rng: np.random.Generator
) -> list[int]:
    n = len(coords)
    if n_vac <= 0:
        return []
    if n_vac >= n:
        return list(range(n))
    remaining = set(range(n))
    chosen: list[int] = []
    for _ in range(n_vac):
        best_i = None
        best_key = None
        for i in remaining:
            if not chosen:
                key = (float(scores[i]), float(rng.random()))
            else:
                dmin = min(float(np.linalg.norm(coords[i] - coords[j])) for j in chosen)
                key = (float(scores[i]), dmin)
            if best_key is None or key > best_key:
                best_key = key
                best_i = i
        assert best_i is not None
        chosen.append(int(best_i))
        remaining.remove(int(best_i))
    return chosen


def match_ctype_16c_oxygen(host: Structure, ox_idx: list[int], tol: float = 0.40) -> list[int]:
    """Oxygen sites that fold onto C-type 16c in a 2a cube (about 1/4 of fluorite O)."""
    a_f = min(float(x) for x in host.lattice.abc)
    a_c = 2.0 * a_f
    proto = Structure.from_spacegroup(
        206, Lattice.cubic(a_c), [X_SP], [[0.125, 0.125, 0.125]]
    )
    targets = np.array([s.coords for s in proto], dtype=float)

    def min_image(p: np.ndarray) -> float:
        delta = targets - p
        delta -= a_c * np.round(delta / a_c)
        return float(np.linalg.norm(delta, axis=1).min())

    chosen: list[int] = []
    for n, oi in enumerate(ox_idx):
        if min_image(np.array(host[oi].coords, dtype=float)) < tol:
            chosen.append(n)
    return chosen


def apply_delta_pyrochlore(
    host: Structure,
    info: dict,
    metals: tuple[str, ...],
    delta: float,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    cat_idx = [i for i, s in enumerate(host) if site_symbol(s) not in {"O", "X"}]
    pairs = cation_bonds_from_structure(host, cat_idx)
    labels, unlike = sample_pyrochlore_labels(metals, len(cat_idx), pairs, rng, n_trials)
    ordered = relabel_cations(host, labels)
    ox_idx = list(info["_ox_idx"])
    scores = oxygen_host_neighbor_count(ordered, ox_idx, set(FLUORITE_FORMERS))
    n_vac = n_vac_for_delta(int(info["n_cations"]), delta)
    vac_local = greedy_scored_vacancies(cart_of(ordered, ox_idx), scores, n_vac, rng)
    drop = {ox_idx[i] for i in vac_local}
    structure = drop_sites(ordered, drop)
    n_cat = int(info["n_cations"])
    n_ox = n_cat * 2 - n_vac
    out = {k: v for k, v in info.items() if not str(k).startswith("_")}
    out.update(
        {
            "decoration": "pyrochlore_like",
            "delta_O": n_vac / n_cat if n_cat else 0.0,
            "o_per_cation": n_ox / n_cat if n_cat else 0.0,
            "n_oxygen": n_ox,
            "n_vacancy": n_vac,
            "n_atoms": len(structure),
            "host_re_unlike_pairs": unlike,
            "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
            "cation_counts": {m: labels.count(m) for m in metals},
        }
    )
    return structure, out


def apply_delta_delta_phase(
    host: Structure,
    info: dict,
    delta: float,
    rng: np.random.Generator,
) -> tuple[Structure, dict]:
    ox_idx = list(info["_ox_idx"])
    n_cat = int(info["n_cations"])
    n_vac = n_vac_for_delta(n_cat, delta)
    preferred = match_ctype_16c_oxygen(host, ox_idx)
    if len(preferred) >= n_vac:
        coords = cart_of(host, [ox_idx[i] for i in preferred])
        local = farthest_vacancies(coords, n_vac, rng)
        vac_local = [preferred[i] for i in local]
    else:
        vac_local = list(preferred)
        remain = [i for i in range(len(ox_idx)) if i not in set(vac_local)]
        extra = farthest_vacancies(
            cart_of(host, [ox_idx[i] for i in remain]), n_vac - len(vac_local), rng
        )
        vac_local.extend(remain[i] for i in extra)
    drop = {ox_idx[i] for i in vac_local}
    structure = drop_sites(host, drop)
    n_ox = n_cat * 2 - n_vac
    out = {k: v for k, v in info.items() if not str(k).startswith("_")}
    out.update(
        {
            "decoration": "delta_like",
            "delta_O": n_vac / n_cat if n_cat else 0.0,
            "o_per_cation": n_ox / n_cat if n_cat else 0.0,
            "n_oxygen": n_ox,
            "n_vacancy": n_vac,
            "n_atoms": len(structure),
            "n_16c_matched": len(preferred),
        }
    )
    return structure, out


def load_compete_sqs_map(compete: Path) -> dict[str, list[tuple[float, float]]]:
    """metals -> [(delta_O, e_fluorite per cation), ...] from full-cell compete."""
    path = compete / "energies_long.csv"
    if not path.is_file():
        return {}
    import pandas as pd

    df = pd.read_csv(path)
    if "prototype" not in df.columns or "e_per_cation_eV" not in df.columns:
        return {}
    work = df.dropna(subset=["e_per_cation_eV"])
    work = work[work["prototype"].astype(str) == "fluorite"]
    out: dict[str, list[tuple[float, float]]] = {}
    for _, row in work.iterrows():
        out.setdefault(str(row["metals"]), []).append(
            (float(row["delta_O"]), float(row["e_per_cation_eV"]))
        )
    return out


def nearest_compete_e(
    series: list[tuple[float, float]] | None, target: float
) -> float | None:
    if not series:
        return None
    delta, energy = min(series, key=lambda t: abs(t[0] - target))
    return energy


def load_pitike_endmembers(path: Path) -> dict:
    if not path.is_file():
        return {}
    blob = json.loads(path.read_text(encoding="utf-8"))
    return blob.get("endmembers") or {}


def host_re_weights(n: int, n_f: int) -> tuple[float, float]:
    """等摩尔：x_host = n_F/n（Zr/Hf/Ce 个数），其余为 RE。"""
    if n < 1:
        raise ValueError(f"n={n} too small")
    x_host = float(n_f) / float(n)
    return x_host, 1.0 - x_host


def tie_pitike_binaries(metals: tuple[str, ...], em: dict) -> float | None:
    """(1/n) Σ_i E_i ；+4 用萤石端元，RE 用 GS（La 为 A 型）。"""
    if not em:
        return None
    w = 1.0 / len(metals)
    acc = 0.0
    for m in metals:
        row = em.get(m)
        if not row:
            return None
        if m in FLUORITE_FORMERS:
            acc += w * float(row["e_fluorite_eV_per_cation"])
        else:
            acc += w * float(row["e_gs_eV_per_cation"])
    return acc


def cache_key(name: str, delta: float, relax: bool) -> str:
    return f"{name}|d{delta:.4f}|relax={int(relax)}"


def merge_energy_caches(dest: Path, sources: list[Path]) -> dict:
    cache: dict = {}
    if dest.is_file():
        cache.update(json.loads(dest.read_text(encoding="utf-8")))
    for src in sources:
        path = Path(src)
        if path.is_dir():
            path = path / "energies.json"
        if not path.is_file():
            continue
        blob = json.loads(path.read_text(encoding="utf-8"))
        for key, val in blob.items():
            cache.setdefault(key, val)
        print(f"seeded cache from {path} ({len(blob)} keys)", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return cache


def job_row(kind: str, metals: tuple[str, ...], structure: Structure, info: dict, rec: dict) -> dict:
    has_yb = int("Yb" in metals)
    name = f"{slug(metals)}_{kind}"
    row = {
        "kind": kind,
        "formula": rec.get("formula") or "(" + "".join(metals) + ")O2-d",
        "metals": "-".join(metals),
        "queue_rank": rec.get("queue_rank"),
        "role": rec.get("role"),
        "exp_label": rec.get("exp_label"),
        "has_Yb": has_yb,
        "rank_eligible": bool(has_yb == 0),
        "cell_name": name,
        "n_cations": int(info.get("n_cations") or 0),
        "n_oxygen": int(info.get("n_oxygen") or 0),
        "n_atoms": int(info.get("n_atoms") or len(structure)),
        "delta_O": float(info.get("delta_O") or 0.0),
        "decoration": info.get("decoration", kind),
        "host_re_unlike_pairs": info.get("host_re_unlike_pairs"),
        "n_16c_matched": info.get("n_16c_matched"),
        "sqs_pair_mismatch": info.get("sqs_pair_mismatch"),
    }
    return row


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    args = parse_args()
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    data = load_data(args.data)
    props = data["elements"]
    experimental = data.get("experimental", {})
    rows_in = load_queue(args)
    out = resolve_out(args.out)
    compete = resolve_out(args.compete)
    pitike_path = resolve_out(args.pitike)
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    kt = kT_sinter_meV(args.t_sinter)

    compete_map = load_compete_sqs_map(compete)
    pitike_em = load_pitike_endmembers(pitike_path)
    cache_path = out / "energies.json"
    merge_energy_caches(cache_path, [resolve_out(p) for p in args.cache_from])

    built: list[tuple[tuple[str, ...], Structure, dict]] = []
    backbone_done: set[tuple[str, ...]] = set()
    re_done: set[tuple[str, ...]] = set()

    for rec in rows_in:
        metals = parse_metals_token(str(rec["metals"]))
        host_m, re_m = split_host_re(metals)
        delta = (
            float(args.delta)
            if args.delta is not None
            else charge_compensating_delta(len(metals), len(host_m))
        )
        rng_h = np.random.default_rng(stable_seed(args.seed, *metals, "fluorite-sqs"))
        sqs_host, sqs_info = build_fluorite_host(
            metals, props, args.cn, rng_h, args.sqs_trials
        )
        rng_d = np.random.default_rng(
            stable_seed(args.seed, *metals, "fluorite", f"d{delta:.4f}")
        )
        st_sqs, inf_sqs = apply_delta_fluorite(sqs_host, sqs_info, delta, rng_d)
        inf_sqs["decoration"] = "sqs_disordered"
        built.append((metals, st_sqs, job_row("sqs", metals, st_sqs, inf_sqs, rec)))

        rng_p = np.random.default_rng(stable_seed(args.seed, *metals, "pyrochlore-like"))
        st_p, inf_p = apply_delta_pyrochlore(
            sqs_host, sqs_info, metals, delta, rng_p, args.sqs_trials
        )
        built.append((metals, st_p, job_row("pyrochlore_like", metals, st_p, inf_p, rec)))

        if not args.skip_delta_like:
            rng_dl = np.random.default_rng(
                stable_seed(args.seed, *metals, "delta-like", f"d{delta:.4f}")
            )
            st_dl, inf_dl = apply_delta_delta_phase(sqs_host, sqs_info, delta, rng_dl)
            built.append((metals, st_dl, job_row("delta_like", metals, st_dl, inf_dl, rec)))

        if host_m not in backbone_done:
            rng_b = np.random.default_rng(stable_seed(args.seed, *host_m, "fluorite-sqs"))
            b_host, b_info = build_fluorite_host(
                host_m, props, args.cn, rng_b, args.sqs_trials
            )
            rng_bd = np.random.default_rng(stable_seed(args.seed, *host_m, "fluorite", "d0.0000"))
            st_b, inf_b = apply_delta_fluorite(b_host, b_info, 0.0, rng_bd)
            inf_b["decoration"] = "backbone_fluorite"
            rec_b = {"formula": "(" + "".join(host_m) + ")O2", "queue_rank": None, "role": "backbone"}
            built.append((host_m, st_b, job_row("backbone_fluorite", host_m, st_b, inf_b, rec_b)))
            backbone_done.add(host_m)

        if re_m not in re_done:
            rng_r = np.random.default_rng(stable_seed(args.seed, *re_m, "ctype-sqs"))
            st_r, inf_r = decorate_ctype(re_m, props, rng_r, args.sqs_trials)
            inf_r["delta_O"] = 0.50
            inf_r["decoration"] = "re_ctype"
            rec_r = {
                "formula": "(" + "".join(re_m) + ")O1.5",
                "queue_rank": None,
                "role": "unmix_C",
            }
            built.append((re_m, st_r, job_row("re_ctype", re_m, st_r, inf_r, rec_r)))
            re_done.add(re_m)

    for metals, structure, row in built:
        cif_path = cif_root / f"{row['cell_name']}_init.cif"
        CifWriter(structure).write_file(str(cif_path))
        row["cif_init"] = str(cif_path.relative_to(ROOT)).replace("\\", "/")
        print(
            f"{row['cell_name']}: {row['n_cations']} cat + {row['n_oxygen']} O "
            f"({row['n_atoms']} atoms, {row['decoration']})"
        )

    import pandas as pd

    struct_df = pd.DataFrame([r for _, _, r in built])
    struct_df.to_csv(out / "sqs_structures.csv", index=False)
    print(f"Wrote {out / 'sqs_structures.csv'} ({len(struct_df)} cells)")

    scored = [row for _, _, row in built]
    if not args.cifs_only:
        device = resolve_device(args.device)
        print(f"Loading MACE medium-mpa-0 on {device} ...")
        dtype = "float32" if args.no_relax else "float64"
        calc = get_mace(device, args.model_path, dtype=dtype)
        relax = not args.no_relax
        cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
        scored = []
        for metals, structure, row in built:
            key = cache_key(row["cell_name"], float(row["delta_O"]), relax)
            hit = cache.get(key)
            if (
                args.reuse_compete
                and row["kind"] == "sqs"
                and hit is None
            ):
                e_cat = nearest_compete_e(
                    compete_map.get(str(row["metals"])), float(row["delta_O"])
                )
                if e_cat is not None:
                    payload = {
                        "energy_eV": e_cat * int(row["n_cations"]),
                        "e_per_cation_eV": e_cat,
                        "relaxed": True,
                        "source": "compete_sqs",
                    }
                    cache[key] = payload
                    row.update(payload)
                    scored.append(row)
                    print(f"  reuse compete {row['cell_name']}: {1000.0 * e_cat:.1f} meV/cation")
                    cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
                    continue
            if hit and hit.get("relaxed") == relax and "e_per_cation_eV" in hit:
                row.update(hit)
                scored.append(row)
                print(f"  cache {row['cell_name']}: {1000.0 * row['e_per_cation_eV']:.1f} meV/cation")
                continue
            try:
                e, st_r = structure_energy(
                    structure, calc, relax, args.fmax, args.max_steps
                )
            except Exception as exc:  # noqa: BLE001
                row["error"] = str(exc)
                scored.append(row)
                print(f"FAILED {row['cell_name']}: {exc}")
                continue
            n_cat = int(row["n_cations"])
            rel_path = cif_root / f"{row['cell_name']}_relaxed.cif"
            CifWriter(st_r).write_file(str(rel_path))
            e_cat = e / n_cat
            payload = {
                "energy_eV": e,
                "e_per_cation_eV": e_cat,
                "e_per_atom_eV": e / len(st_r),
                "relaxed": relax,
                "source": "mace",
                "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
            }
            cache[key] = payload
            row.update(payload)
            scored.append(row)
            print(f"  {row['cell_name']}: {1000.0 * e_cat:.1f} meV/cation")
            cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    long_df = pd.DataFrame(scored)
    long_df.to_csv(out / "energies_long.csv", index=False)

    by_kind: dict[tuple[str, str], dict] = {}
    for row in scored:
        if "e_per_cation_eV" not in row:
            continue
        by_kind[(str(row["kind"]), str(row["metals"]))] = row

    report = []
    for rec in rows_in:
        metals = parse_metals_token(str(rec["metals"]))
        host_m, re_m = split_host_re(metals)
        mkey = "-".join(metals)
        sqs = by_kind.get(("sqs", mkey))
        e_sqs = None
        e_source = None
        if sqs and "e_per_cation_eV" in sqs:
            e_sqs = float(sqs["e_per_cation_eV"])
            e_source = sqs.get("source")
        elif args.reuse_compete:
            target = (
                charge_compensating_delta(len(metals), len(host_m))
                if args.delta is None
                else float(args.delta)
            )
            e_sqs = nearest_compete_e(compete_map.get(mkey), target)
            if e_sqs is not None:
                e_source = "compete_sqs"
        e_pyro = (by_kind.get(("pyrochlore_like", mkey)) or {}).get("e_per_cation_eV")
        e_delta = (by_kind.get(("delta_like", mkey)) or {}).get("e_per_cation_eV")
        e_back = (by_kind.get(("backbone_fluorite", "-".join(host_m))) or {}).get(
            "e_per_cation_eV"
        )
        e_re = (by_kind.get(("re_ctype", "-".join(re_m))) or {}).get("e_per_cation_eV")
        e_tie_p = tie_pitike_binaries(metals, pitike_em)
        x_host, x_re = host_re_weights(len(metals), len(host_m))
        work_delta = (
            float(args.delta)
            if args.delta is not None
            else charge_compensating_delta(len(metals), len(host_m))
        )
        e_tie_ss = None
        if e_back is not None and e_re is not None:
            e_tie_ss = x_host * float(e_back) + x_re * float(e_re)

        def mev(a, b):
            if a is None or b is None:
                return None
            return 1000.0 * (float(a) - float(b))

        rec_out = {
            "queue_rank": rec.get("queue_rank"),
            "role": rec.get("role"),
            "formula": rec.get("formula"),
            "metals": mkey,
            "exp_label": rec.get("exp_label") or experimental_label(metals, experimental),
            "n": len(metals),
            "n_F": len(host_m),
            "x_host": x_host,
            "x_re": x_re,
            "delta_O": work_delta,
            "has_Yb": int("Yb" in metals),
            "rank_eligible": "Yb" not in metals,
            "e_sqs_eV_per_cation": e_sqs,
            "e_sqs_source": e_source,
            "e_pyrochlore_like_eV_per_cation": e_pyro,
            "e_delta_like_eV_per_cation": e_delta,
            "dE_order_pyro_meV": mev(e_sqs, e_pyro),
            "dE_order_delta_meV": mev(e_sqs, e_delta),
            "e_backbone_fluorite_eV_per_cation": e_back,
            "e_re_ctype_eV_per_cation": e_re,
            "e_tie_ss_eV_per_cation": e_tie_ss,
            "dE_unmix_ss_meV": mev(e_sqs, e_tie_ss),
            "e_tie_pitike_binaries_eV_per_cation": e_tie_p,
            "dE_unmix_pitike_meV": mev(e_sqs, e_tie_p),
            "kT_meV": kt,
            "pass_order": (
                None if mev(e_sqs, e_pyro) is None else mev(e_sqs, e_pyro) <= kt
            ),
            "pass_unmix": (
                None if mev(e_sqs, e_tie_ss) is None else mev(e_sqs, e_tie_ss) <= kt
            ),
            "note": (
                "Positive dE_order = disordered fluorite higher than pyrochlore-like. "
                "Positive dE_unmix = disordered fluorite higher than host fluorite + C-type RE2O3. "
                "Same O/M via compensating delta. Not a composition gate."
            ),
        }
        rec_out["pass_ou"] = bool(rec_out["pass_order"] and rec_out["pass_unmix"])
        rec_out["dE_order_meV"] = rec_out["dE_order_pyro_meV"]
        rec_out["dE_unmix_meV"] = rec_out["dE_unmix_ss_meV"]
        report.append(rec_out)

    rep_df = pd.DataFrame(report)
    if "dE_unmix_ss_meV" in rep_df.columns:
        work = rep_df.copy()
        work["dE_max_meV"] = work[["dE_order_pyro_meV", "dE_unmix_ss_meV"]].max(axis=1)
        work = work.sort_values("dE_max_meV", kind="mergesort").reset_index(drop=True)
        work.insert(0, "rank_ou", range(1, len(work) + 1))
        rep_df = work
    rep_path = out / "order_unmix.csv"
    rep_df.to_csv(rep_path, index=False)
    ranked = out / "ranked_order_unmix.csv"
    rep_df.to_csv(ranked, index=False)
    print(f"Wrote {rep_path}")
    show_cols = [
        c
        for c in (
            "formula",
            "dE_order_pyro_meV",
            "dE_order_delta_meV",
            "dE_unmix_ss_meV",
            "dE_unmix_pitike_meV",
            "rank_eligible",
        )
        if c in rep_df.columns
    ]
    if show_cols:
        print(rep_df[show_cols].to_string(index=False))

    n_pass = int(rep_df["pass_ou"].sum()) if "pass_ou" in rep_df.columns else 0
    summary = {
        "delta_O": args.delta,
        "delta_rule": "0.5*(n-n_F)/n" if args.delta is None else "cli",
        "kT_meV": kt,
        "n_formulas": len(rows_in),
        "n_cells": len(built),
        "n_pass": n_pass,
        "skip_delta_like": bool(args.skip_delta_like),
        "rank_col_unchanged": "radius_SD_A",
        "not_rewriting_pass_gate": True,
        "note": (
            "Pyrochlore-like cation order with compensating vacancies, and unmix to "
            "host fluorite AO2 + C-type RE2O3. Same O/M. Does not rewrite pass_gate."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'summary.json'}")


if __name__ == "__main__":
    main()
