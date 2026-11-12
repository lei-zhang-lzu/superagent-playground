"""方案 C 的并列扩散臂：只换阳离子占位。

骨干是 HuggingFace ``BertForMaskedLM``。噪声把位点换成 ``[MASK]``，损失只算被盖住的
位点，和 BERT 的掩码语言模型相同。位置编号是 5×1×1 胞里固定的阳离子序号。
序列第一个 token 是无序度条件，由半径、质量、价态无序度 (Γ_r, Γ_M, Γ_v) 线性投影而来，不参与掩码和损失。采样从全掩码开始。每步用匈牙利算法填满 [MASK]，只按分配 logit 从高到低揭开余弦日程规定的位点数。最后取近邻失配 S 最小的一条。

氧空位、焓、ρ_C 不进网络。w_H 与 w_σ 冻结为方案 C 的锚点尺子，本脚本不算 MACE，
也不改写 ``dicks_c_synth`` 里的 pass_C、rho_C、Γ_M。

    python scripts/he_ceramic_scheme_c_diffusion.py train
    python scripts/he_ceramic_scheme_c_diffusion.py sample
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from pymatgen.io.cif import CifWriter
from scipy.optimize import linear_sum_assignment
from torch import nn
from transformers import BertConfig, BertForMaskedLM

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_fluorite_sqs import (  # noqa: E402
    cation_bonds_from_structure,
    farthest_vacancies,
    fluorite_conventional,
    n_oxygen_vacancies,
    pair_mismatch,
    supercell_dims,
    vegard_a,
)
from he_ceramic_screen import DEFAULT_DATA, load_data  # noqa: E402

GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c11_n5" / "ranked_n5_cn8.csv"
SCHEME_C = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "ranked_pool.csv"
SCHEME_C_SUMMARY = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "summary.json"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "scheme_c_diffusion"

N_SITES = 20
N_EACH = 4
N_METALS = 5
CN = 8
D_MODEL = 128
N_LAYERS = 4
N_HEADS = 4
D_FF = 512
N_RBF = 8
N_FOURIER = 4
DEFAULT_STEPS = 16
DEFAULT_TRAJ = 32
DEFAULT_CLEAN = 16
DEFAULT_SQS_TRIALS = 400
NEIGHBOR_SCALE = 1.15


def composition_seed(metals: tuple[str, ...], salt: int) -> int:
    digest = hashlib.sha256(("-".join(metals) + f":{salt}").encode()).digest()
    return int.from_bytes(digest[:8], "little") % (2**32 - 1)


def lam_cosine(step: int, steps: int) -> float:
    if steps <= 0:
        return 0.0
    return 0.5 * (1.0 - math.cos(math.pi * float(step) / float(steps)))


def frozen_weights() -> tuple[float, float]:
    """方案 C 已经标定的尺子。扩散臂不反解 w_σ。"""
    if SCHEME_C_SUMMARY.is_file():
        blob = json.loads(SCHEME_C_SUMMARY.read_text(encoding="utf-8"))
        return float(blob["w_sigma_meV"]), float(blob["w_H_meV"])
    return 85.74299351491364, 219.42315685399817


def pool_symbols(data: dict) -> list[str]:
    exclude = set(data.get("_screen_exclude") or [])
    elements = data["elements"]
    return [name for name in elements if name not in exclude]


def load_formulas(gate: Path, symbols: list[str]) -> pd.DataFrame:
    df = pd.read_csv(gate)
    df = df[df["pass_gate"].astype(bool) & (df["n"].astype(int) == N_METALS)].copy()
    allowed = set(symbols)
    keep = []
    for metals in df["metals"]:
        parts = str(metals).split("-")
        keep.append(len(parts) == N_METALS and all(part in allowed for part in parts))
    df = df.loc[keep].drop_duplicates("metals").reset_index(drop=True)
    if len(df) != 210:
        raise SystemExit(f"Expected 210 Ce-gated pentanaries, found {len(df)} in {gate}")
    return df


class FluoriteSites:
    """固定 5×1×1 阳离子位点。近邻与方案 C 的 pair_mismatch 同一套。"""

    def __init__(self, symbols: list[str], props: dict):
        self.symbols = list(symbols)
        self.index = {name: i for i, name in enumerate(self.symbols)}
        dims = supercell_dims(N_METALS)
        proto = fluorite_conventional(vegard_a(tuple(self.symbols[:N_METALS]), props, CN), self.symbols[0])
        proto.make_supercell(list(dims))
        cat_idx = [i for i, site in enumerate(proto) if site.specie.symbol != "O"]
        ox_idx = [i for i, site in enumerate(proto) if site.specie.symbol == "O"]
        if len(cat_idx) != N_SITES:
            raise RuntimeError(f"Expected {N_SITES} cations, found {len(cat_idx)} in {dims}")
        pairs = cation_bonds_from_structure(proto, cat_idx)
        frac = np.array([proto[i].frac_coords for i in cat_idx], dtype=np.float64)
        ox_frac = np.array([proto[i].frac_coords for i in ox_idx], dtype=np.float64)
        dmat = np.asarray(proto.lattice.get_all_distances(frac, frac), dtype=np.float64)
        np.fill_diagonal(dmat, np.inf)
        dmin = float(dmat.min())
        neigh = dmat < (dmin * NEIGHBOR_SCALE)
        pair_i = np.array([i for i, _ in pairs], dtype=np.int64)
        pair_j = np.array([j for _, j in pairs], dtype=np.int64)
        self.dims = tuple(int(v) for v in dims)
        self.frac = frac
        self.ox_frac = ox_frac
        self.dmin = dmin
        self.neigh = neigh
        self.pair_i = pair_i
        self.pair_j = pair_j
        self.n_pairs = int(len(pairs))
        self.pairs = pairs
        self.expected = self._expected()
        self.rbf = self._rbf(dmat / dmin)

    def _expected(self) -> np.ndarray:
        frac = 1.0 / N_METALS
        expected = np.zeros((N_METALS, N_METALS), dtype=np.float64)
        for i in range(N_METALS):
            for j in range(i, N_METALS):
                if i == j:
                    expected[i, j] = frac * frac * self.n_pairs
                else:
                    expected[i, j] = 2.0 * frac * frac * self.n_pairs
        return expected

    def _rbf(self, d_norm: np.ndarray) -> np.ndarray:
        finite = np.isfinite(d_norm)
        safe = np.where(finite, d_norm, 0.0)
        centers = np.linspace(1.0, 3.0, N_RBF)
        width = float(centers[1] - centers[0]) if N_RBF > 1 else 1.0
        rbf = np.exp(-0.5 * ((safe[..., None] - centers) / width) ** 2)
        rbf[~finite] = 0.0
        return rbf.astype(np.float32)

    def local_ids(self, metals: tuple[str, ...]) -> np.ndarray:
        return np.array([self.index[m] for m in metals], dtype=np.int64)

    def mismatch_global(self, labels: np.ndarray, elem_ids: np.ndarray) -> float:
        local = {int(elem): i for i, elem in enumerate(elem_ids)}
        mapped = np.array([local[int(v)] for v in labels], dtype=np.int64)
        return self.mismatch_local(mapped)

    def mismatch_local(self, local_labels: np.ndarray) -> float:
        left = local_labels[self.pair_i]
        right = local_labels[self.pair_j]
        lo = np.minimum(left, right)
        hi = np.maximum(left, right)
        counts = np.zeros((N_METALS, N_METALS), dtype=np.float64)
        np.add.at(counts, (lo, hi), 1.0)
        return float(np.sum((counts - self.expected) ** 2))

    def assert_matches_scheme_c(self, labels: np.ndarray, elem_ids: np.ndarray) -> None:
        metals = tuple(self.symbols[int(i)] for i in elem_ids)
        strings = [self.symbols[int(v)] for v in labels]
        reference = pair_mismatch(strings, self.pairs, metals)
        got = self.mismatch_global(labels, elem_ids)
        if abs(reference - got) > 1e-6:
            raise RuntimeError(f"S mismatch vs scheme C definition: {got} vs {reference}")


def disorder_vector(metals: tuple[str, ...], props: dict) -> np.ndarray:
    """等摩尔无序度 (Γ_r, Γ_M, Γ_v)。同一成分的所有构型共用这一向量。"""
    values = []
    for key in (f"radius_cn{CN}_A", "atomic_mass_u", "valence"):
        column = np.array([float(props[metal][key]) for metal in metals], dtype=np.float64)
        center = float(column.mean())
        values.append(float(np.mean((1.0 - column / center) ** 2)))
    return np.asarray(values, dtype=np.float32)


def mask_count(lam: float, n_sites: int) -> int:
    """λ>0 时至少盖住 1 个位点。λ=0 保持全开。"""
    if lam <= 0.0:
        return 0
    return max(1, int(round(float(lam) * n_sites)))


def apply_mask_rows(
    labels: np.ndarray,
    lams: np.ndarray,
    rng: np.random.Generator,
    mask_id: int,
) -> tuple[np.ndarray, np.ndarray]:
    """把选中的位点换成 [MASK]。返回带掩码的输入，以及布尔掩码。"""
    out = np.array(labels, copy=True)
    token_mask = np.zeros(out.shape, dtype=bool)
    n_sites = out.shape[1]
    for row, lam in enumerate(np.atleast_1d(lams)):
        count = mask_count(float(lam), n_sites)
        if count == 0:
            continue
        picked = rng.choice(n_sites, size=count, replace=False)
        token_mask[row, picked] = True
        out[row, picked] = mask_id
    return out, token_mask


def hungarian_fill(logits: np.ndarray, elem_ids: np.ndarray, state: np.ndarray, mask_id: int) -> np.ndarray:
    """只填 [MASK] 位点。已露出的标签不动，剩余名额仍是每种元素 4 个。"""
    assigned = np.array(state, copy=True)
    unknown = np.flatnonzero(assigned == mask_id)
    if len(unknown) == 0:
        return assigned
    supply: list[int] = []
    for elem in elem_ids:
        have = int(np.sum(assigned == int(elem)))
        need = N_EACH - have
        if need < 0:
            raise RuntimeError(f"element {int(elem)} already exceeds {N_EACH}")
        supply.extend([int(elem)] * need)
    if len(supply) != len(unknown):
        raise RuntimeError(f"masked sites {len(unknown)} != remaining supply {len(supply)}")
    cost = np.empty((len(unknown), len(supply)), dtype=np.float64)
    for slot, elem in enumerate(supply):
        cost[:, slot] = -np.asarray(logits[unknown, elem], dtype=np.float64)
    row, col = linear_sum_assignment(cost)
    for left, right in zip(row, col):
        assigned[unknown[int(left)]] = supply[int(right)]
    return assigned


def best_shuffle(
    elem_ids: np.ndarray,
    sites: FluoriteSites,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[np.ndarray, float]:
    base = np.repeat(np.arange(N_METALS, dtype=np.int64), N_EACH)
    trials = np.stack([base for _ in range(n_trials)])
    for row in trials:
        rng.shuffle(row)
    left = trials[:, sites.pair_i]
    right = trials[:, sites.pair_j]
    lo = np.minimum(left, right)
    hi = np.maximum(left, right)
    keys = lo * N_METALS + hi
    offsets = (np.arange(n_trials)[:, None] * (N_METALS * N_METALS) + keys).ravel()
    counts = np.bincount(offsets, minlength=n_trials * N_METALS * N_METALS)
    counts = counts.reshape(n_trials, N_METALS, N_METALS).astype(np.float64)
    upper = np.triu(np.ones((N_METALS, N_METALS), dtype=bool))
    score = ((counts - sites.expected) ** 2)[:, upper].sum(axis=1)
    pick = int(np.argmin(score))
    labels = elem_ids[trials[pick]]
    return labels.astype(np.int64), float(score[pick])


def build_targets(
    formulas: pd.DataFrame,
    sites: FluoriteSites,
    n_clean: int,
    n_trials: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    labels = np.zeros((len(formulas), n_clean, N_SITES), dtype=np.int64)
    scores = np.zeros((len(formulas), n_clean), dtype=np.float64)
    names: list[str] = []
    for row_i, metals_text in enumerate(formulas["metals"]):
        metals = tuple(str(metals_text).split("-"))
        names.append("-".join(metals))
        elem_ids = sites.local_ids(metals)
        for copy_i in range(n_clean):
            rng = np.random.default_rng(composition_seed(metals, seed + copy_i))
            labels[row_i, copy_i], scores[row_i, copy_i] = best_shuffle(elem_ids, sites, rng, n_trials)
        if row_i == 0:
            sites.assert_matches_scheme_c(labels[0, 0], elem_ids)
    return labels, scores, names


def fourier_coords(frac: np.ndarray) -> torch.Tensor:
    bank = []
    for k in range(N_FOURIER):
        freq = 2.0**k
        angle = 2.0 * math.pi * freq * frac
        bank.append(np.sin(angle))
        bank.append(np.cos(angle))
    return torch.from_numpy(np.concatenate(bank, axis=1).astype(np.float32))


def fourier_scalar(lam: torch.Tensor) -> torch.Tensor:
    bank = []
    for k in range(N_FOURIER):
        freq = 2.0**k
        angle = 2.0 * math.pi * freq * lam
        bank.append(torch.sin(angle))
        bank.append(torch.cos(angle))
    return torch.stack(bank, dim=-1)


class CationDiffusion(nn.Module):
    """HuggingFace BERT 掩码语言模型。词表最后一格是 [MASK]。"""

    def __init__(self, n_elem: int, frac: np.ndarray):
        super().__init__()
        self.n_elem = int(n_elem)
        self.mask_id = int(n_elem)
        config = BertConfig(
            vocab_size=n_elem + 1,
            hidden_size=D_MODEL,
            num_hidden_layers=N_LAYERS,
            num_attention_heads=N_HEADS,
            intermediate_size=D_FF,
            max_position_embeddings=N_SITES + 1,
            type_vocab_size=2,
            hidden_dropout_prob=0.1,
            attention_probs_dropout_prob=0.1,
        )
        self.mlm = BertForMaskedLM(config)
        self.coord = nn.Linear(3 * 2 * N_FOURIER, D_MODEL)
        self.lam = nn.Linear(2 * N_FOURIER, D_MODEL)
        self.disorder = nn.Linear(3, D_MODEL)
        self.register_buffer("coord_feat", fourier_coords(frac))
        self.register_buffer("disorder_mean", torch.zeros(3))
        self.register_buffer("disorder_std", torch.ones(3))

    def forward(
        self,
        labels: torch.Tensor,
        lam: torch.Tensor,
        present: torch.Tensor,
        disorder: torch.Tensor,
    ) -> torch.Tensor:
        batch, n_site = labels.shape
        position_ids = torch.arange(1, n_site + 1, device=labels.device).unsqueeze(0).expand(batch, -1)
        token_type = torch.zeros_like(labels)
        hidden = self.mlm.bert.embeddings(
            input_ids=labels,
            position_ids=position_ids,
            token_type_ids=token_type,
        )
        hidden = hidden + self.coord(self.coord_feat).unsqueeze(0)
        hidden = hidden + self.lam(fourier_scalar(lam)).unsqueeze(1)
        cond_index = torch.zeros(batch, 1, dtype=torch.long, device=labels.device)
        cond_pos = self.mlm.bert.embeddings.position_embeddings(cond_index)
        cond_type = self.mlm.bert.embeddings.token_type_embeddings(cond_index)
        cond = self.disorder(disorder).unsqueeze(1) + cond_pos + cond_type
        hidden = torch.cat([cond, hidden], dim=1)
        encoded = self.mlm.bert.encoder(hidden)
        sequence = encoded.last_hidden_state if hasattr(encoded, "last_hidden_state") else encoded[0]
        logits = self.mlm.cls(sequence)[:, 1:, :]
        illegal = torch.ones(batch, self.n_elem + 1, dtype=torch.bool, device=logits.device)
        illegal[:, : self.n_elem] = ~present
        illegal[:, self.mask_id] = True
        return logits.masked_fill(illegal[:, None, :], -1.0e4)


def present_rows(labels: np.ndarray, n_elem: int) -> np.ndarray:
    present = np.zeros((labels.shape[0], n_elem), dtype=bool)
    for row, seq in enumerate(labels):
        present[row, np.unique(seq)] = True
    return present


def train(args: argparse.Namespace) -> None:
    data = load_data(args.data)
    symbols = pool_symbols(data)
    formulas = load_formulas(args.gate, symbols)
    formula_limit = int(getattr(args, "formula_limit", 0) or 0)
    if formula_limit > 0:
        formulas = formulas.head(formula_limit).copy()
    sites = FluoriteSites(symbols, data["elements"])
    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(
        f"Sites {sites.dims} cations={N_SITES} pairs={sites.n_pairs} dmin={sites.dmin:.4f} A",
        flush=True,
    )
    labels, scores, names = build_targets(formulas, sites, args.n_clean, args.sqs_trials, args.seed)
    np.savez_compressed(
        out / "low_s_targets.npz",
        labels=labels,
        scores=scores,
        metals=np.array(names),
        symbols=np.array(symbols),
    )
    flat = labels.reshape(-1, N_SITES)
    raw_disorder = np.stack(
        [disorder_vector(tuple(name.split("-")), data["elements"]) for name in names]
    )
    disorder_mean = raw_disorder.mean(axis=0)
    disorder_std = np.maximum(raw_disorder.std(axis=0), 1.0e-6)
    norm_disorder = (raw_disorder - disorder_mean) / disorder_std
    flat_disorder = np.repeat(norm_disorder, args.n_clean, axis=0).astype(np.float32)
    device = torch.device(args.device)
    model = CationDiffusion(len(symbols), sites.frac).to(device)
    model.disorder_mean.copy_(torch.from_numpy(disorder_mean.astype(np.float32)))
    model.disorder_std.copy_(torch.from_numpy(disorder_std.astype(np.float32)))
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1.0e-2)
    rng = np.random.default_rng(args.seed)
    steps = np.arange(1, args.steps + 1)
    history = []
    model.train()
    n = flat.shape[0]
    for epoch in range(1, args.epochs + 1):
        order = rng.permutation(n)
        total = 0.0
        correct = 0
        seen = 0
        for start in range(0, n, args.batch):
            batch_ix = order[start : start + args.batch]
            clean = flat[batch_ix]
            draw = rng.choice(steps, size=len(batch_ix))
            lams = np.array([lam_cosine(int(t), args.steps) for t in draw], dtype=np.float32)
            noisy, token_mask = apply_mask_rows(clean, lams, rng, model.mask_id)
            present = present_rows(clean, len(symbols))
            mlm_labels = clean.copy()
            mlm_labels[~token_mask] = -100
            x = torch.from_numpy(noisy).to(device)
            y = torch.from_numpy(mlm_labels).to(device)
            lam_t = torch.from_numpy(lams).to(device)
            allowed = torch.from_numpy(present).to(device)
            cond = torch.from_numpy(flat_disorder[batch_ix]).to(device)
            opt.zero_grad(set_to_none=True)
            logits = model(x, lam_t, allowed, cond)
            loss = torch.nn.functional.cross_entropy(
                logits.reshape(-1, model.n_elem + 1),
                y.reshape(-1),
                ignore_index=-100,
            )
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total += float(loss.item()) * len(batch_ix)
            pred = logits.argmax(dim=-1).detach().cpu().numpy()
            correct += int((pred[token_mask] == clean[token_mask]).sum())
            seen += int(token_mask.sum())
        row = {"epoch": epoch, "loss": total / n, "masked_acc": correct / max(seen, 1)}
        history.append(row)
        print(f"epoch {epoch:02d}  loss={row['loss']:.4f}  masked_acc={row['masked_acc']:.3f}", flush=True)
    ckpt = {
        "state_dict": model.state_dict(),
        "noise": "bert_mlm_disorder_token",
        "disorder": ["gamma_r", "gamma_M", "gamma_v"],
        "symbols": symbols,
        "steps": args.steps,
        "d_model": D_MODEL,
        "n_layers": N_LAYERS,
        "n_heads": N_HEADS,
        "seed": args.seed,
        "n_clean": args.n_clean,
        "sqs_trials": args.sqs_trials,
        "epochs": args.epochs,
        "mean_target_S": float(scores.mean()),
        "min_target_S": float(scores.min()),
    }
    torch.save(ckpt, out / "model.pt")
    (out / "train_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'model.pt'}  targets={n}  mean S={scores.mean():.3f}", flush=True)


def load_model(path: Path, sites: FluoriteSites, device: torch.device) -> tuple[CationDiffusion, dict]:
    try:
        ckpt = torch.load(path, map_location=device, weights_only=False)
    except TypeError:
        ckpt = torch.load(path, map_location=device)
    if ckpt.get("noise") != "bert_mlm_disorder_token":
        raise SystemExit(f"{path} has no disorder condition token. Run train again.")
    model = CationDiffusion(len(ckpt["symbols"]), sites.frac).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt


def commit_by_confidence(
    state: np.ndarray,
    filled: np.ndarray,
    logits: np.ndarray,
    mask_id: int,
    n_reveal: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """已揭开的位点保持不动。在仍被掩盖的位点里，锁定分配 logit 最高的若干个。"""
    out = np.array(state, copy=True)
    unknown = np.flatnonzero(state == mask_id)
    if len(unknown) == 0 or n_reveal <= 0:
        return out
    n_reveal = min(int(n_reveal), len(unknown))
    confidence = np.asarray(logits[unknown, filled[unknown]], dtype=np.float64)
    confidence = confidence + rng.random(len(unknown)) * 1.0e-8
    chosen = unknown[np.argpartition(-confidence, n_reveal - 1)[:n_reveal]]
    out[chosen] = filled[chosen]
    return out


def sample_composition(
    model: CationDiffusion,
    elem_ids: np.ndarray,
    sites: FluoriteSites,
    steps: int,
    n_traj: int,
    rng: np.random.Generator,
    device: torch.device,
    disorder: np.ndarray,
) -> tuple[np.ndarray, float]:
    present = np.zeros((n_traj, model.n_elem), dtype=bool)
    present[:, elem_ids] = True
    allowed = torch.from_numpy(present).to(device)
    state = np.full((n_traj, N_SITES), model.mask_id, dtype=np.int64)
    with torch.no_grad():
        for step in range(steps, 0, -1):
            lam = lam_cosine(step, steps)
            cond = torch.from_numpy(np.repeat(disorder[None, :], n_traj, axis=0)).to(device)
            logits = model(
                torch.from_numpy(state).to(device),
                torch.full((n_traj,), lam, dtype=torch.float32, device=device),
                allowed,
                cond,
            )
            decoded = logits.detach().cpu().numpy()
            target_masked = mask_count(lam_cosine(step - 1, steps), N_SITES)
            target_revealed = N_SITES - target_masked
            updated = []
            for row in range(n_traj):
                filled = hungarian_fill(decoded[row], elem_ids, state[row], model.mask_id)
                already = int(np.sum(state[row] != model.mask_id))
                n_commit = max(0, target_revealed - already)
                if n_commit == 0 and already == 0:
                    n_commit = 1
                updated.append(
                    commit_by_confidence(
                        state[row], filled, decoded[row], model.mask_id, n_commit, rng
                    )
                )
            state = np.stack(updated)
    scores = np.array([sites.mismatch_global(state[row], elem_ids) for row in range(n_traj)])
    pick = int(np.argmin(scores))
    return state[pick], float(scores[pick])


def structure_from_labels(labels: np.ndarray, metals: tuple[str, ...], props: dict, sites: FluoriteSites, rng: np.random.Generator):
    proto = fluorite_conventional(vegard_a(metals, props, CN), metals[0])
    proto.make_supercell(list(sites.dims))
    cat_idx = [i for i, site in enumerate(proto) if site.specie.symbol != "O"]
    ox_idx = [i for i, site in enumerate(proto) if site.specie.symbol == "O"]
    species = [site.specie.symbol for site in proto]
    for local_i, global_id in enumerate(labels):
        species[cat_idx[local_i]] = sites.symbols[int(global_id)]
    n_vac = n_oxygen_vacancies(metals, props, len(cat_idx))
    drop_local = farthest_vacancies(sites.ox_frac, n_vac, rng)
    drop = {ox_idx[i] for i in drop_local}
    keep = [i for i in range(len(proto)) if i not in drop]
    structure = proto.__class__(
        proto.lattice,
        [species[i] for i in keep],
        [proto[i].frac_coords for i in keep],
    )
    return structure, n_vac


def sample(args: argparse.Namespace) -> None:
    data = load_data(args.data)
    symbols = pool_symbols(data)
    formulas = load_formulas(args.gate, symbols)
    sites = FluoriteSites(symbols, data["elements"])
    out = resolve(args.out)
    ckpt_path = out / "model.pt"
    if not ckpt_path.is_file():
        raise SystemExit(f"Missing {ckpt_path}. Run the train command first.")
    device = torch.device(args.device)
    model, ckpt = load_model(ckpt_path, sites, device)
    if ckpt["symbols"] != symbols:
        raise SystemExit("Checkpoint element order does not match the current pool.")
    steps = int(ckpt["steps"])
    cif_dir = out / "cifs"
    cif_dir.mkdir(parents=True, exist_ok=True)
    scheme = None
    if SCHEME_C.is_file():
        scheme = pd.read_csv(SCHEME_C).drop_duplicates("metals", keep="first").set_index("metals")
    w_sigma, w_h = frozen_weights()
    rows = []
    n_take = len(formulas) if args.limit <= 0 else min(args.limit, len(formulas))
    for rec in formulas.head(n_take).itertuples(index=False):
        metals = tuple(str(rec.metals).split("-"))
        elem_ids = sites.local_ids(metals)
        raw_disorder = disorder_vector(metals, data["elements"])
        norm_disorder = (raw_disorder - model.disorder_mean.detach().cpu().numpy()) / model.disorder_std.detach().cpu().numpy()
        rng = np.random.default_rng(composition_seed(metals, args.seed + 1000))
        labels, score = sample_composition(
            model, elem_ids, sites, steps, args.trajectories, rng, device, norm_disorder.astype(np.float32)
        )
        counts = {sites.symbols[int(i)]: int(np.sum(labels == i)) for i in elem_ids}
        if any(v != N_EACH for v in counts.values()):
            raise RuntimeError(f"{metals} broke the count constraint: {counts}")
        sqs_rng = np.random.default_rng(composition_seed(metals, args.seed))
        _sqs_labels, sqs_score = best_shuffle(elem_ids, sites, sqs_rng, args.sqs_trials)
        vac_rng = np.random.default_rng(composition_seed(metals, 10_000))
        structure, n_vac = structure_from_labels(labels, metals, data["elements"], sites, vac_rng)
        cif_path = cif_dir / f"{''.join(metals)}_diff_init.cif"
        CifWriter(structure).write_file(str(cif_path))
        scheme_rho = float("nan")
        scheme_pass = ""
        if scheme is not None and rec.metals in scheme.index:
            hit = scheme.loc[rec.metals]
            scheme_rho = float(hit["rho_C"]) if "rho_C" in hit.index else float("nan")
            scheme_pass = bool(hit["pass_C"]) if "pass_C" in hit.index else ""
        rows.append(
            {
                "metals": rec.metals,
                "gamma_r": float(raw_disorder[0]),
                "gamma_M": float(raw_disorder[1]),
                "gamma_v": float(raw_disorder[2]),
                "n_F": int(rec.n_F) if hasattr(rec, "n_F") else "",
                "S_diffusion": score,
                "S_sqs": sqs_score,
                "delta_S": score - sqs_score,
                "diffusion_S_le_sqs": bool(score <= sqs_score + 1e-8),
                "n_vacancy": n_vac,
                "schemeC_rho_C": scheme_rho,
                "schemeC_pass_C": scheme_pass,
                "rho_C_diffusion": "",
                "cif": str(cif_path.relative_to(ROOT)).replace("\\", "/"),
            }
        )
        print(
            f"{rec.metals}  S_diff={score:.3f}  S_sqs={sqs_score:.3f}",
            flush=True,
        )
    table = pd.DataFrame(rows)
    table_path = out / "paired_S.csv"
    table.to_csv(table_path, index=False)
    summary = {
        "arm": "scheme_C_diffusion",
        "does_not_rewrite": ["pass_C", "rho_C", "Gamma_M"],
        "mace": False,
        "rho_C_diffusion": "blank until the same MACE protocol is run on these CIFs",
        "w_sigma_meV_frozen": w_sigma,
        "w_H_meV_frozen": w_h,
        "n_formulas": int(len(table)),
        "n_diffusion_S_le_sqs": int(table["diffusion_S_le_sqs"].sum()) if len(table) else 0,
        "median_delta_S": float(table["delta_S"].median()) if len(table) else None,
        "trajectories": args.trajectories,
        "steps": steps,
        "sqs_trials": args.sqs_trials,
        "selection": "minimum cation nearest-neighbour mismatch S among trajectories",
        "backbone": "transformers.BertForMaskedLM",
        "noise": "bert_mlm_disorder_token",
        "disorder": ["gamma_r", "gamma_M", "gamma_v"],
        "decode": "confidence unmasking; Hungarian proposal; keep highest assigned logits",
        "constraint": "[MASK] on sites; loss only on masked positions; Hungarian fill keeps 4 of each element",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {table_path}  ({len(table)} formulas)", flush=True)


def smoke(args: argparse.Namespace) -> None:
    """短训练，检查计数、S 定义和 CIF。不覆盖正式权重。"""
    data = load_data(args.data)
    symbols = pool_symbols(data)
    formulas = load_formulas(args.gate, symbols).head(4).copy()
    sites = FluoriteSites(symbols, data["elements"])
    metals = tuple(str(formulas.iloc[0]["metals"]).split("-"))
    elem_ids = sites.local_ids(metals)
    rng = np.random.default_rng(0)
    labels, _ = best_shuffle(elem_ids, sites, rng, 50)
    sites.assert_matches_scheme_c(labels, elem_ids)
    mask_id = len(symbols)
    noisy, token_mask = apply_mask_rows(labels[None, :], np.array([0.5]), rng, mask_id)
    noisy = noisy[0]
    token_mask = token_mask[0]
    if not token_mask.any() or not np.all(noisy[token_mask] == mask_id):
        raise SystemExit("Mask did not cover the chosen sites")
    if not np.array_equal(noisy[~token_mask], labels[~token_mask]):
        raise SystemExit("Mask rewrote a visible site")
    logits = np.zeros((N_SITES, mask_id + 1), dtype=np.float64)
    logits[np.arange(N_SITES), labels] = 5.0
    state = np.full(N_SITES, mask_id, dtype=np.int64)
    decoded = hungarian_fill(logits, elem_ids, state, mask_id)
    if sorted(decoded.tolist()) != sorted(labels.tolist()):
        raise SystemExit("Hungarian fill broke the count constraint")
    out = resolve(args.out) / "smoke"
    ns = argparse.Namespace(
        data=args.data,
        gate=args.gate,
        out=out,
        device="cpu",
        epochs=1,
        batch=16,
        lr=3.0e-4,
        steps=4,
        n_clean=2,
        sqs_trials=20,
        seed=1,
        trajectories=2,
        limit=2,
        formula_limit=4,
    )
    train(ns)
    sample(ns)
    got = pd.read_csv(out / "paired_S.csv")
    if len(got) != 2:
        raise SystemExit(f"Smoke wrote {len(got)} rows")
    if (out / "model.pt").stat().st_size < 1000:
        raise SystemExit("Smoke checkpoint is empty")
    print("smoke ok", flush=True)


def resolve(path: Path) -> Path:
    path = Path(path)
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--gate", type=Path, default=GATE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=0)
    sub = parser.add_subparsers(dest="cmd", required=True)

    train_p = sub.add_parser("train")
    train_p.add_argument("--epochs", type=int, default=30)
    train_p.add_argument("--batch", type=int, default=128)
    train_p.add_argument("--lr", type=float, default=3.0e-4)
    train_p.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    train_p.add_argument("--n-clean", type=int, default=DEFAULT_CLEAN)
    train_p.add_argument("--sqs-trials", type=int, default=DEFAULT_SQS_TRIALS)

    sample_p = sub.add_parser("sample")
    sample_p.add_argument("--trajectories", type=int, default=DEFAULT_TRAJ)
    sample_p.add_argument("--sqs-trials", type=int, default=DEFAULT_SQS_TRIALS)
    sample_p.add_argument("--limit", type=int, default=0)

    sub.add_parser("smoke")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.cmd == "train":
        train(args)
    elif args.cmd == "sample":
        sample(args)
    elif args.cmd == "smoke":
        smoke(args)
    else:
        raise SystemExit(args.cmd)


if __name__ == "__main__":
    main()
