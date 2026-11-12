"""方案 A：已弛豫萤石 SQS 上后处理 σ_Ei（Dicks 局域原子能无序）。

不换格子、不改 pass_gate、不改 RANK_COL。满氧 AO2 与补偿 δ 的
``*_sqs_relaxed.cif`` 各算一遍。XRD 只贴标签。

    python scripts/he_ceramic_dicks_sigma.py
    python scripts/he_ceramic_dicks_sigma.py --limit 8
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_dicks_common import (  # noqa: E402
    atom_energies,
    counts_cat_ox,
    drop_dummy,
    json_ready,
    sigma_bond_ao,
    sigma_ei_from_atoms,
)
from he_ceramic_fluorite_sqs import (  # noqa: E402
    get_mace,
    parse_metals_token,
    resolve_device,
    slug,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    FLUORITE_FORMERS,
    experimental_label,
    load_data,
)

AO2_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "cifs"
DELTA_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "cifs"
DELTA_FALLBACK = (
    ROOT / "outputs" / "he_ceramic_screen" / "order_unmix" / "cifs",
)
COMPETE_CIFS = (
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs" / "cifs",
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs_c16_nf3" / "cifs",
)
AO2_RANKED = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "ranked_emix.csv"
DELTA_RANKED = (
    ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "ranked_order_unmix.csv"
)
GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument("--limit", type=int, default=0, help="Cap jobs (0 = all). Smoke test: 8.")
    p.add_argument("--sources", type=str, default="ao2,delta")
    return p.parse_args()


def n_F_of(metals: tuple[str, ...]) -> int:
    return sum(1 for m in metals if m in FLUORITE_FORMERS)


def descriptor_map() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if GATE.is_file():
        g = pd.read_csv(GATE)
        for rec in g.to_dict(orient="records"):
            key = str(rec.get("metals") or "")
            out[key] = rec
    return out


def inventory(sources: tuple[str, ...]) -> list[dict]:
    jobs = []
    seen: set[tuple[str, str]] = set()

    def add(folder: Path, delta, tag: str) -> None:
        if not folder.is_dir():
            print(f"skip missing {folder}", flush=True)
            return
        for path in sorted(folder.glob("*_sqs_relaxed.cif")):
            try:
                metals = parse_metals_token(path.name.replace("_sqs_relaxed.cif", ""))
            except ValueError as exc:
                print(f"skip {path.name}: {exc}", flush=True)
                continue
            key = (tag, "-".join(metals))
            if key in seen:
                continue
            seen.add(key)
            jobs.append(
                {
                    "source": tag,
                    "metals": "-".join(metals),
                    "metals_tuple": metals,
                    "cif": path,
                    "delta_O_nominal": delta,
                }
            )

    if "ao2" in sources:
        add(AO2_CIFS, 0.0, "ao2_fluorite")
    if "delta" in sources:
        add(DELTA_CIFS, None, "delta_fluorite")
        for folder in DELTA_FALLBACK:
            add(folder, None, "delta_fluorite")
        for compete_dir in COMPETE_CIFS:
            if not compete_dir.is_dir():
                continue
            for path in sorted(compete_dir.glob("*_fluorite_d0p*_relaxed.cif")):
                stem = path.name.replace("_relaxed.cif", "")
                if "_fluorite_" not in stem:
                    continue
                slug, dtag = stem.split("_fluorite_", 1)
                try:
                    metals = parse_metals_token(slug)
                except ValueError as exc:
                    print(f"skip {path.name}: {exc}", flush=True)
                    continue
                n_f = n_F_of(metals)
                want = 0.5 * (len(metals) - n_f) / len(metals)
                tag_val = int(dtag.replace("d0p", "")) / 100.0
                if abs(tag_val - want) > 0.02:
                    continue
                key = ("delta_fluorite", "-".join(metals))
                if key in seen:
                    continue
                seen.add(key)
                jobs.append(
                    {
                        "source": "delta_fluorite",
                        "metals": "-".join(metals),
                        "metals_tuple": metals,
                        "cif": path,
                        "delta_O_nominal": want,
                    }
                )
    return jobs


def attach_meta(row: dict, desc: dict[str, dict], experimental: dict) -> dict:
    metals = parse_metals_token(row["metals"])
    rec = desc.get(row["metals"], {})
    row["n"] = len(metals)
    row["n_F"] = int(rec["n_F"]) if rec.get("n_F") == rec.get("n_F") and rec.get("n_F") is not None else n_F_of(metals)
    row["radius_SD_A"] = rec.get("radius_SD_A")
    row["delta_r_pct"] = rec.get("delta_r_pct")
    row["exp_label"] = experimental_label(metals, experimental)
    row["has_Yb"] = int("Yb" in metals)
    row["has_Nb"] = int("Nb" in metals)
    return row


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    args = parse_args()
    data = load_data(DEFAULT_DATA)
    experimental = data.get("experimental", {})
    desc = descriptor_map()
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    sources = tuple(s.strip() for s in args.sources.split(",") if s.strip())
    jobs = inventory(sources)
    if args.limit and args.limit > 0:
        jobs = jobs[: int(args.limit)]
    print(f"Jobs {len(jobs)} -> {out}", flush=True)

    cache_path = out / "energies.json"
    cache: dict = {}
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    calc = None
    device = resolve_device(args.device)
    print(f"Loading MACE on {device} …", flush=True)
    calc = get_mace(device, args.model_path, dtype="float64")

    rows = []
    n_new = 0
    for i, job in enumerate(jobs, start=1):
        key = f"{job['source']}|{job['metals']}"
        cached = cache.get(key) or {}
        om = cached.get("o_per_cation")
        delta_is_ao2 = job["source"] == "delta_fluorite" and om is not None and float(om) > 1.95
        if cached.get("ok") and not delta_is_ao2:
            row = dict(cached)
            row["source"] = job["source"]
            row["metals"] = job["metals"]
            attach_meta(row, desc, experimental)
            rows.append(row)
            if i % 50 == 0:
                print(f"cache {i}/{len(jobs)} {key}", flush=True)
            continue
        if delta_is_ao2:
            print(f"recompute {key}: cache was full-oxygen AO2", flush=True)
        st = drop_dummy(Structure.from_file(str(job["cif"])))
        n_cat, n_ox = counts_cat_ox(st)
        e_tot, energies, symbols = atom_energies(st, calc)
        sig = sigma_ei_from_atoms(symbols, energies)
        packed = {
            "ok": True,
            "source": job["source"],
            "metals": job["metals"],
            "formula": "(" + slug(job["metals_tuple"]) + ")O" + f"{n_ox / n_cat:.2f}",
            "n_cations": n_cat,
            "n_oxygen": n_ox,
            "o_per_cation": n_ox / n_cat if n_cat else float("nan"),
            "delta_O": 2.0 - n_ox / n_cat if n_cat else float("nan"),
            "energy_eV": e_tot,
            "energy_eV_per_cation": e_tot / n_cat if n_cat else float("nan"),
            "sigma_Ei_eV": sig["sigma_Ei_eV"],
            "sigma_Ei_meV": sig["sigma_Ei_meV"],
            "sigma_bond_A": sigma_bond_ao(st),
            "n_cation_species": sig["n_cation_species"],
            "per_species_eV": sig["per_species_eV"],
            "cif": str(job["cif"].relative_to(ROOT)).replace("\\", "/"),
        }
        attach_meta(packed, desc, experimental)
        cache[key] = json_ready(packed)
        rows.append(packed)
        n_new += 1
        if n_new % 10 == 0 or i == len(jobs):
            cache_path.write_text(json.dumps(json_ready(cache), indent=2), encoding="utf-8")
        print(
            f"{i}/{len(jobs)} {key}  σEi={packed['sigma_Ei_meV']:.1f} meV  "
            f"O/M={packed['o_per_cation']:.2f}",
            flush=True,
        )

    cache_path.write_text(json.dumps(json_ready(cache), indent=2), encoding="utf-8")
    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit("No σ_Ei rows")
    df = df.sort_values(["source", "sigma_Ei_meV"], kind="mergesort").reset_index(drop=True)
    df.insert(0, "rank_sigma", np.arange(1, len(df) + 1))
    csv_path = out / "ranked_sigma_ei.csv"
    slim_cols = [
        c
        for c in df.columns
        if c not in {"per_species_eV"}
    ]
    df[slim_cols].to_csv(csv_path, index=False)
    (out / "per_species.json").write_text(
        json.dumps(json_ready({r["source"] + "|" + r["metals"]: r.get("per_species_eV") for r in rows}), indent=2),
        encoding="utf-8",
    )
    summary = {
        "n_rows": int(len(df)),
        "n_by_source": df["source"].value_counts().to_dict(),
        "median_sigma_Ei_meV": {
            str(k): float(v) for k, v in df.groupby("source")["sigma_Ei_meV"].median().items()
        },
        "note": (
            "Post-process only: MACE-MPA-0 single point on already-relaxed fluorite SQS. "
            "σ_Ei is Dicks' cation local-energy SD. Not a gate. XRD labels are hold-out."
        ),
    }
    (out / "summary.json").write_text(json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {csv_path}  {summary}", flush=True)


if __name__ == "__main__":
    main()
