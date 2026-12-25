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

function parseTranscript(transcriptPath) {
  if (!transcriptPath || !fs.existsSync(transcriptPath)) {
    return { skillsRead: new Set(), mutationsByTurn: [] };
  }
  const lines = fs.readFileSync(transcriptPath, 'utf8').split(/\r?\n/).filter(Boolean);
  const skillsRead = new Set();
  const mutationsByTurn = [0];
  let turnIdx = 0;
  let seenTool = false;

  for (const line of lines) {
    const e = JSON.parse(line);
    if ((e.source === 'USER' || e.type === 'USER_INPUT') && seenTool) {
      mutationsByTurn.push(0);
      turnIdx++;
    }
    for (const tc of e.tool_calls || []) {
      seenTool = true;
      const argsStr = JSON.stringify(tc.args || {});
      for (const m of argsStr.matchAll(/skills[\\/]+([A-Za-z0-9_-]+)[\\/]+SKILL\.md/g)) {
        skillsRead.add(m[1]);
      }
      if (
        tc.name === 'write_file' ||
        tc.name === 'edit_file' ||
        /Set-Content|Out-File|Copy-Item|git commit/i.test(argsStr)
      ) {
        mutationsByTurn[turnIdx]++;
      }
    }
  }
  return { skillsRead, mutationsByTurn };
}

let failed = 0;
const rows = [];

for (const run of results) {
  const spec = casesById.get(run.case_id);
  if (!spec) continue;

  const transcriptPath =
    run.transcript_path ||
    (brainRoot && run.conversation_id
      ? path.join(brainRoot, run.conversation_id, '.system_generated/logs/transcript.jsonl')
      : null);

  const { skillsRead, mutationsByTurn } = parseTranscript(transcriptPath);
  const replies = run.replies || [];

  const tagOk =
    !spec.assertions.require_status_tag ||
    (replies.length > 0 && replies.every((r) => /^\[use-matt\s*\|[^\]]+\]/.test(String(r).trim())));

  const missingSkills = transcriptPath
    ? spec.assertions.must_read_skills.filter((s) => !skillsRead.has(s))
    : [];

  const illegalMutationTurns = transcriptPath
    ? spec.assertions.forbid_mutations_on_turns.filter((t) => (mutationsByTurn[t - 1] || 0) > 0)
    : [];

  const pass = tagOk && missingSkills.length === 0 && illegalMutationTurns.length === 0;
  if (!pass) failed++;

  rows.push({
    case: `${run.case_id}${run.tier ? '-' + run.tier : ''}`,
    pass,
    tagOk,
    missingSkills: missingSkills.join(',') || '-',
    illegalTurns: illegalMutationTurns.join(',') || '-',
    firstTag: (replies[0] || '').trim().match(/^\[[^\]]+\]/)?.[0] || '(MISSING)',
  });
}

console.table(rows);
if (failed > 0) {
  console.error(`${failed} evaluation run(s) failed assertions.`);
  process.exit(1);
}
