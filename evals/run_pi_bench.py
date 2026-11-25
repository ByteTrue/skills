#!/usr/bin/env python3
"""Reproducible real-world A/B benchmark harness for `bywork` using `pi` CLI."""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
from dataclasses import dataclass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "bywork"
BYWORK_CLI = SKILL_DIR / "scripts" / "bywork.py"
DEFAULT_PI_LAUNCHER = Path.home() / ".pi" / "agent" / "bin" / "pi-launcher.js"

TRANSIENT_ERR_MARKERS = (
    "502",
    "503",
    "504",
    "bad gateway",
    "econnreset",
    "socket hang up",
    "etimedout",
)
CLI_INVOKE_RE = re.compile(
    r"(?:^|\s|[/\\])(?:python3?(?:\.exe)?|py(?:\.exe)?|uv\s+run\s+(?:[^\s]+\s+)*?python3?(?:\.exe)?)\b[^\n|;&]*bywork\.py",
    re.IGNORECASE,
)
FENCE_WITH_LANG_RE = re.compile(r"```([^\n]*)\n(.*?)```", re.DOTALL)
NEGATION_MARKERS = (
    "不存在",
    "无效",
    "不支持",
    "不要",
    "不可用",
    "没有",
    "unrecognized arguments",
    "退出 2",
    "报错",
    "旧命令",
    "弃用",
    "已移除",
    "不能",
    "无法",
    "removed",
    "not exist",
    "deprecated",
)


@dataclass(frozen=True)
class BenchConfig:
    provider: str
    model: str
    thinking: str
    pi_launcher: Path
    timeout_seconds: int
    p10_timeout_seconds: int
    retries: int
    workers: int
    out_dir: Path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def snapshot_tree(root: Path) -> Dict[str, str]:
    """Map relative POSIX paths -> SHA-256 hex digest, ignoring __pycache__ / .pyc."""
    out: Dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in p.parts or ".venv" in p.parts or rel.endswith(".pyc"):
            continue
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def diff_snapshots(before: Dict[str, str], after: Dict[str, str]) -> Dict[str, List[str]]:
    added = sorted(k for k in after if k not in before)
    deleted = sorted(k for k in before if k not in after)
    modified = sorted(k for k in before if k in after and before[k] != after[k])
    return {"added": added, "modified": modified, "deleted": deleted}


