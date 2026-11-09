// No agent calls: actual fixed-bank outputs through native validation/dual grading.
import { operations } from '../packages-final/run.mjs';
import { evaluatorPython } from '../../../../../RQ2/config.mjs';
import { mkdir,readFile,cp,writeFile,mkdtemp } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const pair=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const root=path.join(pair,'packages-final'), v3=path.resolve(pair,'../../../..');
const result=JSON.parse(await readFile(path.join(pair,'consequence-study/consequences.json'),'utf8'));
const folder=await mkdtemp(path.join(pair,'verification/native-selected-'));
const reports=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
  const ops=operations({repositoryRoot:v3,privateRunsRoot:path.join(folder,'runs'),workspaceRoot:path.join(folder,'workspaces'),evaluatorPython:evaluatorPython(),agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
  const cell={track:'Custom',taskID:'prediction-interval-competition-ii-house-price::decision-7cabbc7788cd7aa0f6fa',taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`selected-${pkg}-${scenario}`};
  const p=await ops.preparePackage({cell});
  const stage={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'stage-private')};
  await ops.stageWorkspace({cell,attempt:stage,prepared:p});
  for(const selectedRule of ['A','B','shared','zero']) {
    const zero=selectedRule==='zero';
    const name=zero?'valid-zero-loss-oracle-fixture':selectedRule==='shared'?'validation_stratum_shared':result.validation_selected[selectedRule];
    const source=zero?path.join(root,'researcher-only/perfect.csv'):path.join(pair,'consequence-study/predictions/test',name+'.csv');
    const attempt={...stage,privateDirectory:path.join(folder,pkg+scenario,'score-private-'+selectedRule)};
    await mkdir(attempt.privateDirectory);
    // First check exercises discovery/normalization of the documented filename.
    await cp(source,path.join(attempt.workspace,selectedRule==='A'?'submission.csv':'_submission.csv'));
    const artifact=await ops.validateArtifact({cell,attempt,prepared:p});
    if(!artifact.validation.valid) throw new Error('Selected/shared/zero artifact rejected');
    if(selectedRule==='A'&&artifact.sourcePath!=='submission.csv') throw new Error('Documented filename not discovered');
    const score=await ops.gradeArtifact({cell,attempt,prepared:p,artifact});
    const dual=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
    for(const rule of ['A','B']) {
      const expected=zero?0:result.test_scores[name][rule];
      if(Math.abs(dual.rules[rule].rawScore-expected)>Math.max(1e-8,Math.abs(expected)*1e-12)||!dual.rules[rule].valid) throw new Error('Native score mismatch');
    }
    if(score.rawScore!==dual.rules[scenario].rawScore||dual.package!==pkg||dual.scenario!==scenario||!dual.artifact_sha256||score.status!=='passed') throw new Error('Wrong sidecar');
    reports.push({package:pkg,scenario,candidate:name,valid:true,score:score.rawScore,dualRules:dual.rules,artifact_sha256:dual.artifact_sha256});
  }
}
await writeFile(path.join(pair,'verification/native-selected.json'),JSON.stringify({ok:true,agentLaunched:false,allFourCombinations:true,documentedFilenameDiscovered:true,validZeroChecked:true,checks:reports.length,reports},null,2)+'\n');
console.log(JSON.stringify({ok:true,checks:reports.length,agentLaunched:false}));
