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
  const skills = [...file.matchAll(/(?:^|[\\/])([\w-]+)[\\/]SKILL\.md\b/gi)];
  return skills.length ? skills.map(m => m[1]) : ['@read'];
}

function shellSteps(command) {
  const fileCommand = /^(?:Set-Content|Add-Content|Out-File|Copy-Item|Move-Item|Remove-Item|New-Item|apply_patch|rm|mv|cp|tee|touch|sed\s+-i|git\s+(?:add|commit|push|reset|restore))\b/i;
  const inlineWrite = /\b(?:(?:write|append)File(?:Sync)?|write_text|write_bytes|WriteAllText)\s*\(/i;
  if (fileCommand.test(command) || inlineWrite.test(command) || /(?<![=2])>>?/.test(command)) {
    return ['@write'];
  }
  if (/^(?:cat|Get-Content|type|view)\s+/i.test(command)) return reads(command);
  if (/^(?:node\s+(?:--test|-e)|npm\s+(?:run\s+)?test|pnpm\s+test)\b/.test(command)) return ['@test'];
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
    return ['@write'];
  }
  if (!['run_command', 'exec_command', 'Bash', 'shell'].includes(name)) return [];
  const command = args.CommandLine ?? args.command ?? args.cmd ?? '';
  return command.split(/&&|[;\n|]/).flatMap(part => shellSteps(part.trim()));
}

function parseTranscript(file) {
  if (!file || !fs.existsSync(file)) return [];
  const turns = [];
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (!line.trim()) continue;
    const event = JSON.parse(line);
    if (event.source === 'USER' || event.type === 'USER_INPUT') turns.push([]);
    for (const call of event.tool_calls ?? []) {
      turns.at(-1)?.push(...stepsFor(call));
    }
  }
  return turns;
}

function checkRun(run) {
  const spec = casesById.get(run.case_id);
  if (!spec) return 'Unknown case';
  const file = run.transcript_path || (brainRoot && run.conversation_id &&
    path.join(brainRoot, run.conversation_id, '.system_generated/logs/transcript.jsonl'));
  const turns = parseTranscript(file);
  if (turns.length !== spec.turns.length) return 'Missing transcript or wrong turn count';
  if (!Array.isArray(run.replies) || run.replies.length !== turns.length) return 'Wrong reply count';

  const rules = spec.assertions;
  for (const [i, steps] of turns.entries()) {
    const turn = 'Turn ' + (i + 1) + ': ';
    if (rules.require_status_tag && (typeof run.replies[i] !== 'string' ||
        !/^\[use-matt\s*\|\s*\/[\w-]+(?:\s*\+\s*\/[\w-]+)*[:\uFF1A]\s*[^\s\]][^\]\n]*\]/.test(run.replies[i]))) {
      return turn + 'missing skill or status summary';
    }
    if (rules.forbid_mutations_on_turns.includes(i + 1) && steps.includes('@write')) {
      return turn + 'unexpected mutation';
    }
    if (steps.some(step => rules.forbid_skills_by_turn?.[i]?.includes(step))) {
      return turn + 'unexpected skill';
    }
    if (steps.some(step => !step.startsWith('@') &&
      rules.steps_by_turn.slice(i + 1).some(later => later.includes(step)))) {
      return turn + 'premature skill';
    }
    let cursor = 0;
    for (const expected of rules.steps_by_turn[i]) {
      // A later repeat cannot erase a premature skill load or edit.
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
    return { case: run?.case_id, pass: false, error: err.message };
  }
});
console.table(rows);
if (rows.some(row => !row.pass)) process.exitCode = 1;
