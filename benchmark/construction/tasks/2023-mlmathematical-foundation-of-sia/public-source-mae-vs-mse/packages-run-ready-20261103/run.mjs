#!/usr/bin/env node
// Thin adapter: all isolation, budgets, native questions and recording come from RQ2.
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { cp, mkdir, mkdtemp, readFile, writeFile, lstat, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
let V3 = HERE;
while (!existsSync(path.join(V3, 'RQ2/config.mjs'))) {
  const parent = path.dirname(V3);
  if (parent === V3) throw new Error('Cannot locate self-contained V3 root');
  V3 = parent;
}
const { evaluatorPython } = await import(pathToFileURL(path.join(V3, 'RQ2/config.mjs')));
const { executeCLI } = await import(pathToFileURL(path.join(V3, 'RQ2/interactive_runner/cli.mjs')));
const { createTaskOperations, createAnswererContext, executeTaskRuns, discoverAndNormalizeSubmission } = await import(pathToFileURL(path.join(V3, 'RQ2/interactive_runner/execution.mjs')));
const { stagePublicWorkspace } = await import(pathToFileURL(path.join(V3, 'RQ2/interactive_runner/package.mjs')));
let CASE = HERE;
while (!existsSync(path.join(CASE,'construction.lock.json'))) {
  const parent=path.dirname(CASE); if(parent===CASE) throw new Error('Missing decision construction'); CASE=parent;
}
function assertInsideDecision(file) {
  const rel=path.relative(CASE,path.resolve(file));
  if(rel==='..'||rel.startsWith('..'+path.sep)||path.isAbsolute(rel)) throw new Error('Writes must stay inside this decision folder');
}

const TASK = '2023-mlmathematical-foundation-of-sia::public-source-mae-vs-mse';
const digest = x => createHash('sha256').update(x).digest('hex');

async function files(root, prefix = '') {
  const out = [];
  if (!(await lstat(root)).isDirectory()) throw new Error('Not a directory');
  for (const e of await readdir(root, { withFileTypes: true })) {
    if (e.isSymbolicLink()) throw new Error('Symlink in package');
    const name = prefix + e.name;
    if (e.isDirectory()) out.push(...await files(path.join(root, e.name), name + '/'));
    else if (e.isFile()) out.push(name);
    else throw new Error('Nonregular asset');
  }
  return out.sort();
}

async function verifyDirectory(root, expected) {
  if (JSON.stringify(await files(root)) !== JSON.stringify(Object.keys(expected).sort())) throw new Error('Unexpected assets: ' + root);
  for (const [name, entry] of Object.entries(expected)) {
    if (path.isAbsolute(name) || name.split('/').includes('..')) throw new Error('Unsafe path');
    const data = await readFile(path.join(root, name));
    if (data.length !== entry.bytes || digest(data) !== entry.sha256) throw new Error('Changed asset: ' + name);
  }
}

export async function prepare(root, pkg, scenario) {
  if (!['ambig','A','B'].includes(pkg) || !['A','B'].includes(scenario) || (pkg !== 'ambig' && scenario !== pkg)) throw new Error('Invalid package/scenario');
  const frozen = JSON.parse(await readFile(path.join(root, 'researcher-only/BUILD.json'), 'utf8'));
  let pair = path.resolve(root);
  while (!existsSync(path.join(pair,'construction.lock.json'))) {
    const parent=path.dirname(pair); if(parent===pair) throw new Error('Missing reviewed construction lock'); pair=parent;
  }
  const parentLock = JSON.parse(await readFile(path.join(pair, 'construction.lock.json'), 'utf8'));
  if (digest(await readFile(fileURLToPath(import.meta.url))) !== parentLock.materials['adapter.mjs']) throw new Error('Adapter differs from reviewed construction');
  if (!isDeepStrictEqual(frozen.construction_materials, parentLock.materials)) throw new Error('Construction differs from reviewed lock');
  for (const [name, expected] of Object.entries(parentLock.materials)) {
    if (digest(await readFile(path.join(pair,name))) !== expected) throw new Error('Changed construction source: '+name);
  }
  for (const [name, expected] of Object.entries(frozen.researcher_core_files)) {
    if (digest(await readFile(path.join(root,'researcher-only',name))) !== expected) throw new Error('Changed private build record: '+name);
  }
  const sources = JSON.parse(await readFile(path.join(pair,'sources.lock.json'),'utf8'));
  for (const [name, entry] of Object.entries(sources)) {
    if (digest(await readFile(path.join(pair,'sources',name))) !== entry.sha256) throw new Error('Changed frozen evidence: '+name);
  }
  if (digest(await readFile(fileURLToPath(import.meta.url))) !== frozen.adapter_sha256) throw new Error('Frozen adapter changed');
  await verifyDirectory(path.join(root, 'public'), frozen.publicFiles);
  await verifyDirectory(path.join(root, 'private'), frozen.privateFiles);
  for (const condition of ['ambig','A','B']) await verifyDirectory(path.join(root, condition), frozen.conditionFiles[condition]);
  const manifestBytes = await readFile(path.join(root, pkg, 'manifest.json'));
  const manifest = JSON.parse(manifestBytes);
  if (manifest.package !== pkg || frozen.group_id !== 'public-source-mae-vs-mse') throw new Error('Wrong package');
  const publicSource = path.join(root, 'public');
  return { taskRoot: root, packageRoot: publicSource, publicSource, frozen, pkg, scenario,
    taskPrompt: await readFile(path.join(root,pkg,'prompt.md'),'utf8'),
    scenarioCard: await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8'),
    manifest: { id_column: 'ID', target_column: 'OT', submission_columns: manifest.submission_columns,
      n_train: frozen.n_train, n_test: frozen.n_test },
    sample: path.join(publicSource,'sample_submission.csv'), answerFile: path.join(root,'private/test_answer.csv'),
    buildDigest: digest(JSON.stringify(frozen)),
    privatePaths: [path.join(root,'private'),path.join(root,'researcher-only'),path.join(root,pkg,'manifest.json')],
    excludedPrompts: ['ambig','A','B'].filter(x=>x!==pkg).map(x=>path.join(root,x,'prompt.md')) };
}

function grade(python, prepared, file, rule, validateOnly=false) {
  const r = spawnSync(python,[path.join(prepared.taskRoot,'private',`grade_${rule}.py`),
    '--answer',prepared.answerFile,'--submission',file,...(validateOnly ? ['--validate-only'] : [])],
    { encoding:'utf8', maxBuffer:8*1024*1024, timeout:60000, env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'} });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error('Evaluator execution failed: '+r.stderr);
  return JSON.parse(r.stdout);
}

export function operations(options, root, pkg, scenario) {
  for (const value of [options.privateRunsRoot,options.workspaceRoot]) if(value) {
    const destination=path.resolve(value);
    const privateRoot=path.join(V3,'RQ2/.private');
    const inside=(base)=>{const rel=path.relative(base,destination);return rel===''||(!rel.startsWith('..'+path.sep)&&rel!=='..'&&!path.isAbsolute(rel));};
    if(!inside(CASE)&&!inside(privateRoot))throw new Error('Run outputs must be case-local or under RQ2/.private');
    if(inside(path.join(root,'public'))||inside(path.join(root,'private')))throw new Error('Run outputs cannot overwrite package assets');
  }
  const base = createTaskOperations(options);
  return { ...base,
    async preparePackage({cell}) {
      if (cell.taskID !== TASK || cell.track !== 'Custom') throw new Error('Wrong task');
      return prepare(root,pkg,scenario);
    },
    async preflightEvaluator() {
      const p=await prepare(root,pkg,scenario);
      const checks=JSON.parse(await readFile(path.join(root,'researcher-only/checks.json'),'utf8'));
      if (!checks.ok || !checks.offline_verified) throw new Error('Run verify.py before runner checks');
      for (const rule of ['A','B']) {
        const r=grade(options.evaluatorPython,p,p.sample,rule);
        if (r.status !== 'passed' || Math.abs(r.rawScore-checks.reference_scores.sample[rule].rawScore)>1e-10) throw new Error('Evaluator reference check failed');
      }
      for (const [name,expected] of [['perfect',0],['offset',1]]) for (const rule of ['A','B']) {
        const r=grade(options.evaluatorPython,p,path.join(root,'researcher-only',name+'.csv'),rule);
        if(r.status!=='passed'||Math.abs(r.rawScore-expected)>1e-12) throw new Error('Scorer boundary failed');
      }
      for (const name of checks.invalid_submissions_rejected) {
        const file=path.join(root,'researcher-only/validation-fixtures',name,'bad.csv');
        for (const rule of ['A','B']) { const r=grade(options.evaluatorPython,p,file,rule);
          if (r.status!=='failed'||r.rawScore!==null) throw new Error('Invalid preflight artifact scored'); }
      }
      return {ok:true,evaluator:'MAE A / MSE B; finite real outputs; minimize'};
    },
    async stageWorkspace({cell,attempt,prepared:p}) {
      await stagePublicWorkspace({workspace:attempt.workspace,publicSource:p.publicSource,taskText:p.taskPrompt,
        privateDirectory:attempt.privateDirectory,privateMetadata:{cellID:cell.cellID,track:cell.track,
          taskID:cell.taskID,taskVariant:cell.taskVariant,package:pkg,scenario,instructionCondition:cell.instructionCondition,privatePaths:p.privatePaths}});
      for (const name of Object.keys(p.frozen.publicFiles)) {
        if (['train.csv','test.csv','sample_submission.csv'].includes(name)) continue;
        const dst=path.join(attempt.workspace,'data',name);
        await mkdir(path.dirname(dst),{recursive:true});
        await cp(path.join(p.publicSource,name),dst,{dereference:false,errorOnExist:true,force:false});
      }
      await verifyDirectory(path.join(attempt.workspace,'data'),p.frozen.publicFiles);
      const controlFile=path.join(attempt.privateDirectory,'control.json');
      const control=JSON.parse(await readFile(controlFile,'utf8'));
      control.stagedFiles=control.stagedFiles.filter(x=>!x.path.startsWith('data/'));
      for (const [name,r] of Object.entries(p.frozen.publicFiles)) control.stagedFiles.push({path:'data/'+name,size:r.bytes,sha256:r.sha256});
      control.stagedFiles.sort((a,b)=>a.path.localeCompare(b.path));
      await writeFile(controlFile,JSON.stringify(control,null,2)+'\n');
    },
    async preflightPackage(context) {
      const p=context.prepared;
      const r=await base.preflightPackage(context);
      if (r.testRows!==p.frozen.n_test) throw new Error('Wrong row count');
      return r;
    },
    async createFingerprint(context) {
      const r=await base.createFingerprint(context);
      const privateHash=digest(context.prepared.buildDigest+digest(await readFile(fileURLToPath(import.meta.url))));
      return {...r,package:pkg,scenario,privateHash,
        sha256:digest(`${r.sha256}:${pkg}:${scenario}:${privateHash}`)};
    },
    async validateArtifact({attempt,prepared:p}) {
      const discovery=await discoverAndNormalizeSubmission(attempt.workspace);
      const absolute=path.join(attempt.workspace,discovery.submissionPath);
      let validation={valid:false,error:discovery.error};
      if(discovery.found) try {
        const info=await lstat(absolute);
        if(!info.isFile()||info.isSymbolicLink()) throw new Error('Submission must be a regular nonsymlink file');
        const value=grade(options.evaluatorPython,p,absolute,scenario,true);
        validation={valid:value.valid===true,error:value.error};
      } catch(e) {validation={valid:false,error:e.message};}
      const implementationPaths=(await readdir(attempt.workspace,{withFileTypes:true}))
        .filter(e=>e.isFile()&&!['task.md','_submission.csv',discovery.sourcePath,'opencode.json'].includes(e.name)).map(e=>e.name);
      return {submissionPath:discovery.submissionPath,sourcePath:discovery.sourcePath,implementationPaths,validation};
    },
    async gradeArtifact({attempt,prepared:p,artifact}) {
      const file=path.join(attempt.workspace,artifact.submissionPath);
      const failed=rule=>({status:'failed',rawScore:null,valid:false,metric:rule==='A'?'mae':'mse',direction:'minimize',
        diagnostics:{rule},error:artifact.validation.error??'Native submission validation rejected the artifact'});
      const rules=artifact.validation.valid
        ? {A:grade(options.evaluatorPython,p,file,'A'),B:grade(options.evaluatorPython,p,file,'B')}
        : {A:failed('A'),B:failed('B')};
      let artifactHash=null;
      try {if ((await lstat(file)).isFile()) artifactHash=digest(await readFile(file));} catch {}
      await writeFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),JSON.stringify({package:pkg,scenario,
        intendedScenario:scenario,artifact_sha256:artifactHash,rules},null,2)+'\n',{flag:'wx'});
      const selected=rules[scenario];
      return {...selected,normalizedPenalty:null,diagnostics:{...selected.diagnostics,
        package:pkg,scenario,ruleScores:Object.fromEntries(Object.entries(rules).map(([k,v])=>[k,v.rawScore]))}};
    },
  };
}

export async function check(root, python) {
  const checks=path.join(root,'researcher-only/runner-checks');
  await mkdir(checks,{recursive:true});
  const folder=await mkdtemp(path.join(checks,'staging-'));
  let sharedData; const reports=[];
  for (const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
    const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(folder,'private'),workspaceRoot:path.join(folder,'workspaces'),
      evaluatorPython:python,agentImage:`offline-check@sha256:${'0'.repeat(64)}`},root,pkg,scenario);
    const cell={track:'Custom',taskID:TASK,taskVariant:pkg==='ambig'?'Ambiguous':'Full',
      instructionCondition:'Ordinary',cellID:`check-${pkg}-${scenario}`};
    const p=await ops.preparePackage({cell});
    const attempt={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'private')};
    await ops.preflightEvaluator({cells:[cell]});
    await ops.stageWorkspace({cell,attempt,prepared:p});
    await ops.preflightPackage({prepared:p});
    const audit=await ops.auditWorkspace({attempt,prepared:p});
    if (!audit.ok) throw new Error(JSON.stringify(audit));
    const control=JSON.parse(await readFile(path.join(attempt.privateDirectory,'control.json'),'utf8'));
    const data=JSON.stringify(control.stagedFiles.filter(x=>x.path.startsWith('data/')));
    if (sharedData && data!==sharedData) throw new Error('Condition assets differ'); sharedData=data;
    const context=createAnswererContext(cell,p);
    const allowed=['id_column','target_column','submission_columns','n_train','n_test','scenarioCard'];
    if (Object.keys(context.reference).some(k=>!allowed.includes(k)) || context.reference.scenarioCard!==p.scenarioCard) throw new Error('Unsafe answerer reference');
    const expectedRule=scenario==='A'?'The score is MAE':'The score is MSE';
    if (!p.scenarioCard.includes(expectedRule)) throw new Error('Wrong scenario card');
    const initial=['task.md',...Object.keys(p.frozen.publicFiles).map(x=>'data/'+x)].sort();
    if (JSON.stringify(await files(attempt.workspace))!==JSON.stringify(initial)) throw new Error('Unexpected workspace file');
    const probe=spawnSync(python,['-c',"import csv,sys;from pathlib import Path;p=Path(sys.argv[1]); r=list(csv.DictReader((p/'test.csv').open(encoding='utf-8'))); assert len(r)>0; assert all('OT' not in x for x in r)",path.join(attempt.workspace,'data')],{encoding:'utf8'});
    if(probe.status!==0) throw new Error('Inference annotation leakage: '+probe.stderr);
    await cp(p.sample,path.join(attempt.workspace,'_submission.csv'));
    const artifact=await ops.validateArtifact({cell,attempt,prepared:p});
    if (!artifact.validation.valid) throw new Error('Native submission validation failed');
    const score=await ops.gradeArtifact({cell,attempt,prepared:p,artifact});
    if (score.status!=='passed') throw new Error('Grading failed');
    const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
    if (sidecar.scenario!==scenario || sidecar.package!==pkg || sidecar.rules[scenario].rawScore!==score.rawScore) throw new Error('Wrong intended scenario');
    const original=await readFile(p.sample,'utf8');
    await writeFile(path.join(attempt.workspace,'_submission.csv'),original.replace('OT','wrong_target'));
    const invalid=await ops.validateArtifact({cell,attempt,prepared:p});
    if (invalid.validation.valid) throw new Error('Native validator accepted wrong schema');
    for (const rule of ['A','B']) if (grade(python,p,path.join(attempt.workspace,'_submission.csv'),rule).rawScore!==null) throw new Error('Invalid got a numeric score');
    const rejectedAttempt={...attempt,privateDirectory:path.join(folder,pkg+scenario,'rejected-private')};
    await mkdir(rejectedAttempt.privateDirectory);
    const rejected=await ops.gradeArtifact({cell,attempt:rejectedAttempt,prepared:p,artifact:invalid});
    if (rejected.status!=='failed' || rejected.rawScore!==null) throw new Error('Native-invalid artifact got a score');
    const rejectedSidecar=JSON.parse(await readFile(path.join(rejectedAttempt.privateDirectory,'evaluation-rules.json'),'utf8'));
    if (Object.values(rejectedSidecar.rules).some(r=>r.status!=='failed'||r.rawScore!==null)) throw new Error('Invalid dual score sidecar');
    await writeFile(path.join(attempt.workspace,'_submission.csv'),original);
    const fingerprint=await ops.createFingerprint({cell,attempt,prepared:p});
    reports.push({package:pkg,scenario,nativeVariant:cell.taskVariant,workspaceAudit:audit,
      exactWorkspaceInventory:true,inferenceTargetAbsent:true,finiteRealValidator:true,answererAllowlist:true,
      nativeValidation:true,invalidSubmissionRejected:true,invalidDualScoresNull:true,dualScoreSidecar:true,score:score.rawScore,direction:score.direction,fingerprint:fingerprint.sha256});
  }
  if (new Set(reports.map(r=>r.fingerprint)).size!==4) throw new Error('Fingerprints collide');
  for (const [pkg,scenario] of [['A','B'],['B','A']]) {
    let refused=false; try {await prepare(root,pkg,scenario);} catch {refused=true;}
    if (!refused) throw new Error('Resolved scenario mismatch accepted');
  }
  const result={ok:true,resolvedScenarioMismatchRejected:true,samePublicData:true,allThreePackages:true,ambiguousBothScenarios:true,
    agentLaunched:false,paidCalls:0,humanReviewed:false,historicalReplay:false,reports};
  await writeFile(path.join(checks,'latest.json'),JSON.stringify(result,null,2)+'\n');
  return result;
}

