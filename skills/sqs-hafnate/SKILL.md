---
name: sqs-hafnate
description: 用 A2B2O7 铪酸盐管线（SQS + MACE 弛豫）对给定组成做筛选，并报告结果。当有人问“筛一下铪酸盐 / 算 A2B2O7 的 δE / 跑一下 Hf 基萤石-烧绿石比较”时使用。
---

# 铪酸盐筛选（sqs-hafnate）

## 何时使用

- 有人要求筛选铪酸盐组成、比较烧绿石与萤石相、或重跑某批组成的 δE。
- 不用于萤石 HEO 的 11 元等摩尔筛选（那是 `he_ceramic` 管线，另一套命令）。

## 先做什么

1. 确认 GPU 空闲：`nvidia-smi --query-gpu=memory.free --format=csv,noheader`。
   空闲 < 6 GB 时**不要启动**，直接回复“显卡被占用，预计要等多久”，并问对方是否排队。
2. 用 `tools/sqs-hafnate/cli.py status` 看有没有正在跑的 run；有就排队，不要并发。

## 命令

```bash
# 起一轮（默认 20 条梯子队列，约 10–15 分钟）
python3 tools/sqs-hafnate/cli.py run --limit 20 --device cuda

# 只看状态（JSON 给机器读，不带 --json 给人读）
python3 tools/sqs-hafnate/cli.py status --json

# 判卡死（systemd timer 每 5 分钟跑一次）
python3 tools/sqs-hafnate/cli.py check --stall-min 3
```

## 参数边界（不要替人改）

以下全部来自 `configs/hafnate.json`，agent **只读不改**：

| 参数 | 值 | 含义 |
|---|---|---|
| `chunk` | 10 | 每 10 条一个进程，约 5 min，控制显存碎片 |
| `seed` | 0 | SQS 抽样种子 |
| `sqs_trials` | 400 | 每胞 SQS 尝试次数 |
| `fmax` / `max_steps` | 0.05 / 80 | 弛豫收敛判据 |
| `min_free_gb` | 6 | 起跑前最低空闲显存 |
| `stall_min` | 3 | 心跳超过 3 分钟即判卡死 |

元素池、`N_LADDER`、相判定规则属于科学判断，写死在管线脚本里；要改必须先改配置并让人确认。

## 报告规则（重要）

**只在三种情况发消息给人：**

1. `finished`：给一条结果摘要——过门条数、δE 分布（中位/最小/最大）、耗时、产物路径；
2. `failed`：给失败阶段、退出码、日志末尾 20 行；
3. `stalled`：给“已 N 分钟无心跳，最后完成 X/40 胞”，并问是否要 kill（不自动 kill）。

其余进度写进工单，不刷群。有人主动问“跑到哪了”再答，用：

> 已跑 {done}/{total} 胞，用时 {elapsed}，预计还要 {eta} 分钟。

## ETA 口径

`eta = 剩余条数 × per_item_min`，`per_item_min` 由 `cli.py` 用实测中位数滚动更新，初值 0.5。
不要用固定的 3 分钟——那条数不是默认弛豫设置下的实测值。

## 不做什么

- 不 kill 其他 GPU 进程（ComfyUI 等）；被占就等。
- 不覆盖已有 `runs/<id>/`；重跑必须新 run-id。
- 不改 `outputs/` 下的历史结果；新结果只写 `runs/`。
- 不在 `data/` 上写任何东西。
