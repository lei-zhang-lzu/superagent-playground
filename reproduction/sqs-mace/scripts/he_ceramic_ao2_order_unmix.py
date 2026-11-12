"""满氧萤石上相对有序相 / 分相的能量。

无序参考：五元萤石 SQS（可复用 ``fluorite_sqs_ao2``）。
有序：同一 AO₂ 超胞上烧绿石样阳离子有序（骨架–稀土近邻最大化），氧位全占。
分相：同一 AO₂ 化学计量，x_host E(骨架萤石) + x_RE E(稀土萤石)，
x_host = n_F/n。一元 / 二元碎片用 Pitike Φ^F；三元及以上另做 SQS。

ΔE = E(SQS) − E(对照)，正值 = 无序萤石更高。过关取 ΔE_order 与 ΔE_unmix
均 ≤ k_B T。空位 δ、C 型、烧绿石氧格子不进本层。不写回 pass_gate。

    python scripts/he_ceramic_ao2_order_unmix.py
    python scripts/he_ceramic_ao2_order_unmix.py --head 20
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_ao2_emix import phi_fluorite  # noqa: E402
from he_ceramic_compete_sqs import (  # noqa: E402
    apply_delta_fluorite,
    build_fluorite_host,
    n_fluorite_formers,
    stable_seed,
)
from he_ceramic_fluorite_sqs import (  # noqa: E402
    get_mace,
    parse_metals_token,
    resolve_device,
    slug,
    structure_energy,
)
from he_ceramic_order_unmix import (  # noqa: E402
    apply_delta_pyrochlore,
    host_re_weights,
    split_host_re,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    DEFAULT_PITIKE,
    T_SINTER_K,
    experimental_label,
    kT_sinter_meV,
    load_data,
)

KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
AO2 = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_ao2_order_unmix"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--kappa", type=Path, default=KAPPA)
    p.add_argument("--pitike", type=Path, default=DEFAULT_PITIKE)
    p.add_argument("--ao2", type=Path, default=AO2)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--head", type=int, default=20, help="Γ_M merged-table head.")
    p.add_argument("--queue", type=Path, default=None)
    p.add_argument("--cn", type=int, default=8)
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument("--t-sinter", type=float, default=T_SINTER_K)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-reuse-ao2", action="store_true")
    return p.parse_args()


def pair_key(a: str, b: str) -> str:
    x, y = sorted((a, b))
    return f"{x}|{y}"


def load_pitike_blob(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pitike_unary(phi: dict[str, float], metal: str) -> float:
    if metal not in phi:
        raise KeyError(f"no Pitike Φ^F for {metal}")
    return float(phi[metal])


def pitike_binary(blob: dict, phi: dict[str, float], metals: tuple[str, ...]) -> float | None:
    if len(metals) != 2:
        return None
    pairs = blob.get("pairs") or {}
    row = pairs.get(pair_key(metals[0], metals[1]))
    if not row:
        return None
    dhm = float(row["dH_mix_meV_per_cation"]) / 1000.0
    return dhm + 0.5 * (pitike_unary(phi, metals[0]) + pitike_unary(phi, metals[1]))


def build_queue(args: argparse.Namespace) -> pd.DataFrame:
    if args.queue is not None:
        return pd.read_csv(args.queue)
    k = pd.read_csv(args.kappa)
    k["metals"] = k["metals"].astype(str)
    parts = []
    if "exp_label" in k.columns:
        parts.append(k[k["exp_label"].isin(("single_phase", "multi_phase"))])
    parts.append(k.sort_values("rank_kappa").head(int(args.head)))
    df = pd.concat(parts, ignore_index=True)
    df = df.drop_duplicates("metals", keep="first").reset_index(drop=True)
    df["queue_rank"] = np.arange(1, len(df) + 1)
    return df


def load_ao2_sqs(ao2: Path) -> dict[str, dict]:
    cache: dict[str, dict] = {}
    js = Path(ao2) / "energies.json"
    csv = Path(ao2) / "ranked_emix.csv"
    n_cat: dict[str, int] = {}
    if csv.is_file():
        df = pd.read_csv(csv)
        for _, r in df.iterrows():
            n_cat[str(r["metals"])] = int(r["n_cations"])
    blob = json.loads(js.read_text(encoding="utf-8")) if js.is_file() else {}
    for key, row in blob.items():
        if not row.get("relaxed"):
            continue
        nc = n_cat.get(key)
        if nc is None and row.get("n_atoms_relaxed"):
            nc = int(row["n_atoms_relaxed"]) // 3
        if not nc:
            continue
        cache[key] = {
            "energy_eV": float(row["energy_eV"]),
            "e_per_cation_eV": float(row["energy_eV"]) / nc,
            "n_cations": nc,
            "source": "fluorite_sqs_ao2",
            "cif_relaxed": row.get("cif_relaxed"),
        }
    return cache


def ao2_structure(metals, props, cn, seed, n_trials, delta_tag: str):
    rng = np.random.default_rng(stable_seed(seed, *metals, "ao2-sqs"))
    host, info = build_fluorite_host(metals, props, cn, rng, n_trials)
    rng_d = np.random.default_rng(stable_seed(seed, *metals, delta_tag))
    structure, info_d = apply_delta_fluorite(host, info, 0.0, rng_d)
    info_d["decoration"] = "sqs_disordered"
    return host, info, structure, info_d


def ordered_structure(host, info, metals, seed, n_trials):
    rng = np.random.default_rng(stable_seed(seed, *metals, "pyrochlore-like"))
    structure, out = apply_delta_pyrochlore(host, info, metals, 0.0, rng, n_trials)
    return structure, out


def cache_put(path: Path, cache: dict, key: str, payload: dict) -> None:
    cache[key] = payload
    path.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def relax_cell(structure, calc, fmax, max_steps, cif_root: Path, name: str):
    e, st_r = structure_energy(structure, calc, True, fmax, max_steps)
    rel = cif_root / f"{name}_relaxed.cif"
    CifWriter(st_r).write_file(str(rel))
    n_cat = sum(1 for s in st_r if getattr(s.specie, "symbol", "") != "O")
    return {
        "energy_eV": float(e),
        "e_per_cation_eV": float(e) / n_cat,
        "n_cations": n_cat,
        "n_atoms_relaxed": len(st_r),
        "relaxed": True,
        "source": "mace",
        "cif_relaxed": str(rel.relative_to(ROOT)).replace("\\", "/"),
    }


def fragment_energy(
    metals: tuple[str, ...],
    *,
    phi: dict[str, float],
    pitike: dict,
    props: dict,
    args,
    calc,
    cache: dict,
    cache_path: Path,
    cif_root: Path,
    frag_kind: str,
) -> dict:
    key = f"frag|{frag_kind}|{'-'.join(metals)}"
    if key in cache and cache[key].get("relaxed"):
        return cache[key]
    if len(metals) == 1:
        e = pitike_unary(phi, metals[0])
        payload = {
            "energy_eV": e,
            "e_per_cation_eV": e,
            "n_cations": 1,
            "relaxed": True,
            "source": "pitike_unary",
        }
        cache_put(cache_path, cache, key, payload)
        return payload
    if len(metals) == 2:
        e = pitike_binary(pitike, phi, metals)
        if e is not None:
            payload = {
                "energy_eV": e,
                "e_per_cation_eV": e,
                "n_cations": 2,
                "relaxed": True,
                "source": "pitike_binary",
            }
            cache_put(cache_path, cache, key, payload)
            return payload
    if calc is None:
        raise RuntimeError(f"need MACE for fragment {'-'.join(metals)}")
    _host, _info, structure, info_d = ao2_structure(
        metals, props, args.cn, args.seed, args.sqs_trials, "d0"
    )
    name = f"{slug(metals)}_{frag_kind}"
    CifWriter(structure).write_file(str(cif_root / f"{name}_init.cif"))
    payload = relax_cell(structure, calc, args.fmax, args.max_steps, cif_root, name)
    payload["sqs_pair_mismatch"] = float(info_d["sqs_pair_mismatch"])
    cache_put(cache_path, cache, key, payload)
    print(
        f"  frag {frag_kind} {'-'.join(metals)}: "
        f"{1000.0 * payload['e_per_cation_eV']:.1f} meV/cat  {payload['source']}",
        flush=True,
    )
    return payload


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    experimental = data.get("experimental", {})
    phi = phi_fluorite(args.pitike)
    pitike = load_pitike_blob(args.pitike)
    kt = kT_sinter_meV(args.t_sinter)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    queue = build_queue(args)
    queue.to_csv(out / "queue.csv", index=False)
    print(f"Queue {len(queue)} -> {out / 'queue.csv'}", flush=True)

    cache_path = out / "energies.json"
    cache: dict = {}
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    ao2_map = {} if args.no_reuse_ao2 else load_ao2_sqs(args.ao2)

    calc = None
    if not args.cifs_only:
        device = resolve_device(args.device)
        print(f"Loading MACE on {device} …", flush=True)
        calc = get_mace(device, args.model_path, dtype="float64")

    rows = []
    for rec in queue.to_dict(orient="records"):
        metals = parse_metals_token(str(rec["metals"]))
        mkey = "-".join(metals)
        host_m, re_m = split_host_re(metals)
        n_f = n_fluorite_formers(metals)
        x_host, x_re = host_re_weights(len(metals), n_f)
        host_full, info_full, st_sqs, info_sqs = ao2_structure(
            metals, props, args.cn, args.seed, args.sqs_trials, "d0"
        )
        st_ord, inf_ord = ordered_structure(
            host_full, info_full, metals, args.seed, args.sqs_trials
        )
        name_sqs = f"{slug(metals)}_sqs"
        name_ord = f"{slug(metals)}_ordered"
        CifWriter(st_sqs).write_file(str(cif_root / f"{name_sqs}_init.cif"))
        CifWriter(st_ord).write_file(str(cif_root / f"{name_ord}_init.cif"))

        row = {
            "queue_rank": rec.get("queue_rank"),
            "metals": mkey,
            "formula": rec.get("formula") or "(" + "".join(metals) + ")O2",
            "n": len(metals),
            "n_F": n_f,
            "rank_kappa": rec.get("rank_kappa"),
            "exp_label": experimental_label(metals, experimental),
            "x_host": x_host,
            "x_re": x_re,
            "host_metals": "-".join(host_m),
            "re_metals": "-".join(re_m),
            "delta_O": 0.0,
            "host_re_unlike_pairs": inf_ord.get("host_re_unlike_pairs"),
            "sqs_pair_mismatch": float(info_sqs.get("sqs_pair_mismatch") or 0.0),
        }
        if args.cifs_only:
            rows.append(row)
            continue

        sqs_key = f"sqs|{mkey}"
        if sqs_key in cache and cache[sqs_key].get("relaxed"):
            sqs_p = cache[sqs_key]
            print(f"cache SQS {mkey}", flush=True)
        elif mkey in ao2_map:
            sqs_p = ao2_map[mkey]
            cache_put(cache_path, cache, sqs_key, sqs_p)
            print(f"reuse AO2 SQS {mkey}", flush=True)
        else:
            sqs_p = relax_cell(st_sqs, calc, args.fmax, args.max_steps, cif_root, name_sqs)
            cache_put(cache_path, cache, sqs_key, sqs_p)
            print(f"SQS {mkey}: {1000.0 * sqs_p['e_per_cation_eV']:.1f} meV/cat", flush=True)

        ord_key = f"ordered|{mkey}"
        if ord_key in cache and cache[ord_key].get("relaxed"):
            ord_p = cache[ord_key]
            print(f"cache ordered {mkey}", flush=True)
        else:
            ord_p = relax_cell(st_ord, calc, args.fmax, args.max_steps, cif_root, name_ord)
            cache_put(cache_path, cache, ord_key, ord_p)
            print(
                f"ordered {mkey}: {1000.0 * ord_p['e_per_cation_eV']:.1f} meV/cat",
                flush=True,
            )

        host_p = fragment_energy(
            host_m,
            phi=phi,
            pitike=pitike,
            props=props,
            args=args,
            calc=calc,
            cache=cache,
            cache_path=cache_path,
            cif_root=cif_root,
            frag_kind="host",
        )
        re_p = fragment_energy(
            re_m,
            phi=phi,
            pitike=pitike,
            props=props,
            args=args,
            calc=calc,
            cache=cache,
            cache_path=cache_path,
            cif_root=cif_root,
            frag_kind="re",
        )

        e_sqs = float(sqs_p["e_per_cation_eV"])
        e_ord = float(ord_p["e_per_cation_eV"])
        e_host = float(host_p["e_per_cation_eV"])
        e_re = float(re_p["e_per_cation_eV"])
        e_tie = x_host * e_host + x_re * e_re
        d_order = 1000.0 * (e_sqs - e_ord)
        d_unmix = 1000.0 * (e_sqs - e_tie)
        pass_ou = bool(d_order <= kt and d_unmix <= kt)
        row.update(
            {
                "e_sqs_eV_per_cation": e_sqs,
                "e_ordered_eV_per_cation": e_ord,
                "e_host_eV_per_cation": e_host,
                "e_re_eV_per_cation": e_re,
                "e_unmix_eV_per_cation": e_tie,
                "dE_order_meV": d_order,
                "dE_unmix_meV": d_unmix,
                "kT_meV": kt,
                "pass_order": d_order <= kt,
                "pass_unmix": d_unmix <= kt,
                "pass_ou": pass_ou,
                "sqs_source": sqs_p.get("source"),
                "host_source": host_p.get("source"),
                "re_source": re_p.get("source"),
            }
        )
        rows.append(row)
        print(
            f"{mkey}: dE_order={d_order:.1f}  dE_unmix={d_unmix:.1f}  "
            f"pass={pass_ou}  {row['exp_label']}",
            flush=True,
        )
        write_report(out, rows, kt, args.t_sinter, len(queue))

    write_report(out, rows, kt, args.t_sinter, len(queue), final=True)


def write_report(
    out: Path,
    rows: list[dict],
    kt: float,
    t_sinter: float,
    n_queue: int,
    final: bool = False,
) -> None:
    df = pd.DataFrame(rows)
    path = out / "ranked_order_unmix.csv"
    if "dE_unmix_meV" in df.columns:
        work = df.copy()
        work["dE_max_meV"] = work[["dE_order_meV", "dE_unmix_meV"]].max(axis=1)
        work = work.sort_values("dE_max_meV", kind="mergesort").reset_index(drop=True)
        work.insert(0, "rank_ou", np.arange(1, len(work) + 1))
        work.to_csv(path, index=False)
        df = work
    else:
        df.to_csv(path, index=False)
    n_pass = int(df["pass_ou"].sum()) if "pass_ou" in df.columns else 0
    n_done = int(df["dE_unmix_meV"].notna().sum()) if "dE_unmix_meV" in df.columns else 0
    summary = {
        "delta_O": 0.0,
        "kT_meV": kt,
        "T_K": t_sinter,
        "n_queue": int(n_queue),
        "n_done": n_done,
        "n_pass": n_pass,
        "pass": "dE_order <= kT and dE_unmix <= kT",
        "ordered": "pyrochlore-like cation order on AO2 fluorite (no vacancies)",
        "unmix": "x_host host-fluorite + x_RE RE-fluorite, same AO2",
        "not_rewriting_pass_gate": True,
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if final:
        print(f"Wrote {path}  {summary}", flush=True)
        if "dE_order_meV" in df.columns:
            show = [
                c
                for c in (
                    "formula",
                    "n_F",
                    "exp_label",
                    "dE_order_meV",
                    "dE_unmix_meV",
                    "pass_ou",
                )
                if c in df.columns
            ]
            print(df[show].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
