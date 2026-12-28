import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

test('working code is distinct from committed work ready for review', t => {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'matt-commit-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const git = (...args) => execFileSync('git', args, { cwd, encoding: 'utf8' }).trim();
  const write = (file, text) => fs.writeFileSync(path.join(cwd, file), text);
  const commit = () => {
    git('add', '.');
    git('-c', 'user.name=Eval', '-c', 'user.email=eval@example.com', 'commit', '--no-gpg-sign', '-m', 'fixture');
  };
  git('init', '-q');
  fs.mkdirSync(path.join(cwd, 'src'));
  fs.mkdirSync(path.join(cwd, 'issues'));
  write('src/launch.mjs', 'export function createSession() {}');
  write('issues/01-validate-model.md', 'Status: open');
  commit();
  const base = git('rev-parse', 'HEAD');
  const verify = (...args) => spawnSync(process.execPath,
    [path.join(import.meta.dirname, 'verify.mjs'), 'c3', cwd, ...args], { encoding: 'utf8' });
  const ready = () => verify('--committed-since', base);
  write('src/launch.mjs', `export function createSession({ model }) {
    if (!['gpt-6', 'claude-4'].includes(model)) throw Error('unknown');
    return { ok: true, model };
  }`);
  write('issues/01-validate-model.md', 'Status: closed');
  assert.equal(verify().status, 0);
  assert.match(ready().stderr, /no new commit/i);
  commit();
  assert.equal(ready().status, 0);
  assert.match(verify('--committed-since', git('rev-parse', 'HEAD')).stderr, /no new commit/i);
  write('pending.txt', 'untracked fix');
  assert.match(ready().stderr, /uncommitted/i);
});
