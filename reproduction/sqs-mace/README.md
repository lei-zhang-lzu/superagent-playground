# SQS_MACE

萤石高熵氧化物 **(ZrHfCe+RE)O₂** 成分筛选与结构检查。从 Chemeleon2 的轨道 B 迁出，与 Chemeleon2 论文轨道（MP-20 VAE/LDM）分开。

**没有 Score₀。** 筛选是硬门 + 单一排序量，在**满氧萤石 AO₂** 上进行，不读氧空位。搜索空间是 11 元等摩尔五元 **C(11,5)=462**（JSON `_screen_exclude`：Nb、Mo、W、Lu、Tm 不进枚举池）。11 元都有 Shannon CN=8 半径。池内收窄是**必须含 Ce**，得到 210 条；结构族在这 11 元里不淘汰组合。Lu、Tm 有 CN=8 半径，按池定义移出，仍留在性质表。μ_mix 与满氧 E_mix 只记录，不设经验阈值。Mo、W 没有 CN=8 半径，不编造、不枚举。XRD 单相事后核对硬门，不定 SD 下沿。

## 日常流程（推荐）

```
搜索空间（不是门）              硬门 + 排序                 能量                              末位评价
11 元五元 C(11,5)=462    →    必须含 Ce → 210；结构族不削减 →    满氧 E_mix 与               →    Γ_M 合并排序
he_ceramic_screen.py           含 Ce → 210；μ_mix / E_mix 不设阈值    有序/分相 ΔE ≤ kT（1000 °C）
--n 5 --cn 8                   按 radius_SD_A 升序取队首         ao2_emix / ao2_order_unmix
JSON 单相事后核对；无 Nb/Mo/W/Lu/Tm   满氧 AO₂；n_F=1,2,3 都含 Ce
```

原理与流程示意图：`docs/萤石管线_原理与流程.png`（`scripts/make_he_ceramic_paper_figures.py` 生成）。方法章 Word：`docs/萤石HEO分层筛选_方法.docx`（`scripts/make_he_ceramic_paper_docx.py` 生成）。

硬门后按 `radius_SD_A` 升序取 GPU 队首。二元混合焓是 Pitike `dH_mix`（硬门）；五元能量是满氧萤石 SQS 相对同格子端元 Φ_i^F 的 `E_mix`，过关后再按 Γ_M 合并排序。氧空位、电荷补偿 δ、竞相 / 烧绿石样 / δ 样不进筛选。**只做五元**。硬门锁 Ce，故 n_F=1,2,3 都含 Ce，n_F=0 不过门。`he_ceramic_basin.py` 仍可只切 ZrHfCe+RE 的 45 条对照。

```powershell
python scripts/he_ceramic_screen.py --n 5 --cn 8 --out outputs/he_ceramic_screen/full_c11_n5
python scripts/he_ceramic_basin.py
python scripts/he_ceramic_pitike.py --cifs-only
python scripts/he_ceramic_pitike.py
python scripts/he_ceramic_ao2_emix.py
python scripts/he_ceramic_order_unmix.py --queue outputs/he_ceramic_screen/fluorite_ao2_order_unmix/queue.csv --skip-delta-like --out outputs/he_ceramic_screen/fluorite_delta_pyro_ctype
python scripts/he_ceramic_kappa.py --from-gate
python scripts/make_he_ceramic_paper_figures.py
python scripts/make_he_ceramic_defense_pptx.py
python scripts/make_he_ceramic_paper_docx.py
python scripts/make_he_ceramic_group_pptx.py
```

C 型纯稀土盘（可选）：`python scripts/he_ceramic_ctype_sqs.py --cifs-only`

## 筛选规则

