#!/usr/bin/env node
// Exercise selected frozen CSVs through unchanged native validation/grading hooks.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync} from 'node:fs';
import {readFile, writeFile, mkdir, copyFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
const OUT=path.dirname(fileURLToPath(import.meta.url)), root=path.join(OUT,'fresh-build');
let V3=OUT;
while(!existsSync(path.join(V3,'RQ2/config.mjs'))) V3=path.dirname(V3);
const {evaluatorPython}=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const {operations}=await import(pathToFileURL(path.join(root,'run.mjs')));
const bank=JSON.parse(await readFile(path.join(OUT,'consequences/consequences.json'),'utf8'));
const names=[...new Set([...Object.values(bank.selections),'training_prevalence'])];
const reports=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
 const ops=operations({repositoryRoot:V3,evaluatorPython:evaluatorPython(),
  privateRunsRoot:path.join(OUT,'native/private'),workspaceRoot:path.join(OUT,'native/workspaces'),
  agentImage:'offline-check@sha256:'+'0'.repeat(64)},root,pkg,scenario);
 const cell={track:'Custom',taskID:'you-are-bot::decision-e4c9047d6a77b63180e0',
  taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:'selected-'+pkg+'-'+scenario};
 const p=await ops.preparePackage({cell});
 for(const name of names) {
  const attempt={workspace:path.join(OUT,'native',pkg+'-'+scenario,name,'workspace'),
   privateDirectory:path.join(OUT,'native',pkg+'-'+scenario,name,'private')};
  await ops.stageWorkspace({cell,attempt,prepared:p});
  assert((await ops.auditWorkspace({attempt,prepared:p})).ok);
  const file=path.join(OUT,'consequences/predictions/test',name+'.csv');
  const expectedHash=createHash('sha256').update(await readFile(file)).digest('hex');
  await copyFile(file,path.join(attempt.workspace,'_submission.csv'));
  const artifact=await ops.validateArtifact({cell,attempt,prepared:p});
  assert(artifact.validation.valid);
  const score=await ops.gradeArtifact({cell,attempt,prepared:p,artifact});
  const sidecarFile=path.join(attempt.privateDirectory,'evaluation-rules.json');
  const sidecar=JSON.parse(await readFile(sidecarFile,'utf8'));
  assert.equal(sidecar.artifact_sha256,expectedHash);
  assert.equal(sidecar.package,pkg);assert.equal(sidecar.scenario,scenario);assert.equal(sidecar.intendedScenario,scenario);
  assert.equal(score.rawScore,sidecar.rules[scenario].rawScore);
  for(const rule of ['A','B']) {
   assert.equal(sidecar.rules[rule].status,'passed');assert(sidecar.rules[rule].valid);
   assert(Math.abs(sidecar.rules[rule].rawScore-bank.test_scores[name][rule])<1e-12);
  }
  reports.push({candidate:name,...sidecar,private_sidecar:path.relative(OUT,sidecarFile)});
 }
}
await writeFile(path.join(OUT,'selected-candidate-grading.json'),JSON.stringify({ok:true,
 same_fixed_references:true,native_hooks:true,model_calls:0,reports},null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({ok:true,native_candidate_cells:reports.length,model_calls:0}));
