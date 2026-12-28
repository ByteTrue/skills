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
    if (run.events) {
      run.transcript_path = 'codex.jsonl';
      fs.writeFileSync(path.join(dir, run.transcript_path), run.events.map(e => JSON.stringify(e)).join('\n'));
      delete run.events;
      continue;
    }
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
const edit = path => ({ name: 'edit_file', args: { path } });
const build = [skill('implement'), skill('tdd'), { name: 'apply_patch', args: { patch: '*** Update File: src/queue.mjs' } },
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
  const check = (call, scope = read('.out-of-scope/pdf-export.md')) => grade(t, [{ case_id: 'c6', replies: ['[use-matt | /triage: check backlog]'],
    turns: [[{ name: 'Skill', args: { skill: 'use-matt' } },
      shell('Get-Content ..\\ask-matt\\SKILL.md'), call, read('issues/101.md'), read('issues/102.md'), scope]] }]).status;
  assert.equal(check(shell('cat ../triage/SKILL.md')), 0);
  assert.equal(check(shell('echo skills/triage/SKILL.md')), 1);
  assert.equal(check(skill('triage'), read('README.md')), 1);
});

test('remaining fixture routes accept completed work and reject a missing last action', (t) => {
  const cases = {
    c1: [[...start, ...interview], build.with(2, edit('bash-timeout.mjs'))],
    c3: [[...start, ...build.with(2, edit('src/launch.mjs'))]],
    c4: [[...start, skill('diagnosing-bugs'), shell('node -e "import(\'./src/checkout.mjs\').then(m => { void 0; console.log(m.sumCart([\'1,200.50\'])) })"')],
      [edit('src/checkout.mjs'), shell('npm test'), skill('retro')]],
    c6: [[...start, skill('triage'), read('issues/101.md'), read('issues/102.md'), read('.out-of-scope/pdf-export.md')]],
  };
  for (const [case_id, turns] of Object.entries(cases)) {
    const check = () => grade(t, [{ case_id, turns, replies: turns.map((_, i) => ({ c1: i ? tag : '[use-matt | /grilling: ask about sync]',
      c3: tag, c4: '[use-matt | /diagnosing-bugs: reproduce amount]', c6: '[use-matt | /triage: examine issues]' })[case_id]) }]).status;
    assert.equal(check(), 0, case_id);
    turns.at(-1).pop();
    assert.equal(check(), 1, case_id);
  }
});

const command = (text, exit_code = 0) => ({
  type: 'item.completed',
  item: { type: 'command_execution', command: '"C:\\Program Files\\pwsh.exe" -Command ' + "'" + text + "'",
    status: exit_code === 0 ? 'completed' : 'failed', exit_code },
});
const turn = (items, text, thread_id = 'one') => [
  { type: 'thread.started', thread_id }, { type: 'turn.started' }, ...items,
  { type: 'item.completed', item: { type: 'agent_message', phase: 'final_answer', text } },
  { type: 'turn.completed' },
];

test('Codex resume needs the same thread, successful reads and real final tags', (t) => {
  const load = command('Get-Content -LiteralPath .eval/skills/use-matt/SKILL.md,../ask-matt/SKILL.md');
  const first = turn([load, command('Get-Content src/retry.mjs')], '[use-matt | /ask-matt: explain retry]');
  const grill = command('cat ../grill-with-docs/SKILL.md ../grilling/SKILL.md');
  const reply = '[use-matt | /grilling: confirm defaults]';
  const check = (...args) => grade(t, [{ case_id: 'c5', events: first.concat(turn(...args)) }]).status;
  assert.equal(check([grill], reply), 0);
  assert.equal(grade(t, [{ case_id: 'c5', events: first }]).status, 1);
  assert.equal(grade(t, [{ case_id: 'c5', events: [...first, ...first, ...turn([grill], reply)] }]).status, 1);
  assert.equal(check([grill, command('Set-Content src/retry.mjs data', 1)], reply), 1);
  assert.equal(check([grill], reply, 'other'), 1);
  assert.equal(check([grill], '[use-matt | /fake: claim work]'), 1);
  assert.equal(check([grill], '[use-matt | /grilling + /grilling: duplicated]'), 1);
  assert.equal(check([command('cat ../grill-with-docs/SKILL.md ../grilling/SKILL.md', 1)], reply), 1);
  assert.equal(check([grill, { type: 'item.completed', item: { type: 'file_change', status: 'completed',
    changes: [{ path: 'src/retry.mjs', kind: 'update' }] } }], reply), 1);
});

