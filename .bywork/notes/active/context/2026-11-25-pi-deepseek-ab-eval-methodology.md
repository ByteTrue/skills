---
title: pi + DeepSeek A/B 测评方法论
status: active
kind: context
summary: 用非交互 pi CLI 隔离宿主扩展并以 DeepSeek high 思考档对比有/无 bywork 技能真实表现
tags: [eval, pi, deepseek]
created: 2026-11-25
updated: 2026-11-25
---

## Premise
- 主力轻量验证基线采用 `pi` 非交互 CLI + `bytetrueapi/deepseek/deepseek-flash --thinking high`（比旗舰模型更易暴露提示词与 CLI friction）。
- 每条测试在独立临时仓与独立 `BYWORK_GLOBAL_DIR` 中运行，启用 `--no-extensions --no-mcp --no-prompt-templates --no-themes --no-context-files --no-skills --no-session`（仅 `with_skill` 组附加 `--skill skills/bywork`）。

## Impact
- 可复现脚本见 [run_pi_bench.py](../../../../evals/run_pi_bench.py)（支持 `--only P04,P10` 定向复测与 `--timeout 300 --retries 1`）。
- 核心指标：A/B 功能通过率、非缓存 token（`nonCachedTokens`）、CLI 错误次数、`bywork.py` 源码读取次数（目标为 `0`）及 Layer 2/Layer 3 按需命中率。

## Source & Validity
源自 v4.0–v4.1 `pi + DeepSeek` 实测沉淀；更换基准模型、升级 `pi` CLI 参数或扩充场景集时同步更新。
