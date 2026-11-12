"""等摩尔高熵氧化物筛选——硬门 + 单一排序量（无 Score₀）。

阅读顺序
--------
1. ``evaluate_combo``：描述符；``pass_gate`` = 配方结构族混合不过金红石主导、必须含 Ce，
   必须含 Ce。μ_mix 只记录，不进硬门。半径 SD 不定下沿，过门后升序排。
   枚举池默认不含 Nb、Mo、W、Lu、Tm（JSON ``_screen_exclude``）。Mo/W 无 CN=8 半径，不编造、不枚举。Lu、Tm 有 CN=8 半径，按池定义移出，仍留在性质表。
2. ``rank_frame``：通过硬门的配方按 ``radius_SD_A`` **从小到大**排（立方萤石窗口；不是 Spiridigliozzi 大的在前）。
3. ``experimental_label``：XRD 只贴标签，不按标签给配方打分。n=5 单相名单事后核对硬门，不定 SD 下限、不定焓上沿。筛选在满氧萤石 AO₂ 上，不读氧空位。
4. 日常推荐 ``he_ceramic_basin.py``（在 XRD 划定的 ZrHfCe+RE 空间里枚举，不是硬门的一层）。

口径
----
- **没有** 加权总分 Score₀。S_δr / S_χ / S_VEC 仍写出诊断 Lorentz 分，不合成。
- 硬门：配方结构族混合不过金红石主导（``2 n_family_rutile < n``），必须含 Ce，且（若有成对焓表）
  μ_mix 与满氧 E_mix 只作描述符，不设经验阈值。Nb、Mo、W、Lu、Tm 不进枚举池。Mo/W 无 CN=8 半径，不编造。Lu、Tm 有半径，按池定义移出。
  因此 n_F=1,2,3 都含 Ce；n_F=0 不过门。XRD 单相只作事后核对，不定 SD 下沿、不定焓上沿。
- ``VEC`` 和冻住价的 ``delta_O`` 只作诊断列，**不进硬门**。氧空位不进入筛选。
- 排序量：``radius_SD_A``。**过门后小的在前**（立方萤石窗口）。
- Pitike 门用萤石格子上的二元混合焓 ``dH_mix``，不用含转焓的 ``dH_pair``。
- Spiridigliozzi 文献阈值 0.095 Å 只写 ``pass_radius_sd_literature``，不进硬门。
- ``VEC`` 是氧化物价平均，不是合金 Guo 规则。
- ``delta_r_pct``、``sigma_r_A``、``radius_SD_A``、``delta_O`` 不是同一个 δ。
- 盆地默认 **CN=8**；本文件 CLI 默认仍 **CN=6**。跨表勿比绝对值。
- ``--select-by strict`` 才用旧的 δᵣ≤8% / σ_χ 诊断门；默认不用。

数据
----
``data/he_ceramic/element_properties.json``：Shannon 半径、手册 Tm/ΔH_f、
结构族成对分、实验 single_phase 名单。改物理请改 JSON。

Example
-------
    python scripts/he_ceramic_screen.py
    python scripts/he_ceramic_screen.py --n 5 --cn 8 --must-contain Zr,Hf,Ce
    python scripts/he_ceramic_screen.py --select-by strict
"""

from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

R_GAS = 8.314  # J mol^-1 K^-1；熵用「单位 R」，不进排序量
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "data" / "he_ceramic" / "element_properties.json"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen"

CHI_SCALE = 0.15  # σ_χ 诊断 Lorentz 尺度；不进硬门
VEC_LO, VEC_HI = 3.5, 4.0  # 诊断窗（pass_vec / S_VEC）；不进硬门
VEC_SCALE = 0.35  # 窗口外 Lorentz 半宽（只用于诊断 S_VEC）
# Spiridigliozzi F-ESO 文献阈值（Å）。只作诊断列；不定硬门。
RADIUS_SD_LITERATURE_A = 0.095
RADIUS_SD_FLOOR_A = RADIUS_SD_LITERATURE_A  # 兼容旧名；evaluate_combo 的 floor 只写诊断列
RANK_COL = "radius_SD_A"
# 过门后小 SD 在前（立方萤石窗口）。硬门不含 SD 下沿。
RANK_SD_ASCENDING = True
# MDP 奖励：过门为 (REF − SD)，未过门为 0。REF 大于盆地里任何五元 SD。
REWARD_SD_REF_A = 0.25
FLUORITE_FORMERS = ("Zr", "Hf", "Ce")  # 目标相骨架；由实验盆地锁，不是排序搜出来的
# 端元氧化物原型（JSON structure_family=rutile）。Nb、Mo、W 均不进枚举池。
RUTILE_FORMERS = ("Nb", "Mo", "W")
SCREEN_EXCLUDE_DEFAULT = ("Nb", "Mo", "W", "Lu", "Tm")
FAMILY_SHORT = {"fluorite": "F", "rare_earth": "RE", "rutile": "R"}
N_CATIONS = 5  # 只筛五元；六元不再枚举、MDP 也不能 STOP 在 n=6
DESCRIPTOR_COLS = (
    "n",
    "cn",
    "delta_S_config_over_R",
    "S_config",
    "delta_r_pct",
    "S_delta_r",
    "S_chi",
    "S_VEC",
    "S_valence",
    "S_structure",
    "Tm_oxide_C",
    "S_Tm",
    "S_oxide",
    "VEC",
    "mean_chi",
    "sigma_chi",
    "delta_chi",
    "mean_radius_A",
    "sigma_r_A",
    "radius_SD_A",
    "radius_sd_floor_A",
    "mean_mass_u",
    "delta_M_pct",
    "mean_valence",
    "delta_O",
    "anion_vac_frac",
    "x_plus4",
    "n_plus3",
    "n_F",
    "n_rutile",
    "n_family_fluorite",
    "n_family_rare_earth",
    "n_family_rutile",
    "family_mix",
    "dominant_family",
    "min_structure_pair",
    "n_Mo_W",
    "pass_family",
    "pitike_complete",
    "gate_fail_reason",
    "has_Y",
    "has_Yb",
    "has_Ce",
    "pitike_mu_meV",
    "pitike_sigma_meV",
    "pitike_mu_hi_meV",
    "pitike_sigma_hi_meV",
)

