# 方案 D  文献检索 · 候选评价 · 重排

方案 D 是与方案 C 并列的下游管线，**不改写** `pass_gate`、`rho_C`、`Gamma_M`。物理召回仍是方案 C：含 Ce 的 210 条里切 `rho_C<=1` 得 129 条。本方案只对这 129 条做文献侧处理。

运行（需 gensim，可用 matterchat_5080）：

```text
F:\Users\lzu\anaconda3\envs\matterchat_5080\python.exe scripts/he_ceramic_scheme_d.py
F:\Users\lzu\anaconda3\envs\matterchat_5080\python.exe scripts/he_ceramic_scheme_d.py --skip-openalex
```

输出目录：`outputs/he_ceramic_screen/scheme_d/`。不覆盖 `ranked_pass_C.csv` 与 `ranked_kappa_pass_C.csv`。

## L1 文献检索

检索对象是论文/证据，不是新配方。

- 种子：Gild HEFO7B / Wright 等摩尔萤石 `Zr-Hf-Ce-Y-Gd`（同时是 `rho_C=1` 锚点，方案 D **留出**，不参与阈值选择）。
- 可选 OpenAlex：high-entropy fluorite + thermal conductivity / thermal barrier。
- 本工作 XRD 单相名单只作标签，**不算** L1 文献命中，避免循环。

## L2 候选评价

每个过关配方三条互不改写：

- 物理：只读 `rho_C`、`Gamma_M`、`n_F`。
- 知情：热障规则 + 与 L1 证据的阳离子重叠。重叠 >=4 为 support；`thermoelectric` 余弦高于 `thermal_barrier` 0.02 为 conflict（领域污染）；否则 ignorance。
- 盲评价：去掉热障规则，只用 `thermal_conductivity` 余弦。

五元化学式不进词表。配方向量是端元氧化物（ZrO2、Y2O3 等）的等摩尔平均。

## L3 重排

`rank_lit`（`thermal_barrier` 余弦降序）与 `rank_kappa`（`Gamma_M` 降序）分列。**禁止 Score0。**

验收写在 `rerank_compare.json`：两表 top-10 Jaccard；对照查询 `thermal_conductivity` 的 Jaccard 预期不高于主查询；YGd 的 `rank_lit` 只报告、不调参。

## 作图

```text
F:\Users\lzu\anaconda3\envs\matterchat_5080\python.exe scripts/he_ceramic_scheme_d_figures.py
```

图在 `outputs/he_ceramic_screen/scheme_d/fig_d_rerank.png` 与 `fig_d_lit_top10.png`，副本在 `docs/paper/figures/scheme_d/`。