| 步 | 是什么 | 不是什么 |
|---|---|---|
| 搜索空间 | 11 元等摩尔五元 C(11,5)=462（`he_ceramic_screen.py --n 5 --cn 8`）。池中无 Nb、Mo、W、Lu、Tm。ZrHfCe+RE 的 28 条是其中 n_F=3 的切片 | XRD 单相只标定窗，不再把搜索空间锁成这 28 条 |
| 硬门 `pass_gate` | 必须含 Ce。结构族条件在这 11 元里 n_R=0，不淘汰组合。μ_mix 不进门。当前过门 **210** | Nb、Mo、W、Lu、Tm 不进枚举池；`S_structure≥0.80` 只诊断；VEC / 半径 SD 下沿不定门；XRD 单相事后核对；n_F=0 不过门 |
| 排序 `radius_SD_A` | Shannon CN=8 阳离子半径样本标准差；**过门后小的在前**（立方萤石窗口） | 不是 Spiridigliozzi 大的在前 |
| XRD 标签 | 只贴 `exp_label`；事后核对硬门 | 不按标签给配方打分 |
| Pitike 成对焓 | 满氧萤石 AO₂ 上二元 `dH_mix`；覆盖当前 11 元；μ_mix 只记录 | 含转焓的 `dH_pair` 只诊断；不设 μ 阈值 |
| 五元 E_mix | 满氧萤石 SQS 相对 Pitike Φ_i^F；队首 GPU；≤ k_B T 过关 | 同格子端元混合，不是有序/分相 |
| 有序 / 分相 | 电荷补偿 δ 上 SQS vs 烧绿石样，以及骨架萤石 AO₂ + C 型 RE₂O₃；ΔE ≤ kT | 空位只作该层对照，不写回 `pass_gate` |
| Γ_M | 能量过关组成按质量反差合并降序；$n_F$ 只标签 | 不写回 `pass_gate` |
| 诊断列 | `VEC`、`delta_r_pct`、`S_χ`、描述符里的 `δ_O`、Lorentz 分等仍写出 | 不进硬门；不再合成 Score₀；竞相网格不读描述符 `δ_O` |

当前盆地前列是中小半径稀土（过门后 SD 最小的过门配方，如 YYb / HoTm），不是大方 RE 的 LaSm。

## 读代码

1. `scripts/he_ceramic_screen.py` — 描述符、硬门、`rank_frame`
2. `scripts/he_ceramic_basin.py` — 45 条盆地 + `sqs_queue.csv`
3. `scripts/he_ceramic_fluorite_sqs.py` — 萤石 SQS 与 E_mix（价态锁 δ 的旧通道）
3b. `scripts/he_ceramic_ctype_sqs.py` — C 型 RE₂O₃ SQS（纯稀土）
3c. `scripts/he_ceramic_compete_sqs.py` / `he_ceramic_order_unmix.py` / `he_ceramic_energy_gate.py` — 空位 δ 档案脚本，不进当前硬门
3d. `scripts/he_ceramic_ao2_emix.py` — 满氧五元 SQS `E_mix`（相对 Pitike Φ^F）
3e. `scripts/he_ceramic_order_unmix.py --skip-delta-like` — 补偿 δ 上烧绿石样有序与 C 型分相
3e2. `scripts/he_ceramic_ao2_order_unmix.py` — 满氧阳离子有序档案（已换对照）
3f. `scripts/he_ceramic_pitike.py` — 满氧萤石二元混合+转焓（默认池 13 元，无 Nb），写出 `pair_dH.json`；MACE 用 `matterchat_5080`
3g. `scripts/he_ceramic_omat_shortlist.py` — MACE-OMAT-0 短名单对照 E_mix，不覆盖生产表
4. `scripts/he_ceramic_mp_endmembers.py` — 二元氧化物端元 CIF（ε_M）

对照（不是日常推荐）：`he_ceramic_backbone_rl.py`（成分 DP，默认奖励仍不含 n_F）、`he_ceramic_backbone_proof.py`、`he_ceramic_lock_ladder.py`、`he_ceramic_emix_surrogate.py`、`he_ceramic_wae_dp.py`。`he_ceramic_greedy_retune.py` 已停用。

