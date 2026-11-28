#!/usr/bin/env python3
"""sqs-hafnate: thin wrapper around the A2B2O7 hafnate screening pipeline.

Subcommands
    run    [--config P] [--limit N] [--run-id ID] [--device cuda] [--dry-run] [--screen]
    status [--run-id ID] [--json]
    check  [--config P] [--stall-min N]

Design notes (see skills/sqs-hafnate/SKILL.md):
  * the pipeline itself is NOT modified; this wrapper only splits the queue into
    parts, calls `a2b2o7_hafnate.py` per part with one shared --out (its
    energies.json cache is the checkpoint), and writes status/manifest files.
  * one GPU: runs/.gpu.lock holds pid + run id; a second run queues instead of
    starting.
  * progress is derived from the energies.json cache, never from log scraping.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE / "configs" / "hafnate.json"


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_config(path: Path) -> dict:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("root", "python", "queue", "out", "chunk"):
        if key not in cfg:
            raise SystemExit(f"config missing required key: {key}")
    return cfg


def win_path(value: str) -> str:
    """Convert /mnt/<drive>/rest to <DRIVE>:/rest for a Windows interpreter."""
    s = str(value)
    if s.startswith("/mnt/") and len(s) > 6 and s[5].isalpha() and s[6] == "/":
        return f"{s[5].upper()}:/{s[7:]}"
    return s

def run_dir(cfg: dict, run_id: str | None) -> Path:
    base = Path(cfg["runs_dir"]) if "runs_dir" in cfg else Path(cfg["root"]) / "runs"
    if run_id:
        return base / run_id
    latest = base / "LATEST"
    if latest.exists():
        name = latest.read_text(encoding="utf-8").strip()
        if name:
            return base / name
    raise SystemExit("no run id given and no LATEST pointer")


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def count_done(cfg: dict, out_dir: Path) -> int:
    cache = read_json(out_dir / "energies.json")
    return len(cache) if isinstance(cache, dict) else 0


def read_queue(cfg: dict) -> list[dict]:
    import csv

    path = Path(cfg["queue"])
    if not path.exists():
        raise SystemExit(f"queue not found: {path} (run with --screen first)")
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    rows.sort(key=lambda r: int(r.get("queue_rank") or 0))
    return rows


def git_commit(root: Path) -> str:
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def gpu_free_gb() -> float | None:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10)
        return max(float(x) for x in out.stdout.split()) / 1024.0
    except Exception:
        return None


def acquire_lock(lock_path: Path, run_id: str) -> bool:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        info = read_json(lock_path)
        pid = info.get("pid")
        alive = False
        if isinstance(pid, int):
            try:
                os.kill(pid, 0)
                alive = True
            except OSError:
                alive = False
        if alive:
            return False
        lock_path.unlink(missing_ok=True)
    write_json(lock_path, {"pid": os.getpid(), "run_id": run_id, "at": now()})
    return True


def release_lock(lock_path: Path) -> None:
    lock_path.unlink(missing_ok=True)


def cmd_run(args) -> int:
    cfg = load_config(Path(args.config))
    root = Path(cfg["root"])
    out_base = Path(cfg["out"])
    runs = Path(cfg["runs_dir"]) if "runs_dir" in cfg else root / "runs"
    runs.mkdir(parents=True, exist_ok=True)

    rows = read_queue(cfg)
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit("queue is empty")

    run_id = args.run_id or datetime.now().strftime("%Y%m%d-%H%M%S")
    rd = runs / run_id
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "queue").mkdir(exist_ok=True)

    chunk = int(cfg.get("chunk", 10))
    parts = [rows[i:i + chunk] for i in range(0, len(rows), chunk)]
    expected_cells = len(rows) * 2  # pyrochlore + fluorite per composition

    # one shared --out so energies.json keeps acting as the checkpoint
    out_dir = Path(cfg.get("out_run_dir") or (out_base / run_id))
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "run_id": run_id,
        "started_at": now(),
        "root": str(root),
        "queue": str(cfg["queue"]),
        "items": len(rows),
        "chunk": chunk,
        "parts": len(parts),
        "expected_cells": expected_cells,
        "device": args.device,
        "python": cfg["python"],
        "git_commit": git_commit(root),
        "config_sha1": hashlib.sha1(Path(args.config).read_bytes()).hexdigest()[:12],
        "seed": cfg.get("seed", 0),
        "sqs_trials": cfg.get("sqs_trials", 400),
        "fmax": cfg.get("fmax", 0.05),
        "max_steps": cfg.get("max_steps", 80),
    }
    write_json(rd / "manifest.json", manifest)
    (runs / "LATEST").write_text(run_id, encoding="utf-8")

    lock = Path(cfg.get("lock", str(runs / ".gpu.lock")))
    if not args.dry_run and not acquire_lock(lock, run_id):
        write_json(rd / "status.json", {"state": "queued", "reason": "gpu lock held", "at": now(),
                                        "run_id": run_id, "items": len(rows)})
        print(json.dumps({"state": "queued", "run_id": run_id}, ensure_ascii=False))
        return 0

    free = gpu_free_gb()
    need = float(cfg.get("min_free_gb", 6))
    if free is not None and free < need:
        write_json(rd / "status.json", {"state": "blocked", "reason": f"gpu free {free:.1f} GB < {need} GB",
                                        "at": now(), "run_id": run_id})
        release_lock(lock)
        print(json.dumps({"state": "blocked", "gpu_free_gb": round(free, 1)}, ensure_ascii=False))
        return 0

    status = {
        "run_id": run_id, "state": "running", "phase": "energy",
        "items": len(rows), "cells_expected": expected_cells,
        "cells_done": count_done(cfg, out_dir), "parts_done": 0, "parts": len(parts),
        "started_at": manifest["started_at"], "at": now(),
        "last_heartbeat": time.time(), "per_item_min": cfg.get("per_item_min_estimate", 0.5),
        "out_dir": str(out_dir),
    }
    write_json(rd / "status.json", status)

    # A Windows interpreter launched from WSL needs a cwd that Windows can map;
    # a cwd inside the Linux filesystem (e.g. /root/...) fails with EINVAL.
    script = root / "scripts" / "a2b2o7_hafnate.py"
    env = dict(os.environ)
    env["KMP_DUPLICATE_LIB_OK"] = "TRUE"
    env["PYTHONUNBUFFERED"] = "1"
    # the pipeline prints a U+2212 minus; a GBK console raises UnicodeEncodeError
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"

    log = (rd / "log.txt").open("a", encoding="utf-8")
    t0 = time.time()
    try:
        for idx, part in enumerate(parts, start=1):
            part_csv = rd / "queue" / f"part_{idx:02d}.csv"
            with part_csv.open("w", newline="", encoding="utf-8") as fh:
                writer = __import__("csv").DictWriter(fh, fieldnames=list(part[0].keys()))
                writer.writeheader()
                writer.writerows(part)
            # "-X utf8": WSL does not forward PYTHONIOENCODING to the Windows
            # interpreter, and a GBK console fails on the U+2212 in the summary.
            cmd = [cfg["python"], "-X", "utf8", win_path(script), "--queue", win_path(part_csv),
                   "--out", win_path(out_dir), "--device", args.device]
            if cfg.get("sqs_trials"):
                cmd += ["--sqs-trials", str(cfg["sqs_trials"])]
            if cfg.get("seed") is not None:
                cmd += ["--seed", str(cfg["seed"])]
            print(f"[{idx}/{len(parts)}] " + " ".join(cmd), flush=True)
            log.write(f"[{now()}] " + " ".join(cmd) + "\n"); log.flush()
            if args.dry_run:
                continue
            proc = subprocess.run(cmd, env=env, cwd=str(root), capture_output=True,
                                  text=True, timeout=int(cfg.get("part_timeout_s", 3600)))
            log.write(proc.stdout[-8000:] if proc.stdout else "")
            log.write(proc.stderr[-8000:] if proc.stderr else "")
            log.flush()
            if proc.returncode != 0:
                status.update({"state": "failed", "at": now(),
                               "reason": f"part {idx} exit {proc.returncode}",
                               "stderr_tail": (proc.stderr or "")[-600:]})
                write_json(rd / "status.json", status)
                return 1

            done = count_done(cfg, out_dir)
            elapsed_min = (time.time() - t0) / 60.0
            per_item = elapsed_min / (idx * len(part)) if idx * len(part) else status["per_item_min"]
            remaining_items = len(rows) - idx * len(part)
            status.update({
                "cells_done": done, "parts_done": idx, "at": now(),
                "last_heartbeat": time.time(), "per_item_min": round(per_item, 3),
                "eta_min": round(remaining_items * per_item, 1),
            })
            write_json(rd / "status.json", status)

        status.update({"state": "finished", "at": now(),
                       "elapsed_min": round((time.time() - t0) / 60.0, 1),
                       "cells_done": count_done(cfg, out_dir), "eta_min": 0})
        write_json(rd / "status.json", status)
        print(json.dumps({"state": "finished", "run_id": run_id,
                          "elapsed_min": status["elapsed_min"]}, ensure_ascii=False))
        return 0
    except subprocess.TimeoutExpired as exc:
        status.update({"state": "failed", "at": now(), "reason": f"timeout: {exc}"})
        write_json(rd / "status.json", status)
        return 1
    finally:
        log.close()
        if not args.dry_run:
            release_lock(lock)


def cmd_status(args) -> int:
    cfg = load_config(Path(args.config))
    rd = run_dir(cfg, args.run_id)
    status = read_json(rd / "status.json")
    if not status:
        raise SystemExit(f"no status.json in {rd}")
    status["cells_done_recount"] = count_done(cfg, Path(cfg["out"])) if not status.get("out_dir") \
        else count_done(cfg, Path(status["out_dir"]))
    if args.json:
        print(json.dumps(status, ensure_ascii=False, indent=2))
    else:
        print(f"{status.get('run_id')}  {status.get('state')}  "
              f"{status.get('cells_done')}/{status.get('cells_expected')} cells  "
              f"parts {status.get('parts_done')}/{status.get('parts')}  "
              f"eta {status.get('eta_min')} min")
    return 0


def cmd_check(args) -> int:
    cfg = load_config(Path(args.config))
    rd = run_dir(cfg, args.run_id)
    status = read_json(rd / "status.json")
    if not status or status.get("state") != "running":
        print(json.dumps({"state": status.get("state", "unknown")}, ensure_ascii=False))
        return 0
    age_min = (time.time() - float(status.get("last_heartbeat", 0))) / 60.0
    stall = float(args.stall_min or cfg.get("stall_min", 3))
    if age_min >= stall:
        status.update({"state": "stalled", "at": now(),
                       "reason": f"no heartbeat for {age_min:.1f} min (threshold {stall})"})
        write_json(rd / "status.json", status)
        print(json.dumps({"state": "stalled", "minutes": round(age_min, 1)}, ensure_ascii=False))
        return 2
    print(json.dumps({"state": "running", "minutes": round(age_min, 1)}, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="sqs-hafnate")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("run")
    p.add_argument("--limit", type=int)
    p.add_argument("--run-id")
    p.add_argument("--device", default="cuda")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("status")
    p.add_argument("--run-id")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("check")
    p.add_argument("--run-id")
    p.add_argument("--stall-min", type=float)
    p.set_defaults(fn=cmd_check)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