DEFAULT_PITIKE = ROOT / "outputs" / "he_ceramic_screen" / "pitike" / "pair_dH.json"
PITIKE_KEY = "dH_mix_meV_per_cation"
T_HOLD_C = 1000.0
T_HOLD_K = T_HOLD_C + 273.15
# Callers still import this name. The default is the aerogel hold, not a 1500 °C sinter.
T_SINTER_K = T_HOLD_K
K_B_EV_PER_K = 8.617333262145e-5


def kT_sinter_meV(temperature_K: float = T_SINTER_K) -> float:
    """k_B T in meV. Default is the 1000 °C hold, not an XRD fit."""
    return K_B_EV_PER_K * float(temperature_K) * 1000.0


def pitike_kT_box(temperature_K: float = T_SINTER_K) -> tuple[float, float]:
    """μ_mix ≤ k_B T; no σ cut (second slot +inf)."""
    return kT_sinter_meV(temperature_K), float("inf")


def load_data(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def pair_key(a: str, b: str) -> str:
    return "|".join(sorted([a, b]))


def radius_of(elem: dict, cn: int) -> float | None:
    """Shannon 离子半径（Å）。CN=8 无表则返回 None（Mo/W 会被丢掉）。"""
    key = f"radius_cn{cn}_A"
    value = elem.get(key)
    return float(value) if value is not None else None


def t_eff(elem: dict) -> float:
    """氧化物有效「耐热」温度：熔点 / 分解 / 挥发三者取最小。不是烧结工艺 T。"""
    return min(elem["Tm_oxide_C"], elem["Td_oxide_C"], elem["Tv_oxide_C"])


def h_per_oxygen(elem: dict) -> float:
    """端元生成焓按氧原子摊（kJ/mol-O）。RE₂O₃ 的 oxygen_stoich=3。"""
    return elem["dHf_oxide_kJ_mol"] / elem["oxygen_stoich"]


def structure_family_mix(
    metals: tuple[str, ...],
    props: dict,
    pair_scores: dict[str, float] | None = None,
) -> dict:
    """配方级结构族：端元原型计数 + 成对分。不过金红石主导才过 ``pass_family``。

    金红石族过滤问的是「这条五元的主导族是不是金红石」，不是「池里有没有 Nb/Mo/W」。
    n=5 时 ``2 n_R < 5`` → 允许 0–2 个金红石原型端元当少数；≥3 个才判配方是金红石主导。
    ``S_structure`` / ``pass_structure``（均值 ≥0.80）仍是诊断，不进硬门——否则一条金红石端元
    就会把均值打到 ~0.67，等于又把元素排除写回门里。
    """
    n = len(metals)
    fams = [str(props[m]["structure_family"]) for m in metals]
    n_f = sum(1 for f in fams if f == "fluorite")
    n_re = sum(1 for f in fams if f == "rare_earth")
    n_r = sum(1 for f in fams if f == "rutile")
    counts = {"fluorite": n_f, "rare_earth": n_re, "rutile": n_r}
    mx = max(counts.values()) if n else 0
    leaders = [k for k, v in counts.items() if v == mx and v > 0]
    dominant = "|".join(leaders) if leaders else ""
    parts = [f"{FAMILY_SHORT.get(k, k)}{counts[k]}" for k in ("fluorite", "rare_earth", "rutile") if counts[k]]
    min_pair = 1.0
    if pair_scores and n >= 2:
        pairs = [
            float(pair_scores[pair_key(fams[i], fams[j])])
            for i in range(n)
            for j in range(i + 1, n)
        ]
        min_pair = float(min(pairs)) if pairs else 1.0
    return {
        "n_family_fluorite": n_f,
        "n_family_rare_earth": n_re,
        "n_family_rutile": n_r,
        "family_mix": "+".join(parts),
        "dominant_family": dominant,
        "min_structure_pair": min_pair,
        "pass_family": bool((2 * n_r) < n),
    }


def valence_pair_score(vi: int, vj: int) -> float:
    dv = abs(vi - vj)
    if dv <= 1:
        return 1.0
    if dv == 2:
        return 0.70
    if dv == 3:
        return 0.40
    return 0.0


def mean_pairwise(values: list[float]) -> float:
    """Average of unique i<j pair scores. Equivalent to [2/n(n-1)] Σ C_ij."""
    if not values:
        return 1.0
    return float(np.mean(values))


def rms_rel_pct(values: np.ndarray, xs: np.ndarray) -> float:
    """Hume–Rothery 相对 RMS 错配（%）：100 √Σ x_i ((v_i−v̄)/v̄)²。"""
    bar = float(np.dot(xs, values))
    if abs(bar) < 1e-18:
        return 0.0
    return 100.0 * math.sqrt(float(np.dot(xs, (1.0 - values / bar) ** 2)))


def cation_radius_sd_A(radii: np.ndarray) -> float:
    """Spiridigliozzi 阳离子半径样本标准差（Å）。

    SD = √[ Σ_i (r_i − r̄)² / (n−1) ]，每种阳离子等权，r̄ 为 n 个半径的算术平均。
    半径必须是 Shannon、与当前 CN 一致（萤石文献用 CN=8）。等摩尔时
    SD = σ_r × √[n/(n−1)]，σ_r 即 ``sigma_r_A``。n<2 时为 0。
    """
    n = int(len(radii))
    if n < 2:
        return 0.0
    bar = float(np.mean(radii))
    return math.sqrt(float(np.sum((radii - bar) ** 2) / (n - 1)))


def basin_single_phase_radius_sds(
    props: dict,
    experimental: dict,
    cn: int,
    hosts: tuple[str, ...] = FLUORITE_FORMERS,
) -> list[tuple[tuple[str, ...], float]]:
    """盆地 n=5 单相配方在当前 CN 下的 radius_SD_A，按 SD 升序。

    只用 ``experimental.single_phase`` 里含 {Zr,Hf,Ce} 的五元；n=6 名单不标定窗。
    """
    host = frozenset(hosts)
    out: list[tuple[tuple[str, ...], float]] = []
    for combo in experimental.get("single_phase", []):
        metals = tuple(str(m) for m in combo)
        if len(metals) != N_CATIONS or not host.issubset(metals):
            continue
        radii: list[float] = []
        ok = True
        for m in metals:
            if m not in props:
                ok = False
                break
            r = radius_of(props[m], cn)
            if r is None:
                ok = False
                break
            radii.append(r)
        if not ok:
            continue
        out.append((metals, cation_radius_sd_A(np.array(radii, dtype=float))))
    out.sort(key=lambda item: item[1])
    return out


def calibrated_radius_sd_floor_A(
    props: dict,
    experimental: dict,
    cn: int,
    hosts: tuple[str, ...] = FLUORITE_FORMERS,
) -> float:
    """诊断：盆地单相最小 ``radius_SD_A``。不进 ``pass_gate``。"""
    pairs = basin_single_phase_radius_sds(props, experimental, cn, hosts)
    if not pairs:
        return RADIUS_SD_LITERATURE_A
    return float(pairs[0][1])


def resolve_radius_sd_floor(
    props: dict,
    cn: int,
    sd_floor: float | None = None,
    experimental: dict | None = None,
) -> float:
    if sd_floor is not None:
        return float(sd_floor)
    return calibrated_radius_sd_floor_A(props, experimental or {}, cn)


def load_pitike_pairs(path: Path | None = None) -> dict[str, dict]:
    """读 he_ceramic_pitike.py 写出的成对焓表。无文件则空表（硬门不含 Pitike）。"""
    p = Path(path) if path is not None else DEFAULT_PITIKE
    if not p.is_file():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    pairs = raw.get("pairs", raw)
    return {str(k): dict(v) for k, v in pairs.items()}


def pitike_mu_sigma(
    metals: tuple[str, ...],
    pairs: dict[str, dict],
    key: str = PITIKE_KEY,
) -> tuple[float | None, float | None]:
    """等摩尔配方：C(n,2) 对焓的均值 μ、样本标准差 σ（meV/阳离子）。缺一对则 (None, None)。"""
    if not pairs or len(metals) < 2:
        return None, None
    vals: list[float] = []
    for a, b in combinations(metals, 2):
        rec = pairs.get(pair_key(a, b))
        if rec is None or rec.get(key) is None:
            return None, None
        vals.append(float(rec[key]))
    mu = float(np.mean(vals))
    n = len(vals)
    if n < 2:
        return mu, 0.0
    var = float(np.sum((np.array(vals, dtype=float) - mu) ** 2) / (n - 1))
    return mu, math.sqrt(var)


def calibrated_pitike_box(
    experimental: dict,
    pairs: dict[str, dict],
    key: str = PITIKE_KEY,
    hosts: tuple[str, ...] = FLUORITE_FORMERS,
) -> tuple[float, float] | None:
    """诊断：盆地 n=5 单相的最大 μ 与最大 σ。不进 ``pass_gate``。"""
    host = frozenset(hosts)
    mus: list[float] = []
    sigs: list[float] = []
    n_labels = 0
    for combo in experimental.get("single_phase", []):
        metals = tuple(str(m) for m in combo)
        if len(metals) != N_CATIONS or not host.issubset(metals):
            continue
        n_labels += 1
        mu, sig = pitike_mu_sigma(metals, pairs, key)
        if mu is None or sig is None:
            return None
        mus.append(mu)
        sigs.append(sig)
    if not mus or len(mus) != n_labels:
        return None
    return float(max(mus)), float(max(sigs))


def resolve_pitike(
    experimental: dict | None = None,
    path: Path | None = None,
    key: str = PITIKE_KEY,
    temperature_K: float = T_SINTER_K,
) -> tuple[dict[str, dict], tuple[float, float] | None]:
    del experimental  # XRD singles do not set the mix-enthalpy cut.
    pairs = load_pitike_pairs(path)
    if not pairs:
        return {}, None
    return pairs, pitike_kT_box(temperature_K)


def lorentz_score(x: float, scale: float) -> float:
    """1 / (1 + (x/scale)²)，scale>0。"""
    if scale <= 0:
        return 1.0 if abs(x) < 1e-18 else 0.0
    return 1.0 / (1.0 + (x / scale) ** 2)


def score_vec(vec: float) -> float:
    """平均阳离子价：3.5–4.0 为 1（缺陷萤石/MO₂），窗外 Lorentz 衰减。"""
    if VEC_LO <= vec <= VEC_HI:
        return 1.0
    dist = min(abs(vec - VEC_LO), abs(vec - VEC_HI))
    return lorentz_score(dist, VEC_SCALE)


def evaluate_combo(
    metals: tuple[str, ...],
    props: dict,
    pair_scores: dict[str, float],
    h_abs_min: float,
    h_abs_max: float,
    cn: int,
    sd_floor: float | None = None,
    experimental: dict | None = None,
    pitike_pairs: dict | None = None,
    pitike_box: tuple[float, float] | None = None,
    pitike_key: str = PITIKE_KEY,
) -> dict | None:
    """对一组等摩尔阳离子算描述符与硬门。缺 CN 半径则返回 None。"""
    n = len(metals)
    xs = np.full(n, 1.0 / n)  # 本仓库只做等摩尔；改摩尔分数要同时改 SQS 占位
    elems = [props[m] for m in metals]
    radii = [radius_of(e, cn) for e in elems]
    if any(r is None for r in radii):
        return None
    radii_a = np.array(radii, dtype=float)

    # 理想混合熵（单位 R）。等摩尔：ln n。再除以 ln n 得到 S_config∈[0,1] → 恒≈1。
    delta_s = -float(np.sum(xs * np.log(xs)))
    s_config = float(np.clip(delta_s / math.log(n), 0.0, 1.0))

    # Hume–Rothery 式半径错配（%）。8 是极严门槛的尺度，也是 S_δr 分母。
    r_bar = float(np.dot(xs, radii_a))
    delta_r = rms_rel_pct(radii_a, xs)
    sigma_r = math.sqrt(float(np.dot(xs, (radii_a - r_bar) ** 2)))
    radius_sd = cation_radius_sd_A(radii_a)
    s_delta_r = lorentz_score(delta_r, 8.0)

    masses = np.array([float(e["atomic_mass_u"]) for e in elems], dtype=float)
    m_bar = float(np.dot(xs, masses))
    delta_m = rms_rel_pct(masses, xs)

    val_pairs = [
        valence_pair_score(elems[i]["valence"], elems[j]["valence"])
        for i in range(n)
        for j in range(i + 1, n)
    ]
    s_valence = mean_pairwise(val_pairs)

    # 结构族成对分来自 JSON，不是空间群。盆地内萤石+稀土 ≈ 常数 0.82。
    struct_pairs = [
        pair_scores[
            pair_key(elems[i]["structure_family"], elems[j]["structure_family"])
        ]
        for i in range(n)
        for j in range(i + 1, n)
    ]
    s_structure = mean_pairwise(struct_pairs)

    t_vals = np.array([t_eff(e) for e in elems], dtype=float)
    t_bar = float(np.dot(xs, t_vals))
    # 1500–2800 °C 线性拉到 [0,1]；与热力学温度 T、烧结曲线无关。
    s_tm = float(np.clip((t_bar - 1500.0) / (2800.0 - 1500.0), 0.0, 1.0))

    h_o = np.array([h_per_oxygen(e) for e in elems], dtype=float)
    # 在「全元素池」的 |ΔH_f|/O 上归一，不是只在当前配方内归一。
    s_ox_i = (np.abs(h_o) - h_abs_min) / (h_abs_max - h_abs_min + 1e-12)
    n_mow = sum(1 for m in metals if m in {"Mo", "W"})
    s_oxide = float(np.dot(xs, s_ox_i) - 0.05 * n_mow)

    chi = np.array([e["pauling_chi"] for e in elems], dtype=float)
    chi_bar = float(np.dot(xs, chi))
    # 成分加权总体标准差（与 σ_r 同一口径，不是样本 s_{n-1}）。
    sigma_chi = math.sqrt(float(np.dot(xs, (chi - chi_bar) ** 2)))
    s_chi = lorentz_score(sigma_chi, CHI_SCALE)
    valences = np.array([e["valence"] for e in elems], dtype=float)
    vec = float(np.dot(xs, valences))  # 等摩尔平均价 = VEC = mean_valence
    s_vec = score_vec(vec)
    mean_radius = float(np.dot(xs, radii_a))
    n_plus3 = int(np.sum(valences < 3.5))
    x_plus4 = float(np.mean(valences >= 3.5))
    # O/M = VEC/2；相对 AO₂ 的氧缺位 δ_O = 2 − VEC/2 = (4−VEC)/2。
    # n=5 且 2 个 RE³⁺ → δ_O=0.20。不是半径 δᵣ。
    delta_O = (4.0 - vec) / 2.0
    # 萤石阴离子亚晶格空位分数 ≈ δ/2（AO_{2-δ} 中 2 个氧位）。
    anion_vac_frac = delta_O / 2.0
    n_f = sum(1 for m in metals if m in FLUORITE_FORMERS)
    fam = structure_family_mix(metals, props, pair_scores)
    n_rut = fam["n_family_rutile"]
    pass_vec = VEC_LO <= vec <= VEC_HI
    floor = resolve_radius_sd_floor(
        props, cn, sd_floor=sd_floor, experimental=experimental
    )
    pass_radius_sd = radius_sd >= floor
    pass_radius_sd_literature = radius_sd >= RADIUS_SD_LITERATURE_A
    pitike_mu = pitike_sig = float("nan")
    mu_hi = sig_hi = float("nan")
    pass_pitike = True
    pitike_complete = True
    if pitike_pairs:
        mu, sig = pitike_mu_sigma(metals, pitike_pairs, pitike_key)
        pitike_complete = mu is not None and sig is not None
        if pitike_complete:
            pitike_mu, pitike_sig = mu, sig
        if pitike_box is not None:
            mu_hi, sig_hi = float(pitike_box[0]), float(pitike_box[1])
            if not pitike_complete:
                pass_pitike = False
            elif math.isfinite(sig_hi):
                pass_pitike = pitike_mu <= mu_hi and pitike_sig <= sig_hi
            else:
                pass_pitike = pitike_mu <= mu_hi
    has_ce = "Ce" in metals
    pass_family = bool(fam["pass_family"])
    # μ_mix is recorded in pass_pitike and does not enter the gate.
    pass_gate = bool(pass_family and has_ce)
    if not pass_family:
        fail_reason = "rutile_dominant_mix"
    elif not has_ce:
        fail_reason = "no_Ce"
    else:
        fail_reason = ""

    formula = "(" + "".join(metals) + ")O2-d"
    return {
        "formula": formula,
        "metals": "-".join(metals),
        "n": n,
        "cn": cn,
        "delta_S_config_over_R": delta_s,
        "delta_r_pct": delta_r,
        "S_config": s_config,
        "S_delta_r": s_delta_r,
        "S_chi": s_chi,
        "S_VEC": s_vec,
        "S_valence": s_valence,
        "S_structure": s_structure,
        "Tm_oxide_C": t_bar,
        "S_Tm": s_tm,
        "S_oxide": s_oxide,
        "VEC": vec,
        "mean_chi": chi_bar,
        "sigma_chi": sigma_chi,
        "delta_chi": sigma_chi,
        "mean_radius_A": mean_radius,
        "sigma_r_A": sigma_r,
        "radius_SD_A": radius_sd,
        "radius_sd_floor_A": floor,
        "mean_mass_u": m_bar,
        "delta_M_pct": delta_m,
        "mean_valence": vec,
        "delta_O": delta_O,
        "anion_vac_frac": anion_vac_frac,
        "x_plus4": x_plus4,
        "n_plus3": n_plus3,
        "n_F": n_f,
        "n_rutile": n_rut,
        "n_family_fluorite": fam["n_family_fluorite"],
        "n_family_rare_earth": fam["n_family_rare_earth"],
        "n_family_rutile": n_rut,
        "family_mix": fam["family_mix"],
        "dominant_family": fam["dominant_family"],
        "min_structure_pair": fam["min_structure_pair"],
        "n_Mo_W": n_mow,
        "has_Y": int("Y" in metals),
        "has_Yb": int("Yb" in metals),
        "has_Ce": int(has_ce),
        "pitike_mu_meV": pitike_mu,
        "pitike_sigma_meV": pitike_sig,
        "pitike_mu_hi_meV": mu_hi,
        "pitike_sigma_hi_meV": sig_hi,
        "pass_entropy": delta_s >= 1.5,
        "pass_delta_r": delta_r <= 8.0,
        # 萤石经验：SD 要够大。与 pass_delta_r（Zhang：δ 要小）方向相反。
        "pass_radius_sd": pass_radius_sd,
        "pass_radius_sd_literature": pass_radius_sd_literature,
        "pass_chi": sigma_chi <= CHI_SCALE,
        "pass_vec": pass_vec,
        "pass_pitike": pass_pitike,
        "pass_family": pass_family,
        "pitike_complete": pitike_complete,
        "gate_fail_reason": fail_reason,
        "pass_gate": pass_gate,
        "pass_valence": s_valence >= 0.90,
        "pass_structure": s_structure >= 0.80,
        "pass_Tm": t_bar >= 2350.0,
        "pass_oxide": s_oxide >= 0.92,
        "unevaluable": "",
    }


def unevaluable_combo(
    metals: tuple[str, ...],
    cn: int,
    reason: str,
    props: dict | None = None,
    pair_scores: dict | None = None,
) -> dict:
    """缺 CN 半径时仍占一条五元位，硬门记未过。这是半径表缺口，不是结构族禁元素。"""
    n_f = sum(1 for m in metals if m in FLUORITE_FORMERS)
    n_mow = sum(1 for m in metals if m in {"Mo", "W"})
    if props is not None:
        fam = structure_family_mix(metals, props, pair_scores)
    else:
        n_rut = sum(1 for m in metals if m in RUTILE_FORMERS)
        fam = {
            "n_family_fluorite": n_f,
            "n_family_rare_earth": max(0, len(metals) - n_f - n_rut),
            "n_family_rutile": n_rut,
            "family_mix": "",
            "dominant_family": "",
            "min_structure_pair": float("nan"),
            "pass_family": bool((2 * n_rut) < len(metals)),
        }
    n_rut = fam["n_family_rutile"]
    has_ce = "Ce" in metals
    if not fam["pass_family"]:
        fail_reason = "rutile_dominant_mix"
    else:
        fail_reason = reason
    return {
        "formula": "(" + "".join(metals) + ")O2-d",
        "metals": "-".join(metals),
        "n": len(metals),
        "cn": cn,
        "n_F": n_f,
        "n_rutile": n_rut,
        "n_family_fluorite": fam["n_family_fluorite"],
        "n_family_rare_earth": fam["n_family_rare_earth"],
        "n_family_rutile": n_rut,
        "family_mix": fam["family_mix"],
        "dominant_family": fam["dominant_family"],
        "min_structure_pair": fam["min_structure_pair"],
        "n_Mo_W": n_mow,
        "has_Y": int("Y" in metals),
        "has_Yb": int("Yb" in metals),
        "has_Ce": int(has_ce),
        "pass_family": bool(fam["pass_family"]),
        "pitike_complete": False,
        "gate_fail_reason": fail_reason,
        "pass_gate": False,
        "pass_radius_sd": False,
        "pass_radius_sd_literature": False,
        "pass_pitike": False,
        "pass_vec": False,
        "pass_entropy": False,
        "pass_delta_r": False,
        "pass_chi": False,
        "pass_valence": False,
        "pass_structure": False,
        "pass_Tm": False,
        "pass_oxide": False,
        "unevaluable": reason,
    }


def attach_descriptors(
    df: pd.DataFrame,
    props: dict,
    pair_scores: dict[str, float],
    cn: int,
    metals_col: str = "metals",
    sd_floor: float | None = None,
    experimental: dict | None = None,
    pitike_pairs: dict | None = None,
    pitike_box: tuple[float, float] | None = None,
) -> pd.DataFrame:
    """按 metals 列重算描述符并写回。已有 rank/能量列保留；DESCRIPTOR_COLS 用新值覆盖。"""
    if df.empty or metals_col not in df.columns:
        return df
    h_abs = np.array([abs(h_per_oxygen(props[e])) for e in props], dtype=float)
    h_min, h_max = float(h_abs.min()), float(h_abs.max())
    floor = resolve_radius_sd_floor(
        props, cn, sd_floor=sd_floor, experimental=experimental
    )
    if pitike_pairs is None and experimental is not None:
        pitike_pairs, pitike_box = resolve_pitike(experimental)
    rows = []
    for raw in df[metals_col].astype(str):
        metals = tuple(x for x in raw.split("-") if x)
        rec = evaluate_combo(
            metals,
            props,
            pair_scores,
            h_min,
            h_max,
            cn,
            sd_floor=floor,
            experimental=experimental,
            pitike_pairs=pitike_pairs,
            pitike_box=pitike_box,
        )
        rows.append(rec or {})
    extra = pd.DataFrame(rows)
    out = df.copy().reset_index(drop=True)
    extra = extra.reset_index(drop=True)
    for col in extra.columns:
        if col in ("metals", "formula") and col in out.columns:
            continue
        if col not in out.columns or col in DESCRIPTOR_COLS:
            out[col] = extra[col]
    return out


def layout_rank_columns(df: pd.DataFrame, lead: tuple[str, ...] = ()) -> pd.DataFrame:
    """把 rank/配方 放最前，接着全套描述符，再跟能量或 CIF 路径。"""
    seen: list[str] = []
    for col in (*lead, *DESCRIPTOR_COLS):
        if col in df.columns and col not in seen:
            seen.append(col)
    rest = [c for c in df.columns if c not in seen]
    return df[seen + rest]


def spearman_vs(
    df: pd.DataFrame,
    target: str,
    feature_cols: tuple[str, ...] = DESCRIPTOR_COLS,
) -> pd.DataFrame:
    """Spearman：看排序目标与组分列是否同序。方差为 0（盆地内 S_valence 等）→ NaN。
    样本 <3 不算。E_mix / MatterChat 条数很少时不要当发现。
    """
    if target not in df.columns:
        return pd.DataFrame()
    y = pd.to_numeric(df[target], errors="coerce")
    rows = []
    for col in feature_cols:
        if col not in df.columns or col == target:
            continue
        x = pd.to_numeric(df[col], errors="coerce")
        pair = pd.concat([x, y], axis=1).dropna()
        if len(pair) < 3 or pair.iloc[:, 0].nunique() < 2 or pair.iloc[:, 1].nunique() < 2:
            rho = float("nan")
        else:
            rho = float(pair.iloc[:, 0].corr(pair.iloc[:, 1], method="spearman"))
        rows.append(
            {
                "target": target,
                "feature": col,
                "spearman": rho,
                "n": int(len(pair)),
            }
        )
    out = pd.DataFrame(rows)
    if not out.empty:
        out["abs_spearman"] = out["spearman"].abs()
        out = out.sort_values("abs_spearman", ascending=False).drop(columns=["abs_spearman"])
    return out


def experimental_label(metals: tuple[str, ...], experimental: dict) -> str:
    """XRD 标签。completed_not_listed ≠ 干净负例；untested 不是「差」。

    不按标签给配方打分或排序。单相名单只用来标定 SD 窗下限（见
    ``calibrated_radius_sd_floor_A``）。``multi_phase`` 是已完成但未成单相（及文献次相），不进能量盒。
    """
    key = frozenset(metals)
    single = {frozenset(x) for x in experimental.get("single_phase", [])}
    completed = {
        frozenset(x) for x in experimental.get("completed_not_listed_single_phase", [])
    }
    multi = {frozenset(x) for x in experimental.get("multi_phase", [])}
    if key in single:
        return "single_phase"
    if key in multi:
        return "multi_phase"
    if key in completed:
        return "completed_not_listed_single_phase"
    return "untested"


def rank_frame(df: pd.DataFrame) -> pd.DataFrame:
    """硬门通过者按 radius_SD_A 从小到大；未通过排在后面。"""
    if df.empty:
        return df
    work = df.copy()
    if "pass_gate" not in work.columns:
        if "pass_family" in work.columns:
            g = work["pass_family"].astype(bool)
        else:
            n_col = work["n"] if "n" in work.columns else N_CATIONS
            g = (2 * work["n_rutile"].astype(int)) < n_col
        if "has_Ce" in work.columns:
            g = g & work["has_Ce"].astype(bool)
        work["pass_gate"] = g
    if "rank" in work.columns:
        work = work.drop(columns=["rank"])
    work = work.sort_values(
        ["pass_gate", RANK_COL],
        ascending=[False, RANK_SD_ASCENDING],
        kind="mergesort",
    ).reset_index(drop=True)
    work.insert(0, "rank", np.arange(1, len(work) + 1))
    return work


def gate_reward(row: pd.Series) -> float:
    """MDP / 对照用的标量：未过门为 0；过门为 REF−SD（SD 越小奖励越高）。"""
    if "pass_gate" in row.index:
        passed = bool(row["pass_gate"])
    else:
        if "pass_family" in row.index:
            passed = bool(row["pass_family"])
        else:
            passed = (2 * int(row.get("n_rutile", 0))) < int(row.get("n", N_CATIONS))
        if "has_Ce" in row.index:
            passed = passed and bool(row["has_Ce"])
    if not passed:
        return 0.0
    sd = float(row[RANK_COL])
    if RANK_SD_ASCENDING:
        return float(REWARD_SD_REF_A - sd)
    return sd


def select_dft_batch(pool: pd.DataFrame, score_floor: float | None = None) -> pd.DataFrame:
    """建议 DFT/SQS 抽样：过门头部 25 + 特征空间最远 15 + 最靠近门槛 10。

    Top 按过门后的 radius_SD_A 名次（小的在前）。Diverse/boundary 默认只在 pass_gate 里找。
    ``score_floor`` 保留签名以免旧调用报错，已忽略。
    """
    del score_floor
    if pool.empty:
        return pool
    work = rank_frame(pool)
    work["dft_batch_role"] = pd.NA
    top_n = min(25, len(work))
    chosen_idx = list(work.index[:top_n])
    chosen = set(chosen_idx)
    work.loc[chosen_idx, "dft_batch_role"] = "top"

    if "pass_gate" in work.columns:
        eligible = set(work.index[work["pass_gate"]].tolist())
    else:
        eligible = set(work.index.tolist())
    if len(eligible) < top_n + 25:
        eligible = set(work.index.tolist())

    feat_cols = [
        "delta_r_pct",
        "radius_SD_A",
        "sigma_chi",
        "VEC",
    ]
    feat_cols = [c for c in feat_cols if c in work.columns]
    feats = work[feat_cols].to_numpy(dtype=float)
    feats = (feats - feats.mean(axis=0)) / (feats.std(axis=0) + 1e-9)

    need_div = min(15, max(0, len(eligible) - len(chosen)))
    for _ in range(need_div):
        remaining = [i for i in eligible if i not in chosen]
        if not remaining:
            break
        chosen_arr = feats[list(chosen)]
        best_i = None
        best_d = -1.0
        for i in remaining:
            dmin = float(np.linalg.norm(chosen_arr - feats[i], axis=1).min())
            if dmin > best_d:
                best_d = dmin
                best_i = i
        chosen.add(best_i)
        work.loc[best_i, "dft_batch_role"] = "diverse"

    remaining = [i for i in eligible if i not in chosen]
    if remaining:
        sd_floor = RADIUS_SD_LITERATURE_A
        if "radius_sd_floor_A" in work.columns:
            sd_floor = float(work["radius_sd_floor_A"].iloc[0])
        margins = pd.DataFrame(
            {
                "m_delta": 8.0 - work.loc[remaining, "delta_r_pct"],
                "m_chi": CHI_SCALE - work.loc[remaining, "sigma_chi"],
                "m_vec": work.loc[remaining, "S_VEC"] - 0.90,
                "m_sd": work.loc[remaining, "radius_SD_A"] - sd_floor,
            },
            index=remaining,
        )
        work.loc[remaining, "_margin"] = margins.abs().min(axis=1)
        boundary = (
            work.loc[remaining].sort_values("_margin").head(min(10, len(remaining)))
        )
        work.loc[boundary.index, "dft_batch_role"] = "boundary"
        chosen.update(boundary.index)

    batch = work.loc[sorted(chosen)].drop(columns=["_margin"], errors="ignore")
    role_order = {"top": 0, "diverse": 1, "boundary": 2}
    batch = batch.assign(_role_ord=batch["dft_batch_role"].map(role_order))
    batch = batch.sort_values(
        ["_role_ord", RANK_COL],
        ascending=[True, RANK_SD_ASCENDING],
        kind="mergesort",
    )
    return batch.drop(columns=["_role_ord"])


def screen(args: argparse.Namespace) -> None:
    """全库枚举 → 写 all / ranked / passed / dft_batch。实验命中只打印对照。"""
    if args.n != N_CATIONS:
        raise SystemExit(f"--n must be {N_CATIONS} (only pentanary recipes are enumerated).")
    data = load_data(args.data)
    props: dict = data["elements"]
    pair_scores: dict[str, float] = data["structure_pair_scores"]
    experimental: dict = data.get("experimental", {})

    if args.elements:
        pool = [e.strip() for e in args.elements.split(",") if e.strip()]
    else:
        exclude = tuple(data.get("_screen_exclude") or SCREEN_EXCLUDE_DEFAULT)
        pool = [e for e in props.keys() if e not in exclude]
        if exclude:
            print(f"Enumeration pool excludes {list(exclude)} (JSON _screen_exclude).")
    missing = [e for e in pool if e not in props]
    if missing:
        raise SystemExit(f"Unknown elements: {missing}")

    skipped = [e for e in pool if radius_of(props[e], args.cn) is None]
    n_with_radius = len(pool) - len(skipped)
    if skipped:
        print(
            f"{skipped} have no Shannon radius for CN={args.cn}; "
            f"those recipes stay in C({len(pool)},{args.n}) as pass_gate=False "
            "(missing Shannon CN radius). "
            "Use --cn 6 only if you need Mo/W radii (not the fluorite gate)."
        )
    if n_with_radius < args.n and len(pool) < args.n:
        raise SystemExit(f"Need at least {args.n} elements in the pool.")

    h_abs = np.array([abs(h_per_oxygen(props[e])) for e in props], dtype=float)
    h_abs_min, h_abs_max = float(h_abs.min()), float(h_abs.max())
    sd_floor = calibrated_radius_sd_floor_A(props, experimental, args.cn)
    t_sinter = float(getattr(args, "t_sinter", T_SINTER_K))
    pitike_pairs, pitike_box = resolve_pitike(
        experimental, getattr(args, "pitike", None), temperature_K=t_sinter
    )
    if pitike_pairs and pitike_box is not None:
        sig = pitike_box[1]
        sig_txt = "no sigma cut" if not math.isfinite(sig) else f"sigma<={sig:.1f} meV/cat"
        print(
            f"Pitike mix gate: mu_mix<={pitike_box[0]:.1f} meV/cat ({sig_txt}; "
            f"kT at {t_sinter:.0f} K; {len(pitike_pairs)} pairs; XRD singles not used)"
        )
    elif pitike_pairs:
        print("Pitike pair table present but mix cut not set; not used in gate.")
    print(
        f"radius_SD_A ranks passers ascending; no SD floor in pass_gate "
        f"(single_phase min {sd_floor:.6f} A at CN={args.cn} is diagnostic only)"
    )

    rows = []
    pool_order = sorted(pool, key=lambda x: list(props).index(x))
    for combo in combinations(pool_order, args.n):
        rec = evaluate_combo(
            combo,
            props,
            pair_scores,
            h_abs_min,
            h_abs_max,
            args.cn,
            sd_floor=sd_floor,
            experimental=experimental,
            pitike_pairs=pitike_pairs,
            pitike_box=pitike_box,
            pitike_key=PITIKE_KEY,
        )
        if rec is None:
            rec = unevaluable_combo(
                combo,
                args.cn,
                f"missing_cn{args.cn}_radius",
                props=props,
                pair_scores=pair_scores,
            )
        rec["exp_label"] = experimental_label(combo, experimental)
        rec["pass_all"] = bool(
            rec.get("pass_delta_r")
            and rec.get("pass_chi")
            and rec.get("pass_vec")
        )
        rows.append(rec)

    df = rank_frame(pd.DataFrame(rows))
    must = [e.strip() for e in args.must_contain.split(",") if e.strip()]
    if must:
        mask = df["metals"].apply(lambda s: all(e in s.split("-") for e in must))
        df = rank_frame(df[mask].copy())
        print(f"Restricted to formulas containing {must}: {len(df)} left")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_path = out / f"all_n{args.n}_cn{args.cn}.csv"
    df.to_csv(all_path, index=False)

    select_by = args.select_by
    if select_by == "score":
        select_by = "gate"
    if select_by == "gate":
        pool_df = df[df["pass_gate"]].copy()
        print(
            f"Selection: family mix not rutile-dominant + Ce + mu_mix<=kT, "
            f"rank by {RANK_COL} ({len(pool_df)} / {len(df)} formulas)"
        )
    else:
        pool_df = df[df["pass_all"]].copy()
        print(f"Selection: 8% ultra-strict pass_all, {len(pool_df)} formulas")
    pool_df = rank_frame(pool_df)
    if "rank" in pool_df.columns:
        pool_df["queue_rank"] = pool_df["rank"]

    ranked_path = out / f"ranked_n{args.n}_cn{args.cn}.csv"
    pool_df.to_csv(ranked_path, index=False)

    passed = df[df["pass_gate"]].copy()
    if "rank" in passed.columns:
        passed["queue_rank"] = passed["rank"]
    passed_path = out / f"passed_n{args.n}_cn{args.cn}.csv"
    passed.to_csv(passed_path, index=False)

    batch = select_dft_batch(pool_df)
    batch_path = out / f"dft_batch1_n{args.n}_cn{args.cn}.csv"
    batch.to_csv(batch_path, index=False)

    exp = df[df["exp_label"] != "untested"]
    print(f"Element pool ({len(pool)}): {', '.join(pool)}")
    print(f"Enumerated C({len(pool)},{args.n}) = {len(df)}")
    n_uneval = int((df["unevaluable"].astype(str).str.len() > 0).sum()) if "unevaluable" in df.columns else 0
    if n_uneval:
        print(f"Unevaluable at CN={args.cn} (kept as fail): {n_uneval}")
    print(f"Passed gate: {len(passed)}")
    if "gate_fail_reason" in df.columns:
        reasons = df["gate_fail_reason"].fillna("").replace("", "(pass)")
        print("  gate_fail_reason:")
        print("    " + reasons.value_counts().to_string().replace("\n", "\n    "))
    if "pass_family" in df.columns:
        evaluable = df["unevaluable"].astype(str).str.len() == 0
        fam_ok = df["pass_family"].astype(bool)
        ce_ok = df["has_Ce"].astype(bool) if "has_Ce" in df.columns else True
        print(
            f"  funnel remaining: all {len(df)} → pass_family {int(fam_ok.sum())} → "
            f"CN-evaluable {int((fam_ok & evaluable).sum())} → "
            f"has_Ce {int((fam_ok & evaluable & ce_ok).sum())} → "
            f"pass_gate {len(passed)}"
        )
    print(
        "  VEC window (diagnostic, not in gate): "
        f"{(~df['pass_vec']).sum()} | "
        f"fail rutile-dominant mix: {(~df['pass_family']).sum()} | "
        f"(n_rutile>0 diagnostic: {(df['n_rutile'] > 0).sum()}) | "
        f"fail radius_SD>={sd_floor:.4f}: {(~df['pass_radius_sd']).sum()} | "
        f"fail literature SD>={RADIUS_SD_LITERATURE_A}: "
        f"{(~df['pass_radius_sd_literature']).sum()}"
        + (
            f" | fail Pitike: {(~df['pass_pitike']).sum()}"
            if "pass_pitike" in df.columns
            else ""
        )
    )
    if not exp.empty:
        print("Experimental labels from AI组分筛选.docx:")
        print(exp.groupby("exp_label")["pass_all"].agg(["count", "sum"]).to_string())
        hit = exp[exp["exp_label"] == "single_phase"]
        if not hit.empty:
            print("Single-phase formulas vs gate:")
            cols = [
                "formula",
                "delta_r_pct",
                "radius_SD_A",
                "sigma_chi",
                "VEC",
                "pass_gate",
                "pass_radius_sd",
                "pass_radius_sd_literature",
                "pass_pitike",
                "pitike_mu_meV",
                "pitike_sigma_meV",
                "pass_all",
            ]
            print(hit[cols].to_string(index=False))
    print(f"Wrote {all_path}")
    print(f"Wrote {ranked_path}")
    print(f"Wrote {passed_path}")
    print(f"Wrote {batch_path} ({len(batch)} DFT batch-1 candidates)")
    if not batch.empty:
        n_over8 = int((batch["delta_r_pct"] > 8.0).sum())
        print(
            f"  of which delta_r>8%: {n_over8}; "
            f"delta_r range {batch['delta_r_pct'].min():.2f}-{batch['delta_r_pct'].max():.2f}%; "
            f"SD {batch['radius_SD_A'].min():.3f}-{batch['radius_SD_A'].max():.3f} A"
        )
    show = pool_df if select_by == "gate" else passed
    if not show.empty:
        print(f"Top 15 by {RANK_COL} (gate first):")
        print(
            show[
                [
                    c
                    for c in [
                        "rank",
                        "formula",
                        "delta_r_pct",
                        "radius_SD_A",
                        "VEC",
                        "pass_gate",
                        "exp_label",
                    ]
                    if c in show.columns
                ]
            ]
            .head(15)
            .to_string(index=False)
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--n", type=int, default=N_CATIONS, help="Metal-cation count (fixed at 5).")
    p.add_argument(
        "--cn",
        type=int,
        default=6,
        choices=(6, 8),
        help="Shannon coordination number. CN=6 covers all 16 elements; "
        "CN=8 drops Mo/W (no tabulated CN=8 radius).",
    )
    p.add_argument(
        "--elements",
        type=str,
        default="",
        help="Optional comma-separated subset, e.g. Zr,Hf,Ce,Y,Sm,Gd,Dy,Er,Yb,Lu,Tm,Ho",
    )
    p.add_argument(
        "--must-contain",
        type=str,
        default="",
        help="Comma-separated metals that every formula must include, e.g. Zr,Hf,Ce",
    )
    p.add_argument(
        "--pitike",
        type=Path,
        default=DEFAULT_PITIKE,
        help="pair_dH.json from he_ceramic_pitike.py. Missing file skips the Pitike gate.",
    )
    p.add_argument(
        "--t-sinter",
        type=float,
        default=T_SINTER_K,
        help="Recorded with mu_mix. Does not screen (default 1000 C = 1273.15 K).",
    )
    p.add_argument(
        "--select-by",
        choices=("gate", "strict", "score"),
        default="gate",
        help="gate: recipe family mix not rutile-dominant and Ce; mu_mix is not a screen; "
        "rank by radius_SD_A ascending after the gate (default). "
        "strict: old δr<=8%% / σ_χ diagnostic set. "
        "score: deprecated alias of gate.",
    )
    return p.parse_args()


if __name__ == "__main__":
    screen(parse_args())
