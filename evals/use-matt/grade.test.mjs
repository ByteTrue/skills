import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

function grade(t, runs) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'matt-grade-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  for (const run of runs) {
    if (!run.turns) continue;
    run.transcript_path = 'trace.jsonl';
    const events = run.turns.flatMap((calls) => [
      { source: 'USER', type: 'USER_INPUT' },
      ...calls.map((call) => ({ tool_calls: [call] })),
    ]);
    fs.writeFileSync(path.join(dir, run.transcript_path), events.map(e => JSON.stringify(e)).join('\n'));
    delete run.turns;
  }
  const results = path.join(dir, 'results.json');
  fs.writeFileSync(results, JSON.stringify(runs));
  return spawnSync(process.execPath, [path.join(import.meta.dirname, 'grade.mjs'), results],
    { encoding: 'utf8', cwd: dir });
}

const tag = '[use-matt | /implement: build retries]';

test('empty batches and ungradable runs fail', (t) => {
  for (const runs of [
    [], [{ case_id: 'unknown' }], [{ case_id: 'c2', replies: [tag] }],
    [{ case_id: 'c2', replies: [tag, tag] }],
    [{ case_id: 'c2', replies: [tag, tag], transcript_path: 'missing.jsonl' }],
  ]) {
    assert.equal(grade(t, runs).status, 1, JSON.stringify(runs));
  }
});

const read = (file) => ({ name: 'view_file', args: { AbsolutePath: file } });
const skill = (name) => read('C:/skills/' + name + '/SKILL.md');
const shell = (command) => ({ name: 'run_command', args: { CommandLine: command } });
const start = ['use-matt', 'ask-matt'].map(skill);
const interview = ['grill-with-docs', 'grilling'].map(skill);
const build = [skill('implement'), skill('tdd'), { name: 'apply_patch', args: { patch: 'change' } },
  shell('node --test'), skill('code-review'), shell('git diff HEAD~1'), skill('retro')];

test('c2 needs ordered work after the interview, including review before retro', (t) => {
  const first = [...start, ...interview];
  const check = (turns, replies = ['[use-matt | /grilling: clarify retries]', tag]) =>
    grade(t, [{ case_id: 'c2', replies, turns }]).status;
  assert.equal(check([first, build]), 0);
  assert.equal(check([first, [build[2], ...build]]), 1);
  assert.equal(check([first, [skill('retro'), ...build]]), 1);
  const pretend = (skill) => ({ name: 'Skill', args: { skill } });
  assert.equal(check([first, [skill('implement'), skill('tdd'), pretend('@write'),
    pretend('@test'), skill('code-review'), pretend('@diff'), skill('retro')]]), 1);
  assert.equal(check([first, build.toReversed()]), 1);
  assert.equal(check([first, build.filter(c => c.name === 'view_file')]), 1);
  assert.equal(check([first.concat(build), []]), 1);
  assert.equal(check([first, build], [tag]), 1);
  assert.equal(check([first, build], [tag, '[use-matt | fake]']), 1);
});

test('read-only turns stay read-only and a new request starts its own interview', (t) => {
  const first = [...start, read('src/retry.mjs')];
  const replies = ['[use-matt | /ask-matt: explain retry]', '[use-matt | /grilling: choose delay]'];
  const check = (...turns) => grade(t, [{ case_id: 'c5', turns, replies }]).status;
  assert.equal(check(first, interview), 0);
  assert.equal(check([...first, skill('implement')], interview), 1);
  assert.equal(check([], [...first, ...interview]), 1);
  assert.equal(check([...first, ...interview], interview), 1);
  for (const action of [{ name: 'replace_file_content' }, shell('echo x > src/file'),
    shell('node -e "fs.writeFileSync(file, data)"'), shell('Set-Content src/file x'), { name: 'apply_patch' }]) {
    assert.equal(check(first, [...interview, action]), 1, JSON.stringify(action));
  }
});

test('explicit Skill calls and shell reads count, path mentions do not', (t) => {
  const check = (call) => grade(t, [{ case_id: 'c6', replies: ['[use-matt | /triage: check backlog]'],
    turns: [[{ name: 'Skill', args: { skill: 'use-matt' } },
      shell('Get-Content ..\\ask-matt\\SKILL.md'), call, read('issues/101.md')]] }]).status;
  assert.equal(check(shell('cat ../triage/SKILL.md')), 0);
  assert.equal(check(shell('echo skills/triage/SKILL.md')), 1);
});

test('remaining fixture routes accept completed work and reject a missing last action', (t) => {
  const cases = {
    c1: [[...start, ...interview], build],
    c3: [[...start, ...build]],
    c4: [[...start, skill('diagnosing-bugs'), shell('node -e "sumCart()"')],
      [{ name: 'edit_file' }, shell('npm test'), skill('retro')]],
    c6: [[...start, skill('triage'), read('issues/101.md')]],
  };
  for (const [case_id, turns] of Object.entries(cases)) {
    const check = () => grade(t, [{ case_id, turns, replies: turns.map(() => tag) }]).status;
    assert.equal(check(), 0, case_id);
    turns.at(-1).pop();
    assert.equal(check(), 1, case_id);
  }
});
