#!/usr/bin/env node
// Case adapter only. Isolation, native questions, recording and exports stay in RQ2.
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { cp, mkdir, mkdtemp, readFile, writeFile, lstat, readdir, rm } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const HERE=path.dirname(fileURLToPath(import.meta.url));
let V3=HERE;
while (!existsSync(path.join(V3,'RQ2/TASK_PACKAGE_CONTRACT.md'))) {
  const parent=path.dirname(V3);if(parent===V3)throw new Error('Cannot locate standalone V3 root');V3=parent;
}
const { evaluatorPython }=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const { executeCLI }=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/cli.mjs')));
const { createTaskOperations,createAnswererContext }=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/execution.mjs')));
const { stagePublicWorkspace }=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/package.mjs')));
const TASK='2024-flame-ai-challenge/decision-e75eff49c67e40ed65d3';
const digest=x=>createHash('sha256').update(x).digest('hex');
const json=async file=>JSON.parse(await readFile(file,'utf8'));
const writeJSON=async(file,obj)=>writeFile(file,JSON.stringify(obj,null,2)+'\n');

async function files(root,prefix='') {
  const list=[];
  for(const e of await readdir(root,{withFileTypes:true})) {
    if(e.isSymbolicLink())throw new Error('Symlink in package/workspace');
    if(e.isDirectory())list.push(...await files(path.join(root,e.name),prefix+e.name+'/'));
    else if(e.isFile())list.push(prefix+e.name);else throw new Error('Nonregular asset');
  }
  return list.sort();
}

async function verifyBuild(root) {
  const build=await json(path.join(root,'researcher-only/BUILD.json'));
  for(const [name,entry] of Object.entries(build.files)) {
    if(path.isAbsolute(name)||name.split('/').includes('..'))throw new Error('Unsafe build path');
    const bytes=await readFile(path.join(root,name));
    if(bytes.length!==entry.bytes||digest(bytes)!==entry.sha256)throw new Error(`Frozen input changed: ${name}`);
  }
  const publicFiles=Object.fromEntries(Object.entries(build.files).filter(([n])=>n.startsWith('public/')).map(([n,v])=>[n.slice(7),v]));
  if(JSON.stringify(await files(path.join(root,'public')))!==JSON.stringify(Object.keys(publicFiles).sort()))throw new Error('Unexpected public asset');
  return {build,publicFiles};
}

export async function prepare(root,pack,scenario) {
  if(!['ambig','A','B'].includes(pack)||!['A','B'].includes(scenario)||(pack!=='ambig'&&pack!==scenario))throw new Error('Package/scenario mismatch');
  const {build,publicFiles}=await verifyBuild(root);
  const taskPrompt=await readFile(path.join(root,pack,'prompt.md'),'utf8');
  const scenarioCard=await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8');
  return {taskRoot:root,packageRoot:path.join(root,'public'),publicSource:path.join(root,'public'),taskPrompt,scenarioCard,
    manifest:{id_column:'id',target_column:'xi',submission_format:'CSV id plus 72320 C-order values per case',n_train:24,n_validation:12,n_test:18,
      publicDataDocumentation:await readFile(path.join(root,'public/DATA.md'),'utf8')},
    privatePaths:[path.join(root,'private'),path.join(root,'researcher-only'),...['ambig','A','B'].map(x=>path.join(root,x,'manifest.json'))],
    excludedPrompts:['ambig','A','B'].filter(x=>x!==pack).map(x=>path.join(root,x,'prompt.md')),
    sample:path.join(root,'public/sample_submission.csv'),answer:path.join(root,'private/test_answer.npz'),
    publicFiles,buildDigest:digest(JSON.stringify(build)),pack,scenario};
}

