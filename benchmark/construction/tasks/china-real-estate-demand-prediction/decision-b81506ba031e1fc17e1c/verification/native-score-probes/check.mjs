// Host-only correctness probes. No agent, Docker, credentials or model calls.
import { existsSync } from 'node:fs';
import { cp, mkdir, mkdtemp, writeFile, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const HERE=path.dirname(fileURLToPath(import.meta.url));
const CASE=path.resolve(HERE,'../..');
const ROOT=path.join(CASE,'packages-final');
let V3=CASE;
while(!existsSync(path.join(V3,'RQ2/config.mjs'))) {
  const parent=path.dirname(V3);if(parent===V3)throw new Error('V3 missing');V3=parent;
}
const {evaluatorPython}=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const {operations}=await import(pathToFileURL(path.join(ROOT,'run.mjs')));
const dir=await mkdtemp(path.join(HERE,'staging-'));
const reports=[];
for(const pkg of ['A','B']) for(const probe of ['negative','gated']) {
  const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(dir,'runs'),workspaceRoot:path.join(dir,'workspaces'),
    evaluatorPython:evaluatorPython(),agentImage:`offline@sha256:${'0'.repeat(64)}`},ROOT,pkg,pkg);
  const cell={track:'Custom',taskID:'china-real-estate-demand-prediction::decision-b81506ba031e1fc17e1c',
    taskVariant:'Full',instructionCondition:'Ordinary',cellID:`native-score-${pkg}-${probe}`};
  const prepared=await ops.preparePackage({cell});
  const attempt={workspace:path.join(dir,pkg+probe,'workspace'),privateDirectory:path.join(dir,pkg+probe,'private')};
  await ops.stageWorkspace({cell,attempt,prepared});
  await cp(path.join(HERE,probe+'.csv'),path.join(attempt.workspace,'_submission.csv'));
  const artifact=await ops.validateArtifact({attempt,prepared});
  if(!artifact.validation.valid)throw new Error('Probe rejected as invalid');
  const score=await ops.gradeArtifact({attempt,prepared,artifact});
  if(score.status!=='passed'||(probe==='negative'?!(score.rawScore<0):score.rawScore!==0))throw new Error('Native score clipped or invalid status');
  const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
  if(Object.values(sidecar.rules).some(r=>r.status!=='passed'||(probe==='negative'?!(r.rawScore<0):r.rawScore!==0)))throw new Error('Dual score sidecar mismatch');
  reports.push({package:pkg,scenario:pkg,probe,valid:true,score:score.rawScore,status:score.status,
    both_rules_preserved:true,gate_triggered:score.diagnostics.gate_triggered});
}
const result={ok:true,negative_valid_scores_preserved:true,gate_zero_is_valid:true,paidCalls:0,reports};
await writeFile(path.join(CASE,'verification/native-score-checks.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result,null,2));
