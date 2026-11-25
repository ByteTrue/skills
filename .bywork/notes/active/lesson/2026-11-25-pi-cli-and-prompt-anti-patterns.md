---
title: pi CLI 非交互与提示词防踩坑护栏
status: active
kind: lesson
summary: pi -p 需传 stdin=DEVNULL 防挂死；提示词移除诱因并用温和 NOTE 替代恐吓 WARNING
tags: [pi, prompt, guardrail]
created: 2026-11-25
updated: 2026-11-25
---

## Pitfall
- 子进程调用 `pi -p` 时若未传入 `stdin=subprocess.DEVNULL`，Node.js 会无限等待 stdin EOF 导致网关零请求超时。
- `tool_execution_end.result.structuredContent` 随工具类型变化（`bash` 为 `dict`，`read` 为 `""`，`edit`/`write` 为 `None`），直接 `.get()` 会抛 `AttributeError`。
- DeepSeek 实测中，`SKILL.md` 暴露 `status --all` 会诱使模型绕过多单认领；Relay Card 出现 `[WARNING] ... exceeded ceiling` 会触发模型读 `bywork.py` 源码。
- 多个并发压测沙盒共用可遍历临时父目录时，迷路 Baseline 组会扫描兄弟目录并偷看 `with_skill` 产物；此外管道符 `|` 若未切分，会将 `bywork.py status | head` 误判为读源码。
- Python 3.12 下无 `__init__.py` 的 `tests/` 运行 `unittest discover` 未发现用例会返回退出码 `5`（而非 `0`），直接导致 `pytest` 回退逻辑被跳过。

## Root cause
- `pi` 在 stdin 未关闭前不启动推理请求；模型遇到“全量快捷参数”或告警字眼会走捷径或排查工具源码，而写“不要用某参数”的负面约束会产生粉色大象效应；并发沙盒与测试探测若按惯性假设（共享 Temp 目录、Python 3.11 退出码 `0`）会引入隐蔽偏差。

## Guardrail
- 自动化压测脚本（如 [run_pi_bench.py](../../../../evals/run_pi_bench.py)）固定传递 `stdin=subprocess.DEVNULL`、显式 `--thinking high`，对 JSON 事件字段做类型守卫，且每个并发作业使用独立 `tempfile.mkdtemp(prefix="bwjob-")` 并在 `finally` 清理。
- bash 源码探测同时按 `|` 分段；Python 3.12 `unittest discover` 检查 `returncode in (0, 5)` 并支持 `.venv` 与 `uv run --with pytest` 回退。
- 提示词贯彻零粉色大象原则：用正向路由并直接移除多余诱因，裁剪提示采用中性 `[NOTE]` 文案；`grade_p08` 类文本断言只校验命令代码块/调用行而不误杀澄清警告。
