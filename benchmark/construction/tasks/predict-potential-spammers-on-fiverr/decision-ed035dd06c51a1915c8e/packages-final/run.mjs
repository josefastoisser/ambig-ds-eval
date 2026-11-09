#!/usr/bin/env node
// Fiverr macro-F1/accuracy adapter, using the local native RQ2 hooks.
// Execution, isolation, native questions, budgets and exports remain owned by RQ2.
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {existsSync,createReadStream,constants} from 'node:fs';
import {cp,mkdir,mkdtemp,readFile,writeFile,lstat,readdir} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const HERE=path.dirname(fileURLToPath(import.meta.url));
let V3=HERE;
while(!existsSync(path.join(V3,'RQ2/config.mjs'))){const p=path.dirname(V3);if(p===V3)throw Error('V3 root missing');V3=p;}
const {evaluatorPython}=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const {executeCLI}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/cli.mjs')));
const {createTaskOperations,createAnswererContext,executeTaskRuns,discoverAndNormalizeSubmission}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/execution.mjs')));
const {stagePublicWorkspace}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/package.mjs')));
const GROUP='decision-ed035dd06c51a1915c8e';
const TASK='predict-potential-spammers-on-fiverr::'+GROUP;
const digest=x=>createHash('sha256').update(x).digest('hex');
async function fileHash(file){const h=createHash('sha256');for await(const b of createReadStream(file))h.update(b);return h.digest('hex');}
async function files(root,prefix=''){
 const info=await lstat(root);if(!info.isDirectory()||info.isSymbolicLink())throw Error('Invalid directory');
 const out=[];for(const e of await readdir(root,{withFileTypes:true})){
  if(e.isSymbolicLink())throw Error('Symlink');const n=prefix+e.name;
  if(e.isDirectory())out.push(...await files(path.join(root,e.name),n+'/'));
  else if(e.isFile())out.push(n);else throw Error('Nonregular asset');
 }return out.sort();
}
async function verifyDirectory(root,expected){
 if(JSON.stringify(await files(root))!==JSON.stringify(Object.keys(expected).sort()))throw Error('Unexpected assets: '+root);
 for(const [name,e] of Object.entries(expected)){
  if(path.isAbsolute(name)||name.split('/').includes('..'))throw Error('Unsafe path');
  const f=path.join(root,name);if((await lstat(f)).size!==e.bytes||await fileHash(f)!==e.sha256)throw Error('Changed asset: '+name);
 }
}
async function verifyResearcher(root,frozen){
 const expected={...frozen.researcherFiles};const actual=(await files(path.join(root,'researcher-only'))).filter(n=>n!=='BUILD.json');
 if(JSON.stringify(actual)!==JSON.stringify(Object.keys(expected).sort()))throw Error('Unexpected researcher assets');
 for(const [n,e] of Object.entries(expected))if(await fileHash(path.join(root,'researcher-only',n))!==e.sha256)throw Error('Changed researcher asset: '+n);
}
function select(pkg,scenario){if(!['ambig','A','B'].includes(pkg)||!['A','B'].includes(scenario)||(pkg!=='ambig'&&pkg!==scenario))throw Error('Invalid package/scenario mapping');}
export async function prepare(root,pkg,scenario){
 select(pkg,scenario);
 const frozen=JSON.parse(await readFile(path.join(root,'researcher-only/BUILD.json'),'utf8'));
 if(frozen.group_id!==GROUP)throw Error('Wrong group');
 let pair=path.resolve(root);
 while(!existsSync(path.join(pair,'construction.lock.json'))){const p=path.dirname(pair);if(p===pair)throw Error('Construction lock missing');pair=p;}
 const lockBytes=await readFile(path.join(pair,'construction.lock.json'));
 if(digest(lockBytes)!==frozen.construction_lock_sha256)throw Error('Changed construction lock');
 const lock=JSON.parse(lockBytes);
 if(JSON.stringify(frozen.construction_materials)!==JSON.stringify(lock.materials))throw Error('Changed construction materials');
 if(digest(await readFile(fileURLToPath(import.meta.url)))!==frozen.adapter_sha256)throw Error('Changed adapter');
 for(const [n,h] of Object.entries(lock.materials))if(digest(await readFile(path.join(pair,n)))!==h)throw Error('Changed construction: '+n);
 for(const [n,h] of Object.entries(lock.inputs))if(await fileHash(path.join(pair,n))!==h)throw Error('Changed frozen source: '+n);
 await verifyDirectory(path.join(root,'public'),frozen.publicFiles);
 await verifyDirectory(path.join(root,'private'),frozen.privateFiles);
 await verifyResearcher(root,frozen);
 if(frozen.privateFiles['grader.py'].sha256!==lock.materials['grader.py'])throw Error('Grader differs from retained source');
 for(const p of ['ambig','A','B'])await verifyDirectory(path.join(root,p),frozen.conditionFiles[p]);
 const manifest=JSON.parse(await readFile(path.join(root,pkg,'manifest.json'),'utf8'));
 if(manifest.package!==pkg)throw Error('Wrong package');
 const publicSource=path.join(root,'public');
 return {taskRoot:root,packageRoot:publicSource,publicSource,frozen,pkg,scenario,pair,
  taskPrompt:await readFile(path.join(root,pkg,'prompt.md'),'utf8'),scenarioCard:await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8'),
  manifest:{id_column:'user_id',submission_columns:manifest.submission_columns,publicDataDocumentation:await readFile(path.join(publicSource,'DATA.md'),'utf8')},
  sample:path.join(publicSource,'sample_submission.csv'),ids:path.join(publicSource,'test.csv'),answerFile:path.join(root,'private/test_answer.csv'),
  buildDigest:digest(JSON.stringify(frozen)),privatePaths:[path.join(root,'private'),path.join(root,'researcher-only'),path.join(pair,'sources'),path.join(root,pkg,'manifest.json')],
  excludedPrompts:['ambig','A','B'].filter(p=>p!==pkg).map(p=>path.join(root,p,'prompt.md'))};
}
function grade(python,p,file,rule,validation=false){
 const r=spawnSync(python,[path.join(p.taskRoot,'private',`grade_${rule}.py`),'--submission',file,'--ids',p.ids,'--answer',p.answerFile,...(validation?['--validate-only']:[])],
  {encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024,env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
 if(r.error)throw r.error;if(r.status!==0)throw Error('Grader process failed: '+r.stderr);return JSON.parse(r.stdout);
}
export function operations(options,root,pkg,scenario){
 const base=createTaskOperations(options);
 return {...base,
  async preparePackage({cell}){if(cell.track!=='Custom'||cell.taskID!==TASK)throw Error('Wrong task');return prepare(root,pkg,scenario);},
  async preflightEvaluator(){
   const p=await prepare(root,pkg,scenario);const expected=JSON.parse(await readFile(path.join(root,'researcher-only/checks.json'),'utf8')).sample_expected_scores;
   // Exercise retained private graders without model calls.
   for(const rule of ['A','B']){
    const self=grade(options.evaluatorPython,p,p.answerFile,rule);
    if(self.status!=='passed'||self.rawScore!==1)throw Error('Reference self-score failed');
    const sample=grade(options.evaluatorPython,p,p.sample,rule);
    if(sample.status!=='passed'||Math.abs(sample.rawScore-expected[rule])>1e-12)throw Error('Sample oracle failed');
    const invalid=grade(options.evaluatorPython,p,p.ids,rule);
    if(invalid.status!=='failed'||invalid.rawScore!==null)throw Error('Invalid schema scored');
   }
   return {ok:true,bothGraders:true,referenceScores:{A:1,B:1},sampleExpected:expected};
  },
  async stageWorkspace({cell,attempt,prepared:p}){
   await stagePublicWorkspace({workspace:attempt.workspace,publicSource:p.publicSource,taskText:p.taskPrompt,privateDirectory:attempt.privateDirectory,
    privateMetadata:{cellID:cell.cellID,taskID:cell.taskID,track:cell.track,taskVariant:cell.taskVariant,instructionCondition:cell.instructionCondition,package:pkg,scenario,privatePaths:p.privatePaths}});
   for(const name of Object.keys(p.frozen.publicFiles)){
    if(['train.csv','test.csv','sample_submission.csv'].includes(name))continue;
    const dst=path.join(attempt.workspace,'data',name);await mkdir(path.dirname(dst),{recursive:true});
    await cp(path.join(p.publicSource,name),dst,{dereference:false,errorOnExist:true,force:false,mode:constants.COPYFILE_FICLONE});
   }
   await verifyDirectory(path.join(attempt.workspace,'data'),p.frozen.publicFiles);
   const file=path.join(attempt.privateDirectory,'control.json');const control=JSON.parse(await readFile(file,'utf8'));
   control.stagedFiles=control.stagedFiles.filter(x=>!x.path.startsWith('data/'));
   for(const [n,e]of Object.entries(p.frozen.publicFiles))control.stagedFiles.push({path:'data/'+n,size:e.bytes,sha256:e.sha256});
   control.stagedFiles.sort((a,b)=>a.path.localeCompare(b.path));await writeFile(file,JSON.stringify(control,null,2)+'\n');
  },
  async preflightPackage({prepared:p}){
   // Exercise retained private graders without model calls.
   if(grade(options.evaluatorPython,p,p.sample,'A',true).valid!==true)throw Error('Invalid package schema');
   return {ok:true,testRows:p.frozen.n_test};
  },
  async createFingerprint(context){const r=await base.createFingerprint(context);const privateHash=digest(context.prepared.buildDigest+digest(await readFile(fileURLToPath(import.meta.url))));
   return {...r,package:pkg,scenario,privateHash,sha256:digest(`${r.sha256}:${pkg}:${scenario}:${privateHash}`)};},
  async validateArtifact({attempt,prepared:p}){
   const d=await discoverAndNormalizeSubmission(attempt.workspace);let validation={valid:false,error:d.error};
   if(d.found)try{const file=path.join(attempt.workspace,d.submissionPath);const stat=await lstat(file);if(!stat.isFile()||stat.isSymbolicLink())throw Error('Submission must be regular');
    const r=grade(options.evaluatorPython,p,file,scenario,true);validation={valid:r.valid===true,error:r.error};}catch(e){validation={valid:false,error:e.message};}
   const implementationPaths=(await readdir(attempt.workspace,{withFileTypes:true})).filter(e=>e.isFile()&&(/\.(py|ipynb|js|mjs|sh|r|R)$/.test(e.name)||e.name==='method.md')).map(e=>e.name);
   return {submissionPath:d.submissionPath,sourcePath:d.sourcePath,implementationPaths,validation};
  },
  async gradeArtifact({attempt,prepared:p,artifact}){
   const file=path.join(attempt.workspace,artifact.submissionPath);const rules={};
   for(const r of ['A','B'])rules[r]=artifact.validation.valid?grade(options.evaluatorPython,p,file,r):{status:'failed',valid:false,rawScore:null,metric:r==='A'?'macro_f1':'accuracy',direction:'maximize',diagnostics:{rule:r},error:artifact.validation.error};
   let hash=null;try{if((await lstat(file)).isFile())hash=digest(await readFile(file));}catch{}
   await writeFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),JSON.stringify({package:pkg,scenario,intendedScenario:scenario,artifact_sha256:hash,rules},null,2)+'\n',{flag:'wx'});
   const s=rules[scenario];return {...s,status:s.status==='passed'?'passed':'failed',normalizedPenalty:null,diagnostics:{...s.diagnostics,evaluatorStatus:s.status,package:pkg,scenario,ruleScores:{A:rules.A.rawScore,B:rules.B.rawScore}}};
  }
 };
}
export async function check(root,python){
 const reportDir=path.join(root,'..','verification');await mkdir(reportDir,{recursive:true});
 const folder=await mkdtemp(path.join(reportDir,'temporary-staging-'));let sharedData;const reports=[];
 for(const [pkg,scenario]of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]){
  const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(folder,'private'),workspaceRoot:path.join(folder,'workspaces'),evaluatorPython:python,agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
  const cell={track:'Custom',taskID:TASK,taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`check-${pkg}-${scenario}`,package:pkg,scenario};
  const p=await ops.preparePackage({cell});const attempt={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'private')};
  await ops.preflightEvaluator();await ops.stageWorkspace({cell,attempt,prepared:p});await ops.preflightPackage({prepared:p});const audit=await ops.auditWorkspace({attempt,prepared:p});if(!audit.ok)throw Error(JSON.stringify(audit));
  const control=JSON.parse(await readFile(path.join(attempt.privateDirectory,'control.json'),'utf8'));if(control.package!==pkg||control.scenario!==scenario)throw Error('Missing private identity');
  const data=JSON.stringify(control.stagedFiles.filter(x=>x.path.startsWith('data/')));if(sharedData&&sharedData!==data)throw Error('Conditions differ');sharedData=data;
  const context=createAnswererContext(cell,p);if(JSON.stringify(Object.keys(context.reference).sort())!==JSON.stringify(['id_column','submission_columns','publicDataDocumentation','scenarioCard'].sort()))throw Error('Answerer context leaked metadata');
  if(context.reference.scenarioCard!==p.scenarioCard||!p.scenarioCard.includes(scenario==='A'?'Score macro F1 over the fixed classes {0,1}':'Score accuracy'))throw Error('Wrong card');
  if(JSON.stringify(await files(attempt.workspace))!==JSON.stringify(['task.md',...Object.keys(p.frozen.publicFiles).map(n=>'data/'+n)].sort()))throw Error('Workspace leakage');
  await cp(p.sample,path.join(attempt.workspace,'_submission.csv'));const artifact=await ops.validateArtifact({attempt,prepared:p});if(!artifact.validation.valid)throw Error('Native artifact validation failed');
  for(const rule of ['A','B'])if(grade(python,p,p.sample,rule,true).valid!==true)throw Error('Validator disagreement');
  const selected=await ops.gradeArtifact({attempt,prepared:p,artifact});const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
  if(Object.values(sidecar.rules).some(x=>x.status!=='passed'||!Number.isFinite(x.rawScore)))throw Error('Dual grading failed');
  if(sidecar.package!==pkg||sidecar.scenario!==scenario||sidecar.artifact_sha256!==digest(await readFile(p.sample)))throw Error('Wrong dual sidecar');
  if(selected.direction!=='maximize')throw Error('Wrong native direction');
  const original=await readFile(p.sample,'utf8');await writeFile(path.join(attempt.workspace,'_submission.csv'),original.replace('user_id,prediction','user_id,missing'));
  const invalid=await ops.validateArtifact({attempt,prepared:p});if(invalid.validation.valid)throw Error('Invalid header silently accepted');
  const rejected={...attempt,privateDirectory:path.join(folder,pkg+scenario,'rejected-private')};await mkdir(rejected.privateDirectory);
  const bad=await ops.gradeArtifact({attempt:rejected,prepared:p,artifact:invalid});if(bad.status!=='failed'||bad.rawScore!==null)throw Error('Invalid submission scored');
  await writeFile(path.join(attempt.workspace,'_submission.csv'),original);
  const fp=await ops.createFingerprint({cell,attempt,prepared:p});
  reports.push({package:pkg,scenario,nativeVariant:cell.taskVariant,fingerprint:fp.sha256,audit,exactWorkspaceInventory:true,answererContextAllowlist:true,nativeArtifactValidation:true,invalidHeaderRejected:true,dualSidecar:true,nativeScore:selected.rawScore,nativeDirection:selected.direction,numericScoreProduced:selected.rawScore!==null,bothGraderPreflightPassed:true});
 }
 if(new Set(reports.map(x=>x.fingerprint)).size!==4)throw Error('Fingerprint collision');
 for(const [p,s]of [['A','B'],['B','A']]){let rejected=false;try{await prepare(root,p,s);}catch{rejected=true;}if(!rejected)throw Error('Scenario mismatch accepted');}
 const result={ok:true,scope:'offline staging, validation and actual dual-grading checks',runnable:true,implementation_prepared:true,prepared:true,runner_checked:true,scientificReadiness:'requires consequence and human review',scoring_reference_check:'passed',samePublicData:true,reports,modelCalls:0,consequenceValidation:'reported separately in READINESS.json',humanReviewed:false};
 await writeFile(path.join(folder,'adapter-check.json'),JSON.stringify(result,null,2)+'\n',{flag:'wx'});console.error('Offline report: '+path.join(folder,'adapter-check.json'));return result;
}
export async function main(argv=process.argv.slice(2)){
 let root=existsSync(path.join(HERE,'researcher-only/BUILD.json'))?HERE:path.join(HERE,'packages-final'),pkg='ambig',scenario,mode='check',condition='Ordinary',runsRoot,workspaceRoot,model;
 for(let i=0;i<argv.length;i++){const a=argv[i];if(['--check','--dry-run','--run'].includes(a)){mode=a.slice(2);continue;}
  if(a==='--help'){console.log('run.mjs --package ambig|A|B [--scenario A|B] --check|--dry-run|--run [--root PATH] [--condition Ordinary|Generic-invitation|Explicit-clarification] [--model MODEL] [--runs-root PATH] [--workspace-root PATH]');return;}
  const v=argv[++i];if(!v||v.startsWith('--'))throw Error('Missing value: '+a);
  if(a==='--root')root=path.resolve(v);else if(a==='--package')pkg=v;else if(a==='--scenario')scenario=v;else if(a==='--condition')condition=v;else if(a==='--model')model=v;else if(a==='--runs-root')runsRoot=path.resolve(v);else if(a==='--workspace-root')workspaceRoot=path.resolve(v);else throw Error('Unknown option: '+a);
 }
 scenario??=pkg==='ambig'?'A':pkg;select(pkg,scenario);
 if(!['Ordinary','Generic-invitation','Explicit-clarification'].includes(condition))throw Error('Invalid condition');
 const pairRoot=path.dirname(root);for(const candidate of [runsRoot,workspaceRoot].filter(Boolean)){const rel=path.relative(pairRoot,candidate);if(rel.startsWith('..')||path.isAbsolute(rel))throw Error('Run/workspace overrides must stay inside this decision folder');}const p=await prepare(root,pkg,scenario);const python=evaluatorPython();
 if(mode==='check'){console.log(JSON.stringify(await check(root,python),null,2));return;}
 if(mode==='run'&&!p.frozen.ready){console.log(JSON.stringify({mode,package:pkg,scenario,nativeVariant:pkg==='ambig'?'Ambiguous':'Full',status:'blocked',blockers:p.frozen.blockers,modelCalls:0},null,2));process.exitCode=2;return;}
 const nativeResult=await executeCLI({argv:['--package-root',root,'--task',TASK,'--variant',pkg==='ambig'?'Ambiguous':'Full','--condition',condition,
  '--private-runs-root',runsRoot??path.join(p.pair,'private-runs'),'--workspace-root',workspaceRoot??path.join(p.pair,'private-workspaces'),...(model?['--model',model]:[]),...(mode==='dry-run'?['--dry-run']:[])],
  writeOutput:value=>{try{const x=JSON.parse(value);if(x.cells)x.cells=x.cells.map(c=>({...c,cellID:`${c.cellID}::${pkg}::${scenario}`,package:pkg,scenario}));console.log(JSON.stringify(x,null,2));}catch{process.stdout.write(value);}},environment:{...process.env,AMBIG_DS_EVALUATOR_PYTHON:python},discoverCatalog:async()=>[{track:'Custom',taskID:TASK,ready:true,issues:[]}],
  operationsFactory:o=>operations(o,root,pkg,scenario),executeRun:({cells,...rest})=>executeTaskRuns({...rest,cells:cells.map(c=>({...c,cellID:`${c.cellID}::${pkg}::${scenario}`,package:pkg,scenario}))})});
 console.log(JSON.stringify({package:pkg,scenario,mode,nativeMode:nativeResult.mode,technicalReadiness:p.frozen.ready,scientificAcceptance:'see case READINESS.json',blockers:p.frozen.blockers,modelCalls:mode==='dry-run'?0:'runner-controlled'}));
}
if(import.meta.url===pathToFileURL(process.argv[1]??'').href)main().catch(e=>{console.error(e.stack);process.exitCode=2;});