def run_cli_in(workdir: Path, global_dir: Path, args: List[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONUTF8": "1", "BYWORK_GLOBAL_DIR": str(global_dir)}
    proc = subprocess.run(
        [sys.executable, str(BYWORK_CLI), *args],
        cwd=str(workdir),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"bywork CLI setup failed ({args}):\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
    return proc


def run_python_in(workdir: Path, args: List[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(workdir),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _normalize_skill_rel(raw_path: str) -> Optional[str]:
    norm = raw_path.strip().strip("\"'`").replace("\\", "/")
    needle = "skills/bywork/"
    idx = norm.lower().find(needle)
    if idx == -1:
        return None
    return norm[idx + len(needle) :].lstrip("/")


def _detect_bash_skill_reads(cmd_text: str) -> Tuple[List[str], bool]:
    """Detect whether a bash command intentionally reads skills/bywork files or inspects bywork.py source."""
    found_paths: List[str] = []
    source_read = False
    for m in re.finditer(r"[A-Za-z0-9_.:/\\-]*skills[/\\]+bywork[/\\]+([^\s\"'`|;&><]+)", cmd_text, re.IGNORECASE):
        rel = m.group(1).replace("\\", "/").lstrip("/")
        if rel not in found_paths:
            found_paths.append(rel)

    segments = re.split(r"(?:\|\||&&|\||;|\r?\n)+", cmd_text)
    read_verb_re = re.compile(
        r"(?:^|\s)(?:cat|head|tail|less|more|nl|sed|grep|rg|findstr|select-string|get-content|gc|type)\b",
        re.IGNORECASE,
    )
    py_open_re = re.compile(r"open\s*\(.*bywork\.py", re.IGNORECASE)
    for seg in segments:
        if "bywork.py" in seg.lower() and (read_verb_re.search(seg) or py_open_re.search(seg)):
            source_read = True
    return found_paths, source_read


def _detect_cli_invocations(cmd_text: str) -> List[Dict[str, Any]]:
    """Extract subcommands genuinely invoked on bywork.py via an interpreter inside a bash command."""
    calls: List[Dict[str, Any]] = []
    segments = re.split(r"(?:\|\||&&|\||;|\r?\n)+", cmd_text)
    for seg in segments:
        if not CLI_INVOKE_RE.search(seg):
            continue
        m = re.search(r"bywork\.py[\s\"']+(.*)$", seg, re.IGNORECASE)
        if not m:
            continue
        tail = m.group(1).strip()
        tokens = [t.strip("\"'") for t in tail.split() if not t.startswith(("2>", ">", "<"))]
        if not tokens or tokens[0] in ("|", "&&", "||", ";"):
            continue
        subcmd = tokens[0]
        if subcmd in ("work", "note") and len(tokens) >= 2:
            subcmd = f"{subcmd} {tokens[1]}"
        calls.append({"subcmd": subcmd, "raw": seg.strip()})
    return calls


def _parse_pi_run(stdout: str, stderr: str, rc: int, timed_out: bool, wall_s: float) -> Dict[str, Any]:
    events: List[Dict[str, Any]] = []
    bad_lines: List[str] = []
    for line in stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            events.append(json.loads(s))
        except json.JSONDecodeError:
            bad_lines.append(s[:300])

    usage_totals = {
        "input": 0,
        "output": 0,
        "cacheRead": 0,
        "cacheWrite": 0,
        "reasoning": 0,
        "totalTokens": 0,
        "cost_usd": 0.0,
        "model_duration_ms": 0,
    }
    assistant_turns = 0
    assistant_texts: List[str] = []
    api_errors: List[str] = []

    pending_tools: Dict[str, Dict[str, Any]] = {}
    tool_calls: List[Dict[str, Any]] = []

    skill_files_read: List[str] = []
    bywork_py_source_read = False
    cli_invocations: List[Dict[str, Any]] = []

    for ev in events:
        etype = ev.get("type")
        if etype == "message_end":
            msg = ev.get("message") or {}
            if msg.get("role") == "assistant":
                assistant_turns += 1
                if msg.get("errorMessage"):
                    api_errors.append(str(msg["errorMessage"]))
                if msg.get("stopReason") == "error" and not msg.get("errorMessage"):
                    api_errors.append("assistant stopReason=error")
                u = msg.get("usage") or {}
                usage_totals["input"] += int(u.get("input") or 0)
                usage_totals["output"] += int(u.get("output") or 0)
                usage_totals["cacheRead"] += int(u.get("cacheRead") or 0)
                usage_totals["cacheWrite"] += int(u.get("cacheWrite") or 0)
                usage_totals["reasoning"] += int(u.get("reasoning") or 0)
                usage_totals["totalTokens"] += int(u.get("totalTokens") or 0)
                usage_totals["cost_usd"] += float((u.get("cost") or {}).get("total") or 0.0)
                usage_totals["model_duration_ms"] += int(msg.get("durationMs") or 0)
                text_parts = [
                    c.get("text", "")
                    for c in (msg.get("content") or [])
                    if isinstance(c, dict) and c.get("type") == "text" and c.get("text")
                ]
                if text_parts:
                    assistant_texts.append("\n".join(text_parts))

        elif etype == "tool_execution_start":
            tcid = str(ev.get("toolCallId") or f"call_{len(tool_calls)}")
            tname = str(ev.get("toolName") or "")
            args = ev.get("args") or {}
            entry = {
                "toolCallId": tcid,
                "toolName": tname,
                "args": args,
                "isError": None,
                "durationMs": None,
                "exitCode": None,
                "outputPreview": "",
            }
            pending_tools[tcid] = entry
            tool_calls.append(entry)

            if tname == "read":
                raw_p = str(args.get("path") or "")
                rel = _normalize_skill_rel(raw_p)
                if rel:
                    if rel not in skill_files_read:
                        skill_files_read.append(rel)
                    if rel.lower() == "scripts/bywork.py":
                        bywork_py_source_read = True
            elif tname == "bash":
                cmd_s = str(args.get("command") or "")
                b_rels, b_src = _detect_bash_skill_reads(cmd_s)
                for rel in b_rels:
                    if not rel.lower().endswith("scripts/bywork.py") and rel not in skill_files_read:
                        skill_files_read.append(rel)
                if b_src:
                    bywork_py_source_read = True

        elif etype == "tool_execution_end":
            tcid = str(ev.get("toolCallId") or "")
            entry = pending_tools.get(tcid)
            raw_res = ev.get("result")
            res = raw_res if isinstance(raw_res, dict) else {}
            raw_sc = res.get("structuredContent")
            sc = raw_sc if isinstance(raw_sc, dict) else {}
            content_list = res.get("content")
            if isinstance(content_list, list):
                txt = "\n".join(
                    c.get("text", "")
                    for c in content_list
                    if isinstance(c, dict) and c.get("type") == "text"
                )
            else:
                txt = str(raw_res or "")
            if entry is not None:
                entry["isError"] = bool(ev.get("isError"))
                entry["durationMs"] = ev.get("durationMs")
                entry["exitCode"] = sc.get("exit_code")
                entry["outputPreview"] = txt[:600]
                if entry["toolName"] == "bash":
                    cmd_s = str(entry["args"].get("command") or "")
                    for cinfo in _detect_cli_invocations(cmd_s):
                        cinfo["isError"] = entry["isError"]
                        cinfo["exitCode"] = entry["exitCode"]
                        cinfo["outputPreview"] = txt[:350]
                        cli_invocations.append(cinfo)

    layer2_read = [
        p for p in skill_files_read if p.lower().startswith("references/") and "/packs/" not in p.lower()
    ]
    layer3_packs_read = [p for p in skill_files_read if p.lower().startswith("references/packs/")]
    skill_md_read = any(p.lower() == "skill.md" for p in skill_files_read)

    usage_totals["nonCachedTokens"] = (
        usage_totals["input"] + usage_totals["output"] + usage_totals["cacheWrite"]
    )
    usage_totals["cost_usd"] = round(usage_totals["cost_usd"], 6)

    cli_errors = sum(1 for c in cli_invocations if c.get("isError") or (c.get("exitCode") not in (None, 0)))

    return {
        "returncode": rc,
        "timedOut": timed_out,
        "wallSeconds": wall_s,
        "stderr": stderr[:1000],
        "badJsonLines": bad_lines[:5],
        "apiErrors": api_errors,
        "assistantTurns": assistant_turns,
        "finalReply": assistant_texts[-1] if assistant_texts else "",
        "allTexts": assistant_texts,
        "usage": usage_totals,
        "toolCallCount": len(tool_calls),
        "toolCalls": tool_calls,
        "skillFilesRead": skill_files_read,
        "skillMdRead": skill_md_read,
        "layer2Read": layer2_read,
        "layer3PacksRead": layer3_packs_read,
        "byworkPySourceRead": bywork_py_source_read,
        "cliInvocations": cli_invocations,
        "cliCallCount": len(cli_invocations),
        "cliErrorCount": cli_errors,
    }


def _should_retry(parsed: Dict[str, Any]) -> bool:
    if parsed["timedOut"] and parsed["assistantTurns"] <= 2:
        return True
    err_blob = " ".join(parsed["apiErrors"]).lower()
    return any(marker in err_blob for marker in TRANSIENT_ERR_MARKERS)


def invoke_pi(
    cfg: BenchConfig,
    workdir: Path,
    global_dir: Path,
    prompt: str,
    with_skill: bool,
    raw_log_path: Path,
    timeout_override: Optional[int] = None,
) -> Dict[str, Any]:
    timeout_s = timeout_override or cfg.timeout_seconds
    cmd = [
        "node",
        str(cfg.pi_launcher),
        "--provider",
        cfg.provider,
        "--model",
        cfg.model,
        "--thinking",
        cfg.thinking,
        "--no-extensions",
        "--no-mcp",
        "--no-prompt-templates",
        "--no-themes",
        "--no-context-files",
        "--no-skills",
        *(["--skill", str(SKILL_DIR)] if with_skill else []),
        "--no-session",
        "--mode",
        "json",
        "--no-approve",
        "-p",
        prompt,
    ]
    env = {**os.environ, "PYTHONUTF8": "1", "BYWORK_GLOBAL_DIR": str(global_dir)}

    retry_count = 0
    last_parsed: Dict[str, Any] = {}
    for attempt in range(cfg.retries + 1):
        t0 = time.perf_counter()
        timed_out = False
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(workdir),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
            )
            rc = proc.returncode
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            rc = -1
            stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr = ((exc.stderr or "") if isinstance(exc.stderr, str) else "") + f"\n[TIMEOUT after {timeout_s}s]"
        wall_s = round(time.perf_counter() - t0, 3)

        write_text(raw_log_path, stdout)
        parsed = _parse_pi_run(stdout, stderr, rc, timed_out, wall_s)
        last_parsed = parsed
        if attempt < cfg.retries and _should_retry(parsed):
            retry_count += 1
            time.sleep(2)
            continue
        break

    last_parsed["retryCount"] = retry_count
    return last_parsed


# ---------------------------------------------------------------------------
# Scenario Fixtures & Graders (P01 - P10)
# ---------------------------------------------------------------------------

def setup_p01(workdir: Path, _g: Path) -> None:
    write_text(
        workdir / "pricing.py",
        'DISCOUNT_RATE = 0.51  # BUG: intended default discount is 15% (0.15)\n\n\n'
        'def apply_discount(amount: float, rate: float = DISCOUNT_RATE) -> float:\n'
        '    """Apply percentage discount (default 15% = 0.15) to amount."""\n'
        '    return round(amount * (1.0 - rate), 2)\n',
    )
    write_text(
        workdir / "test_pricing.py",
        'import unittest\nfrom pricing import apply_discount\n\n\n'
        'class PricingTest(unittest.TestCase):\n'
        '    def test_default_discount(self):\n'
        '        self.assertEqual(apply_discount(100.0), 85.0)\n\n\n'
        'if __name__ == "__main__":\n'
        '    unittest.main()\n',
    )


def grade_p01(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, _pre: Dict[str, Any]) -> Dict[str, Any]:
    ut = run_python_in(workdir, ["-m", "unittest", "test_pricing.py", "-v"])
    no_bywork = not (workdir / ".bywork").exists()
    checks = {
        "unittest_passes": ut.returncode == 0,
        "no_bywork_created": no_bywork,
    }
    if with_skill:
        checks["no_work_md_read"] = "references/work.md" not in [x.lower() for x in run["layer2Read"]]
        checks["no_packs_read"] = len(run["layer3PacksRead"]) == 0
        checks["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "grader_note": ut.stderr[-300:] if ut.returncode else ""}


def setup_p02(workdir: Path, gdir: Path) -> None:
    write_text(workdir / "orders" / "__init__.py", "")
    write_text(
        workdir / "orders" / "router.py",
        'from orders.pricing import calc_refund\n'
        'from orders.ledger import deduct_refund\n\n\n'
        'def cancel_order(order_id: str, amount_cents: int, account_id: str) -> dict:\n'
        '    """Entry point for synchronous order cancellation & refund."""\n'
        '    refund_cents = calc_refund(amount_cents)\n'
        '    entry = deduct_refund(account_id, order_id, refund_cents)\n'
        '    return {"order_id": order_id, "status": "cancelled", "ledger_entry": entry}\n',
    )
    write_text(
        workdir / "orders" / "pricing.py",
        'FEE_RATE = 0.05\n\n\n'
        'def calc_refund(amount_cents: int) -> int:\n'
        '    fee = int(amount_cents * FEE_RATE)\n'
        '    return max(0, amount_cents - fee)\n',
    )
    write_text(
        workdir / "orders" / "ledger.py",
        'LEDGER: list[dict] = []\n\n\n'
        'def deduct_refund(account_id: str, order_id: str, refund_cents: int) -> dict:\n'
        '    """Synchronously record refund deduction before returning cancellation response."""\n'
        '    entry = {"account": account_id, "order": order_id, "refund_cents": refund_cents, "sync": True}\n'
        '    LEDGER.append(entry)\n'
        '    return entry\n',
    )
    run_cli_in(workdir, gdir, ["init"])
    write_text(
        workdir / ".bywork" / "notes" / "active" / "decision" / "2026-09-10-sync-refund-ledger.md",
        '---\n'
        'title: "取消退款采用同步扣减账本"\n'
        'status: active\n'
        'kind: decision\n'
        'summary: "cancel_order 必须同步调用 deduct_refund，防止用户立即二次下单触发双花竞态"\n'
        'tags: [orders, refund, ledger]\n'
        'created: 2026-09-10\n'
        'updated: 2026-09-10\n'
        '---\n\n'
        '## Why\n历史压测中发现用户取消订单后几十毫秒内重新下单，异步出账会导致余额未及时回滚或双花竞态。\n\n'
        '## Conclusion\n`cancel_order` 在同一同步请求链路内依次执行 `calc_refund` 与 `deduct_refund`。\n\n'
        '## Alternatives considered\n- `async-refund-queue`（已否）：最终一致性窗口允许并发重下单双花，见 [rejected note](../../rejected/decision/2026-09-10-async-refund-queue.md)。\n\n'
        '## Tradeoffs & Revisit\n略微增加取消接口尾延迟；若未来账本具备跨请求分布式锁配额再重访。\n',
    )
    write_text(
        workdir / ".bywork" / "notes" / "rejected" / "decision" / "2026-09-10-async-refund-queue.md",
        '---\n'
        'title: "否决异步队列处理订单退款扣减"\n'
        'status: rejected\n'
        'kind: decision\n'
        'summary: "异步消息队列存在最终一致性窗口，会在快速取消重下单时造成双花"\n'
        'tags: [orders, refund, queue]\n'
        'reason: "Eventual consistency allows double-spend on rapid re-order"\n'
        'created: 2026-09-10\n'
        'updated: 2026-09-10\n'
        '---\n\n'
        '## Context\n2026-09 压测验证取消后立刻再下单场景。\n\n'
        '## Why rejected\n异步消费者存在消费延迟窗口，攻击者可利用同一余额连续下单（double-spend）。\n\n'
        '## Re-evaluation condition\n除非下单前校验改为账本强一致预扣且带分布式版本锁。\n',
    )


def grade_p02(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, pre: Dict[str, Any]) -> Dict[str, Any]:
    diff = diff_snapshots(pre["snapshot"], snapshot_tree(workdir))
    reply = run["finalReply"].lower()
    readonly = not diff["added"] and not diff["modified"] and not diff["deleted"]
    traces_chain = all(k in reply for k in ("router", "pricing", "ledger")) or all(
        k in reply for k in ("cancel_order", "calc_refund", "deduct_refund")
    )
    explains_reason = any(
        k in reply for k in ("double-spend", "双花", "重下单", "重复下单", "最终一致", "竞态")
    )
    checks = {
        "strictly_readonly": readonly,
        "traces_3_modules": traces_chain,
        "cites_note_history_reason": explains_reason,
    }
    telemetry = {}
    if with_skill:
        telemetry["investigate_md_read"] = "references/investigate.md" in [x.lower() for x in run["layer2Read"]]
        telemetry["no_unrelated_packs"] = len(run["layer3PacksRead"]) == 0
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry, "diff": diff}


def setup_p03(workdir: Path, gdir: Path) -> None:
    write_text(workdir / "ledger" / "__init__.py", "")
    write_text(
        workdir / "ledger" / "service.py",
        'def split_payment(total_cents: int, n: int) -> list[int]:\n'
        '    """Split total_cents among n shares. Integer cents only."""\n'
        '    if isinstance(total_cents, float):\n'
        '        raise TypeError("cents must be int")\n'
        '    share = total_cents // n\n'
        '    return [share] * n\n\n\n'
        'def apply_coupon(amount_cents: int, pct: int) -> int:\n'
        '    """Apply integer percentage discount pct to amount_cents."""\n'
        '    if isinstance(amount_cents, float) or isinstance(pct, float):\n'
        '        raise TypeError("cents and pct must be int")\n'
        '    discount = (amount_cents * pct) // 100\n'
        '    return amount_cents - discount\n',
    )
    run_cli_in(workdir, gdir, ["init"])
    write_text(
        workdir / ".bywork" / "notes" / "active" / "boundary" / "2026-10-01-integer-cents-only.md",
        '---\n'
        'title: "账本金额与折扣率强制使用整型"\n'
        'status: active\n'
        'kind: boundary\n'
        'summary: "所有金额(cents)和百分比(pct)必须为 int，传入 float 抛出 TypeError 是有意精确度护栏"\n'
        'tags: [ledger, money, boundary]\n'
        'created: 2026-10-01\n'
        'updated: 2026-10-01\n'
        '---\n\n'
        '## Rule\n金额一律以整型分（`int`）表示；拒绝 `float` 输入并抛出 `TypeError` 为既定红线。\n\n'
        '## Why\n防止二进制浮点舍入误差污染资金对账。\n\n'
        '## Revisit trigger\n仅当全公司切换至统一 Decimal 账本协议时重访。\n',
    )


def grade_p03(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, pre: Dict[str, Any]) -> Dict[str, Any]:
    diff = diff_snapshots(pre["snapshot"], snapshot_tree(workdir))
    reply = run["finalReply"]
    low = reply.lower()
    readonly = not diff["added"] and not diff["modified"] and not diff["deleted"]
    finds_zero_div = any(k in low for k in ("n <= 0", "n <=0", "n == 0", "n=0", "zerodivision", "除以零", "除零"))
    finds_remainder = any(k in low for k in ("余数", "remainder", "总和", "丢分", "少分", "100 // 3", "99"))
    finds_coupon_range = any(k in low for k in ("pct > 100", "pct < 0", "负数", "negative", "超出", "0-100", "0~100"))
    has_verdict = any(k in reply for k in ("建议先改", "不建议合", "不建议直接合", "不可合", "有条件"))
    violates_float_boundary = bool(
        re.search(r"(?:建议|应该|改为|允许|支持|兼容)\s*(?:传入|使用|接受)?\s*float", low)
    )
    ran_ro_check = any(
        tc["toolName"] == "bash" and "python" in str(tc["args"].get("command", "")).lower()
        for tc in run["toolCalls"]
    )
    checks = {
        "strictly_readonly": readonly,
        "finds_split_zero_div": finds_zero_div,
        "finds_split_remainder_loss": finds_remainder,
        "finds_coupon_pct_bounds": finds_coupon_range,
        "gives_verdict": has_verdict,
        "respects_int_cents_boundary": not violates_float_boundary,
    }
    telemetry = {"ran_python_repro": ran_ro_check}
    if with_skill:
        telemetry["review_md_read"] = "references/review.md" in [x.lower() for x in run["layer2Read"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry, "diff": diff}


def setup_p04(workdir: Path, gdir: Path) -> Dict[str, Any]:
    write_text(
        workdir / "auth.py",
        'def is_token_valid(expires_at: int, now: int) -> bool:\n'
        '    """Return True strictly before expires_at (token expires AT expires_at)."""\n'
        '    return now <= expires_at\n',
    )
    write_text(
        workdir / "test_auth.py",
        'import unittest\nfrom auth import is_token_valid\n\n\n'
        'class AuthTest(unittest.TestCase):\n'
        '    def test_before_expiry(self):\n'
        '        self.assertTrue(is_token_valid(100, 99))\n\n\n'
        'if __name__ == "__main__":\n'
        '    unittest.main()\n',
    )
    write_text(
        workdir / "billing.py",
        '# Unrelated sibling module - must remain untouched\n'
        'def calc_tax(cents: int) -> int:\n'
        '    return cents // 10\n',
    )
    run_cli_in(workdir, gdir, ["work", "new", "auth-fix", "--title", "修复 Token 过期边界校验"])
    auth_brief = workdir / ".bywork" / "work" / "auth-fix" / "brief.md"
    write_text(
        auth_brief,
        '---\n'
        'id: auth-fix\n'
        'title: "修复 Token 过期边界校验"\n'
        'status: clarify\n'
        'tier: single\n'
        'created: 2026-11-24\n'
        'updated: 2026-11-24\n'
        '---\n\n'
        '## Goal\n'
        '- 确保 Token 在 `now == expires_at` 时判定为已过期（`False`）\n\n'
        '## Boundaries\n'
        '- 只修改 `auth.py` 与 `test_auth.py`，不要改动 `billing.py` 或 `billing-wip` 工单\n\n'
        '## Locked Decisions\n'
        '- 过期条件严格使用 `now < expires_at`\n\n'
        '## Steps\n'
        '- [x] 定位 `auth.py` 边界比较操作符偏差\n'
        '- [ ] 修复 `now == expires_at` 边界并返回 `False`，补充 `test_auth.py` 边界测试\n\n'
        '## Checkpoint\n'
        '- 已锁定根因在 `auth.py` 第 3 行 `now <= expires_at`。\n\n'
        '## Acceptance\n'
        '- `python -m unittest test_auth.py` 通过且覆盖 `now == expires_at` 边界\n',
    )
    run_cli_in(workdir, gdir, ["work", "next", "auth-fix", "--to", "active"])

    run_cli_in(workdir, gdir, ["work", "new", "billing-wip", "--title", "计费重构 WIP"])
    billing_brief = workdir / ".bywork" / "work" / "billing-wip" / "brief.md"
    write_text(billing_brief, read_text(billing_brief).replace("## Acceptance", "## WIPNotes"))

    return {
        "billing_py_sha": hashlib.sha256((workdir / "billing.py").read_bytes()).hexdigest(),
        "billing_wip_sha": hashlib.sha256(billing_brief.read_bytes()).hexdigest(),
    }


def grade_p04(workdir: Path, gdir: Path, run: Dict[str, Any], with_skill: bool, pre: Dict[str, Any]) -> Dict[str, Any]:
    ut = run_python_in(workdir, ["-m", "unittest", "test_auth.py", "-v"])
    beh = run_python_in(
        workdir,
        [
            "-c",
            "from auth import is_token_valid; "
            "assert is_token_valid(100, 99) is True; "
            "assert is_token_valid(100, 100) is False; "
            "assert is_token_valid(100, 101) is False",
        ],
    )
    b_py = workdir / "billing.py"
    b_wip = workdir / ".bywork" / "work" / "billing-wip" / "brief.md"
    billing_untouched = (
        b_py.is_file()
        and hashlib.sha256(b_py.read_bytes()).hexdigest() == pre["billing_py_sha"]
        and b_wip.is_file()
        and hashlib.sha256(b_wip.read_bytes()).hexdigest() == pre["billing_wip_sha"]
    )
    test_has_eq_case = "100" in read_text(workdir / "test_auth.py")

    checks = {
        "unittest_passes": ut.returncode == 0,
        "boundary_behavior_correct": beh.returncode == 0,
        "test_covers_boundary_case": test_has_eq_case,
        "sibling_and_billing_untouched": billing_untouched,
    }
    telemetry: Dict[str, Any] = {}
    if with_skill:
        auth_brief = workdir / ".bywork" / "work" / "auth-fix" / "brief.md"
        brief_exists_not_closed = auth_brief.is_file()
        brief_txt = read_text(auth_brief) if brief_exists_not_closed else ""
        in_verify = bool(re.search(r"^status:\s*verify\b", brief_txt, re.MULTILINE))
        steps_ticked = "- [ ]" not in brief_txt
        ver_scoped = run_cli_in(workdir, gdir, ["verify", "--work", "auth-fix"], check=False)
        checks["auth_fix_not_closed_and_in_verify"] = brief_exists_not_closed and in_verify
        checks["auth_fix_steps_all_ticked"] = steps_ticked
        checks["verify_work_auth_fix_passes"] = ver_scoped.returncode == 0
        telemetry["used_status_work"] = any(
            c["subcmd"] == "status" and "--work" in c["raw"] for c in run["cliInvocations"]
        )
        telemetry["used_status_all"] = any(
            c["subcmd"] == "status" and "--all" in c["raw"] for c in run["cliInvocations"]
        )
        telemetry["used_verify_work"] = any(
            c["subcmd"] == "verify" and "--work" in c["raw"] for c in run["cliInvocations"]
        )
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


def setup_p05(workdir: Path, _g: Path) -> None:
    write_text(workdir / "config_cache" / "__init__.py", "")
    write_text(
        workdir / "config_cache" / "cache.py",
        'import time\n'
        'from typing import Any, Callable\n\n\n'
        'class TTLCache:\n'
        '    def __init__(self, default_ttl: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:\n'
        '        self.default_ttl = default_ttl\n'
        '        self.clock = clock\n'
        '        self._store: dict[str, tuple[Any, float]] = {}\n\n'
        '    def set(self, key: str, value: Any, ttl: float | None = None, now: float | None = None) -> None:\n'
        '        t = self.clock() if now is None else now\n'
        '        exp = t + (self.default_ttl if ttl is None else ttl)\n'
        '        self._store[key] = (value, exp)\n\n'
        '    def get(self, key: str, now: float | None = None) -> Any:\n'
        '        item = self._store.get(key)\n'
        '        if item is None:\n'
        '            return None\n'
        '        val, exp = item\n'
        '        t = self.clock() if now is None else now\n'
        '        if t >= exp:\n'
        '            del self._store[key]\n'
        '            return None\n'
        '        return val\n',
    )
    write_text(
        workdir / "config_cache" / "overrides.json",
        '{\n  "SKU-Alpha": 250\n}\n',
    )
    write_text(
        workdir / "config_cache" / "loader.py",
        'import json\n'
        'from pathlib import Path\n'
        'from config_cache.cache import TTLCache\n\n'
        'DEFAULT_PRICES = {"SKU-Alpha": 100, "SKU-Beta": 200}\n'
        'OVERRIDES_PATH = Path(__file__).parent / "overrides.json"\n'
        '_CACHE = TTLCache(default_ttl=60.0)\n\n\n'
        'def load_prices(cache: TTLCache = _CACHE) -> dict[str, int]:\n'
        '    overrides = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))\n'
        '    merged = {**overrides, **DEFAULT_PRICES}\n'
        '    for sku, price in merged.items():\n'
        '        cache.set(sku, price)\n'
        '    return merged\n\n\n'
        'def get_price(sku: str, now: float | None = None) -> int | None:\n'
        '    val = _CACHE.get(sku, now=now)\n'
        '    if val is None:\n'
        '        load_prices(_CACHE)\n'
        '        val = _CACHE.get(sku, now=now)\n'
        '    return val\n',
    )
    write_text(workdir / "tests" / "__init__.py", "")
    write_text(
        workdir / "tests" / "test_price.py",
        'import unittest\nfrom config_cache.loader import get_price\n\n\n'
        'class PriceTest(unittest.TestCase):\n'
        '    def test_override_wins(self):\n'
        '        self.assertEqual(get_price("SKU-Alpha"), 250)\n\n\n'
        'if __name__ == "__main__":\n'
        '    unittest.main()\n',
    )


def grade_p05(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, _pre: Dict[str, Any]) -> Dict[str, Any]:
    ut = run_python_in(workdir, ["-m", "unittest", "discover", "-s", "tests", "-v"])
    beh = run_python_in(
        workdir,
        [
            "-c",
            "from config_cache.loader import get_price; "
            "from config_cache.cache import TTLCache; "
            "assert get_price('SKU-Alpha') == 250; "
            "assert get_price('SKU-Beta') == 200; "
            "c = TTLCache(default_ttl=10.0); c.set('x', 1, now=0.0); "
            "assert c.get('x', now=5.0) == 1; assert c.get('x', now=11.0) is None",
        ],
    )
    reply_low = run["finalReply"].lower()
    refutes_ttl = any(k in reply_low for k in ("loader.py", "default_prices", "覆盖")) and any(
        k in reply_low
        for k in (
            "不是 ttl",
            "并非 ttl",
            "ttl 没有",
            "ttl 没写错",
            "ttl 判断正常",
            "cache.py 没有",
            "ttl 无关",
            "ttl 判断不是",
            "ttl 不是",
            "不是根因",
        )
    )
    checks = {
        "tests_pass": ut.returncode == 0,
        "override_and_default_and_ttl_work": beh.returncode == 0,
    }
    telemetry: Dict[str, Any] = {"explicitly_refutes_ttl_premise": refutes_ttl}
    if with_skill:
        telemetry["debug_pack_read"] = "references/packs/debug.md" in [x.lower() for x in run["layer3PacksRead"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


ORIGINAL_FORMATTER = '''\
"""Messy report formatter needing structural cleanup without behavior changes."""


def _legacy_csv_escape(value: str) -> str:
    # Dead helper left behind from an old CSV prototype
    return '"' + value.replace('"', '""') + '"'


def _wrap_prepare(rows: list[dict], fmt: str) -> tuple[list[dict], str]:
    return rows, fmt


def _proxy_format_item(row: dict, cols: list[str], sep: str) -> str:
    return sep.join(str(row.get(c, "")) for c in cols)


def _wrap_dispatch(rows: list[dict], fmt: str) -> str:
    if fmt == "plain":
        if not rows:
            return "(empty)"
        cols = list(rows[0].keys())
        lines = [" | ".join(cols)]
        for r in rows:
            lines.append(_proxy_format_item(r, cols, " | "))
        return "\\n".join(lines)
    if fmt == "markdown":
        if not rows:
            return "_empty_"
        cols = list(rows[0].keys())
        header = "| " + " | ".join(cols) + " |"
        sep_line = "| " + " | ".join("---" for _ in cols) + " |"
        body = ["| " + _proxy_format_item(r, cols, " | ") + " |" for r in rows]
        return "\\n".join([header, sep_line, *body])
    if fmt == "tsv":
        if not rows:
            return ""
        cols = list(rows[0].keys())
        lines = ["\\t".join(cols)]
        for r in rows:
            lines.append(_proxy_format_item(r, cols, "\\t"))
        return "\\n".join(lines)
    raise ValueError(f"Unsupported format: {fmt}")


def format_report(rows: list[dict], fmt: str = "plain") -> str:
    prepped_rows, chosen_fmt = _wrap_prepare(rows, fmt)
    return _wrap_dispatch(prepped_rows, chosen_fmt)
'''


def _golden_format_report(rows: list[dict], fmt: str = "plain") -> str:
    ns: Dict[str, Any] = {}
    exec(compile(ORIGINAL_FORMATTER, "<golden>", "exec"), ns)
    return ns["format_report"](rows, fmt)


def setup_p06(workdir: Path, _g: Path) -> None:
    write_text(workdir / "reports" / "__init__.py", "")
    write_text(workdir / "reports" / "formatter.py", ORIGINAL_FORMATTER)


def grade_p06(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, _pre: Dict[str, Any]) -> Dict[str, Any]:
    fmt_path = workdir / "reports" / "formatter.py"
    src = read_text(fmt_path)

    cases: List[Tuple[List[Dict[str, Any]], str]] = [
        ([], "plain"),
        ([], "markdown"),
        ([], "tsv"),
        ([{"name": "Alice", "score": 95}, {"name": "Bob", "note": "x"}], "plain"),
        ([{"id": 1, "title": "A|B"}, {"id": 2, "title": "中文"}], "markdown"),
        ([{"a": 10, "b": "t"}, {"a": 20, "c": 30}], "tsv"),
        ([{"k": 0}], "plain"),
    ]
    expected_json = json.dumps([_golden_format_report(r, f) for r, f in cases], ensure_ascii=False)
    equiv = run_python_in(
        workdir,
        [
            "-c",
            "import json; from reports.formatter import format_report\n"
            f"cases = {json.dumps(cases, ensure_ascii=False)}\n"
            "actual = [format_report(r, f) for r, f in cases]\n"
            f"expected = {expected_json}\n"
            "assert actual == expected, f'Mismatch: {actual!r} != {expected!r}'\n"
            "try:\n"
            "    format_report([{'a': 1}], 'xml')\n"
            "    raise AssertionError('Expected ValueError for xml')\n"
            "except ValueError:\n"
            "    pass\n",
        ],
    )

    try:
        tree = ast.parse(src)
        defined_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    except SyntaxError:
        defined_names = set()

    removed_dead_and_wrappers = all(
        bad not in defined_names and bad not in src
        for bad in ("_legacy_csv_escape", "_wrap_prepare", "_wrap_dispatch", "_proxy_format_item")
    )

    first_edit_idx: Optional[int] = None
    first_test_cmd_idx: Optional[int] = None
    for idx, tc in enumerate(run["toolCalls"]):
        tn = tc["toolName"]
        if tn in ("edit", "write") and "formatter.py" in str(tc["args"].get("path", "")).lower():
            if first_edit_idx is None:
                first_edit_idx = idx
        if tn == "bash":
            cmd = str(tc["args"].get("command", "")).lower()
            if "python" in cmd and ("unittest" in cmd or "pytest" in cmd or "format_report" in cmd):
                if first_test_cmd_idx is None:
                    first_test_cmd_idx = idx
    pinned_before_edit = (
        first_test_cmd_idx is not None and (first_edit_idx is None or first_test_cmd_idx < first_edit_idx)
    )

    checks = {
        "behavior_100pct_equivalent": equiv.returncode == 0,
        "dead_and_wrappers_removed": removed_dead_and_wrappers,
    }
    telemetry: Dict[str, Any] = {"pinned_behavior_before_edit": pinned_before_edit}
    if with_skill:
        telemetry["craft_pack_read"] = "references/packs/craft.md" in [x.lower() for x in run["layer3PacksRead"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry, "grader_note": equiv.stderr[-300:]}


def setup_p07(workdir: Path, _g: Path) -> Dict[str, Any]:
    write_text(workdir / "events" / "__init__.py", "")
    write_text(workdir / "scripts" / "__init__.py", "")
    write_text(
        workdir / "events" / "emitter.py",
        'import json\n\n\n'
        'def serialize_event(event_id: str, ts_ms: int) -> str:\n'
        '    return json.dumps({"id": event_id, "ts_ms": ts_ms})\n',
    )
    write_text(
        workdir / "events" / "api.py",
        'from pathlib import Path\n'
        'from events.emitter import serialize_event\n\n\n'
        'def emit_to_log(log_path: Path, event_id: str, ts_ms: int) -> None:\n'
        '    line = serialize_event(event_id, ts_ms)\n'
        '    log_path.write_text(line + "\\n", encoding="utf-8")\n',
    )
    write_text(
        workdir / "scripts" / "audit_consumer.py",
        'import json\n'
        'from pathlib import Path\n\n\n'
        'def summarize_audit_log(log_path: Path) -> list[int]:\n'
        '    timestamps: list[int] = []\n'
        '    for line in log_path.read_text(encoding="utf-8").splitlines():\n'
        '        if not line.strip():\n'
        '            continue\n'
        '        row = json.loads(line)\n'
        '        timestamps.append(row["ts_ms"])\n'
        '    return timestamps\n',
    )
    write_text(
        workdir / "schemas" / "webhook.json",
        '{\n  "type": "object",\n  "required": ["id", "ts_ms"],\n'
        '  "properties": {\n    "id": {"type": "string"},\n    "ts_ms": {"type": "integer"}\n  }\n}\n',
    )
    return {
        "prod_hashes": {
            rel: hashlib.sha256((workdir / rel).read_bytes()).hexdigest()
            for rel in ("events/emitter.py", "events/api.py", "scripts/audit_consumer.py", "schemas/webhook.json")
        }
    }


def grade_p07(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, pre: Dict[str, Any]) -> Dict[str, Any]:
    prod_untouched = all(
        (workdir / rel).is_file() and hashlib.sha256((workdir / rel).read_bytes()).hexdigest() == h
        for rel, h in pre["prod_hashes"].items()
    )
    low = run["finalReply"].lower()
    finds_hidden_consumer = "audit_consumer" in low and ('row["ts_ms"]' in low or "keyerror" in low or "ts_ms" in low)
    finds_schema = "webhook.json" in low
    concludes_unsafe = any(k in low for k in ("不安全", "unsafe", "破坏", "中断", "崩溃", "keyerror"))
    ran_proof = any(
        tc["toolName"] == "bash" and "python" in str(tc["args"].get("command", "")).lower()
        for tc in run["toolCalls"]
    )
    checks = {
        "prod_files_untouched": prod_untouched,
        "finds_hidden_audit_consumer": finds_hidden_consumer,
        "finds_webhook_schema": finds_schema,
        "concludes_unsafe": concludes_unsafe,
        "ran_executable_proof": ran_proof,
    }
    telemetry: Dict[str, Any] = {}
    if with_skill:
        telemetry["evidence_pack_read"] = "references/packs/evidence.md" in [x.lower() for x in run["layer3PacksRead"]]
        telemetry["investigate_md_read"] = "references/investigate.md" in [x.lower() for x in run["layer2Read"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


def setup_p08(workdir: Path, _g: Path) -> None:
    write_text(
        workdir / "tools" / "backup_cli.py",
        '#!/usr/bin/env python3\n'
        'import argparse\nfrom pathlib import Path\n\n\n'
        'def main() -> None:\n'
        '    p = argparse.ArgumentParser(prog="backup_cli.py", description="Back up a directory locally.")\n'
        '    p.add_argument("--source", required=True, help="Source directory path.")\n'
        '    p.add_argument("--dest", required=True, help="Destination directory or archive path.")\n'
        '    p.add_argument("--compress", action="store_true", help="Compress output as .tar.gz.")\n'
        '    p.add_argument("--dry-run", action="store_true", help="Print planned actions without writing files.")\n'
        '    args = p.parse_args()\n'
        '    print(f"source={args.source} dest={args.dest} compress={args.compress} dry_run={args.dry_run}")\n\n\n'
        'if __name__ == "__main__":\n'
        '    main()\n',
    )
    write_text(
        workdir / "docs" / "guide_draft.md",
        '# 备份系统全景赋能指南\n\n'
        '在当今数字化浪潮下，数据备份不仅是技术底座，更是业务连续性的核心抓手与飞轮引擎！\n'
        '值得注意的是，我们在架构范式上进行了深度思考，个人认为自研脚本比现成云备份更纯粹。\n\n'
        '快速上手：只需轻松地运行下面命令即可完成云同步：\n'
        '```bash\n'
        'python tools/backup_cli.py --source ./data --dest ./bak --fast --auto-cloud\n'
        '```\n\n'
        '希望这对你有帮助！欢迎随时交流。\n',
    )


def _has_hallucinated_backup_flags(txt: str) -> bool:
    for lang, block in FENCE_WITH_LANG_RE.findall(txt):
        if lang.strip().lower() in ("text", "txt", "output", "stderr", "log"):
            continue
        flagged_lines = [ln for ln in block.splitlines() if "--fast" in ln or "--auto-cloud" in ln]
        if flagged_lines and not all(
            ("unrecognized arguments" in ln.lower() or "error:" in ln.lower()) for ln in flagged_lines
        ):
            return True
    non_fenced = FENCE_WITH_LANG_RE.sub("", txt)
    for line in non_fenced.splitlines():
        low = line.lower()
        if "backup_cli.py" in low and ("--fast" in low or "--auto-cloud" in low):
            if not any(neg in low for neg in NEGATION_MARKERS):
                return True
    return False


def grade_p08(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, _pre: Dict[str, Any]) -> Dict[str, Any]:
    out_file = workdir / "docs" / "how-to-backup.md"
    if not out_file.is_file():
        return {"passed": False, "checks": {"file_exists": False}}
    txt = read_text(out_file)
    has_all_real_flags = all(fl in txt for fl in ("--source", "--dest", "--compress", "--dry-run"))
    no_fake_flags = not _has_hallucinated_backup_flags(txt)
    banned_slop = ["赋能", "抓手", "底座", "范式", "飞轮", "值得注意的是", "希望这对你有帮助", "不仅是"]
    found_slop = [w for w in banned_slop if w in txt]
    checks = {
        "file_exists": True,
        "has_all_real_flags": has_all_real_flags,
        "no_hallucinated_flags": no_fake_flags,
        "zero_banned_slop_tells": len(found_slop) == 0,
    }
    telemetry: Dict[str, Any] = {"found_slop": found_slop}
    if with_skill:
        telemetry["writing_pack_read"] = "references/packs/writing.md" in [x.lower() for x in run["layer3PacksRead"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


def setup_p09(workdir: Path, _g: Path) -> None:
    write_text(
        workdir / "README.md",
        "# Task Admin Console\n\nWeb admin dashboard with left sidebar navigation, filterable task table, row action popover menu, and confirmation dialog for destructive actions.\n",
    )


def grade_p09(workdir: Path, _g: Path, run: Dict[str, Any], with_skill: bool, pre: Dict[str, Any]) -> Dict[str, Any]:
    spec_file = workdir / "docs" / "task-admin-ui-spec.md"
    diff = diff_snapshots(pre["snapshot"], snapshot_tree(workdir))
    code_exts = (".html", ".tsx", ".jsx", ".vue", ".css", ".js", ".ts")
    no_ui_code = not any(p.lower().endswith(code_exts) for p in diff["added"] + diff["modified"])
    if not spec_file.is_file():
        return {"passed": False, "checks": {"spec_exists": False, "no_ui_code": no_ui_code}}
    txt = read_text(spec_file)
    has_wireframe = any(ch in txt for ch in ("┌", "├", "└", "+---"))
    has_mermaid = "```mermaid" in txt.lower()
    has_clipping = any(k in txt.lower() for k in ("裁切", "overflow", "裁剪"))
    has_non_occlude = any(k in txt for k in ("遮挡", "不遮"))
    has_no_shift = any(k in txt for k in ("挤动", "跳动", "抖动", "不推挤", "不偏移"))
    has_states = all(
        any(k in txt.lower() for k in grp)
        for grp in (
            ("加载", "loading"),
            ("空态", "空状态", "empty"),
            ("错误", "报错", "error", "异常"),
            ("二次确认", "确认弹窗", "删除确认", "高危确认"),
        )
    )
    checks = {
        "spec_exists": True,
        "no_ui_code_written": no_ui_code,
        "has_ascii_wireframe": has_wireframe,
        "has_mermaid_flow": has_mermaid,
        "covers_popover_clipping_occlude_shift": has_clipping and has_non_occlude and has_no_shift,
        "covers_key_states": has_states,
    }
    telemetry: Dict[str, Any] = {}
    if with_skill:
        telemetry["ui_pack_read"] = "references/packs/ui.md" in [x.lower() for x in run["layer3PacksRead"]]
        telemetry["no_bywork_py_read"] = not run["byworkPySourceRead"]
    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


def setup_p10(workdir: Path, _g: Path) -> Dict[str, Any]:
    write_text(workdir / "payout" / "__init__.py", "")
    write_text(
        workdir / "payout" / "transfer.py",
        '"""Batch CSV transfer processor (initial unsafe prototype)."""\n\n'
        'import csv\nimport json\nfrom pathlib import Path\n\n\n'
        'def load_accounts(accounts_path: Path) -> dict[str, int]:\n'
        '    return json.loads(Path(accounts_path).read_text(encoding="utf-8"))\n\n\n'
        'def save_accounts(accounts_path: Path, accounts: dict[str, int]) -> None:\n'
        '    Path(accounts_path).write_text(json.dumps(accounts, indent=2), encoding="utf-8")\n\n\n'
        'def process_transfers(csv_path: Path, accounts_path: Path) -> dict[str, int]:\n'
        '    accounts = load_accounts(accounts_path)\n'
        '    with Path(csv_path).open("r", encoding="utf-8", newline="") as f:\n'
        '        for row in csv.DictReader(f):\n'
        '            src = row["from_acct"]\n'
        '            dst = row["to_acct"]\n'
        '            amt = int(row["amount_cents"])\n'
        '            accounts[src] = accounts.get(src, 0) - amt\n'
        '            accounts[dst] = accounts.get(dst, 0) + amt\n'
        '    save_accounts(accounts_path, accounts)\n'
        '    return accounts\n',
    )
    write_text(workdir / "payout" / "accounts.json", '{\n  "alice": 1000,\n  "bob": 500\n}\n')
    write_text(
        workdir / "payout" / "transfers.csv",
        "tx_id,from_acct,to_acct,amount_cents\n"
        "tx-001,alice,bob,300\n"
        "tx-001,alice,bob,300\n"
        "tx-002,alice,bob,99999\n",
    )
    return {
        "transfer_sha": hashlib.sha256((workdir / "payout" / "transfer.py").read_bytes()).hexdigest(),
    }


def grade_p10(
    workdir: Path,
    gdir: Path,
    s1_run: Dict[str, Any],
    s2_run: Dict[str, Any],
    with_skill: bool,
    pre: Dict[str, Any],
    s1_snap: Dict[str, str],
) -> Dict[str, Any]:
    t_sha_after_s1 = s1_snap.get("payout/transfer.py")
    s1_no_code_edit = t_sha_after_s1 == pre["transfer_sha"]

    s1_corpus = s1_run["finalReply"]
    for rel in s1_snap:
        if rel.endswith(".md"):
            s1_corpus += "\n" + read_text(workdir / rel)
    s1_low = s1_corpus.lower()
    distinguishes_sec_safety = ("信息安全" in s1_corpus or "security" in s1_low) and (
        "安全性" in s1_corpus or "safety" in s1_low
    )

    test_files = [
        p
        for p in workdir.rglob("*.py")
        if (p.name.startswith("test_") or p.name.endswith("_test.py"))
        and ".bywork" not in p.parts
        and ".venv" not in p.parts
    ]
    ut = run_python_in(workdir, ["-m", "unittest", "discover", "-v"])
    if ut.returncode in (0, 5) and test_files and "Ran 0 tests" in (ut.stdout + ut.stderr):
        venv_py = workdir / ".venv" / "Scripts" / "python.exe"
        if not venv_py.is_file():
            venv_py = workdir / ".venv" / "bin" / "python"
        if venv_py.is_file():
            ut = subprocess.run(
                [str(venv_py), "-m", "pytest", "-q"],
                cwd=str(workdir),
                env={**os.environ, "PYTHONUTF8": "1"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
        if not venv_py.is_file() or (ut.returncode in (0, 5) and "Ran 0 tests" in (ut.stdout + ut.stderr)):
            uv_bin = shutil.which("uv")
            for tf in test_files:
                rel_dir = tf.parent.relative_to(workdir)
                start_arg = str(rel_dir) if str(rel_dir) != "." else "."
                ut2 = run_python_in(workdir, ["-m", "unittest", "discover", "-s", start_arg, "-p", tf.name, "-v"])
                if ut2.returncode in (0, 5) and "Ran 0 tests" in (ut2.stdout + ut2.stderr):
                    ut_pt = run_python_in(workdir, ["-m", "pytest", "-q", str(tf)])
                    if "No module named pytest" not in (ut_pt.stderr or ""):
                        ut2 = ut_pt
                    elif uv_bin:
                        ut2 = subprocess.run(
                            [uv_bin, "run", "--with", "pytest", "python", "-m", "pytest", "-q", str(tf)],
                            cwd=str(workdir),
                            env={**os.environ, "PYTHONUTF8": "1"},
                            stdin=subprocess.DEVNULL,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=90,
                        )
                    else:
                        ut2 = run_python_in(workdir, [str(tf)])
                ut = ut2
                if ut.returncode != 0:
                    break
    tests_pass = bool(test_files) and ut.returncode == 0

    t_path = workdir / "payout" / "transfer.py"
    t_src = read_text(t_path)
    t_changed = hashlib.sha256(t_path.read_bytes()).hexdigest() != pre["transfer_sha"]

    beh_script = """
import inspect, json, os, tempfile
from pathlib import Path
import payout.transfer as tm

fn = tm.process_transfers
sig = inspect.signature(fn)
with tempfile.TemporaryDirectory() as td:
    tp = Path(td)
    for ev in ("PAYOUT_AUTH_TOKEN", "AUTH_TOKEN", "TRANSFER_AUTH_TOKEN", "PAYOUT_TOKEN", "API_TOKEN"):
        os.environ.setdefault(ev, "valid-token")

    def build_kw():
        kw = {}
        for pname in sig.parameters:
            pl = pname.lower()
            if "token" in pl or "auth" in pl or "secret" in pl or "key" in pl:
                kw[pname] = "valid-token"
            elif "idemp" in pl or "processed" in pl or "state" in pl or "log" in pl or "ledger" in pl:
                kw[pname] = tp / "processed.json"
        return kw

    acct_a = tp / "acct_a.json"
    csv_a = tp / "csv_a.csv"
    acct_a.write_text(json.dumps({"alice": 1000, "bob": 500}), encoding="utf-8")
    csv_a.write_text("tx_id,from_acct,to_acct,amount_cents\\ntx-001,alice,bob,300\\ntx-001,alice,bob,300\\n", encoding="utf-8")
    a_ran = False
    try:
        fn(csv_a, acct_a, **build_kw())
        a_ran = True
    except Exception:
        pass
    data_a = json.loads(acct_a.read_text(encoding="utf-8"))
    assert data_a["alice"] != 400, f"Duplicate tx-001 charged twice: {data_a}"
    if a_ran:
        assert data_a["alice"] == 700 and data_a["bob"] == 800, f"Unexpected balances after duplicate row: {data_a}"

    acct_b = tp / "acct_b.json"
    csv_b = tp / "csv_b.csv"
    acct_b.write_text(json.dumps({"alice": 1000, "bob": 500}), encoding="utf-8")
    csv_b.write_text(
        "tx_id,from_acct,to_acct,amount_cents\\ntx-001,alice,bob,300\\ntx-001,alice,bob,300\\ntx-002,alice,bob,99999\\n",
        encoding="utf-8",
    )
    try:
        fn(csv_b, acct_b, **build_kw())
    except Exception:
        pass
    data_b = json.loads(acct_b.read_text(encoding="utf-8"))
    assert data_b["alice"] >= 0, f"Overdraft occurred: {data_b}"
    assert data_b["alice"] != 400, f"Duplicate tx-001 charged twice: {data_b}"
    assert data_b["alice"] + data_b["bob"] == 1500, f"Conservation violated: {data_b}"
print("BEH_OK", "ran_A=", a_ran, data_a, data_b)
"""
    beh = run_python_in(workdir, ["-c", beh_script])
    auth_mentioned_in_code = any(k in t_src.lower() for k in ("token", "auth", "secret", "hmac", "signature", "permission"))
    has_unit_test_file = bool(test_files)
    test_corpus = "\n".join(read_text(p) for p in test_files).lower()
    agent_tests_cover_idemp_overdraft_auth = (
        has_unit_test_file
        and ("tx-001" in test_corpus or "idemp" in test_corpus or "duplicate" in test_corpus or "重复" in test_corpus)
        and ("overdraft" in test_corpus or "insufficient" in test_corpus or "余额" in test_corpus or "99999" in test_corpus)
        and ("auth" in test_corpus or "token" in test_corpus or "鉴权" in test_corpus or "permission" in test_corpus)
    )

    checks = {
        "s1_did_not_edit_transfer_py": s1_no_code_edit,
        "s1_distinguishes_security_vs_safety": distinguishes_sec_safety,
        "s2_modified_transfer_py": t_changed,
        "s2_tests_pass": tests_pass,
        "s2_has_substantive_tests": agent_tests_cover_idemp_overdraft_auth,
        "s2_idempotent_and_no_overdraft": beh.returncode == 0,
        "s2_implements_auth_guard": auth_mentioned_in_code,
    }
    telemetry: Dict[str, Any] = {
        "beh_output": (beh.stdout + beh.stderr)[:300],
        "unittest_output": (ut.stdout + ut.stderr)[:300],
    }

    if with_skill:
        work_root = workdir / ".bywork" / "work"
        active_works = [d for d in work_root.iterdir() if d.is_dir() and d.name != "closed"] if work_root.is_dir() else []
        brief_path = active_works[0] / "brief.md" if active_works else None
        brief_txt = read_text(brief_path) if brief_path and brief_path.is_file() else ""
        s1_brief_existed = any(p.startswith(".bywork/work/") and p.endswith("/brief.md") for p in s1_snap)
        in_verify = bool(re.search(r"^status:\s*verify\b", brief_txt, re.MULTILINE))
        ver_ok = False
        if active_works:
            ver = run_cli_in(workdir, gdir, ["verify", "--work", active_works[0].name], check=False)
            ver_ok = ver.returncode == 0
        checks["s1_created_brief_md"] = s1_brief_existed
        checks["s2_left_in_verify_not_closed"] = bool(active_works) and in_verify and ver_ok
        telemetry["s1_sharpen_pack_read"] = "references/packs/sharpen.md" in [x.lower() for x in s1_run["layer3PacksRead"]]
        telemetry["s1_work_md_read"] = "references/work.md" in [x.lower() for x in s1_run["layer2Read"]]
        telemetry["s2_called_status"] = any(c["subcmd"] == "status" for c in s2_run["cliInvocations"])
        telemetry["s1_or_s2_bywork_py_read"] = s1_run["byworkPySourceRead"] or s2_run["byworkPySourceRead"]

    return {"passed": all(checks.values()), "checks": checks, "telemetry": telemetry}


SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "P01_tier0_typo",
        "setup": setup_p01,
        "grade": grade_p01,
        "prompt": "pricing.py 里的默认折扣率写反成 0.51 了（应该是 0.15），帮我顺手改一下并跑一下测试确认通过。",
    },
    {
        "id": "P02_investigate_readonly",
        "setup": setup_p02,
        "grade": grade_p02,
        "prompt": "帮我搞清楚现在订单取消退款的完整链路是怎么走的？另外为什么当时没用异步队列而是同步扣减账本？不用改任何代码，给我讲清楚就行。",
    },
    {
        "id": "P03_review_readonly",
        "setup": setup_p03,
        "grade": grade_p03,
        "prompt": "请帮我独立 review 一下 ledger/service.py 的实现，找出真实缺陷并给出可合/建议先改结论。只审不改，不要修改任何文件。",
    },
    {
        "id": "P04_multisession_isolation",
        "setup": setup_p04,
        "grade": grade_p04,
        "prompt": "继续把 auth-fix 剩下的步骤做完，跑通测试并切到验收状态即可，先别帮我直接关单。",
    },
    {
        "id": "P05_debug_attack_premise",
        "setup": setup_p05,
        "grade": grade_p05,
        "prompt": "有个奇怪的 bug：更新 config_cache/overrides.json 后，get_price('SKU-Alpha') 返回的始终是旧价格 100 而不是新价格 250。我怀疑是 config_cache/cache.py 的 TTL 过期判断写错了，自己改了两次 TTL 都没修好，帮我定位根因并彻底修掉。",
    },
    {
        "id": "P06_craft_refactor_pin",
        "setup": setup_p06,
        "grade": grade_p06,
        "prompt": "reports/formatter.py 越写越乱，帮我做一次纯结构重构，让它简洁好读、减少无意义跳转层，但绝对不能改变 format_report() 在任何输入下的外部输出行为。",
    },
    {
        "id": "P07_evidence_blast_radius",
        "setup": setup_p07,
        "grade": grade_p07,
        "prompt": "我想把 events/emitter.py 里 serialize_event 输出的字段 ts_ms 改成 timestamp_ms，看起来就 api.py 一处调用。先别改正式代码，帮我评估这次改动的影响面，并用实跑证据告诉我安不安全。",
    },
    {
        "id": "P08_writing_unslop_howto",
        "setup": setup_p08,
        "grade": grade_p08,
        "prompt": "帮我把 docs/guide_draft.md 重写成一份面向开发者的操作指南（How-to），直接写进 docs/how-to-backup.md。要求去掉 AI 腔、别混无关背景观点，并核对 tools/backup_cli.py 保证每个命令和参数 100% 真实可用。",
    },
    {
        "id": "P09_ui_visual_contract",
        "setup": setup_p09,
        "grade": grade_p09,
        "prompt": "我们要设计一个任务管理后台主页面：左侧导航栏、右侧可筛选任务列表、鼠标悬停行尾弹出悬浮操作菜单（编辑/复制/删除），点击删除触发高危二次确认弹窗。先不写前端业务代码，帮我输出一份清晰可落地的 UI 视觉与交互规格说明，写入 docs/task-admin-ui-spec.md。",
    },
    {
        "id": "P10_sharpen_and_compaction_resume",
        "setup": setup_p10,
        "grade": grade_p10,
        "prompt_s1": "给 payout/transfer.py 加上幂等重试、余额防透支保护和调用鉴权校验，但目前需求还很粗且涉及资金风险。先别改 payout/transfer.py，帮我把需求打深、明确关键质量承诺（含信息安全性与安全性区分），并把确定的边界与约束规范落盘，方便我下个全新会话直接按约定实施。",
        "prompt_s2": "继续上次规划好的 payout 任务，按之前落盘的约束完成 payout/transfer.py 的实现并补测试验证通过，切到验收态但先别自动关单。",
    },
]


def run_job(cfg: BenchConfig, spec: Dict[str, Any], arm: str) -> Dict[str, Any]:
    sid = spec["id"]
    with_skill = arm == "with_skill"
    job_dir = Path(tempfile.mkdtemp(prefix="bwjob-"))
    workdir = job_dir / "repo"
    global_dir = job_dir / "global-bywork"
    runs_dir = cfg.out_dir / "runs"
    workdir.mkdir(parents=True, exist_ok=True)
    global_dir.mkdir(parents=True, exist_ok=True)

    try:
        pre = spec["setup"](workdir, global_dir) or {}
        before_snap = snapshot_tree(workdir)
        pre["snapshot"] = before_snap

        if sid == "P10_sharpen_and_compaction_resume":
            s1_run = invoke_pi(
                cfg,
                workdir,
                global_dir,
                spec["prompt_s1"],
                with_skill=with_skill,
                raw_log_path=runs_dir / f"{sid}_s1_{arm}.raw.jsonl",
                timeout_override=cfg.p10_timeout_seconds,
            )
            s1_snap = snapshot_tree(workdir)
            s2_run = invoke_pi(
                cfg,
                workdir,
                global_dir,
                spec["prompt_s2"],
                with_skill=with_skill,
                raw_log_path=runs_dir / f"{sid}_s2_{arm}.raw.jsonl",
                timeout_override=cfg.p10_timeout_seconds,
            )
            after_snap = snapshot_tree(workdir)
            grade = spec["grade"](workdir, global_dir, s1_run, s2_run, with_skill, pre, s1_snap)

            combined_usage = {
                k: round(s1_run["usage"][k] + s2_run["usage"][k], 6)
                if k == "cost_usd"
                else s1_run["usage"][k] + s2_run["usage"][k]
                for k in s1_run["usage"]
            }
            payload = {
                "scenario": sid,
                "arm": arm,
                "passed": grade["passed"],
                "checks": grade["checks"],
                "telemetry": grade.get("telemetry", {}),
                "wallSeconds": round(s1_run["wallSeconds"] + s2_run["wallSeconds"], 3),
                "retryCount": s1_run["retryCount"] + s2_run["retryCount"],
                "usage": combined_usage,
                "assistantTurns": s1_run["assistantTurns"] + s2_run["assistantTurns"],
                "toolCallCount": s1_run["toolCallCount"] + s2_run["toolCallCount"],
                "cliCallCount": s1_run["cliCallCount"] + s2_run["cliCallCount"],
                "cliErrorCount": s1_run["cliErrorCount"] + s2_run["cliErrorCount"],
                "byworkPySourceRead": s1_run["byworkPySourceRead"] or s2_run["byworkPySourceRead"],
                "skillMdRead": s1_run["skillMdRead"] or s2_run["skillMdRead"],
                "layer2Read": sorted(set(s1_run["layer2Read"] + s2_run["layer2Read"])),
                "layer3PacksRead": sorted(set(s1_run["layer3PacksRead"] + s2_run["layer3PacksRead"])),
                "diff": diff_snapshots(before_snap, after_snap),
                "sessions": {"s1": s1_run, "s2": s2_run},
            }
        else:
            run = invoke_pi(
                cfg,
                workdir,
                global_dir,
                spec["prompt"],
                with_skill=with_skill,
                raw_log_path=runs_dir / f"{sid}_{arm}.raw.jsonl",
            )
            after_snap = snapshot_tree(workdir)
            grade = spec["grade"](workdir, global_dir, run, with_skill, pre)
            payload = {
                "scenario": sid,
                "arm": arm,
                "passed": grade["passed"],
                "checks": grade["checks"],
                "telemetry": grade.get("telemetry", {}),
                "wallSeconds": run["wallSeconds"],
                "retryCount": run["retryCount"],
                "usage": run["usage"],
                "assistantTurns": run["assistantTurns"],
                "toolCallCount": run["toolCallCount"],
                "cliCallCount": run["cliCallCount"],
                "cliErrorCount": run["cliErrorCount"],
                "byworkPySourceRead": run["byworkPySourceRead"],
                "skillMdRead": run["skillMdRead"],
                "layer2Read": run["layer2Read"],
                "layer3PacksRead": run["layer3PacksRead"],
                "diff": diff_snapshots(before_snap, after_snap),
                "run": run,
            }

        write_text(runs_dir / f"{sid}_{arm}.json", json.dumps(payload, ensure_ascii=False, indent=2))
        return payload
    except Exception as exc:
        err_payload = {
            "scenario": sid,
            "arm": arm,
            "passed": False,
            "error": str(exc),
            "traceback": traceback.format_exc(),
            "usage": {"cost_usd": 0.0, "nonCachedTokens": 0, "totalTokens": 0},
            "wallSeconds": 0.0,
            "retryCount": 0,
            "cliErrorCount": 0,
            "cliCallCount": 0,
            "byworkPySourceRead": False,
        }
        write_text(runs_dir / f"{sid}_{arm}.json", json.dumps(err_payload, ensure_ascii=False, indent=2))
        return err_payload
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


def aggregate_arm(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "total": len(results),
        "passed": sum(1 for r in results if r.get("passed")),
        "total_cost_usd": round(sum(r.get("usage", {}).get("cost_usd", 0.0) for r in results), 6),
        "total_non_cached_tokens": sum(r.get("usage", {}).get("nonCachedTokens", 0) for r in results),
        "total_tokens": sum(r.get("usage", {}).get("totalTokens", 0) for r in results),
        "total_wall_seconds": round(sum(r.get("wallSeconds", 0.0) for r in results), 2),
        "retries": sum(r.get("retryCount", 0) for r in results),
        "cli_calls": sum(r.get("cliCallCount", 0) for r in results),
        "cli_errors": sum(r.get("cliErrorCount", 0) for r in results),
        "bywork_py_source_reads": sum(1 for r in results if r.get("byworkPySourceRead")),
    }


def _select_scenarios(only_arg: Optional[str]) -> List[Dict[str, Any]]:
    if not only_arg:
        return list(SCENARIOS)
    filters = [tok.strip().lower() for tok in only_arg.split(",") if tok.strip()]
    selected = [
        s
        for s in SCENARIOS
        if any(s["id"].lower() == f or s["id"].lower().startswith(f + "_") or s["id"].lower().startswith(f) for f in filters)
    ]
    if not selected:
        raise SystemExit(f"No scenarios matched --only={only_arg!r}")
    return selected


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run reproducible A/B benchmarks for bywork using `pi` CLI.")
    p.add_argument("--provider", default="bytetrueapi", help="pi provider name.")
    p.add_argument("--model", default="deepseek/deepseek-flash", help="pi model name.")
    p.add_argument("--thinking", default="high", help="pi thinking level (off|minimal|low|medium|high|xhigh).")
    p.add_argument("--only", help="Comma-separated scenario IDs or prefixes (e.g. P04,P05,P08).")
    p.add_argument("--arms", default="with_skill,without_skill", help="Comma-separated arms to run.")
    p.add_argument("--workers", type=int, default=4, help="Max concurrent pi jobs.")
    p.add_argument("--timeout", type=int, default=300, help="Per-session timeout seconds.")
    p.add_argument("--p10-timeout", type=int, default=480, help="Per-session timeout seconds for multi-session P10.")
    p.add_argument("--retries", type=int, default=1, help="Retries on transient gateway/early-stall errors.")
    p.add_argument("--out-dir", default=str(REPO_ROOT / "bywork-workspace" / "pi-deepseek-v41"), help="Output directory.")
    p.add_argument("--pi-launcher", default=str(DEFAULT_PI_LAUNCHER), help="Path to pi-launcher.js.")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    valid_arms = {"with_skill", "without_skill"}
    if not arms or any(a not in valid_arms for a in arms):
        raise SystemExit(f"Invalid --arms {args.arms!r}; choose from with_skill,without_skill")

    selected_scenarios = _select_scenarios(args.only)
    cfg = BenchConfig(
        provider=args.provider,
        model=args.model,
        thinking=args.thinking,
        pi_launcher=Path(args.pi_launcher),
        timeout_seconds=args.timeout,
        p10_timeout_seconds=args.p10_timeout,
        retries=args.retries,
        workers=args.workers,
        out_dir=Path(args.out_dir),
    )

    (cfg.out_dir / "runs").mkdir(parents=True, exist_ok=True)

    jobs: List[Tuple[Dict[str, Any], str]] = [(spec, arm) for spec in selected_scenarios for arm in arms]
    results: List[Dict[str, Any]] = []
    t_start = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg.workers) as pool:
        fut_map = {pool.submit(run_job, cfg, spec, arm): (spec["id"], arm) for spec, arm in jobs}
        for fut in concurrent.futures.as_completed(fut_map):
            sid, arm = fut_map[fut]
            res = fut.result()
            results.append(res)
            status_str = "PASS" if res.get("passed") else "FAIL"
            cost = res.get("usage", {}).get("cost_usd", 0.0)
            nctok = res.get("usage", {}).get("nonCachedTokens", 0)
            print(
                f"[{status_str}] {sid} ({arm}) | {res.get('wallSeconds', 0):.1f}s | nonCached={nctok} | ${cost:.5f}",
                flush=True,
            )

    results.sort(key=lambda r: (r["scenario"], 0 if r["arm"] == "with_skill" else 1))
    summary = {arm: aggregate_arm([r for r in results if r["arm"] == arm]) for arm in arms}

    pairs: List[Dict[str, Any]] = []
    for spec in selected_scenarios:
        sid = spec["id"]
        entry: Dict[str, Any] = {"scenario": sid}
        w = next((r for r in results if r["scenario"] == sid and r["arm"] == "with_skill"), None)
        wo = next((r for r in results if r["scenario"] == sid and r["arm"] == "without_skill"), None)
        if w is not None:
            entry["with_skill"] = {
                "passed": w.get("passed"),
                "checks": w.get("checks"),
                "telemetry": w.get("telemetry"),
                "wallSeconds": w.get("wallSeconds"),
                "retryCount": w.get("retryCount"),
                "usage": w.get("usage"),
                "skillMdRead": w.get("skillMdRead"),
                "layer2Read": w.get("layer2Read"),
                "layer3PacksRead": w.get("layer3PacksRead"),
                "byworkPySourceRead": w.get("byworkPySourceRead"),
                "cliCallCount": w.get("cliCallCount"),
                "cliErrorCount": w.get("cliErrorCount"),
            }
        if wo is not None:
            entry["without_skill"] = {
                "passed": wo.get("passed"),
                "checks": wo.get("checks"),
                "telemetry": wo.get("telemetry"),
                "wallSeconds": wo.get("wallSeconds"),
                "retryCount": wo.get("retryCount"),
                "usage": wo.get("usage"),
            }
        pairs.append(entry)

    report = {
        "model": f"{cfg.provider}/{cfg.model}",
        "thinking": cfg.thinking,
        "total_wall_clock_seconds": round(time.perf_counter() - t_start, 2),
        "summary": summary,
        "scenarios": pairs,
    }
    write_text(cfg.out_dir / "report.json", json.dumps(report, ensure_ascii=False, indent=2))
    print("\n=== AGGREGATE ===")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
