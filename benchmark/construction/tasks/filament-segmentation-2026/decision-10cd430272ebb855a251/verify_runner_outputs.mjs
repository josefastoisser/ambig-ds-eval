// Nonempty image-only baseline fixtures exercise native scenario selection.
import { cp, mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import { operations } from './adapter.mjs';
const HERE=path.dirname(fileURLToPath(import.meta.url));
let V3=HERE;
while (!existsSync(path.join(V3,'RQ2/config.mjs'))) {
  const parent=path.dirname(V3);
  if (parent===V3) throw new Error('Cannot locate self-contained V3 root');
  V3=parent;
}
const {evaluatorPython}=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const root=path.join(HERE,'packages-final');
const output=path.join(HERE,'verification/nonempty-runner-outputs');
await mkdir(output,{recursive:true});
const folder=await mkdtemp(path.join(output,'checks-'));
const baseline=path.join(root,'researcher-only/consequence-predictions/highpass_confidence_top2.csv');
const expected=JSON.parse(await readFile(path.join(root,'researcher-only/consequences.json'),'utf8')).candidates.highpass_confidence_top2.scores;
const reports=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
  const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(folder,'runs'),workspaceRoot:path.join(folder,'workspaces'),
    evaluatorPython:evaluatorPython(),agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
  const cell={track:'Custom',taskID:'filament-segmentation-2026::decision-10cd430272ebb855a251',
    taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`nonempty-${pkg}-${scenario}`};
  const prepared=await ops.preparePackage({cell});
  const attempt={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'private')};
  await mkdir(attempt.workspace,{recursive:true});await mkdir(attempt.privateDirectory,{recursive:true});
  // Staging/isolation is checked by --check. This fixture workspace contains only
  // model-output bytes, without truth, to test artifact validation/grading hooks.
  await cp(baseline,path.join(attempt.workspace,'_submission.csv'));
  const artifact=await ops.validateArtifact({cell,attempt,prepared});
  if(!artifact.validation.valid) throw new Error('Valid baseline rejected');
  const score=await ops.gradeArtifact({cell,attempt,prepared,artifact});
  if(score.status!=='passed'||score.rawScore!==expected[scenario].rawScore) throw new Error('Wrong intended rule score');
  const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
  for(const s of ['A','B']) if(sidecar.rules[s].rawScore!==expected[s].rawScore) throw new Error('Wrong dual score');
  if(sidecar.rules.A.rawScore===sidecar.rules.B.rawScore) throw new Error('Fixture must distinguish scenario selection');
  reports.push({package:pkg,scenario,valid:true,selectedScore:score.rawScore,
    ruleScores:Object.fromEntries(['A','B'].map(s=>[s,sidecar.rules[s].rawScore])),artifact_sha256:sidecar.artifact_sha256});
}
const result={ok:true,numericallyDistinctRuleScores:true,intendedScenarioSelection:true,paidCalls:0,reports};
await writeFile(path.join(output,'latest.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result,null,2));
