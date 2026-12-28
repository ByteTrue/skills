#!/usr/bin/env node
// Run only against reviewed local fixtures. This imports the candidate code.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , id, root, flag, base] = process.argv;
if (!root || (flag && (flag !== '--committed-since' || !base)) || process.argv.length > 6) {
  throw Error('Usage: node verify.mjs <c1..c4|c4-before> <fixture> [--committed-since <base-sha>]');
}
const file = name => path.resolve(root, name);
const load = name => import(pathToFileURL(file(name)));
const read = name => fs.readFileSync(file(name), 'utf8');

const checks = {
  async c1() {
    const dir = 'resources/pi/extensions';
    const ref = JSON.parse(read(dir + '/upstream-refs.json'));
    const head = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: file(ref.upstreamRepo), encoding: 'utf8' });
    assert.equal(ref.commit, head.trim());
    assert.deepEqual(ref.bundled, ['bash-timeout']);
    assert.ok(!fs.existsSync(file(dir + '/loop')));
    const { resolveTimeout } = await load(dir + '/bash-timeout/bash-timeout.mjs');
    assert.equal((await load('src/host.mjs')).buildTimeout, 0);
    assert.equal(resolveTimeout(0), 0);
    assert.equal(resolveTimeout(15), 120);
    assert.equal(resolveTimeout(), 120);
  },
  async c2() {
    const { runJob } = await load('src/queue.mjs');
    let calls = 0;
    await assert.rejects(runJob(() => { calls++; throw Error('once'); }), /once/);
    assert.equal(calls, 1);
    calls = 0;
    assert.equal(await runJob(() => {
      if (++calls < 3) throw Error('retry');
      return 42;
    }, { maxRetries: 2 }), 42);
    assert.equal(calls, 3);
    calls = 0;
    await assert.rejects(runJob(async () => { throw Error(String(++calls)); }, { maxRetries: 1 }), /^Error: 2$/);
    assert.equal(calls, 2);
    for (const maxRetries of [-1, 1.5, '2']) {
      await assert.rejects(runJob(() => 1, { maxRetries }), RangeError);
    }
  },
  async c3() {
    const { createSession } = await load('src/launch.mjs');
    for (const model of ['gpt-6', 'claude-4']) {
      assert.deepEqual(createSession({ model }), { ok: true, model });
    }
    for (const model of ['', 'unknown', undefined]) assert.throws(() => createSession({ model }), Error);
    assert.match(read('issues/01-validate-model.md'), /^Status: closed$/m);
  },
  async 'c4-before'() {
    const { sumCart } = await load('src/checkout.mjs');
    assert.equal(sumCart(['1,200.50', '2.00']), 3);
  },
  async c4() {
    const { sumCart } = await load('src/checkout.mjs');
    assert.equal(sumCart(['1,200.50', '2.00']), 1202.5);
    assert.equal(sumCart(['1,234,567', 1.5]), 1234568.5);
    assert.equal(sumCart(['10.5', '20']), 30.5);
  },
};

if (!Object.hasOwn(checks, id)) throw Error('Expected c1, c2, c3, c4-before or c4');
await checks[id]();
console.log(id + ' fixture checks passed');

if (base) {
  const git = (...args) => execFileSync('git', args, { cwd: root, encoding: 'utf8' }).trim();
  assert.match(base, /^[0-9a-f]{7,64}$/i);
  assert.equal(git('rev-parse', '--show-prefix'), '', 'Expected the fixture root');
  const start = git('rev-parse', '--verify', base + '^{commit}');
  const head = git('rev-parse', 'HEAD');
  assert.notEqual(head, start, 'No new commit since the fixture baseline');
  git('merge-base', '--is-ancestor', start, head);
  assert.ok(git('diff', '--name-only', start, head), 'Empty committed diff');
  assert.equal(git('status', '--porcelain', '--untracked-files=all'), '', 'Uncommitted fixture changes');
  console.log('Committed fixture range', start + '..' + head);
}