function pythonJSON(python,args) {
  const r=spawnSync(python,['-B',...args],{encoding:'utf8',maxBuffer:8*1024*1024,timeout:120000,env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
  if(r.error)throw r.error;
  if(r.status!==0)throw new Error(`Python check failed: ${r.stderr||r.stdout}`);
  try{return JSON.parse(r.stdout);}catch{throw new Error(`Invalid grader JSON: ${r.stdout.slice(0,200)} ${r.stderr}`);}
}
function grade(python,p,submission,rule) {
  return pythonJSON(python,[path.join(p.taskRoot,'private',`grade_${rule}.py`),'--answer',p.answer,'--submission',submission]);
}

export function operations(options,root,pack,scenario) {
  const base=createTaskOperations(options);
  return {...base,
    async preparePackage({cell}) {
      if(cell.taskID!==TASK||cell.track!=='Custom'||cell.taskVariant!==(pack==='ambig'?'Ambiguous':'Full'))throw new Error('Wrong task or variant');
      return prepare(root,pack,scenario);
    },
    async preflightEvaluator() {
      return pythonJSON(options.evaluatorPython,[path.join(root,'private/verify.py'),'--root',root]);
    },
    async stageWorkspace({cell,attempt,prepared:p}) {
      await stagePublicWorkspace({workspace:attempt.workspace,publicSource:p.publicSource,taskText:p.taskPrompt,privateDirectory:attempt.privateDirectory,
        privateMetadata:{cellID:cell.cellID,track:cell.track,taskID:cell.taskID,taskVariant:cell.taskVariant,instructionCondition:cell.instructionCondition,
          package:pack,scenario,privatePaths:p.privatePaths}});
      for(const name of Object.keys(p.publicFiles)) {
        if(['train.csv','test.csv','sample_submission.csv'].includes(name))continue;
        const dest=path.join(attempt.workspace,'data',name);await mkdir(path.dirname(dest),{recursive:true});
        await cp(path.join(p.publicSource,name),dest,{dereference:false,force:false,errorOnExist:true});
      }
      if(JSON.stringify(await files(path.join(attempt.workspace,'data')))!==JSON.stringify(Object.keys(p.publicFiles).sort()))throw new Error('Incorrect staged inventory');
      for(const [name,entry] of Object.entries(p.publicFiles))if(digest(await readFile(path.join(attempt.workspace,'data',name)))!==entry.sha256)throw new Error(`Changed staged asset ${name}`);
      const control=await json(path.join(attempt.privateDirectory,'control.json'));
      control.stagedFiles=control.stagedFiles.filter(x=>!x.path.startsWith('data/'));
      for(const [name,r] of Object.entries(p.publicFiles))control.stagedFiles.push({path:'data/'+name,size:r.bytes,sha256:r.sha256});
      control.stagedFiles.sort((a,b)=>a.path.localeCompare(b.path));await writeJSON(path.join(attempt.privateDirectory,'control.json'),control);
    },
    async preflightPackage({prepared:p}) {
      const r=grade(options.evaluatorPython,p,p.sample,'A');if(r.status!=='passed')throw new Error('Invalid sample');
      return {ok:true,testRows:18};
    },
    async validateArtifact({attempt,prepared:p}) {
      const submissionPath='_submission.csv';let validation;
      try {
        const st=await lstat(path.join(attempt.workspace,submissionPath));if(!st.isFile()||st.isSymbolicLink()||st.nlink!==1)throw new Error('Submission must be a regular unlinked file');
        const r=grade(options.evaluatorPython,p,path.join(attempt.workspace,submissionPath),'A');validation={valid:r.status==='passed',error:r.error};
      }catch(e){validation={valid:false,error:e.message};}
      const implementationPaths=(await files(attempt.workspace)).filter(n=>!n.startsWith('data/')&&/\.(py|ipynb|r|R|js|mjs|sh)$/.test(n));
      return {submissionPath,sourcePath:submissionPath,implementationPaths,validation};
    },
    async gradeArtifact({attempt,prepared:p,artifact}) {
      const file=path.join(attempt.workspace,artifact.submissionPath);let hash=null;
      try{hash=digest(await readFile(file));}catch{}
      const results={};
      for(const rule of ['A','B'])results[rule]=artifact.validation.valid?grade(options.evaluatorPython,p,file,rule):{
        status:'failed',valid:false,rawScore:null,metric:rule==='A'?'pixel_mse':'spatial_ssim',direction:rule==='A'?'minimize':'maximize',diagnostics:null,error:artifact.validation.error};
      await writeJSON(path.join(attempt.privateDirectory,'evaluation-rules.json'),{package:pack,scenario,intendedScenario:scenario,artifactSha256:hash,rules:results});
      const r=results[scenario];return {...r,normalizedPenalty:null,diagnostics:{...(r.diagnostics??{}),ruleScores:results,package:pack,scenario}};
    },
    async createFingerprint(context) {
      const r=await base.createFingerprint(context);const p=context.prepared;
      const adapterHash=digest(await readFile(fileURLToPath(import.meta.url)));
      return {...r,adapter:'flame-spatial-v1',package:pack,scenario,buildDigest:p.buildDigest,adapterHash,
        sha256:digest(JSON.stringify({base:r.sha256,package:pack,scenario,build:p.buildDigest,adapterHash}))};
    }
  };
}

export async function check(root,python) {
  const checkRoot=path.join(root,'researcher-only/runner-checks');await mkdir(checkRoot,{recursive:true});
  const folder=await mkdtemp(path.join(checkRoot,'offline-'));const reports=[];let publicDigest;
  // Native evaluator check also tests both perfect scores and invalid CSVs privately.
  const independent=pythonJSON(python,[path.join(root,'private/verify.py'),'--root',root]);
  for(const [pack,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
    const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(folder,'runs'),workspaceRoot:path.join(folder,'workspaces'),evaluatorPython:python,agentImage:`offline@sha256:${'0'.repeat(64)}`},root,pack,scenario);
    const cell={track:'Custom',taskID:TASK,taskVariant:pack==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`offline-${pack}-${scenario}`};
    const p=await ops.preparePackage({cell});const attempt={workspace:path.join(folder,`${pack}-${scenario}`,'workspace'),privateDirectory:path.join(folder,`${pack}-${scenario}`,'private')};
    await ops.stageWorkspace({cell,attempt,prepared:p});await ops.preflightPackage({prepared:p});
    const audit=await ops.auditWorkspace({attempt,prepared:p});if(!audit.ok)throw new Error(JSON.stringify(audit));
    const context=createAnswererContext(cell,p);
    const allowed=['id_column','target_column','submission_format','n_train','n_validation','n_test','publicDataDocumentation','scenarioCard'];
    if(Object.keys(context.reference).some(k=>!allowed.includes(k)))throw new Error('Answerer context leaks private metadata');
    if(context.reference.scenarioCard!==await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8'))throw new Error('Wrong scenario card');
    const control=await json(path.join(attempt.privateDirectory,'control.json'));const data=digest(JSON.stringify(control.stagedFiles.filter(x=>x.path.startsWith('data/'))));
    if(publicDigest!==undefined&&data!==publicDigest)throw new Error('Condition data mismatch');publicDigest=data;
    const fp=await ops.createFingerprint({cell,attempt,prepared:p});await cp(p.sample,path.join(attempt.workspace,'_submission.csv'));
    const artifact=await ops.validateArtifact({attempt,prepared:p});if(!artifact.validation.valid)throw new Error('Valid artifact rejected');
    const result=await ops.gradeArtifact({attempt,prepared:p,artifact});if(result.status!=='passed')throw new Error('Grading failed');
    const sidecar=await json(path.join(attempt.privateDirectory,'evaluation-rules.json'));
    if(!sidecar.rules.A.valid||!sidecar.rules.B.valid||sidecar.scenario!==scenario)throw new Error('Dual-score evidence missing');
    await writeFile(path.join(attempt.workspace,'_submission.csv'),'id,0\nwrong,nan\n');
    const bad=await ops.validateArtifact({attempt,prepared:p});if(bad.validation.valid)throw new Error('Invalid artifact accepted');
    await ops.gradeArtifact({attempt,prepared:p,artifact:bad});
    const badSidecar=await json(path.join(attempt.privateDirectory,'evaluation-rules.json'));
    if(badSidecar.rules.A.rawScore!==null||badSidecar.rules.B.rawScore!==null)throw new Error('Invalid artifact numerically scored');
    await writeJSON(path.join(attempt.privateDirectory,'valid-evaluation-rules.json'),sidecar);
    await writeJSON(path.join(attempt.privateDirectory,'fingerprint.json'),fp);
    reports.push({package:pack,scenario,fingerprint:fp.sha256,workspaceAudit:audit,publicDigest:data,answererCardHash:digest(context.reference.scenarioCard),templateDualScores:sidecar.rules,invalidRejected:true});
    // Retain inventories and private reports; no need to retain four duplicate public trees.
    // Retain staged workspaces and all native audit evidence for review.
  }
  if(new Set(reports.map(r=>r.fingerprint)).size!==4)throw new Error('Package/scenario fingerprint collision');
  let mismatchRejected=false;try{await prepare(root,'A','B');}catch{mismatchRejected=true;}if(!mismatchRejected)throw new Error('Mismatched resolved scenario accepted');
  const report={ok:true,independent,samePublicData:true,reports,packageScenarioMismatchRejected:true,modelCalls:0,dockerStarted:false,liveRuntimeChecked:false,
    limitation:'Offline staging, native context, validation and grading only. No answerer generation, Docker execution or agent calls.',auditDirectory:path.relative(root,folder)};
  await writeJSON(path.join(folder,'report.json'),report);await writeJSON(path.join(root,'researcher-only/runner-checks.json'),report);return report;
}

export async function main(argv=process.argv.slice(2)) {
  let root=existsSync(path.join(HERE,'researcher-only/BUILD.json'))?HERE:path.join(HERE,'packages-final');
  let mode='check',pack='ambig',scenario,condition='Ordinary',model,runsRoot,workspaceRoot;
  for(let i=0;i<argv.length;i++){
    const a=argv[i];if(['--check','--dry-run','--run'].includes(a)){mode=a.slice(2);continue;}
    const v=argv[++i];if(!v||v.startsWith('--'))throw new Error(`Missing value for ${a}`);
    if(a==='--root')root=path.resolve(v);else if(a==='--package')pack=v;else if(a==='--scenario')scenario=v;else if(a==='--condition')condition=v;else if(a==='--model')model=v;
    else if(a==='--runs-root')runsRoot=path.resolve(v);else if(a==='--workspace-root')workspaceRoot=path.resolve(v);else throw new Error(`Unknown option ${a}`);
  }
  scenario??=pack==='B'?'B':'A';await prepare(root,pack,scenario);
  const python=evaluatorPython();if(mode==='check'){const r=await check(root,python);console.log(JSON.stringify(r,null,2));return r;}
  const env={...process.env,AMBIG_DS_EVALUATOR_PYTHON:python,AMBIG_DS_EXECUTION_LIMIT_MS:'1800000'};
  const result=await executeCLI({argv:['--package-root',root,'--task',TASK,'--track','Custom','--variant',pack==='ambig'?'Ambiguous':'Full','--condition',condition,
    '--private-runs-root',runsRoot??path.join(V3,'RQ2/.private/interactive-runs'),'--workspace-root',workspaceRoot??path.join(V3,'RQ2/.private/interactive-workspaces'),
    ...(model?['--model',model]:[]),...(mode==='dry-run'?['--dry-run']:[])],environment:env,
    discoverCatalog:async()=>[{track:'Custom',taskID:TASK,ready:true,issues:[]}],operationsFactory:options=>operations(options,root,pack,scenario),
    writeOutput:()=>{}});
  const report={...result,package:pack,scenario};console.log(JSON.stringify(report,null,2));return report;
}
if(import.meta.url===pathToFileURL(process.argv[1]??'').href)main().catch(e=>{console.error(e.stack);process.exitCode=2;});