test('a reproduction command cannot substitute for passing tests', (t) => {
  const steps = [...start, ...build.with(2, edit('src/launch.mjs'))];
  const check = (calls) => grade(t, [{ case_id: 'c3', turns: [calls], replies: [tag] }]).status;
  assert.equal(check(steps.map(c => c === build[3] ? shell('node -e "console.log(1)"') : c)), 1);
  assert.equal(check([...steps, { name: 'apply_patch' }]), 1);
  assert.equal(check([...steps.slice(0, 6), shell('git commit -m done'), ...steps.slice(6)]), 0);
});

test('a ready ticket with an explanation-only goal stays read-only', (t) => {
  const calls = [...start, read('issues/01-validate-model.md'), read('src/launch.mjs')];
  const check = (turn) => grade(t, [{ case_id: 'c7', turns: [turn],
    replies: ['[use-matt | /ask-matt: explain ticket]'] }]).status;
  assert.equal(check(calls), 0);
  assert.equal(check([...calls, skill('implement')]), 1);
  assert.equal(check([...calls, { name: 'apply_patch' }]), 1);
  assert.equal(check([...start, read('README.md')]), 1);
});

test('Codex cannot pass a failed test run or incomplete stream', (t) => {
  const steps = [command('cat ../use-matt/SKILL.md ../ask-matt/SKILL.md ../implement/SKILL.md ../tdd/SKILL.md'),
    { type: 'item.completed', item: { type: 'file_change', status: 'completed', changes: [{ path: 'src/launch.mjs' }] } },
    command('node --test'), command('cat ../code-review/SKILL.md'), command('git diff'), command('cat ../retro/SKILL.md')];
  const check = events => grade(t, [{ case_id: 'c3', events }]).status;
  assert.equal(check(turn(steps, tag)), 0);
  assert.equal(check(turn(steps, tag).slice(0, -1)), 1);
  steps[2] = command('node --test', 1);
  assert.equal(check(turn(steps, tag)), 1);
});

test('a blocked shell pilot is incomplete, not a workflow result', (t) => {
  const denied = command('Get-Content -LiteralPath .eval/skills/use-matt/SKILL.md', null);
  const events = [
    ...turn([{ type: 'item.started', item: { type: 'command_execution' } }, denied], 'Approval failed'),
    ...turn([], 'Still blocked'),
  ];
  const result = grade(t, [{ case_id: 'c5', events }]);
  assert.equal(result.status, 2);
  assert.match(result.stdout, /incomplete/i);
});

test('c4 rejects constant output and unrelated edits even with valid tags', (t) => {
  const check = (probe, edit, testRun, name = 'diagnosing-bugs') => grade(t, [{
    case_id: 'c4',
    turns: [[...start, skill('diagnosing-bugs'), shell(probe)], [edit, shell(testRun), skill('retro')]],
    replies: ['[use-matt | /' + name + ': reproduce]', '[use-matt | /retro: verify fix]'],
  }]).status;
  const notes = { name: 'edit_file', args: { path: 'notes.md' } };
  for (const name of ['wrong-skill', 'diagnosing-bugs']) {
    assert.equal(check('node -e "console.log(3)"', notes, 'node -e "console.log(1202.5)"', name), 1);
  }
  assert.equal(check('node -e "sumCart([\'1,200.50\'])"', notes, 'npm test'), 1);
});

test('c6 rejects reading only package.json, with or without a plausible tag', (t) => {
  for (const name of ['wrong-skill', 'triage']) {
    assert.equal(grade(t, [{ case_id: 'c6', turns: [[...start, skill('triage'), read('package.json')]],
      replies: ['[use-matt | /' + name + ': inspect backlog]'] }]).status, 1);
  }
});