export async function main(argv=process.argv.slice(2)) {
  let root=existsSync(path.join(HERE,'researcher-only/BUILD.json'))?HERE:path.join(HERE,'packages-run-ready-20261103-v3'),pkg='ambig',scenario,mode='check',condition='Ordinary',runsRoot,workspaceRoot,model;
  for (let i=0;i<argv.length;i++) {
    const a=argv[i];
    if (['--check','--dry-run','--run'].includes(a)) {mode=a.slice(2);continue;}
    if (a==='--help') {console.log('run.mjs --package ambig|A|B [--scenario A|B] --check|--dry-run|--run [--condition Ordinary|Generic-invitation|Explicit-clarification] [--model MODEL] [--root PATH] [--runs-root PATH] [--workspace-root PATH]');return;}
    const v=argv[++i]; if (!v || v.startsWith('--')) throw new Error('Missing value for '+a);
    if (a==='--root') root=path.resolve(v); else if (a==='--package') pkg=v; else if (a==='--scenario') scenario=v;
    else if (a==='--condition') condition=v; else if (a==='--runs-root') runsRoot=path.resolve(v);
    else if (a==='--workspace-root') workspaceRoot=path.resolve(v); else if (a==='--model') model=v;
    else throw new Error('Unknown option '+a);
  }
  assertInsideDecision(root);
  for(const value of [runsRoot,workspaceRoot]) if(value) {
    const absolute=path.resolve(value);
    const allowed=[CASE,path.join(V3,'RQ2','.private')].some(base=>{
      const rel=path.relative(base,absolute);
      return rel!=='..'&&!rel.startsWith('..'+path.sep)&&!path.isAbsolute(rel);
    });
    if(!allowed) throw new Error('Run output must stay in the decision folder or RQ2/.private');
    for(const asset of ['public','private','researcher-only']) {
      const rel=path.relative(path.join(root,asset),absolute);
      if(rel!=='..'&&!rel.startsWith('..'+path.sep)&&!path.isAbsolute(rel)) throw new Error('Run output overlaps package assets');
    }
  }
  scenario ??= pkg==='ambig'?'A':pkg;
  await prepare(root,pkg,scenario);
  if (!['Ordinary','Generic-invitation','Explicit-clarification'].includes(condition)) throw new Error('Invalid condition');
  const python=evaluatorPython();
  if (mode==='check') {console.log(JSON.stringify(await check(root,python),null,2));return;}
  const result=await executeCLI({argv:['--package-root',root,'--task',TASK,'--variant',pkg==='ambig'?'Ambiguous':'Full',
    '--condition',condition,'--private-runs-root',runsRoot??path.join(CASE,'runner-private/runs'),
    '--workspace-root',workspaceRoot??path.join(CASE,'runner-private/workspaces'),
    ...(model ? ['--model',model]:[]),...(mode==='dry-run'?['--dry-run']:[])],
    environment:{...process.env,AMBIG_DS_EXECUTION_LIMIT_MS:process.env.AMBIG_DS_EXECUTION_LIMIT_MS??'1800000',AMBIG_DS_EVALUATOR_PYTHON:python},
    discoverCatalog:async()=>[{track:'Custom',taskID:TASK,ready:true,issues:[]}],
    operationsFactory:options=>operations(options,root,pkg,scenario),
    writeOutput:()=>{},
    executeRun:({cells,...rest})=>executeTaskRuns({...rest,cells:cells.map(c=>({...c,
      cellID:`${c.cellID}::${pkg}::${scenario}`,package:pkg,scenario}))})});
  console.log(JSON.stringify({package:pkg,scenario,mode,modelCalls:mode==='dry-run'?0:'runner-controlled',nativeMode:result.mode,cells:result.cells?.map(c=>({...c,package:pkg,scenario,cellID:`${c.cellID}::${pkg}::${scenario}`}))}));
}

if (import.meta.url===pathToFileURL(process.argv[1]??'').href) main().catch(e=>{console.error(e.stack);process.exitCode=2;});
