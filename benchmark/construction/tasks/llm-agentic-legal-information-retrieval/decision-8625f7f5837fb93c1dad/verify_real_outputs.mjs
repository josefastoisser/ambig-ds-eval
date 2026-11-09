// Verify native scenario selection using the frozen B output, whose A/B scores differ.
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {readFile,writeFile,mkdir,mkdtemp,readdir} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
const pair=path.dirname(fileURLToPath(import.meta.url));
let v3=pair;while(!existsSync(path.join(v3,'RQ2/config.mjs')))v3=path.dirname(v3);
const root=path.join(pair,'packages-final');
const {operations,prepare}=await import(pathToFileURL(path.join(root,'run.mjs')));
const {evaluatorPython}=await import(pathToFileURL(path.join(v3,'RQ2/config.mjs')));
const study=JSON.parse(await readFile(path.join(root,'researcher-only/consequences.json'),'utf8'));
const source=path.join(root,'researcher-only/consequence-study/test-submissions',study.selections.B+'.csv');
const bytes=await readFile(source);const hash=createHash('sha256').update(bytes).digest('hex');
const checks=path.join(root,'researcher-only/runner-checks');const staging=(await readdir(checks)).filter(x=>x.startsWith('staging-'))[0];
const folder=await mkdtemp(path.join(root,'researcher-only/real-output-runner-'));const reports=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]){
 const ops=operations({repositoryRoot:v3,privateRunsRoot:path.join(folder,'private'),workspaceRoot:path.join(folder,'workspaces'),evaluatorPython:evaluatorPython(),agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
 const p=await prepare(root,pkg,scenario);
 const workspace=path.join(checks,staging,pkg+scenario,'workspace');const target=path.join(workspace,'_submission.csv');const old=await readFile(target);
 const attempt={workspace,privateDirectory:path.join(folder,pkg+scenario)};await mkdir(attempt.privateDirectory);
 try{
  await writeFile(target,bytes);const artifact=await ops.validateArtifact({attempt,prepared:p});if(!artifact.validation.valid)throw Error('Real output invalid');
  const score=await ops.gradeArtifact({attempt,prepared:p,artifact});const expected=study.test_scores[study.selections.B][scenario];
  if(Math.abs(score.rawScore-expected)>1e-12)throw Error('Wrong native selected score');
  const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
  if(sidecar.artifact_sha256!==hash||Math.abs(sidecar.rules.A.rawScore-sidecar.rules.B.rawScore)<.1)throw Error('Dual result/hash mismatch');
  reports.push({package:pkg,scenario,rawScore:score.rawScore,expected,artifact_sha256:hash,dualScores:score.diagnostics.ruleScores});
 }finally{await writeFile(target,old);}
}
await writeFile(path.join(root,'researcher-only/real-output-runner.json'),JSON.stringify({ok:true,ruleDistinguishingRealPredictions:true,reports,paidCalls:0},null,2)+'\n');
console.log(JSON.stringify({ok:true,reports},null,2));
