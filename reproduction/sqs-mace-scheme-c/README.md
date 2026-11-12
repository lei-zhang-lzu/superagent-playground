# SQS-MACE 方案 C

萤石高熵氧化物等摩尔五元的合成可行性筛选。问的是这条配方更不更像能做成缺陷萤石 HEO，不和同组成的 C 型、烧绿石样或萤石固溶 + RE₂O₃ 比竞相。

来源是本机 `SQS_MACE` 里已经跑完的方案 C，不是整份项目。论文 PDF、方案 D、铪酸盐管线和 MACE 权重没有放进来。

## 筛选

含 Ce 的硬门给出 210 条。能量轴是补偿 δ 萤石 SQS 相对二元基态的 ΔH_HEO，无序轴是同一套胞的 σ_Ei。

```text
ρ_C = 1/√2 * sqrt( (σ_Ei / w_σ)^2 + (ΔH_HEO / w_H)^2 )
```

w_H 是 1000 °C 下的 2 k_B T。w_σ 由文献可合成锚点 Zr-Hf-Ce-Y-Gd 反解，使该点 ρ_C = 1。过关是 `pass_C = pass_gate 且 ρ_C ≤ 1`，当前 129 条。过关名单按 ρ_C 升序。不改写 `pass_gate`。

```bash
python scripts/he_ceramic_dicks_c_synth.py
```

结果在 `outputs/he_ceramic_screen/dicks_c_synth/`。σ_Ei、满氧 E_mix 和二元基态是已经算好的输入表，本目录不再调用 MACE。

## 扩散臂

`scripts/he_ceramic_scheme_c_diffusion.py` 只换阳离子占位。w_H 与 w_σ 沿用方案 C 的尺子，不改写 `pass_C`、`rho_C`、Γ_M。已训练权重是 `outputs/he_ceramic_screen/scheme_c_diffusion/model.pt`。重训需要 torch 和 transformers。
