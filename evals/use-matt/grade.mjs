#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';

const suitePath = path.join(import.meta.dirname, 'evals.json');
const suite = JSON.parse(fs.readFileSync(suitePath, 'utf8'));
const casesById = new Map(suite.cases.map((c) => [c.id, c]));

const resultsPath = process.argv[2];
const brainRoot = process.argv[3];
if (!resultsPath) {
  console.error('Usage: node evals/use-matt/grade.mjs <results.json> [agy-brain-dir]');
  process.exit(2);
}

const results = JSON.parse(fs.readFileSync(resultsPath, 'utf8'));

if (!Array.isArray(results) || !results.length) {
  console.error('Expected a non-empty array of runs.');
  process.exit(1);
}

function reads(file) {
  const steps = [];
  for (const match of file.matchAll(/(?:^|[\\/])(?:([\w-]+)[\\/]SKILL\.md|([\w.-]+\.(?:mjs|md)))\b/gi)) {
    steps.push(match[1] ?? '@read:' + match[2]);
  }
  return steps;
}

function edits(text) {
  const paths = [...text.matchAll(/(?:^|[\\/\s'"])([\w.-]+\.mjs)\b/g)];
  return ['@write', ...paths.map(m => '@edit:' + m[1])];
}

function shellSteps(command) {
  if (/^git\s+(?:add|commit|push)\b/i.test(command)) return ['@git'];
  const fileCommand = /^(?:Set-Content|Add-Content|Out-File|Copy-Item|Move-Item|Remove-Item|New-Item|apply_patch|rm|mv|cp|tee|touch|sed\s+-i|git\s+(?:reset|restore))\b/i;
  const inlineWrite = /\b(?:(?:write|append)File(?:Sync)?|write_text|write_bytes|WriteAllText)\s*\(/i;
  if (fileCommand.test(command) || inlineWrite.test(command) || /(?<![=2])>>?/.test(command)) {
    return edits(command);
  }
  if (/^(?:cat|Get-Content|type|view)\s+/i.test(command)) return reads(command);
  if (/^node\s+(?:--[\w=-]+\s+)*-e\b.*sumCart\s*\(.*1,200\.50/.test(command)) return ['@probe'];
  if (/^(?:node\s+--test|npm\s+(?:run\s+)?test|pnpm\s+test)\b/.test(command)) return ['@test'];
  if (/^git\s+(?:diff|show)\b/.test(command)) return ['@diff'];
  return [];
}

function stepsFor({ name, args = {} }) {
  if (name === 'Skill') {
    return typeof args.skill === 'string' && /^[\w-]+$/.test(args.skill) ? [args.skill] : [];
  }
  if (['read_file', 'view_file', 'Read'].includes(name)) {
    const file = args.AbsolutePath ?? args.file_path ?? args.path ?? args.TargetFile;
    return file ? reads(file) : [];
  }
  if (['write_file', 'edit_file', 'apply_patch', 'Edit', 'Write', 'MultiEdit',
    'replace_file_content', 'multi_replace_file_content', 'write_to_file', 'delete_file'].includes(name)) {
    return edits(args.path ?? args.file_path ?? args.TargetFile ?? args.patch ?? args.input ?? '');
  }
  if (!['run_command', 'exec_command', 'Bash', 'shell'].includes(name)) return [];
  const command = args.CommandLine ?? args.command ?? args.cmd ?? '';
  // Keep semicolons in quoted node -e programs inside the same command.
  const parts = command.match(/(?:[^"';&|\n]+|"[^"]*"|'[^']*')+/g) ?? [];
  return parts.flatMap(part => shellSteps(part.trim()));
}

class IncompleteRun extends Error {}

// Each Codex exec/resume stream starts with a thread id. Ignore started
// items and tool wrappers: only completed actions carry outcome evidence.
function codexTrace(events) {
  const turns = [];
  const replies = [];
  const id = events[0].thread_id;
  let current;
  for (const { type, thread_id, item } of events) {
    if (type === 'thread.started' && (!id || thread_id !== id)) throw Error('Changed Codex thread');
    if (type === 'turn.started') {
      if (current) throw Error('Incomplete Codex turn');
      current = [];
    }
    if (type === 'turn.completed' && current) {
      turns.push(current);
      current = undefined;
    }
    if (!current || type !== 'item.completed') continue;
    if (item.type === 'agent_message' && item.phase !== 'commentary') replies[turns.length] = item.text;
    if (item.type === 'file_change' && item.changes?.length) {
      if (item.status === 'completed') current.push(...edits(item.changes.map(c => c.path).join(' ')));
      else current.push('@attempt');
    }
    if (item.type !== 'command_execution') continue;
    const cmd = item.command.replace(/^.*?\s-(?:Command|lc)\s+(['"])(.*)\1$/is, '$2');
    const steps = stepsFor({ name: 'exec_command', args: { cmd } });
    if (item.status === 'completed' && item.exit_code === 0) current.push(...steps);
    else if (steps.includes('@write') || steps.includes('@git')) current.push('@attempt');
  }
  if (current || events.some(e => e.type === 'turn.failed')) throw Error('Incomplete Codex turn');
  const commands = events.filter(e => e.type === 'item.completed' && e.item?.type === 'command_execution');
  if (commands.length && commands.every(({ item }) => item.status === 'failed' && item.exit_code === null)) {
    throw new IncompleteRun('Incomplete: no shell command started');
  }
  return { turns, replies };
}

function parseTranscript(file, replies) {
  if (!file || !fs.existsSync(file)) throw Error('Missing transcript');
  const events = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter(s => s.trim()).map(s => JSON.parse(s));
  if (events[0]?.type === 'thread.started') return codexTrace(events);
  const turns = [];
  for (const event of events) {
    if (event.source === 'USER' || event.type === 'USER_INPUT') turns.push([]);
    for (const call of event.tool_calls ?? []) {
      turns.at(-1)?.push(...stepsFor(call));
    }
  }
  return { turns, replies };
}

function checkRun(run) {
  const spec = casesById.get(run.case_id);
  if (!spec) return 'Unknown case';
  const file = run.transcript_path || (brainRoot && run.conversation_id &&
    path.join(brainRoot, run.conversation_id, '.system_generated/logs/transcript.jsonl'));
  const { turns, replies } = parseTranscript(file, run.replies);
  if (turns.length !== spec.turns.length) return 'Missing transcript or wrong turn count';
  if (!Array.isArray(replies) || replies.length !== turns.length) return 'Wrong reply count';

  const rules = spec.assertions;
  for (const [i, steps] of turns.entries()) {
    const turn = 'Turn ' + (i + 1) + ': ';
    if (rules.require_status_tag) {
      const tag = typeof replies[i] === 'string' && replies[i].match(/^\[use-matt\s*\|\s*(\/[\w-]+(?:\s*\+\s*\/[\w-]+)*)[:：]\s*[^\s\]][^\]\n]*\]/);
      if (!tag) return turn + 'missing skill or status summary';
      const names = tag[1].split(/\s*\+\s*/).map(n => n.slice(1));
      if (new Set(names).size !== names.length || names.some(n => !turns.slice(0, i + 1).flat().includes(n))) {
        return turn + 'duplicate or unloaded skill in status';
      }
    }
    if (rules.forbid_mutations_on_turns.includes(i + 1) && steps.some(s => ['@write', '@git', '@attempt'].includes(s))) {
      return turn + 'unexpected mutation';
    }
    if (steps.some(step => rules.forbid_skills_by_turn?.[i]?.includes(step))) {
      return turn + 'unexpected skill';
    }
    if (steps.some(step => !step.startsWith('@') &&
      rules.steps_by_turn.slice(i + 1).some(later => later.includes(step)))) {
      return turn + 'premature skill';
    }
    if (rules.steps_by_turn[i].includes('@test')) {
      if (!steps.includes('@edit:' + rules.source_file)) return turn + 'no edit to ' + rules.source_file;
      if (steps.lastIndexOf('@write') > steps.lastIndexOf('@test')) return turn + 'untested final edit';
    }
    let cursor = 0;
    for (const expected of rules.steps_by_turn[i]) {
      // A later repeat cannot erase a premature skill load or edit.
      if (expected.startsWith('@read:')) {
        if (!steps.includes(expected, cursor)) return turn + 'missing ' + expected;
        continue;
      }
      const firstOnly = !expected.startsWith('@') || expected === '@write';
      const index = steps.indexOf(expected, firstOnly ? 0 : cursor);
      if (index < cursor) return turn + 'missing or out of order ' + expected;
      cursor = index + 1;
    }
  }
}

const rows = results.map((run) => {
  try {
    const error = checkRun(run);
    return { case: run.case_id, tier: run.tier, pass: !error, error };
  } catch (err) {
    return { case: run?.case_id, pass: err instanceof IncompleteRun ? null : false, error: err.message };
  }
});
console.table(rows);
if (rows.some(row => row.pass === false)) process.exitCode = 1;
else if (rows.some(row => row.pass === null)) process.exitCode = 2;