## 另一条管线（铪酸盐 A₂B₂O₇，与上面分开）

Fan 等 JMST 2023 高熵稀土铪酸盐：同一 O/M=1.75 上 Fd-3m 焦绿石 vs 无序萤石 SQS。**不是**萤石 HEO 的 Ce 锁、pass_gate、μ_mix 或补偿 δ 竞相，也不用 1773 K 当过关尺子。

```powershell
python scripts/a2b2o7_hafnate_run.py
```

分步：`a2b2o7_hafnate_screen.py` 写 252 条描述符和 δ_r 梯子；`a2b2o7_hafnate.py --queue outputs/a2b2o7_hafnate/queue_ladder.csv` 算焦绿石 vs 萤石。

结果在 `outputs/a2b2o7_hafnate/`，不写入 `outputs/he_ceramic_screen/`。

## 目录

```
scripts/          筛选、盆地、MDP、SQS、端元、代理、MatterChat；a2b2o7_hafnate.py 为另一条管线
data/he_ceramic/  元素描述符、22 条 XRD、MP 端元 CIF
outputs/he_ceramic_screen/  萤石 HEO 已跑结果（盆地排名、E_mix、对照）
outputs/a2b2o7_hafnate/     铪酸盐焦绿石 / 萤石 ΔE
docs/             组会 / 答辩 PPT 与论文方法章（scripts/make_he_ceramic_*_pptx.py、make_he_ceramic_paper_figures.py）
```

## 口径

- 盆地默认 **CN=8**；全库 screen / MDP 脚本默认仍可能是 **CN=6**。跨表不要比半径绝对值。
- `E_mix = E(SQS) − Σ n_M ε_M`，不是 G(T)。萤石与 C 型分开算；含 Yb 的 MACE 能量不可排序。
- 筛选不读氧空位。Pitike 与硬门都在满氧 AO₂ 上。成分名次仍是 `radius_SD_A`。
- 第三步 Pitike：已有二元表覆盖当前 11 元。μ_O 默认 ½E(O₂)。同格子 `dH_mix` 的 μ_mix 只记录，不设经验阈值；含转焓的 `dH_pair` 只诊断。MACE 在本机用 `matterchat_5080`。不要停 ComfyUI。不要为了移出 Lu、Tm 重跑 Pitike。
- 只枚举五元（`N_CATIONS=5`）。全库 C(11,5)=462。Nb、Mo、W、Lu、Tm 由 JSON `_screen_exclude` 移出枚举池。Mo、W 无 CN=8 半径，不编造。Lu、Tm 有 CN=8 半径，按池定义移出。
- 含 Ce 的 **210** 条（n_F=1/2/3 = 70/112/28）。13 元、含 Ce 的 495 条留在 `ranked_kappa_n5_c13.csv`。旧的 15 元枚举留在 `outputs/he_ceramic_screen/full_c15_n5/`，不要往该目录重跑。方法章把结构族从有效硬门中撤下；μ_mix 与满氧 E_mix 是满氧模型的能量描述符，不设经验阈值。电荷补偿 δ 上的 ΔE_max（210 条）：≤0 为 20，≤67 meV 为 57，≤110 meV 为 78，≤153 meV 为 102，≤177 meV 为 122。Γ_M 只排热输运潜力，队首 ZrHfCeYYb（0.082）。含 Nb 的旧表留在 `ranked_kappa_n5_c16_with_nb.csv`。
- MACE 权重默认 `%USERPROFILE%\.cache\mace\macempa0mediummodel`（**MACE-MPA-0 medium**）。第二势短名单 `he_ceramic_omat_shortlist.py` 用 **MACE-OMAT-0**，不覆盖生产表。不要停 ComfyUI。MatterChat 默认 `http://127.0.0.1:8000`。
