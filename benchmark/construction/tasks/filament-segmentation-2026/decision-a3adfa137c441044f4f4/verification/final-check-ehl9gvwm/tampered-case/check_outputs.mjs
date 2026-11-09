// Exercise saved real image-only prediction artifacts through native hooks; no models.
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, writeFile, cp } from 'node:fs/promises';
import { operations } from './adapter.mjs';
const HERE=path.dirname(fileURLToPath(import.meta.url));
let V3=HERE; while(!existsSync(path.join(V3,'RQ2/config.mjs'))) V3=path.dirname(V3);
const { evaluatorPython }=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const root=path.join(HERE,'packages-final');
const output=path.join(HERE,'verification/nonempty-runner'); await mkdir(output,{recursive:true});
const folder=await mkdtemp(path.join(output,'checks-'));
const con=JSON.parse(await readFile(path.join(root,'researcher-only/consequences.json'),'utf8'));
const reports=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
  const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(folder,'private'),workspaceRoot:path.join(folder,'workspaces'),
    evaluatorPython:evaluatorPython(),agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
  const cell={track:'Custom',taskID:'filament-segmentation-2026::decision-a3adfa137c441044f4f4',taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`outputs-${pkg}-${scenario}`};
  const prepared=await ops.preparePackage({cell});
  const staged={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'staging-private')};
  await ops.stageWorkspace({cell,attempt:staged,prepared});
  const audit=await ops.auditWorkspace({attempt:staged,prepared}); if(!audit.ok)throw Error('Workspace leakage');
  for(const [name,candidate] of Object.entries(con.candidates)) {
    const attempt={...staged,privateDirectory:path.join(folder,pkg+scenario,name,'private')}; await mkdir(attempt.privateDirectory,{recursive:true});
    await cp(path.join(root,'researcher-only',candidate.artifact),path.join(attempt.workspace,'_submission.csv'));
    const artifact=await ops.validateArtifact({cell,attempt,prepared}); if(!artifact.validation.valid)throw Error('Real artifact rejected');
    const score=await ops.gradeArtifact({cell,attempt,prepared,artifact});
    const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
    for(const rule of ['A','B']) if(Math.abs(sidecar.rules[rule].rawScore-candidate.scores[rule].rawScore)>1e-12)throw Error('Native/direct score disagreement');
    if(sidecar.package!==pkg||sidecar.scenario!==scenario||score.rawScore!==sidecar.rules[scenario].rawScore||sidecar.artifact_sha256!==candidate.artifact_sha256)throw Error('Private identity or hash disagreement');
    reports.push({package:pkg,scenario,candidate:name,valid:true,selectedScore:score.rawScore,dualScores:Object.fromEntries(Object.entries(sidecar.rules).map(([k,v])=>[k,v.rawScore])),sidecar:path.relative(HERE,path.join(attempt.privateDirectory,'evaluation-rules.json'))});
  }
}
const result={ok:true,realArtifactsThroughNativeContexts:reports.length,modelsLaunched:0,reports};
await writeFile(path.join(output,'latest.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({ok:true,contexts:4,realArtifactChecks:reports.length,modelsLaunched:0}));
