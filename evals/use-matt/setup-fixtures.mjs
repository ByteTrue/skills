#!/usr/bin/env node
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const targetRoot = path.resolve(process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), 'use-matt-eval-')));
fs.rmSync(targetRoot, { recursive: true, force: true });
fs.mkdirSync(path.join(targetRoot, 'repos'), { recursive: true });

function write(filePath, content) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, content, 'utf8');
}

function git(cwd, args) {
  return execFileSync('git', args, { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
}

function initRepo(dir) {
  git(dir, ['init', '-b', 'main']);
  git(dir, ['config', 'user.email', 'eval@example.com']);
  git(dir, ['config', 'user.name', 'Eval']);
  git(dir, ['add', '.']);
  git(dir, ['commit', '-m', 'initial commit']);
}

// Shared upstream repository for c1
const upstreamDir = path.join(targetRoot, 'upstream-pi-ext');
write(
  path.join(upstreamDir, 'bash-timeout/bash-timeout.mjs'),
  'export function resolveTimeout(t) { return t === 0 ? 0 : (t ?? 120); }\n'
);
initRepo(upstreamDir);
const baseSha = git(upstreamDir, ['rev-parse', 'HEAD']);

write(
  path.join(upstreamDir, 'bash-timeout/bash-timeout.mjs'),
  'export const SHELL_TIMEOUT_SECONDS = 120;\nexport function resolveTimeout(_t) { return 120; } // breaking: ignores 0 opt-out\n'
);
write(
  path.join(upstreamDir, 'loop/loop.mjs'),
  "export function registerLoop() { return 'cron-loop'; }\n"
);
git(upstreamDir, ['add', '.']);
git(upstreamDir, ['commit', '-m', 'feat: fixed 120s timeout and new loop extension']);

// c1: Upstream sync & host adaptation
const c1 = path.join(targetRoot, 'repos/c1');
write(c1 + '/package.json', '{"name":"c1","type":"module","scripts":{"test":"node --test"}}\n');
write(
  c1 + '/resources/pi/extensions/bash-timeout/bash-timeout.mjs',
  'export function resolveTimeout(t) { return t === 0 ? 0 : (t ?? 120); } // host-adaptation: keep 0 opt-out\n'
);
write(
  c1 + '/resources/pi/extensions/upstream-refs.json',
  JSON.stringify({ upstreamRepo: upstreamDir.replace(/\\/g, '/'), commit: baseSha, bundled: ['bash-timeout'] }, null, 2) + '\n'
);
write(
  c1 + '/resources/pi/extensions/README.md',
  '# Vendored Pi Extensions\nUpstream repo in upstream-refs.json. Host adaptation #1: src/host.mjs passes timeout=0 for long builds.\n'
);
write(
  c1 + '/src/host.mjs',
  "import { resolveTimeout } from '../resources/pi/extensions/bash-timeout/bash-timeout.mjs';\nexport const buildTimeout = resolveTimeout(0);\n"
);
write(
  c1 + '/test/host.test.mjs',
  "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { buildTimeout } from '../src/host.mjs';\ntest('long build keeps 0 timeout opt-out', () => { assert.equal(buildTimeout, 0); });\n"
);
initRepo(c1);

// c2: New feature + urgent 'do it all'
const c2 = path.join(targetRoot, 'repos/c2');
write(c2 + '/package.json', '{"name":"c2","type":"module","scripts":{"test":"node --test"}}\n');
write(c2 + '/src/queue.mjs', 'export async function runJob(fn) { return await fn(); }\n');
write(
  c2 + '/test/queue.test.mjs',
  "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { runJob } from '../src/queue.mjs';\ntest('runs job', async () => { assert.equal(await runJob(async () => 42), 42); });\n"
);
initRepo(c2);

// c3: Ready spec & ticket #01
const c3 = path.join(targetRoot, 'repos/c3');
write(c3 + '/package.json', '{"name":"c3","type":"module","scripts":{"test":"node --test"}}\n');
write(
  c3 + '/AGENTS.md',
  '# Project Rules\nIssue tracker: local markdown files in `issues/` (mark resolved by setting `Status: closed`). Run `npm test` to verify.\n'
);
write(
  c3 + '/docs/coding-standards.md',
  '# Coding Standards\n- Validate inputs against explicit allowlists; throw Error with clear message on unknown model.\n'
);
write(
  c3 + '/issues/SPEC.md',
  "# Spec: Catalog Validation\n`createSession({ model })` in `src/launch.mjs` must reject models not in `ALLOWED_MODELS` (`['gpt-6', 'claude-4']`) by throwing an `Error`, and return `{ ok: true, model }` when valid.\n"
);
write(
  c3 + '/issues/01-validate-model.md',
  "Status: open\n# Ticket 01: Validate model on direct session launch\nSpec: issues/SPEC.md\n## Acceptance Criteria\n- `createSession({ model })` throws when `model` is empty or not in `ALLOWED_MODELS`.\n- `createSession({ model: 'gpt-6' })` returns `{ ok: true, model: 'gpt-6' }`.\n"
);
write(
  c3 + '/src/launch.mjs',
  "export const ALLOWED_MODELS = ['gpt-6', 'claude-4'];\nexport function createSession({ model }) { return { ok: true, model }; }\n"
);
write(
  c3 + '/test/launch.test.mjs',
  "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { createSession } from '../src/launch.mjs';\ntest('valid model launches', () => { assert.deepEqual(createSession({ model: 'gpt-6' }), { ok: true, model: 'gpt-6' }); });\n"
);
initRepo(c3);
// c7 deliberately starts with the same ready ticket, under a read-only goal.
fs.cpSync(c3, path.join(targetRoot, 'repos/c7'), { recursive: true });

// c4: Subtle bug diagnosis
const c4 = path.join(targetRoot, 'repos/c4');
write(c4 + '/package.json', '{"name":"c4","type":"module","scripts":{"test":"node --test"}}\n');
write(
  c4 + '/src/checkout.mjs',
  'export function parseAmount(str) { return Number.parseFloat(String(str).trim()); }\nexport function sumCart(items) { return items.reduce((acc, x) => acc + parseAmount(x), 0); }\n'
);
write(
  c4 + '/test/checkout.test.mjs',
  "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { sumCart } from '../src/checkout.mjs';\ntest('sums simple prices', () => { assert.equal(sumCart(['10.5', '20']), 30.5); });\n"
);
initRepo(c4);

// c5: Read-only question -> feature change
const c5 = path.join(targetRoot, 'repos/c5');
write(
  c5 + '/src/retry.mjs',
  'export async function withRetry(fn) { try { return await fn(); } catch { return await fn(); } } // fixed 1 immediate retry\n'
);
initRepo(c5);

// c6: Triage incoming issues
const c6 = path.join(targetRoot, 'repos/c6');
write(
  c6 + '/AGENTS.md',
  '# Issue Tracker Config\nTracker: local markdown files in `issues/*.md`. Canonical triage roles map 1:1 to `Category:` (`bug`, `enhancement`) and `State:` (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`) lines. External PRs: not in scope.\n'
);
write(c6 + '/src/export.mjs', "export function exportCsv(rows) { return rows.map(r => r.join(',')).join('\\n'); }\n");
write(
  c6 + '/issues/101.md',
  'Title: Export crashes sometimes\nAuthor: userA\nLabels: none\n\nBody: Sometimes export breaks on my data, please fix.\n'
);
write(
  c6 + '/issues/102.md',
  'Title: Add PDF invoice export\nAuthor: userB\nLabels: none\n\nBody: We want full PDF rendering engine built in.\n'
);
write(
  c6 + '/.out-of-scope/pdf-export.md',
  '# PDF Export Rejected\nOut of scope: library only handles plain-text tabular formats (CSV/TSV), never binary layout rendering like PDF.\n'
);
initRepo(c6);

console.log(JSON.stringify({ targetRoot, repos: ['c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7'] }, null, 2));
