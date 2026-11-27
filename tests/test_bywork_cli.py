#!/usr/bin/env python3
"""Comprehensive automated CLI tests and v3 regression suite for skills/bywork/scripts/bywork.py."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parent.parent
CLI_DIR = REPO_ROOT / "skills" / "bywork" / "scripts"
CLI_PATH = CLI_DIR / "bywork.py"
TODAY = date.today().isoformat()

if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))
import bywork  # noqa: E402


def _replace_section_comment(text: str, heading: str, body_text: str) -> str:
    """Replace the HTML comment placeholder under `## <heading>` with substantive text."""
    lines = text.splitlines()
    out: list[str] = []
    in_target = False
    replaced = False
    target_hdr = f"## {heading}".lower()
    for line in lines:
        if line.strip().lower() == target_hdr:
            in_target = True
            out.append(line)
            continue
        if in_target and line.startswith("## "):
            in_target = False
        if in_target and not replaced and line.strip().startswith("<!--"):
            out.append(body_text)
            replaced = True
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def fill_note_sections(path: Path, values: dict[str, str]) -> None:
    text = path.read_text(encoding="utf-8")
    for heading, content in values.items():
        text = _replace_section_comment(text, heading, content)
    path.write_text(text, encoding="utf-8")


class ByworkCLITestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.workspace = self.root / "project"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.global_dir = self.root / "global-bywork"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(
        self,
        args: list[str],
        cwd: Path | None = None,
        expect_ok: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["BYWORK_GLOBAL_DIR"] = str(self.global_dir)
        env["PYTHONUTF8"] = "1"
        proc = subprocess.run(
            [sys.executable, str(CLI_PATH), *args],
            cwd=str(cwd or self.workspace),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if expect_ok and proc.returncode != 0:
            self.fail(
                f"CLI failed unexpectedly ({proc.returncode}): {' '.join(args)}\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        if not expect_ok and proc.returncode == 0:
            self.fail(
                f"CLI succeeded unexpectedly: {' '.join(args)}\nSTDOUT:\n{proc.stdout}"
            )
        return proc

    def test_init_local_ignore_anchor_and_global(self) -> None:
        proc = self.run_cli(["init", "--ignore-work", "--print-anchor"])
        bywork_dir = self.workspace / ".bywork"
        self.assertTrue(bywork_dir.is_dir())
        gitignore = bywork_dir / ".gitignore"
        self.assertTrue(gitignore.is_file())
        self.assertIn("work/", gitignore.read_text(encoding="utf-8"))
        self.assertIn("AGENTS.md / CLAUDE.md", proc.stdout)

        # CRLF in existing .gitignore does not duplicate or leave stray \r before work/
        gitignore.write_bytes(b"*.tmp\r\n")
        self.run_cli(["init", "--ignore-work"])
        raw_gi = gitignore.read_bytes()
        self.assertNotIn(b"\r", raw_gi)
        self.assertEqual(raw_gi.decode("utf-8").splitlines(), ["*.tmp", "work/"])

        # Idempotent repeat does not duplicate work/
        self.run_cli(["init", "--ignore-work"])
        self.assertEqual(gitignore.read_text(encoding="utf-8").splitlines().count("work/"), 1)

        # Global init respects BYWORK_GLOBAL_DIR
        self.run_cli(["init", "--global"])
        self.assertTrue(self.global_dir.is_dir())
        self.run_cli(["verify"])

    def test_single_work_lifecycle_and_relay_card(self) -> None:
        proc = self.run_cli(["work", "new", "fix-parser", "--title", "修复解析器编码问题"])
        brief_path = self.workspace / ".bywork" / "work" / "fix-parser" / "brief.md"
        self.assertTrue(brief_path.is_file())
        self.assertIn("=== WORK: fix-parser [single | clarify] ===", proc.stdout)

        fill_note_sections(
            brief_path,
            {
                "Goal": "- 修复流式解码 UTF-8 多字节截断问题",
                "Boundaries": "- 仅修改解码器模块\n- 不破坏既有同步 API",
                "Locked Decisions": "- 必须保持 UTF-8 跨平台兼容\n- 不引入第三方解析依赖",
                "Acceptance": "- unittest 解析边界用例全过",
            },
        )
        text = brief_path.read_text(encoding="utf-8").replace(
            "- [ ] Confirm boundaries, constraints, and acceptance with the user",
            "- [x] 添加 UTF-8 回归测试\n- [x] 修复流式解码边界",
        )
        brief_path.write_text(text, encoding="utf-8")

        act = self.run_cli(["work", "next", "fix-parser", "--to", "active"])
        self.assertIn("Boundaries:", act.stdout)
        self.assertIn("仅修改解码器模块", act.stdout)
        self.assertIn("必须保持 UTF-8 跨平台兼容", act.stdout)
        self.assertIn("ALL STEPS DONE", act.stdout)
        self.assertIn("--to verify", act.stdout)

        st_json = json.loads(self.run_cli(["status", "--json"]).stdout)
        self.assertEqual(len(st_json["active_works"]), 1)
        self.assertEqual(st_json["active_works"][0]["id"], "fix-parser")

        paused = self.run_cli(["work", "next", "fix-parser", "--to", "paused"])
        self.assertIn("[single | paused]", paused.stdout)
        self.run_cli(["work", "next", "fix-parser", "--to", "active"])

        ver = self.run_cli(["work", "next", "fix-parser", "--to", "verify"])
        self.assertIn("[single | verify]", ver.stdout)
        self.assertIn("--to closed", ver.stdout)

        closed = self.run_cli(["work", "next", "fix-parser", "--to", "closed"])
        closed_dir = self.workspace / ".bywork" / "work" / "closed" / f"{TODAY}-fix-parser"
        self.assertTrue(closed_dir.is_dir())
        self.assertFalse((self.workspace / ".bywork" / "work" / "fix-parser").exists())
        self.assertIn("Closed work 'fix-parser'", closed.stdout)
        self.run_cli(["verify"])

        st_after = self.run_cli(["status"])
        self.assertIn("closed_works=1", st_after.stdout)

    def test_multi_stage_preserves_locked_design_backwards_jump_and_upgrade(self) -> None:
        self.run_cli(
            [
                "work",
                "new",
                "launch-whitepaper",
                "--title",
                "行业白皮书发布计划",
                "--stages",
                "research,draft,publish",
            ]
        )
        wdir = self.workspace / ".bywork" / "work" / "launch-whitepaper"
        brief_path = wdir / "brief.md"
        stage1_path = wdir / "stages" / "01-research.md"
        stage2_path = wdir / "stages" / "02-draft.md"
        stage3_path = wdir / "stages" / "03-publish.md"
        self.assertTrue(stage3_path.is_file())

        fill_note_sections(
            brief_path,
            {
                "Goal": "- 发布经一手校验的行业白皮书",
                "Boundaries": "- 排除未公开客户数据",
                "Locked Decisions": "- 只引用经过一手的实测数据",
                "Acceptance": "- 三阶段检查项与外审全绿",
            },
        )
        for stp in (stage1_path, stage2_path):
            fill_note_sections(
                stp,
                {
                    "Locked Design": "- 遵循统一数据口径",
                    "Exit Criteria": "- 通过双人复核",
                    "Steps": "- [ ] 完成阶段任务",
                },
            )
        fill_note_sections(
            stage3_path,
            {
                "Locked Design": "- 仅导出单文件 Markdown 与静态 PDF，不使用交互式外链\n- 保留中文术语表附录",
                "Exit Criteria": "- 外部审核员确认数据引用无误",
                "Steps": "- [x] 导出静态 PDF 与发布包",
            },
        )

        self.run_cli(["work", "next", "launch-whitepaper", "--to", "active"])
        self.run_cli(["work", "next", "launch-whitepaper", "--stage", "02"])
        sw3 = self.run_cli(["work", "next", "launch-whitepaper", "--stage", "publish"])

        self.assertIn("Stage: 03/03 (publish)", sw3.stdout)
        self.assertIn("只引用经过一手的实测数据", sw3.stdout)
        self.assertIn("仅导出单文件 Markdown 与静态 PDF", sw3.stdout)
        self.assertIn("外部审核员确认数据引用无误", sw3.stdout)
        self.run_cli(["verify"])

        # Backwards jump from complete Stage 03 -> Stage 02 (incomplete) keeps 03 done; then incomplete 02 -> 01 reverts 02 to pending
        self.run_cli(["work", "next", "launch-whitepaper", "--stage", "02"])
        self.assertIn("status: done", stage3_path.read_text(encoding="utf-8"))
        self.run_cli(["work", "next", "launch-whitepaper", "--stage", "01"])
        self.assertIn("status: pending", stage2_path.read_text(encoding="utf-8"))
        self.assertIn("- [ ] Stage 02 (draft):", brief_path.read_text(encoding="utf-8"))

        # Test seamless upgrade: single -> multi creates 01-initial + 02-rollout (or --current-name)
        self.run_cli(["work", "new", "growing-task"])
        gbrief = self.workspace / ".bywork" / "work" / "growing-task" / "brief.md"
        gbrief.write_text(
            gbrief.read_text(encoding="utf-8").replace(
                "- [ ] Confirm boundaries, constraints, and acceptance with the user",
                "- [x] Complete initial prototype",
            ),
            encoding="utf-8",
        )
        up_def = self.run_cli(["work", "new", "growing-default"])
        _ = up_def
        self.run_cli(["work", "next", "growing-default", "--add-stage", "phase-two"])
        self.assertTrue((self.workspace / ".bywork" / "work" / "growing-default" / "stages" / "01-initial.md").is_file())
        self.assertTrue((self.workspace / ".bywork" / "work" / "growing-default" / "stages" / "02-phase-two.md").is_file())

        up = self.run_cli(
            ["work", "next", "growing-task", "--add-stage", "rollout", "--current-name", "foundation"]
        )
        st1 = self.workspace / ".bywork" / "work" / "growing-task" / "stages" / "01-foundation.md"
        st2 = self.workspace / ".bywork" / "work" / "growing-task" / "stages" / "02-rollout.md"
        self.assertTrue(st1.is_file())
        self.assertTrue(st2.is_file())
        self.assertIn("Complete initial prototype", st1.read_text(encoding="utf-8"))
        self.assertIn("status: active", st1.read_text(encoding="utf-8"))
        self.assertIn("status: pending", st2.read_text(encoding="utf-8"))
        self.assertIn("[multi | clarify]", up.stdout)

        # Duplicate stage slug on multi-stage is rejected
        dup = self.run_cli(["work", "next", "growing-task", "--add-stage", "rollout"], expect_ok=False)
        self.assertIn("already exists", dup.stderr)

        # Close multi-stage work marks remaining active stage done and checks roadmap box
        self.run_cli(["work", "next", "growing-task", "--to", "closed"])
        closed_grow = self.workspace / ".bywork" / "work" / "closed" / f"{TODAY}-growing-task"
        self.assertIn("status: done", (closed_grow / "stages" / "01-foundation.md").read_text(encoding="utf-8"))
        self.assertIn("- [x] Stage 01 (foundation):", (closed_grow / "brief.md").read_text(encoding="utf-8"))
        self.run_cli(["verify"])

    def test_work_next_rejects_malformed_markdown_and_bad_stages(self) -> None:
        self.assertIn(
            "non-empty",
            self.run_cli(["work", "new", "bad-stages", "--stages", ""], expect_ok=False).stderr,
        )
        self.assertIn(
            "Duplicate stage slugs",
            self.run_cli(["work", "new", "dup-stages", "--stages", "a,a"], expect_ok=False).stderr,
        )

        self.run_cli(["work", "new", "broken-work"])
        brief_path = self.workspace / ".bywork" / "work" / "broken-work" / "brief.md"
        text = brief_path.read_text(encoding="utf-8").replace("## Acceptance", "## NotesExtra")
        brief_path.write_text(text, encoding="utf-8")

        fail_proc = self.run_cli(["work", "next", "broken-work", "--to", "active"], expect_ok=False)
        self.assertIn("Missing required section '## Acceptance'", fail_proc.stderr)
        self.assertIn("status: clarify", brief_path.read_text(encoding="utf-8"))

        brief_path.write_text("no frontmatter here\n", encoding="utf-8")
        fail_fm = self.run_cli(["work", "next", "broken-work", "--to", "active"], expect_ok=False)
        self.assertIn("Missing opening YAML frontmatter", fail_fm.stderr)

    def test_note_new_audit_only_stopwords_and_reason_enforcement(self) -> None:
        # --audit-only must not create directories or files when scanning empty workspace
        dry = self.run_cli(
            [
                "note",
                "new",
                "active",
                "decision",
                "use-sqlite",
                "--summary",
                "Use SQLite for local index",
                "--audit-only",
            ]
        )
        self.assertIn("No overlapping", dry.stdout)
        self.assertFalse((self.workspace / ".bywork").exists())

        fail_rej = self.run_cli(["note", "new", "rejected", "decision", "bad-idea"], expect_ok=False)
        self.assertIn("--reason", fail_rej.stderr)

        self.run_cli(
            [
                "note",
                "new",
                "active",
                "decision",
                "sqlite-local-index",
                "--title",
                "本地索引沿用 SQLite",
                "--summary",
                "本地索引使用 SQLite 避免分析库体积暴涨",
                "--tags",
                "storage,sqlite,index",
            ]
        )
        fill_note_sections(
            self.workspace / ".bywork" / "notes" / "active" / "decision" / f"{TODAY}-sqlite-local-index.md",
            {
                "Why": "桌面包需控制离线安装体积与冷启动时延。",
                "Conclusion": "本地索引继续沿用 SQLite。",
                "Alternatives considered": "DuckDB：安装体积显著增大且冷启动较慢。",
                "Tradeoffs & Revisit": "牺牲复杂 OLAP 性能；若未来单库超 50GB 再重访。",
            },
        )
        self.run_cli(
            [
                "note",
                "new",
                "active",
                "boundary",
                "no-ui-db-access",
                "--summary",
                "UI 层禁止直连本地数据库",
                "--tags",
                "architecture,boundary",
            ]
        )
        fill_note_sections(
            self.workspace / ".bywork" / "notes" / "active" / "boundary" / f"{TODAY}-no-ui-db-access.md",
            {
                "Rule": "渲染层不直接读取数据库文件，统一经服务层接口查询。",
                "Why": "防止跨进程写锁竞争与连接泄漏。",
                "Revisit trigger": "切换到独立后台守护进程后可重访。",
            },
        )
        self.run_cli(
            [
                "note",
                "new",
                "active",
                "lesson",
                "windows-cp1252-trap",
                "--summary",
                "Windows 未开 UTF-8 模式会导致 read_text 解码失败",
            ]
        )
        fill_note_sections(
            self.workspace / ".bywork" / "notes" / "active" / "lesson" / f"{TODAY}-windows-cp1252-trap.md",
            {
                "Pitfall": "Windows 下未指定 encoding 时读取中文笔记抛编码异常。",
                "Root cause": "系统区域编码非 UTF-8。",
                "Guardrail": "统一设置 PYTHONUTF8=1 并显式 encoding='utf-8'。",
            },
        )
        self.run_cli(
            [
                "note",
                "new",
                "open",
                "context",
                "vendor-rate-limit",
                "--summary",
                "合作方接口实际限流 30 req/min（未写入文档）",
            ]
        )

        # Overlapping note via --audit-only spots overlap without creating orphan file
        audit_dry = self.run_cli(
            [
                "note",
                "new",
                "rejected",
                "decision",
                "duckdb-local-index",
                "--title",
                "否决改用 DuckDB 做本地索引",
                "--summary",
                "DuckDB 会让包体积增加 45MB 且冷启动慢 3 倍",
                "--tags",
                "storage,index",
                "--audit-only",
            ]
        )
        self.assertIn("[AUDIT] Potential overlapping", audit_dry.stdout)
        self.assertIn("sqlite-local-index.md", audit_dry.stdout)
        rej_path = self.workspace / ".bywork" / "notes" / "rejected" / "decision" / f"{TODAY}-duckdb-local-index.md"
        self.assertFalse(rej_path.exists())

        # Stopword-only similarity should NOT falsely match unrelated active notes
        unrelated = self.run_cli(
            [
                "note",
                "new",
                "active",
                "context",
                "oauth-token-ttl",
                "--title",
                "Use the token for this note decision",
                "--summary",
                "我们采用新的问题方案进行记录",
                "--audit-only",
            ]
        )
        self.assertIn("No overlapping", unrelated.stdout)

        self.run_cli(["verify"])

    def test_note_move_open_active_rejected_and_archive_sealing(self) -> None:
        self.run_cli(
            [
                "note",
                "new",
                "open",
                "decision",
                "old-cache-policy",
                "--summary",
                "采用内存 LRU 缓存",
            ]
        )
        open_path = self.workspace / ".bywork" / "notes" / "open" / "decision" / f"{TODAY}-old-cache-policy.md"
        fill_note_sections(
            open_path,
            {
                "Why": "高频热点读取延迟高。",
                "Proposal": "采用内存 LRU 缓存。",
                "Alternatives considered": "Redis：单机进程无必要引入额外进程。",
                "Tradeoffs & Revisit": "占用部分堆内存；容量不足时重构。",
            },
        )

        # --superseded-by rejected unless target_status == archived
        self.assertIn(
            "only be used when target status is 'archived'",
            self.run_cli(
                ["note", "move", str(open_path), "active", "--superseded-by", str(open_path)],
                expect_ok=False,
            ).stderr,
        )

        blk = self.run_cli(["note", "move", str(open_path), "archived"], expect_ok=False)
        self.assertIn("Only 'active' notes can be archived", blk.stderr)

        # open -> active converts ## Proposal -> ## Conclusion
        self.run_cli(["note", "move", str(open_path), "active"])
        active_old = self.workspace / ".bywork" / "notes" / "active" / "decision" / f"{TODAY}-old-cache-policy.md"
        self.assertTrue(active_old.is_file())
        self.assertIn("## Conclusion", active_old.read_text(encoding="utf-8"))
        self.assertNotIn("## Proposal", active_old.read_text(encoding="utf-8"))

        # Test active -> open preserves fenced code block headings and converts outer ## Conclusion -> ## Proposal
        txt = active_old.read_text(encoding="utf-8") + "\n```markdown\n## Conclusion\ninside fence\n```\n"
        active_old.write_text(txt, encoding="utf-8")
        self.run_cli(["note", "move", str(active_old), "open"])
        reopened = open_path.read_text(encoding="utf-8")
        self.assertIn("## Proposal", reopened)
        self.assertIn("```markdown\n## Conclusion\ninside fence\n```", reopened)

        # Move open -> rejected -> active (with ## 方案 heading inside open -> active test)
        self.run_cli(["note", "move", str(open_path), "rejected", "--reason", "暂缓试验"])
        rej_old = self.workspace / ".bywork" / "notes" / "rejected" / "decision" / f"{TODAY}-old-cache-policy.md"
        self.assertTrue(rej_old.is_file())
        self.run_cli(["note", "move", str(rej_old), "active"])
        self.assertIn("## Conclusion", active_old.read_text(encoding="utf-8"))

        # Create superseding active note and referrer note
        self.run_cli(["note", "new", "active", "decision", "new-tiered-cache", "--summary", "采用分层磁盘+内存缓存"])
        active_new = self.workspace / ".bywork" / "notes" / "active" / "decision" / f"{TODAY}-new-tiered-cache.md"
        fill_note_sections(
            active_new,
            {
                "Why": "纯内存上限受限。",
                "Conclusion": "采用分层磁盘加内存缓存。",
                "Alternatives considered": "纯 LRU 易触达内存预算。",
                "Tradeoffs & Revisit": "磁盘清理增加少量后台 I/O。",
            },
        )
        self.run_cli(["note", "new", "active", "lesson", "cache-oom-lesson", "--summary", "LRU 缓存未设上限导致 OOM"])
        referrer = self.workspace / ".bywork" / "notes" / "active" / "lesson" / f"{TODAY}-cache-oom-lesson.md"
        fill_note_sections(
            referrer,
            {
                "Pitfall": f"旧缓存触发 OOM，见 [old cache](../decision/{TODAY}-old-cache-policy.md)。",
                "Root cause": "未限制淘汰容量。",
                "Guardrail": "统一迁移到分层限额缓存。",
            },
        )

        arch_proc = self.run_cli(
            ["note", "move", str(active_old), "archived", "--superseded-by", str(active_new)]
        )
        archived_old = self.workspace / ".bywork" / "notes" / "archived" / "decision" / f"{TODAY}-old-cache-policy.md"
        self.assertTrue(archived_old.is_file())
        self.assertIn("[LINK AUDIT]", arch_proc.stdout)

        manifest_path = self.workspace / ".bywork" / "notes" / "archived" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        key = f"decision/{TODAY}-old-cache-policy.md"
        self.assertEqual(manifest["entries"][key]["sha256"], bywork.sha256_file(archived_old))

        # Archive SHA-256 survives CRLF checkout conversion on Windows
        crlf_bytes = archived_old.read_bytes().replace(b"\n", b"\r\n")
        archived_old.write_bytes(crlf_bytes)
        self.assertEqual(manifest["entries"][key]["sha256"], bywork.sha256_file(archived_old))

        new_text = active_new.read_text(encoding="utf-8")
        self.assertIn(f"../../archived/decision/{TODAY}-old-cache-policy.md", new_text)
        self.assertIn(f"updated: {TODAY}", new_text)

        fail_link = self.run_cli(["verify"], expect_ok=False)
        self.assertIn("Broken relative link", fail_link.stderr)

        referrer.write_text(
            referrer.read_text(encoding="utf-8").replace(
                f"../decision/{TODAY}-old-cache-policy.md",
                f"../../archived/decision/{TODAY}-old-cache-policy.md",
            ),
            encoding="utf-8",
        )
        self.run_cli(["verify"])

        # Cannot move out of archived
        self.assertIn("frozen", self.run_cli(["note", "move", str(archived_old), "active"], expect_ok=False).stderr)

        # Tampering fails verify
        archived_old.write_text(archived_old.read_text(encoding="utf-8") + "\ntampered\n", encoding="utf-8")
        self.assertIn("SHA-256 mismatch", self.run_cli(["verify"], expect_ok=False).stderr)

        archived_old.unlink()
        self.assertIn("missing on disk", self.run_cli(["verify"], expect_ok=False).stderr)

    def test_v3_regressions_yaml_paths_relay_verify_and_closed_links(self) -> None:
        # 1. Single-pass YAML unescape preserves Windows paths like C:\notes\temp, plus | and > blocks and empty tags:
        fm_text = (
            "---\n"
            'title: "C:\\\\notes\\\\temp\\\\file"\n'
            "status: active\n"
            "kind: context\n"
            "summary: >\n"
            "  first line\n"
            "  second line\n"
            "tags:\n"
            "reason: |\n"
            "  line a\n"
            "  line b\n"
            f"created: {TODAY}\n"
            f"updated: {TODAY}\n"
            "---\n\nbody\n"
        )
        fm, _ = bywork.parse_frontmatter(fm_text)
        self.assertEqual(fm["title"], r"C:\notes\temp\file")
        self.assertEqual(fm["summary"], "first line second line")
        self.assertEqual(fm["tags"], [])
        self.assertEqual(fm["reason"], "line a\nline b")

        # 2. find_local_root skips global_dir; resolve_root_arg ignores unrelated project notes/ folder
        fake_home = self.root / "fake-home"
        home_bywork = fake_home / ".bywork"
        (home_bywork / "notes" / "active").mkdir(parents=True, exist_ok=True)
        subdir = fake_home / "projects" / "app"
        subdir.mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {"BYWORK_GLOBAL_DIR": str(home_bywork)}):
            self.assertIsNone(bywork.find_local_root(subdir))

        unrelated_repo = self.root / "repo-with-notes"
        (unrelated_repo / "notes").mkdir(parents=True, exist_ok=True)
        self.assertEqual(bywork.resolve_root_arg(str(unrelated_repo)), unrelated_repo / ".bywork")

        # 3. Verify catches empty active sections, untouched placeholder, bad dates, id mismatch, bad tags, stage desync,
        #    while ignoring inline code links / tilde fences and resolving <path> "title" links
        self.run_cli(["init"])
        notes_dir = self.workspace / ".bywork" / "notes"
        bad = notes_dir / "active" / "decision" / f"{TODAY}-bad-active.md"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text(
            "---\n"
            "title: Bad\n"
            "status: active\n"
            "kind: decision\n"
            "summary: Bad note\n"
            'tags: "not-a-list"\n'
            "created: 2026-02-30\n"
            f"updated: {TODAY}\n"
            "---\n\n"
            "## Why\n<!-- comment only -->\n\n"
            "## Conclusion\nDone.\n\n"
            "## Alternatives considered\n- None — document real rejected options here.\n\n"
            "## Tradeoffs & Revisit\nCost ok.\n",
            encoding="utf-8",
        )
        ver_err = self.run_cli(["verify"], expect_ok=False).stderr
        self.assertIn("Invalid 'created' date", ver_err)
        self.assertIn("must be a list", ver_err)
        self.assertIn("cannot be empty or comment-only", ver_err)
        self.assertIn("Replace untouched placeholder", ver_err)
        bad.unlink()

        # Verify code links inside `...` / ~~~ are ignored, and <...> "title" resolves cleanly
        good_target = notes_dir / "active" / "lesson" / f"{TODAY}-ref.md"
        good_target.parent.mkdir(parents=True, exist_ok=True)
        good_target.write_text(
            f"---\ntitle: Ref\nstatus: active\nkind: lesson\nsummary: s\ntags: [t]\ncreated: {TODAY}\nupdated: {TODAY}\n---\n\n"
            "## Pitfall\np\n\n## Root cause\nr\n\n## Guardrail\n"
            "Ignore `[bad](missing.md)` and:\n~~~\n[bad2](missing.md)\n~~~\n"
            f"Valid: [ok](<{TODAY}-ref.md> \"title\").\n",
            encoding="utf-8",
        )
        self.run_cli(["verify"])

        # Closed work exempts external drifted links (like deleted src file) while checking internal stage links
        gone_file = self.workspace / "src" / "gone.py"
        gone_file.parent.mkdir(parents=True, exist_ok=True)
        gone_file.write_text("# temp\n", encoding="utf-8")
        self.run_cli(["work", "new", "closed-link-test"])
        cl_brief = self.workspace / ".bywork" / "work" / "closed-link-test" / "brief.md"
        fill_note_sections(
            cl_brief,
            {
                "Goal": "- Fix bug [gone](../../../src/gone.py)",
                "Boundaries": "- None",
                "Locked Decisions": "- Keep minimal",
                "Acceptance": "- Pass",
            },
        )
        self.run_cli(["work", "next", "closed-link-test", "--to", "closed"])
        gone_file.unlink()
        self.run_cli(["verify"])

        # Relay card echoes up to 8 bullets, preserves multi-line bullets, warns on 9+, skips corrupt work without KeyError
        self.run_cli(["work", "new", "relay-rich"])
        r_brief = self.workspace / ".bywork" / "work" / "relay-rich" / "brief.md"
        dec_items = "\n".join(f"- Constraint {i}\n  with continuation" for i in range(1, 11))
        fill_note_sections(
            r_brief,
            {
                "Goal": "- Test relay richness",
                "Boundaries": "- Stay inside module A",
                "Locked Decisions": dec_items,
                "Acceptance": "- Verified",
            },
        )
        corrupt_dir = self.workspace / ".bywork" / "work" / "Not_Valid_Slug"
        corrupt_dir.mkdir(parents=True, exist_ok=True)
        (corrupt_dir / "brief.md").write_text("---\nfoo: bar\n---\n\n## Goal\nx\n", encoding="utf-8")

        st_out = self.run_cli(["status"])
        self.assertIn("Constraint 8 with continuation", st_out.stdout)
        self.assertIn("[TRUNCATED] +2 more", st_out.stdout)
        self.assertIn("[WARNINGS]", st_out.stdout)
        self.assertIn("Inspect workspace", st_out.stdout)

        # Mutually exclusive --global and --root
        self.run_cli(["status", "--global", "--root", str(self.workspace)], expect_ok=False)

    def test_global_scope_isolation_and_discovery(self) -> None:
        self.run_cli(["note", "new", "--global", "active", "context", "personal-style", "--summary", "全局偏好"])
        g_note = self.global_dir / "notes" / "active" / "context" / f"{TODAY}-personal-style.md"
        fill_note_sections(
            g_note,
            {
                "Premise": "默认采用 UTF-8 与简洁中文回复。",
                "Impact": "跨项目通用工具无需重复说明。",
                "Source & Validity": "用户长期偏好，变更时更新。",
            },
        )
        self.run_cli(["verify", "--global"])

        self.run_cli(["init"])
        st = self.run_cli(["status"])
        self.assertIn("Global (", st.stdout)
        self.assertIn("notes active=1", st.stdout)

        nested = self.workspace / "sub" / "deep"
        nested.mkdir(parents=True, exist_ok=True)
        self.run_cli(["work", "new", "from-subdir"], cwd=nested)
        self.assertTrue((self.workspace / ".bywork" / "work" / "from-subdir" / "brief.md").is_file())

    def test_v31_stage_handoff_pause_link_hint_and_roadmap_formats(self) -> None:
        # 1. Multi-stage handoff allows unexpanded ## Steps on newly activated Stage 02 (both 1-step & 2-step + verify),
        #    while still blocking empty brief on --to active, skipping unexpanded Stage 02 forward, or entering --to verify.
        self.run_cli(["work", "new", "handoff-demo", "--stages", "parse,export,strict"])
        wdir = self.workspace / ".bywork" / "work" / "handoff-demo"
        brief_path = wdir / "brief.md"
        st1 = wdir / "stages" / "01-parse.md"
        st2 = wdir / "stages" / "02-export.md"
        st3 = wdir / "stages" / "03-strict.md"

        # Transitioning clarify -> active with empty brief sections must fail cleanly without mutating status
        empty_act = self.run_cli(["work", "next", "handoff-demo", "--to", "active"], expect_ok=False)
        self.assertIn("Cannot transition 'handoff-demo' to 'active'", empty_act.stderr)
        self.assertIn("status: clarify", brief_path.read_text(encoding="utf-8"))

        fill_note_sections(
            brief_path,
            {
                "Goal": "- Ship 3-stage parser/exporter/validator",
                "Boundaries": "- Stdlib only",
                "Locked Decisions": "- Exit code 2 on strict errors",
                "Acceptance": "- All 3 stages verified",
            },
        )
        # Fill Locked Design & Exit Criteria for all stages, but intentionally leave Stage 02 & 03 ## Steps unexpanded!
        fill_note_sections(
            st1,
            {
                "Locked Design": "- Integer minor units",
                "Exit Criteria": "- Parser unit tests pass",
            },
        )
        st1.write_text(
            st1.read_text(encoding="utf-8").replace(
                "- [ ] Confirm concrete steps for this stage", "- [x] Implement parser\n- [x] Add parser tests"
            ),
            encoding="utf-8",
        )
        for stp in (st2, st3):
            fill_note_sections(
                stp,
                {
                    "Locked Design": "- Deterministic output format",
                    "Exit Criteria": "- Output tests pass",
                },
            )

        self.run_cli(["work", "next", "handoff-demo", "--to", "active"])

        # Atomic 1-step handoff: --stage 02 --to paused succeeds with Stage 02 Steps still comment-only
        handoff = self.run_cli(["work", "next", "handoff-demo", "--stage", "02", "--to", "paused"])
        self.assertIn("[multi | paused]", handoff.stdout)
        self.assertIn("0/0 steps defined (unexpanded)", handoff.stdout)
        self.assertIn("Paused at stage boundary", handoff.stdout)
        self.run_cli(["verify"])

        # Resuming to active while Stage 02 Steps are still unexpanded also passes verify and shows expand guidance
        resumed = self.run_cli(["work", "next", "handoff-demo", "--to", "active"])
        self.assertIn("Expand ## Steps in", resumed.stdout)
        self.run_cli(["verify"])

        # Two-step pause after unexpanded stage activation also succeeds
        self.run_cli(["work", "next", "handoff-demo", "--to", "paused"])
        self.run_cli(["work", "next", "handoff-demo", "--to", "active"])

        # Attempting to skip Stage 02 forward (--stage 03) or enter --to verify while Stage 02 Steps are empty MUST fail
        skip_err = self.run_cli(["work", "next", "handoff-demo", "--stage", "03"], expect_ok=False)
        self.assertIn("section '## Steps' is empty/comment-only", skip_err.stderr)
        ver_err = self.run_cli(["work", "next", "handoff-demo", "--to", "verify"], expect_ok=False)
        self.assertIn("Cannot transition 'handoff-demo' to 'verify'", ver_err.stderr)

        # Backwards jump from unexpanded Stage 02 -> Stage 01 still works and reverts Stage 02 to pending
        self.run_cli(["work", "next", "handoff-demo", "--stage", "01"])
        self.assertIn("status: pending", st2.read_text(encoding="utf-8"))

        # 2. Store-relative broken link gets an exact file-relative hint
        self.run_cli(["note", "new", "active", "boundary", "no-floats", "--summary", "Integer only"])
        note_path = self.workspace / ".bywork" / "notes" / "active" / "boundary" / f"{TODAY}-no-floats.md"
        fill_note_sections(
            note_path,
            {"Rule": "No floats", "Why": "Exact arithmetic", "Revisit trigger": "Never"},
        )
        orig_brief = brief_path.read_text(encoding="utf-8")
        brief_path.write_text(
            orig_brief + f"\nSee [no floats](notes/active/boundary/{TODAY}-no-floats.md).\n",
            encoding="utf-8",
        )
        link_err = self.run_cli(["verify"], expect_ok=False).stderr
        self.assertIn(f"use file-relative path '../../notes/active/boundary/{TODAY}-no-floats.md'", link_err)
        brief_path.write_text(
            orig_brief + f"\nSee [no floats](../../notes/active/boundary/{TODAY}-no-floats.md).\n",
            encoding="utf-8",
        )
        self.run_cli(["verify"])

        # 3. _update_roadmap_checkbox handles backtick, Chinese, and stages/NN- roadmap formats
        sample_body = (
            "## Stage Roadmap\n"
            "- [ ] `01` Tokenizer (`stages/01-tokenizer.md`)\n"
            "- [ ] 阶段 02 语法解析 (stages/02-parser.md)\n"
            "- [ ] Stage 03 (emitter): [stages/03-emitter.md](stages/03-emitter.md)\n"
        )
        b1 = bywork._update_roadmap_checkbox(sample_body, "01", checked=True)
        self.assertIn("- [x] `01` Tokenizer", b1)
        self.assertIn("- [ ] 阶段 02", b1)
        b2 = bywork._update_roadmap_checkbox(b1, "02", checked=True)
        self.assertIn("- [x] 阶段 02 语法解析", b2)
        b3 = bywork._update_roadmap_checkbox(b2, "01", checked=False)
        self.assertIn("- [ ] `01` Tokenizer", b3)

    def test_v4_multi_session_status_and_scoped_verify(self) -> None:
        # 1. Single active work: status renders full Relay Card and JSON mode == detail
        self.run_cli(["work", "new", "auth-fix", "--title", "Fix Auth Token Expiry"])
        auth_brief = self.workspace / ".bywork" / "work" / "auth-fix" / "brief.md"
        fill_note_sections(
            auth_brief,
            {
                "Goal": "- Refresh expired tokens safely",
                "Boundaries": "- Touch auth client only",
                "Locked Decisions": "- Keep existing session cookie format",
                "Acceptance": "- Auth expiry regression tests pass",
            },
        )
        st1 = self.run_cli(["status"])
        self.assertIn("=== WORK: auth-fix [single | clarify] ===", st1.stdout)
        self.assertIn("Next Command:", st1.stdout)
        st1_json = json.loads(self.run_cli(["status", "--json"]).stdout)
        self.assertEqual(st1_json["mode"], "detail")
        self.assertIn("relay_card", st1_json["active_works"][0])

        # 2. Add sibling multi-stage WIP work and intentionally break its brief (missing ## Acceptance)
        self.run_cli(
            [
                "work",
                "new",
                "billing-wip",
                "--title",
                "Billing Migration",
                "--stages",
                "schema,cutover",
            ]
        )
        billing_brief = self.workspace / ".bywork" / "work" / "billing-wip" / "brief.md"
        billing_brief.write_text(
            billing_brief.read_text(encoding="utf-8").replace("## Acceptance", "## NotesExtra"),
            encoding="utf-8",
        )

        # Also add a corrupt-frontmatter directory to confirm --work isolates sibling warnings
        corrupt_dir = self.workspace / ".bywork" / "work" / "Broken_Sibling"
        corrupt_dir.mkdir(parents=True, exist_ok=True)
        (corrupt_dir / "brief.md").write_text("---\nbad: true\n---\n\n## Goal\nx\n", encoding="utf-8")

        # 3. Unscoped status with >=2 valid works emits compact index without leaking Next: / Relay Card
        st_idx = self.run_cli(["status"])
        self.assertIn("Multiple active works in", st_idx.stdout)
        self.assertIn("status --work SLUG", st_idx.stdout)
        self.assertIn("auth-fix", st_idx.stdout)
        self.assertIn("billing-wip", st_idx.stdout)
        self.assertIn("(Stage 01: schema)", st_idx.stdout)
        self.assertNotIn("=== WORK:", st_idx.stdout)
        self.assertNotIn("Next Command:", st_idx.stdout)

        st_idx_json = json.loads(self.run_cli(["status", "--json"]).stdout)
        self.assertEqual(st_idx_json["mode"], "index")
        self.assertEqual(len(st_idx_json["active_works"]), 2)
        for item in st_idx_json["active_works"]:
            self.assertNotIn("relay_card", item)

        # 4. status --work auth-fix shows ONLY auth-fix detail and isolates sibling warnings
        st_scoped = self.run_cli(["status", "--work", "auth-fix"])
        self.assertIn("=== WORK: auth-fix [single | clarify] ===", st_scoped.stdout)
        self.assertNotIn("billing-wip", st_scoped.stdout)
        self.assertNotIn("[WARNINGS]", st_scoped.stdout)

        st_scoped_json = json.loads(self.run_cli(["status", "--work", "auth-fix", "--json"]).stdout)
        self.assertEqual(st_scoped_json["mode"], "detail")
        self.assertEqual(st_scoped_json["work"], "auth-fix")
        self.assertEqual(len(st_scoped_json["active_works"]), 1)
        self.assertEqual(st_scoped_json["warnings"], [])

        # 5. status --all renders full Relay Cards for all valid works
        st_all = self.run_cli(["status", "--all"])
        self.assertIn("=== WORK: auth-fix", st_all.stdout)
        self.assertIn("=== WORK: billing-wip", st_all.stdout)

        # 6. Error cases: missing work or mutually exclusive --work + --all
        self.run_cli(["status", "--work", "missing"], expect_ok=False)
        self.run_cli(["status", "--work", "auth-fix", "--all"], expect_ok=False)

        # 7. Scoped verify passes for auth-fix even while sibling billing-wip is broken & Broken_Sibling is corrupt
        ver_scoped = self.run_cli(["verify", "--work", "auth-fix"])
        self.assertIn("work/auth-fix", ver_scoped.stdout)
        ver_scoped_json = json.loads(self.run_cli(["verify", "--work", "auth-fix", "--json"]).stdout)
        self.assertTrue(ver_scoped_json["ok"])
        self.assertEqual(ver_scoped_json["work"], "auth-fix")
        self.assertEqual(ver_scoped_json["errors"], [])

        # 8. Unscoped verify fails on broken billing-wip; scoped verify --work billing-wip / missing also fails
        ver_full_fail = self.run_cli(["verify"], expect_ok=False)
        self.assertIn("Missing required section '## Acceptance'", ver_full_fail.stderr)
        ver_billing_fail = self.run_cli(["verify", "--work", "billing-wip"], expect_ok=False)
        self.assertIn("Missing required section '## Acceptance'", ver_billing_fail.stderr)
        self.run_cli(["verify", "--work", "missing"], expect_ok=False)

    def test_v4_skill_structure_and_internal_links(self) -> None:
        skill_root = REPO_ROOT / "skills" / "bywork"
        expected_rel_paths = [
            "SKILL.md",
            "scripts/bywork.py",
            "references/work.md",
            "references/notes.md",
            "references/investigate.md",
            "references/review.md",
            "references/packs/debug.md",
            "references/packs/craft.md",
            "references/packs/evidence.md",
            "references/packs/writing.md",
            "references/packs/ui.md",
            "references/packs/sharpen.md",
        ]
        for rel in expected_rel_paths:
            self.assertTrue((skill_root / rel).is_file(), f"Missing expected skill file: {rel}")

        md_files = [skill_root / "SKILL.md", *sorted((skill_root / "references").rglob("*.md"))]
        checked_links = 0
        for md_file in md_files:
            text = md_file.read_text(encoding="utf-8")
            for line_no, raw_dest, file_part in bywork._iter_relative_md_links(text):
                if file_part.endswith(".md"):
                    checked_links += 1
                    resolved = (md_file.parent / file_part).resolve()
                    self.assertTrue(
                        resolved.is_file(),
                        f"Broken relative link in {md_file}:{line_no} -> {raw_dest} (resolved {resolved})",
                    )
        self.assertGreaterEqual(checked_links, 10)

    def test_v41_relay_card_subheadings_clipping_and_calm_note(self) -> None:
        long_text = "x" * 220
        sample = (
            "### 范围\n"
            "- 第一条短约束\n"
            "---\n"
            "#### 子节\n"
            f"- {long_text}\n"
        )
        items, more = bywork.extract_bullets(sample)
        self.assertEqual(more, 0)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0], "第一条短约束")
        self.assertFalse(any(it.startswith("#") or it == "---" for it in items))
        self.assertEqual(len(items[1]), 180)
        self.assertTrue(items[1].endswith("…"))

        self.run_cli(["work", "new", "tall-card", "--stages", "phase-one,phase-two"])
        wdir = self.workspace / ".bywork" / "work" / "tall-card"
        brief_path = wdir / "brief.md"
        stage1_path = wdir / "stages" / "01-phase-one.md"
        fill_note_sections(
            brief_path,
            {
                "Goal": "- Verify tall Relay Card note framing",
                "Boundaries": "\n".join(f"- Boundary {i}" for i in range(1, 10)),
                "Locked Decisions": "\n".join(f"- Decision {i}" for i in range(1, 10)),
                "Acceptance": "- Pass",
            },
        )
        fill_note_sections(
            stage1_path,
            {
                "Locked Design": "\n".join(f"- Design {i}" for i in range(1, 9)),
                "Exit Criteria": "\n".join(f"- Exit {i}" for i in range(1, 9)),
                "Steps": "- [ ] Step 1",
            },
        )
        st = self.run_cli(["status", "--work", "tall-card"])
        self.assertIn("[NOTE] Relay Card trimmed to fit — full details remain in brief/stage file.", st.stdout)
        self.assertNotIn("[WARNING] Relay Card exceeded ceiling", st.stdout)

    def test_v42_status_aware_relay_card_and_exit_criteria_guard(self) -> None:
        def extract_card(stdout: str) -> list[str]:
            lines = stdout.splitlines()
            start = next(i for i, line in enumerate(lines) if line.startswith("=== WORK: "))
            end = next(i for i in range(start, len(lines)) if lines[i].startswith("Next Command: "))
            return lines[start : end + 1]

        def parse_card_sections(card_lines: list[str]) -> dict[str, tuple[int, int]]:
            labels = {
                "Boundaries:",
                "Locked Decisions:",
                "Acceptance:",
                "Stage Exit Criteria:",
                "Stage Locked Design:",
            }
            parsed: dict[str, tuple[int, int]] = {}
            current: str | None = None
            shown = 0
            hidden = 0
            for line in card_lines:
                if line in labels:
                    if current is not None:
                        parsed[current] = (shown, hidden)
                    current = line[:-1]
                    shown = 0
                    hidden = 0
                elif current is not None and line.startswith("  - "):
                    if "[TRUNCATED] +" in line:
                        hidden = int(line.split("[TRUNCATED] +", 1)[1].split(" ", 1)[0])
                    else:
                        shown += 1
                elif current is not None:
                    parsed[current] = (shown, hidden)
                    current = None
            if current is not None:
                parsed[current] = (shown, hidden)
            return parsed

        self.run_cli(["work", "new", "card-v42", "--stages", "plan,build"])
        wdir = self.workspace / ".bywork" / "work" / "card-v42"
        brief_path = wdir / "brief.md"
        st1 = wdir / "stages" / "01-plan.md"
        st2 = wdir / "stages" / "02-build.md"
        fill_note_sections(
            brief_path,
            {
                "Boundaries": "- Touch card renderer only",
                "Locked Decisions": "- Keep stdlib only",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        for stp in (st1, st2):
            fill_note_sections(
                stp,
                {
                    "Locked Design": "- Pure helper functions",
                    "Exit Criteria": "- Stage checks pass",
                    "Steps": "- [x] Complete stage",
                },
            )

        clarify_empty_goal = extract_card(self.run_cli(["status", "--work", "card-v42"]).stdout)
        self.assertFalse(any(line.startswith("Goal:") for line in clarify_empty_goal))
        self.assertIn("Acceptance:", clarify_empty_goal)

        long_goal = "G" * 165
        fill_note_sections(
            brief_path,
            {"Goal": f"- {long_goal}\n- Secondary follow-up goal"},
        )
        clarify_goal = extract_card(self.run_cli(["status", "--work", "card-v42"]).stdout)
        brief_idx = next(i for i, line in enumerate(clarify_goal) if line.startswith("Brief: "))
        self.assertEqual(clarify_goal[brief_idx + 1], f"Goal: {'G' * 139}… (+1 more)")
        self.assertTrue(clarify_goal[brief_idx + 2].startswith("Stage: "))
        self.assertIn("Acceptance:", clarify_goal)

        active_card = extract_card(self.run_cli(["work", "next", "card-v42", "--to", "active"]).stdout)
        self.assertIn(f"Goal: {'G' * 139}… (+1 more)", active_card)
        self.assertNotIn("Acceptance:", active_card)
        self.assertIn("Boundaries:", active_card)
        self.assertIn("Locked Decisions:", active_card)
        self.assertIn("Stage Locked Design:", active_card)
        self.assertIn("Stage Exit Criteria:", active_card)

        paused_card = extract_card(self.run_cli(["work", "next", "card-v42", "--to", "paused"]).stdout)
        self.assertNotIn("Acceptance:", paused_card)

        self.run_cli(["work", "next", "card-v42", "--to", "active"])
        verify_card = extract_card(self.run_cli(["work", "next", "card-v42", "--to", "verify"]).stdout)
        self.assertIn("Acceptance:", verify_card)
        self.assertTrue(any("未实测" in line for line in verify_card))

        self.run_cli(["work", "new", "verify-4sec", "--stages", "check,ship"])
        v4_dir = self.workspace / ".bywork" / "work" / "verify-4sec"
        fill_note_sections(
            v4_dir / "brief.md",
            {
                "Goal": "- Preserve priority sections in 4-section verify cards",
                "Boundaries": "\n".join(f"- Boundary {i}" for i in range(1, 9)),
                "Locked Decisions": "\n".join(f"- Decision {i}" for i in range(1, 9)),
                "Acceptance": "\n".join(f"- [x] Acceptance {i} via `unittest`" for i in range(1, 9)),
            },
        )
        fill_note_sections(
            v4_dir / "stages" / "01-check.md",
            {
                "Locked Design": "(see brief locked decisions)",
                "Exit Criteria": "\n".join(f"- Exit {i}" for i in range(1, 9)),
                "Steps": "- [x] Run verification",
            },
        )
        fill_note_sections(
            v4_dir / "stages" / "02-ship.md",
            {
                "Locked Design": "- Final ship",
                "Exit Criteria": "- Clean",
                "Steps": "- [x] Ship",
            },
        )
        v4_out = self.run_cli(["work", "next", "verify-4sec", "--to", "verify"]).stdout
        v4_card = extract_card(v4_out)
        self.assertEqual(len(v4_card), 42)
        self.assertIn("[NOTE] Relay Card trimmed to fit — full details remain in brief/stage file.", v4_card)
        self.assertNotIn("[WARNING]", v4_out)
        self.assertNotIn("[TRUNCATED] +1 more", v4_out)
        v4_sections = parse_card_sections(v4_card)
        self.assertEqual(
            set(v4_sections.keys()),
            {"Boundaries", "Locked Decisions", "Acceptance", "Stage Exit Criteria"},
        )
        self.assertEqual(v4_sections["Acceptance"], (8, 0))
        self.assertEqual(v4_sections["Stage Exit Criteria"], (8, 0))
        self.assertEqual(v4_sections["Boundaries"], (6, 2))
        self.assertEqual(v4_sections["Locked Decisions"], (6, 2))

        self.run_cli(["work", "new", "verify-5sec", "--stages", "check,ship"])
        v5_dir = self.workspace / ".bywork" / "work" / "verify-5sec"
        v5_brief = v5_dir / "brief.md"
        v5_st1 = v5_dir / "stages" / "01-check.md"
        fill_note_sections(
            v5_brief,
            {
                "Goal": "- Preserve all 5 headings under verify trim",
                "Boundaries": "\n".join(f"- Boundary {i}" for i in range(1, 7)),
                "Locked Decisions": "\n".join(f"- Decision {i}" for i in range(1, 7)),
                "Acceptance": "\n".join(f"- [x] Acceptance {i} via `unittest`" for i in range(1, 9)),
            },
        )
        fill_note_sections(
            v5_st1,
            {
                "Locked Design": "\n".join(f"- Design {i}" for i in range(1, 7)),
                "Exit Criteria": "\n".join(f"- Exit {i}" for i in range(1, 9)),
                "Steps": "- [x] Run checks",
            },
        )
        fill_note_sections(
            v5_dir / "stages" / "02-ship.md",
            {
                "Locked Design": "- Final ship",
                "Exit Criteria": "- Clean",
                "Steps": "- [x] Ship",
            },
        )
        v5_out = self.run_cli(["work", "next", "verify-5sec", "--to", "verify"]).stdout
        v5_card = extract_card(v5_out)
        self.assertEqual(len(v5_card), 42)
        self.assertIn("[NOTE] Relay Card trimmed to fit — full details remain in brief/stage file.", v5_card)
        self.assertNotIn("[WARNING]", v5_out)
        self.assertNotIn("[TRUNCATED] +1 more", v5_out)
        v5_sections = parse_card_sections(v5_card)
        self.assertEqual(
            set(v5_sections.keys()),
            {"Boundaries", "Locked Decisions", "Acceptance", "Stage Exit Criteria", "Stage Locked Design"},
        )
        self.assertEqual(v5_sections["Acceptance"], (8, 0))
        self.assertEqual(v5_sections["Stage Exit Criteria"], (8, 0))
        self.assertEqual(v5_sections["Boundaries"], (4, 2))
        self.assertEqual(v5_sections["Locked Decisions"], (4, 2))
        self.assertEqual(v5_sections["Stage Locked Design"], (2, 4))

        v5_brief.write_text(
            v5_brief.read_text(encoding="utf-8")
            .replace("- Boundary 6", "\n".join(f"- Boundary {i}" for i in range(6, 11)))
            .replace("- Decision 6", "\n".join(f"- Decision {i}" for i in range(6, 11)))
            .replace("- [x] Acceptance 8 via `unittest`", "\n".join(f"- [x] Acceptance {i} via `unittest`" for i in range(8, 11))),
            encoding="utf-8",
        )
        v5_st1.write_text(
            v5_st1.read_text(encoding="utf-8")
            .replace("- Design 6", "\n".join(f"- Design {i}" for i in range(6, 11)))
            .replace("- Exit 8", "\n".join(f"- Exit {i}" for i in range(8, 11))),
            encoding="utf-8",
        )
        stress_out = self.run_cli(["status", "--work", "verify-5sec"]).stdout
        stress_card = extract_card(stress_out)
        self.assertEqual(len(stress_card), 42)
        self.assertIn("[NOTE] Relay Card trimmed to fit — full details remain in brief/stage file.", stress_card)
        self.assertNotIn("[WARNING]", stress_out)
        self.assertNotIn("[TRUNCATED] +1 more", stress_out)
        stress_sections = parse_card_sections(stress_card)
        self.assertEqual(
            set(stress_sections.keys()),
            {"Boundaries", "Locked Decisions", "Acceptance", "Stage Exit Criteria", "Stage Locked Design"},
        )
        self.assertEqual(stress_sections["Acceptance"], (7, 3))
        self.assertEqual(stress_sections["Stage Exit Criteria"], (7, 3))
        self.assertEqual(stress_sections["Boundaries"], (4, 6))
        self.assertEqual(stress_sections["Locked Decisions"], (4, 6))
        self.assertEqual(stress_sections["Stage Locked Design"], (2, 8))
        self.assertGreater(stress_sections["Acceptance"][0], stress_sections["Boundaries"][0])
        self.assertGreater(stress_sections["Stage Exit Criteria"][0], stress_sections["Stage Locked Design"][0])
        self.run_cli(["verify"])

    def test_v42_soft_notes_on_verify_close_and_stage_switch(self) -> None:
        self.assertFalse(bywork._has_observable_anchor(None))
        self.assertFalse(bywork._has_observable_anchor("<!-- Run `pytest` on tests/app.py -->"))
        self.assertFalse(bywork._has_observable_anchor("<!-- `unittest` -->\n- Feature works reliably"))
        self.assertFalse(bywork._has_observable_anchor("- [ ] Behavior looks clean to users"))
        self.assertTrue(bywork._has_observable_anchor("- [x] Run `unittest` suite"))
        self.assertTrue(bywork._has_observable_anchor("- Report written to logs/verify.json"))
        self.assertTrue(bywork._has_observable_anchor("- Latency <= 50ms"))

        self.run_cli(["work", "new", "soft-multi", "--stages", "prep,impl,tail"])
        sm_dir = self.workspace / ".bywork" / "work" / "soft-multi"
        fill_note_sections(
            sm_dir / "brief.md",
            {
                "Goal": "- Exercise non-blocking transition notes",
                "Boundaries": "- Stay inside target module",
                "Locked Decisions": "- Emit calm [NOTE] reminders",
                "Acceptance": "<!-- `pytest -q` -->\n- [ ] End-to-end flow feels smooth",
            },
        )
        fill_note_sections(
            sm_dir / "stages" / "01-prep.md",
            {
                "Locked Design": "- Prep design",
                "Exit Criteria": "- [ ] Prep signoff",
                "Steps": "- [x] Done prep step\n- [ ] Remaining prep step",
            },
        )
        fill_note_sections(
            sm_dir / "stages" / "02-impl.md",
            {
                "Locked Design": "- Impl design",
                "Exit Criteria": "- [ ] Impl signoff",
                "Steps": "- [x] Core implementation\n- [ ] Add edge case",
            },
        )
        fill_note_sections(
            sm_dir / "stages" / "03-tail.md",
            {
                "Locked Design": "- Tail design",
                "Exit Criteria": "- [ ] Tail signoff",
                "Steps": "- [ ] Finalize release",
            },
        )

        self.run_cli(["work", "next", "soft-multi", "--to", "active"])
        fwd = self.run_cli(["work", "next", "soft-multi", "--stage", "02"])
        self.assertIn("[NOTE] Stage 01 (prep) marked done with 1 unchecked ## Steps item(s).", fwd.stdout)
        self.assertIn("[NOTE] Stage 01 (prep) marked done with 1 unchecked ## Exit Criteria item(s).", fwd.stdout)
        self.assertNotIn("[WARNING]", fwd.stdout)
        self.assertNotIn("[WARNING]", fwd.stderr)

        ver = self.run_cli(["work", "next", "soft-multi", "--to", "verify"])
        self.assertIn("[NOTE] Stage 02 still has 1 unchecked ## Steps item(s) on transition to 'verify'.", ver.stdout)
        self.assertIn("[NOTE] Multi-stage work still has pending stage(s) 03 on transition to 'verify'.", ver.stdout)
        self.assertIn("[NOTE] ## Acceptance has 1 unchecked item(s)", ver.stdout)
        self.assertIn("[NOTE] ## Acceptance lacks an observable check anchor", ver.stdout)
        self.assertNotIn("[WARNING]", ver.stdout)
        self.assertNotIn("[WARNING]", ver.stderr)

        self.run_cli(["work", "next", "soft-multi", "--to", "active"])
        closed = self.run_cli(["work", "next", "soft-multi", "--to", "closed"])
        self.assertIn("Closed work 'soft-multi' ->", closed.stdout)
        self.assertIn("[NOTE] Closing work 'soft-multi' with unchecked ## Steps in stage(s): 01 (1), 02 (1), 03 (1).", closed.stdout)
        self.assertIn("[NOTE] Closing multi-stage work 'soft-multi' with pending stage(s): 03.", closed.stdout)
        self.assertIn("[NOTE] Closing work 'soft-multi' with unchecked stage ## Exit Criteria in stage(s): 01 (1), 02 (1), 03 (1).", closed.stdout)
        self.assertIn("[NOTE] Closing work 'soft-multi' with 1 unchecked ## Acceptance item(s).", closed.stdout)
        self.assertIn("[NOTE] ## Acceptance lacks an observable check anchor", closed.stdout)
        self.assertIn("[NOTE] Closed work 'soft-multi' directly from status 'active' (without passing through 'verify').", closed.stdout)
        self.assertNotIn("[WARNING]", closed.stdout)
        self.assertNotIn("[WARNING]", closed.stderr)
        self.assertTrue((self.workspace / ".bywork" / "work" / "closed" / f"{TODAY}-soft-multi").is_dir())
        self.run_cli(["verify"])

        self.run_cli(["work", "new", "clean-p04"])
        p04_brief = self.workspace / ".bywork" / "work" / "clean-p04" / "brief.md"
        fill_note_sections(
            p04_brief,
            {
                "Goal": "- Fix auth expiry cleanly",
                "Boundaries": "- Auth client only",
                "Locked Decisions": "- Preserve token payload",
                "Acceptance": "- [x] Expiry tests pass via `unittest`",
            },
        )
        p04_brief.write_text(
            p04_brief.read_text(encoding="utf-8").replace(
                "- [ ] Confirm boundaries, constraints, and acceptance with the user",
                "- [x] Patch expiry calculation\n- [x] Run regression suite",
            ),
            encoding="utf-8",
        )
        self.run_cli(["work", "next", "clean-p04", "--to", "active"])
        clean_ver = self.run_cli(["work", "next", "clean-p04", "--to", "verify"])
        self.assertNotIn("[NOTE]", clean_ver.stdout)
        self.assertNotIn("[WARNING]", clean_ver.stdout)
        clean_close = self.run_cli(["work", "next", "clean-p04", "--to", "closed"])
        self.assertNotIn("[NOTE]", clean_close.stdout)
        self.assertNotIn("[WARNING]", clean_close.stdout)

        self.run_cli(["work", "new", "link-fail"])
        lf_brief = self.workspace / ".bywork" / "work" / "link-fail" / "brief.md"
        fill_note_sections(
            lf_brief,
            {
                "Goal": "- Verify link audit remains hard-enforced",
                "Boundaries": "- Minimal scope",
                "Locked Decisions": "- No broken paths",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        lf_brief.write_text(
            lf_brief.read_text(encoding="utf-8").replace(
                "- [ ] Confirm boundaries, constraints, and acceptance with the user",
                "- [x] Complete implementation",
            ),
            encoding="utf-8",
        )
        self.run_cli(["work", "next", "link-fail", "--to", "active"])
        lf_brief.write_text(
            lf_brief.read_text(encoding="utf-8") + "\nSee [missing](does-not-exist.md).\n",
            encoding="utf-8",
        )
        ver_err = self.run_cli(["verify"], expect_ok=False)
        self.assertIn("Broken relative link", ver_err.stderr)
        next_err = self.run_cli(["work", "next", "link-fail", "--to", "verify"], expect_ok=False)
        self.assertIn("Broken relative link", next_err.stderr)
        self.assertIn("status: active", lf_brief.read_text(encoding="utf-8"))

    def test_v42_roadmap_checkbox_consistency_validation(self) -> None:
        self.assertEqual(
            bywork._parse_roadmap_checkbox_line("- [ ] Stage 01 (prep): feeds stages/02-build.md"),
            (" ", "01"),
        )
        self.assertEqual(
            bywork._parse_roadmap_checkbox_line("- [X] `01` Tokenizer (stages/02-parser.md)"),
            ("X", "01"),
        )
        self.assertEqual(
            bywork._parse_roadmap_checkbox_line("- [x] 阶段02语法解析 (stages/01-prep.md)"),
            ("x", "02"),
        )
        self.assertEqual(
            bywork._parse_roadmap_checkbox_line("- [ ] Fallback ([stages/02-build.md](stages/02-build.md))"),
            (" ", "02"),
        )
        self.assertEqual(
            bywork._parse_roadmap_checkbox_line("- [ ] Stage 010 (extra)"),
            (" ", "010"),
        )
        self.assertIsNone(bywork._parse_roadmap_checkbox_line("- Stage 01 (prep) plain bullet"))

        roadmap_sample = (
            "## Stage Roadmap\n"
            "- [ ] Stage 01 (prep): feeds stages/02-build.md\n"
            "- [ ] 阶段 02 构建 (stages/02-build.md)\n"
            "<!-- - [ ] Stage 02 (commented) -->\n"
            "```markdown\n"
            "- [ ] Stage 02 (fenced)\n"
            "```\n"
        )
        updated_sample = bywork._update_roadmap_checkbox(roadmap_sample, "02", checked=True)
        self.assertIn("- [ ] Stage 01 (prep): feeds stages/02-build.md", updated_sample)
        self.assertIn("- [x] 阶段 02 构建 (stages/02-build.md)", updated_sample)
        self.assertIn("<!-- - [ ] Stage 02 (commented) -->", updated_sample)
        self.assertIn("```markdown\n- [ ] Stage 02 (fenced)\n```", updated_sample)

        self.run_cli(["work", "new", "roadmap-sync", "--stages", "prep,build,release"])
        rs_dir = self.workspace / ".bywork" / "work" / "roadmap-sync"
        rs_brief = rs_dir / "brief.md"
        fill_note_sections(
            rs_brief,
            {
                "Goal": "- Validate roadmap checkbox sync",
                "Boundaries": "- Single work directory",
                "Locked Decisions": "- Keep stage frontmatter authoritative",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        for st_file in ("01-prep.md", "02-build.md", "03-release.md"):
            fill_note_sections(
                rs_dir / "stages" / st_file,
                {
                    "Locked Design": "- Stage design",
                    "Exit Criteria": "- Stage exit",
                    "Steps": "- [x] Complete stage tasks",
                },
            )
        self.run_cli(["work", "next", "roadmap-sync", "--to", "active"])

        old_roadmap = (
            "- [ ] Stage 01 (prep): [stages/01-prep.md](stages/01-prep.md)\n"
            "- [ ] Stage 02 (build): [stages/02-build.md](stages/02-build.md)\n"
            "- [ ] Stage 03 (release): [stages/03-release.md](stages/03-release.md)"
        )
        rich_roadmap = (
            "- [ ] Stage 01 (prep): feeds [stages/02-build.md](stages/02-build.md)\n"
            "- [ ] 阶段 02 构建 ([stages/02-build.md](stages/02-build.md))\n"
            "- [ ] `03` Release (`stages/03-release.md`)\n"
            "- Stage 01 plain note mentioning stages/02-build.md\n"
            "<!--\n"
            "- [x] Stage 02 (commented mismatch)\n"
            "-->\n"
            "```markdown\n"
            "- [x] Stage 01 (fenced mismatch)\n"
            "- [X] 阶段 02 fenced mismatch\n"
            "```\n"
            "~~~\n"
            "- [x] `03` tilde fenced mismatch\n"
            "~~~"
        )
        brief_txt = rs_brief.read_text(encoding="utf-8")
        self.assertIn(old_roadmap, brief_txt)
        rs_brief.write_text(brief_txt.replace(old_roadmap, rich_roadmap), encoding="utf-8")
        self.run_cli(["verify"])
        self.run_cli(["verify", "--work", "roadmap-sync"])

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace(
                "- [ ] Stage 01 (prep):", "- [x] Stage 01 (prep):"
            ),
            encoding="utf-8",
        )
        for bad_cmd in (
            ["verify"],
            ["verify", "--work", "roadmap-sync"],
            ["work", "next", "roadmap-sync", "--to", "active"],
            ["work", "next", "roadmap-sync", "--to", "verify"],
            ["work", "next", "roadmap-sync", "--to", "paused"],
        ):
            err = self.run_cli(bad_cmd, expect_ok=False)
            self.assertIn("Stage Roadmap checkbox for Stage 01 is '[x]' but stage status is 'active'", err.stderr)

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace(
                "- [x] Stage 01 (prep): feeds", "- [x] `01` Prep: feeds"
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "Stage Roadmap checkbox for Stage 01 is '[x]' but stage status is 'active'",
            self.run_cli(["verify", "--work", "roadmap-sync"], expect_ok=False).stderr,
        )

        self.run_cli(["work", "next", "roadmap-sync", "--stage", "02"])
        self.run_cli(["verify"])
        self.assertIn("status: done", (rs_dir / "stages" / "01-prep.md").read_text(encoding="utf-8"))
        self.assertIn("status: active", (rs_dir / "stages" / "02-build.md").read_text(encoding="utf-8"))

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace("- [x] `01` Prep: feeds", "- [ ] `01` Prep: feeds"),
            encoding="utf-8",
        )
        for bad_cmd in (
            ["verify"],
            ["verify", "--work", "roadmap-sync"],
            ["work", "next", "roadmap-sync", "--to", "active"],
            ["work", "next", "roadmap-sync", "--to", "verify"],
            ["work", "next", "roadmap-sync", "--to", "paused"],
        ):
            err = self.run_cli(bad_cmd, expect_ok=False)
            self.assertIn("Stage Roadmap checkbox for Stage 01 is '[ ]' but stage status is 'done'", err.stderr)

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace("- [ ] `01` Prep: feeds", "- [x] `01` Prep: feeds"),
            encoding="utf-8",
        )
        self.run_cli(["verify"])

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace("- [ ] `03` Release", "- [X] `03` Release"),
            encoding="utf-8",
        )
        for bad_cmd in (
            ["verify"],
            ["verify", "--work", "roadmap-sync"],
            ["work", "next", "roadmap-sync", "--to", "active"],
            ["work", "next", "roadmap-sync", "--to", "verify"],
            ["work", "next", "roadmap-sync", "--to", "paused"],
            ["work", "next", "roadmap-sync", "--stage", "03"],
            ["work", "next", "roadmap-sync", "--to", "closed"],
        ):
            err = self.run_cli(bad_cmd, expect_ok=False)
            self.assertIn("Stage Roadmap checkbox for Stage 03 is '[X]' but stage status is 'pending'", err.stderr)

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace("- [X] `03` Release", "- [ ] `03` Release"),
            encoding="utf-8",
        )

        rs_brief.write_text(
            rs_brief.read_text(encoding="utf-8").replace("- [ ] 阶段 02 构建", "- [X] 阶段 02 构建"),
            encoding="utf-8",
        )
        for bad_cmd in (
            ["verify"],
            ["verify", "--work", "roadmap-sync"],
            ["work", "next", "roadmap-sync", "--to", "active"],
            ["work", "next", "roadmap-sync", "--to", "verify"],
            ["work", "next", "roadmap-sync", "--to", "paused"],
        ):
            err = self.run_cli(bad_cmd, expect_ok=False)
            self.assertIn("Stage Roadmap checkbox for Stage 02 is '[X]' but stage status is 'active'", err.stderr)

        self.run_cli(["work", "next", "roadmap-sync", "--to", "closed"])
        closed_rs = self.workspace / ".bywork" / "work" / "closed" / f"{TODAY}-roadmap-sync"
        self.assertIn("- [x] 阶段 02 构建", (closed_rs / "brief.md").read_text(encoding="utf-8"))
        self.assertIn("status: done", (closed_rs / "stages" / "02-build.md").read_text(encoding="utf-8"))
        self.run_cli(["verify"])

    def test_v42_legacy_backtick_roadmap_migration_and_closed_verify(self) -> None:
        self.run_cli(["work", "new", "legacy-roadmap", "--stages", "one,two,three"])
        work_dir = self.workspace / ".bywork" / "work" / "legacy-roadmap"
        brief = work_dir / "brief.md"
        fill_note_sections(
            brief,
            {
                "Goal": "- Upgrade legacy roadmap state",
                "Boundaries": "- Preserve active work",
                "Locked Decisions": "- Repair only legacy backtick entries",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        for stage_file in ("01-one.md", "02-two.md", "03-three.md"):
            fill_note_sections(
                work_dir / "stages" / stage_file,
                {
                    "Locked Design": "- Stage design",
                    "Exit Criteria": "- Stage exit",
                    "Steps": "- [x] Complete stage tasks",
                },
            )
        self.run_cli(["work", "next", "legacy-roadmap", "--to", "active"])
        old_roadmap = (
            "- [ ] Stage 01 (one): [stages/01-one.md](stages/01-one.md)\n"
            "- [ ] Stage 02 (two): [stages/02-two.md](stages/02-two.md)\n"
            "- [ ] Stage 03 (three): [stages/03-three.md](stages/03-three.md)"
        )
        legacy_roadmap = "- [ ] `01` One\n- [ ] `02` Two\n- [ ] `03` Three"
        brief.write_text(brief.read_text(encoding="utf-8").replace(old_roadmap, legacy_roadmap), encoding="utf-8")
        self.run_cli(["work", "next", "legacy-roadmap", "--stage", "02"])
        brief.write_text(brief.read_text(encoding="utf-8").replace("- [x] `01` One", "- [ ] `01` One"), encoding="utf-8")

        for command in (
            ["verify", "--work", "legacy-roadmap"],
            ["work", "next", "legacy-roadmap", "--to", "paused"],
        ):
            error = self.run_cli(command, expect_ok=False)
            self.assertIn("Stage Roadmap checkbox for Stage 01", error.stderr)

        self.run_cli(["work", "next", "legacy-roadmap", "--stage", "03"])
        migrated = brief.read_text(encoding="utf-8")
        self.assertIn("- [x] `01` One", migrated)
        self.assertIn("- [x] `02` Two", migrated)
        self.assertIn("- [ ] `03` Three", migrated)

        brief.write_text(migrated.replace("- [x] `01` One", "- [ ] Stage 01 One"), encoding="utf-8")
        self.run_cli(["work", "next", "legacy-roadmap", "--to", "closed"], expect_ok=False)
        brief.write_text(brief.read_text(encoding="utf-8").replace("- [ ] Stage 01 One", "- [ ] `01` One"), encoding="utf-8")
        self.run_cli(["work", "next", "legacy-roadmap", "--to", "closed"])

        closed_dir = self.workspace / ".bywork" / "work" / "closed" / f"{TODAY}-legacy-roadmap"
        closed_brief = closed_dir / "brief.md"
        self.assertIn("- [x] `01` One", closed_brief.read_text(encoding="utf-8"))
        closed_brief.write_text(closed_brief.read_text(encoding="utf-8").replace("- [x] `01` One", "- [ ] `01` One"), encoding="utf-8")
        self.run_cli(["verify"])

    def test_v42_commented_unclosed_fence_does_not_hide_roadmap(self) -> None:
        self.run_cli(["work", "new", "masked-roadmap", "--stages", "one,two"])
        work_dir = self.workspace / ".bywork" / "work" / "masked-roadmap"
        brief = work_dir / "brief.md"
        fill_note_sections(
            brief,
            {
                "Goal": "- Keep roadmap visible outside comments",
                "Boundaries": "- Preserve the comment",
                "Locked Decisions": "- Mask comments before fences",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        for stage_file in ("01-one.md", "02-two.md"):
            fill_note_sections(
                work_dir / "stages" / stage_file,
                {
                    "Locked Design": "- Stage design",
                    "Exit Criteria": "- Stage exit",
                    "Steps": "- [x] Complete stage tasks",
                },
            )
        self.run_cli(["work", "next", "masked-roadmap", "--to", "active"])
        old_roadmap = (
            "- [ ] Stage 01 (one): [stages/01-one.md](stages/01-one.md)\n"
            "- [ ] Stage 02 (two): [stages/02-two.md](stages/02-two.md)"
        )
        masked_roadmap = (
            "<!-- commented example with an unmatched fence\n"
            "```markdown\n"
            "-->\n"
            "- [ ] `01` One\n"
            "- [ ] `02` Two"
        )
        brief.write_text(brief.read_text(encoding="utf-8").replace(old_roadmap, masked_roadmap), encoding="utf-8")

        self.run_cli(["work", "next", "masked-roadmap", "--stage", "02"])
        migrated = brief.read_text(encoding="utf-8")
        self.assertIn("- [x] `01` One", migrated)
        self.assertIn("- [ ] `02` Two", migrated)
        self.assertIn("<!-- commented example with an unmatched fence", migrated)
        self.assertIn("status: done", (work_dir / "stages" / "01-one.md").read_text(encoding="utf-8"))
        self.run_cli(["verify", "--work", "masked-roadmap"])

    def test_v42_comment_markers_inside_fences_do_not_hide_roadmap(self) -> None:
        self.run_cli(["work", "new", "fenceclose", "--stages", "one,two"])
        work_dir = self.workspace / ".bywork" / "work" / "fenceclose"
        brief = work_dir / "brief.md"
        fill_note_sections(
            brief,
            {
                "Goal": "- Ignore comment markers inside code fences",
                "Boundaries": "- Preserve fenced examples",
                "Locked Decisions": "- Recognize fences outside comments only",
                "Acceptance": "- [x] Verified via `unittest`",
            },
        )
        for stage_file in ("01-one.md", "02-two.md"):
            fill_note_sections(
                work_dir / "stages" / stage_file,
                {
                    "Locked Design": "- Stage design",
                    "Exit Criteria": "- Stage exit",
                    "Steps": "- [x] Complete stage tasks",
                },
            )
        self.run_cli(["work", "next", "fenceclose", "--to", "active"])
        old_roadmap = (
            "- [ ] Stage 01 (one): [stages/01-one.md](stages/01-one.md)\n"
            "- [ ] Stage 02 (two): [stages/02-two.md](stages/02-two.md)"
        )
        masked_roadmap = (
            "```markdown\n"
            "<!--\n"
            "```\n"
            "-->\n"
            "- [ ] `01` One\n"
            "- [ ] `02` Two"
        )
        brief.write_text(brief.read_text(encoding="utf-8").replace(old_roadmap, masked_roadmap), encoding="utf-8")

        self.run_cli(["work", "next", "fenceclose", "--stage", "02"])
        migrated = brief.read_text(encoding="utf-8")
        self.assertIn("- [x] `01` One", migrated)
        self.assertIn("- [ ] `02` Two", migrated)
        self.assertIn(masked_roadmap.split("\n- [ ]", 1)[0], migrated)
        self.assertIn("status: done", (work_dir / "stages" / "01-one.md").read_text(encoding="utf-8"))
        self.run_cli(["verify", "--work", "fenceclose"])

    def test_roadmap_uses_visible_headings_and_legacy_link_case(self) -> None:
        variants = {
            "comment": "<!-- example\n## Stage Roadmap\nplaceholder\n-->\n",
            "fence": "```markdown\n## Stage Roadmap\nplaceholder\n```\n",
            "uppercase": "",
        }
        for kind, decoy in variants.items():
            with self.subTest(kind=kind):
                slug = f"roadmap-visible-{kind}"
                self.run_cli(["work", "new", slug, "--stages", "one,two"])
                work_dir = self.workspace / ".bywork" / "work" / slug
                brief = work_dir / "brief.md"
                fill_note_sections(
                    brief,
                    {
                        "Goal": "- Keep roadmap state synchronized",
                        "Boundaries": "- Preserve Markdown examples and legacy links",
                        "Locked Decisions": "- Use visible headings and case-insensitive stage paths",
                        "Acceptance": "- [x] Verified via `unittest`",
                    },
                )
                for stage_file in ("01-one.md", "02-two.md"):
                    fill_note_sections(
                        work_dir / "stages" / stage_file,
                        {
                            "Locked Design": "- Stage design",
                            "Exit Criteria": "- Stage exit",
                            "Steps": "- [x] Complete stage tasks",
                        },
                    )
                self.run_cli(["work", "next", slug, "--to", "active"])
                original = brief.read_text(encoding="utf-8")
                if decoy:
                    original = original.replace("## Stage Roadmap\n", decoy + "## Stage Roadmap\n", 1)
                else:
                    original = original.replace(
                        "- [ ] Stage 01 (one): [stages/01-one.md](stages/01-one.md)",
                        "- [ ] [Stages/01-one.md](Stages/01-one.md)",
                    )
                brief.write_text(original, encoding="utf-8")

                self.run_cli(["work", "next", slug, "--stage", "02"])
                migrated = brief.read_text(encoding="utf-8")
                expected = (
                    "- [x] [Stages/01-one.md](Stages/01-one.md)"
                    if kind == "uppercase"
                    else "- [x] Stage 01 (one): [stages/01-one.md](stages/01-one.md)"
                )
                self.assertIn(expected, migrated)
                self.assertIn("- [ ] Stage 02 (two): [stages/02-two.md](stages/02-two.md)", migrated)
                if decoy:
                    self.assertIn(decoy.rstrip("\n"), migrated)
                self.run_cli(["verify", "--work", slug])


if __name__ == "__main__":
    unittest.main()
