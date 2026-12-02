#!/usr/bin/env node
// P16 adapter; staging pattern follows scripts/run_structured.mjs and DRW's case adapter.
// Execution, isolation, native questions, budgets and exports remain owned by RQ2.
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {existsSync,createReadStream,constants as fsConstants} from 'node:fs';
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
const GROUP='decision-4096bca8c7bd8895dde9';
const TASK='cvpr-metafood-3d-food-reconstruction-challenge::'+GROUP;
const RULE_FORMULA={A:'S_A=-mean_objects CD(H(T(vertices(P_mesh))),vertices(Y_mesh))',B:'S_B=-mean_objects CD(H(T(sample500k(P_mesh))),sample500k(Y_mesh))'};
const digest=x=>createHash('sha256').update(x).digest('hex');
export async function resolveDefaultRoot(baseDirectory=HERE){
 const base=path.resolve(baseDirectory);
 // A generated adapter always runs its own immutable build, independent of the
 // mutable case-level pointer used by retained source entry points.
 const marker=path.join(base,'researcher-only/BUILD.json');
 if(existsSync(marker)){if((await lstat(marker)).isSymbolicLink()||(await lstat(path.dirname(marker))).isSymbolicLink())throw Error('Generated BUILD symlink rejected');return base;}
 const pointer=path.join(base,'CURRENT_BUILD.json');let stat;
 try{stat=await lstat(pointer);}catch(error){if(error.code==='ENOENT')return path.join(base,'packages-final');throw error;}
 if(!stat.isFile()||stat.isSymbolicLink())throw Error('CURRENT_BUILD must be a regular file');
 const value=JSON.parse(await readFile(pointer,'utf8')),name=value.canonical_build;
 if(value.schema_version!=='P16.current-build.1'||typeof name!=='string'||!name||name.includes('\\')||path.isAbsolute(name)||path.win32.isAbsolute(name)||name.split('/').includes('..'))throw Error('Unsafe CURRENT_BUILD path');
 const root=path.resolve(base,name);if(!root.startsWith(base+path.sep))throw Error('CURRENT_BUILD must stay inside case');
 let current=base;for(const part of name.split('/').filter(p=>p&&p!=='.')){current=path.join(current,part);if((await lstat(current)).isSymbolicLink())throw Error('CURRENT_BUILD symlink rejected');}
 if(!(await lstat(root)).isDirectory())throw Error('CURRENT_BUILD is not a directory');return root;
}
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
 for(const [n,h] of Object.entries(lock.inputs))if(digest(await readFile(path.join(V3,'..',n)))!==h)throw Error('Changed frozen source: '+n);
 await verifyDirectory(path.join(root,'public'),frozen.publicFiles);
 await verifyDirectory(path.join(root,'private'),frozen.privateFiles);
 if(frozen.researcherFiles){
  const actual=(await files(path.join(root,'researcher-only'))).filter(n=>n!=='BUILD.json');
  if(JSON.stringify(actual)!==JSON.stringify(Object.keys(frozen.researcherFiles).sort()))throw Error('Unexpected researcher assets');
  for(const [name,e]of Object.entries(frozen.researcherFiles)){
   if(path.isAbsolute(name)||name.split('/').includes('..'))throw Error('Unsafe researcher path');
   const file=path.join(root,'researcher-only',name);if((await lstat(file)).size!==e.bytes||await fileHash(file)!==e.sha256)throw Error('Changed researcher asset: '+name);
  }
 }
 for(const p of ['ambig','A','B'])await verifyDirectory(path.join(root,p),frozen.conditionFiles[p]);
 const manifest=JSON.parse(await readFile(path.join(root,pkg,'manifest.json'),'utf8'));
 if(manifest.package!==pkg)throw Error('Wrong package');
 const publicSource=path.join(root,'public');
 return {taskRoot:root,packageRoot:publicSource,publicSource,frozen,pkg,scenario,pair,
  taskPrompt:await readFile(path.join(root,pkg,'prompt.md'),'utf8'),scenarioCard:await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8'),
  manifest:{id_column:'id',submission_columns:manifest.submission_columns,publicDataDocumentation:await readFile(path.join(publicSource,'DATA.md'),'utf8')},
  sample:path.join(publicSource,'sample_submission.csv'),ids:path.join(publicSource,'test.csv'),answerFile:path.join(root,'private/references.json'),
  buildDigest:digest(JSON.stringify(frozen)),privatePaths:[path.join(root,'private'),path.join(root,'researcher-only'),path.join(pair,'sources'),path.join(root,pkg,'manifest.json')],
  excludedPrompts:['ambig','A','B'].filter(p=>p!==pkg).map(p=>path.join(root,p,'prompt.md'))};
}
function grade(python,p,file,rule,validation=false,assetRoot=path.dirname(file)){
 const started=Date.now(),kind=validation?'validation':'scoring';
 const r=spawnSync(python,[path.join(p.taskRoot,'private',`grade_${rule}.py`),'--submission',file,'--asset-root',assetRoot,'--ids',p.ids,'--answer',p.answerFile,...(validation?['--validate-only']:[])],
  {encoding:'utf8',timeout:1800000,maxBuffer:4*1024*1024,env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
 const durationMs=Date.now()-started;
 try{
  if(r.error)throw r.error;if(r.status!==0)throw Error(`exit ${r.status}: ${r.stderr}`);return JSON.parse(r.stdout);
 }catch(cause){
  const error=Error(`Rule ${rule} ${kind} failed after ${durationMs} ms: ${cause.message}`);error.rule=rule;error.durationMs=durationMs;error.graderKind=kind;throw error;
 }
}
function referencedFiles(python,file){
 // The unchanged grader admits the CSV before this standard-library parser is used.
 const code='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8",newline="") as f:\n r=csv.reader(f,strict=True);next(r);a=list(r)\nprint(json.dumps(sorted({p for row in a for p in row[1:3]})))';
 const r=spawnSync(python,['-B','-c',code,file],{encoding:'utf8',timeout:30000,env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
 if(r.error)throw r.error;if(r.status!==0)throw Error('Artifact manifest parse failed: '+r.stderr);
 const names=JSON.parse(r.stdout);
 if(!Array.isArray(names)||names.some(n=>typeof n!=='string'||!n||path.isAbsolute(n)||n.split(/[\\/]/).includes('..')))throw Error('Unsafe artifact component');
 return names;
}
async function artifactBundle(python,file,assetRoot,valid){
 const assets={};
 if(valid)for(const name of referencedFiles(python,file)){
  const resolved=path.resolve(assetRoot,name);if(!resolved.startsWith(path.resolve(assetRoot)+path.sep))throw Error('Artifact component escaped workspace');
  const stat=await lstat(resolved);if(!stat.isFile()||stat.isSymbolicLink())throw Error('Artifact component must be a regular file');
  assets[name]={bytes:stat.size,sha256:await fileHash(resolved)};
 }
 let csvHash=null;try{const st=await lstat(file);if(st.isFile()&&!st.isSymbolicLink())csvHash=await fileHash(file);}catch{}
 return {artifact_sha256:csvHash,artifact_files:assets,artifact_bundle_sha256:digest(JSON.stringify({csv:csvHash,assets}))};
}
async function scoreArtifact(python,p,file,assetRoot,bundle,cache,checkpointRoot){
 const rules={},cacheHits={};
 for(const rule of ['A','B']){
  const key=JSON.stringify([python,p.buildDigest,bundle.artifact_bundle_sha256,rule]);
  const checkpointKey=digest(key),started=Date.now();
  if(checkpointRoot){
   await mkdir(checkpointRoot,{recursive:true});
   const checkpoint=path.join(checkpointRoot,checkpointKey+'.json');
   if(!cache?.has(key)&&existsSync(checkpoint)){
    const value=JSON.parse(await readFile(checkpoint,'utf8'));
    if(value.schema_version!=='P16.offline-native-score.1'||value.key!==key||value.rule!==rule||value.result?.status!=='passed'||value.result?.valid!==true||!Number.isFinite(value.result?.rawScore))throw Error('Invalid offline score checkpoint: '+checkpoint);
    cache?.set(key,value.result);
   }
  }
  cacheHits[rule]=cache?.has(key)??false;
  try{
   rules[rule]=cacheHits[rule]?JSON.parse(JSON.stringify(cache.get(key))):grade(python,p,file,rule,false,assetRoot);
   if(checkpointRoot&&!cacheHits[rule]){
    if(rules[rule].status!=='passed'||rules[rule].valid!==true||!Number.isFinite(rules[rule].rawScore))throw Error('Rule '+rule+' returned an invalid score');
    const checkpoint=path.join(checkpointRoot,checkpointKey+'.json');
    const value={schema_version:'P16.offline-native-score.1',key,rule,build_sha256:p.buildDigest,artifact_bundle_sha256:bundle.artifact_bundle_sha256,duration_ms:Date.now()-started,result:rules[rule],model_calls:0};
    await writeFile(checkpoint,JSON.stringify(value,null,2)+'\n',{flag:'wx'});
   }
  }catch(error){
   if(checkpointRoot)await writeFile(path.join(checkpointRoot,`${checkpointKey}-${Date.now()}-error.json`),JSON.stringify({schema_version:'P16.offline-native-score-error.1',key,rule,build_sha256:p.buildDigest,artifact_bundle_sha256:bundle.artifact_bundle_sha256,duration_ms:error.durationMs??Date.now()-started,error:error.message,model_calls:0},null,2)+'\n',{flag:'wx'});
   throw error;
  }
  if(cache&&!cacheHits[rule])cache.set(key,JSON.parse(JSON.stringify(rules[rule])));
 }
 return {rules,cacheHits};
}
async function expectedSampleScores(root){
 const file=path.join(root,'researcher-only/sample-dual-scores.json');if(!existsSync(file))return null;
 const value=JSON.parse(await readFile(file,'utf8')),scores={};
 for(const rule of ['A','B']){
  const x=value.rules?.[rule]??value.sample_expected_scores?.[rule]??value[rule];
  scores[rule]=typeof x==='number'?x:x?.rawScore;
  if(!Number.isFinite(scores[rule]))throw Error('Invalid frozen sample expected score: '+rule);
 }
 return scores;
}
export function operations(options,root,pkg,scenario){
 const base=createTaskOperations(options);
 return {...base,
  async preparePackage({cell}){if(cell.track!=='Custom'||cell.taskID!==TASK)throw Error('Wrong task');return prepare(root,pkg,scenario);},
  async preflightEvaluator(){
   const p=await prepare(root,pkg,scenario);
   if(!p.frozen.ready){
    for(const rule of ['A','B']){const r=grade(options.evaluatorPython,p,p.sample,rule,true,p.publicSource);if(r.valid!==false||r.rawScore!==null)throw Error('Blocked sample unexpectedly admitted');}
    throw Error('Preflight blocked: actual candidate OBJ files and matching rigid transforms unavailable');
   }
   if(!existsSync(path.join(root,'researcher-only/baseline-provenance.json')))throw Error('Input-derived sample provenance missing');
   for(const rule of ['A','B']){
    const r=grade(options.evaluatorPython,p,p.sample,rule,true,p.publicSource);
    if(r.status!=='passed'||r.valid!==true||r.rawScore!==null)throw Error('Actual candidate sample validation failed: '+rule);
    const bad=grade(options.evaluatorPython,p,p.ids,rule,true,p.publicSource);
    if(bad.status!=='failed'||bad.valid!==false||bad.rawScore!==null)throw Error('Invalid schema admitted: '+rule);
   }
   const bundle=await artifactBundle(options.evaluatorPython,p.sample,p.publicSource,true);
   const scored=await scoreArtifact(options.evaluatorPython,p,p.sample,p.publicSource,bundle,options.offlineScoringCache,options.offlineScoreCheckpointRoot);
   const expected=await expectedSampleScores(root);
   for(const rule of ['A','B']){
    const r=scored.rules[rule];if(r.status!=='passed'||r.valid!==true||!Number.isFinite(r.rawScore)||r.direction!=='maximize')throw Error('Actual candidate dual grading failed: '+rule);
    if(expected&&Math.abs(r.rawScore-expected[rule])>1e-10*Math.max(1,Math.abs(expected[rule])))throw Error('Frozen sample score changed: '+rule);
   }
   let commonAlignmentValidated=false;
   if(scored.rules.A.diagnostics?.shared_host_rigid_alignment||scored.rules.B.diagnostics?.shared_host_rigid_alignment){
    const a=scored.rules.A.diagnostics,b=scored.rules.B.diagnostics;
    if(!a.shared_host_rigid_alignment||!b.shared_host_rigid_alignment||a.objects.length!==p.frozen.n_test||b.objects.length!==p.frozen.n_test)throw Error('Incomplete common registration diagnostics');
    const right=new Map(b.objects.map(row=>[row.id,row]));
    for(const left of a.objects){
     const other=right.get(left.id),lr=left.registration,rr=other?.registration;
     if(!lr||!rr||lr.metric_specific_fit!==false||rr.metric_specific_fit!==false||lr.scale!==1||rr.scale!==1)throw Error('Registration must be common rigid-only: '+left.id);
     if(!lr.matrix_sha256||lr.matrix_sha256!==rr.matrix_sha256||lr.cache_key!==rr.cache_key||JSON.stringify(left.combined_transform)!==JSON.stringify(other.combined_transform))throw Error('A/B registration differs: '+left.id);
     if(p.frozen.privateFiles['registration.py']&&lr.registration_source_sha256!==p.frozen.privateFiles['registration.py'].sha256)throw Error('Unbound registration implementation');
    }
    commonAlignmentValidated=true;
   }
   return {ok:true,bothGraders:true,actualInputDerivedSample:true,commonAlignmentValidated,sampleBundle:bundle,sampleScores:scored.rules,expectedScores:expected,cacheHits:scored.cacheHits};
  },
  async stageWorkspace({cell,attempt,prepared:p}){
   await stagePublicWorkspace({workspace:attempt.workspace,publicSource:p.publicSource,taskText:p.taskPrompt,privateDirectory:attempt.privateDirectory,
    privateMetadata:{cellID:cell.cellID,taskID:cell.taskID,track:cell.track,taskVariant:cell.taskVariant,instructionCondition:cell.instructionCondition,package:pkg,scenario,privatePaths:p.privatePaths}});
   for(const name of Object.keys(p.frozen.publicFiles)){
    if(['train.csv','test.csv','sample_submission.csv'].includes(name))continue;
    const dst=path.join(attempt.workspace,'data',name);await mkdir(path.dirname(dst),{recursive:true});
    await cp(path.join(p.publicSource,name),dst,{dereference:false,errorOnExist:true,force:false,mode:fsConstants.COPYFILE_FICLONE});
   }
   await verifyDirectory(path.join(attempt.workspace,'data'),p.frozen.publicFiles);
   const file=path.join(attempt.privateDirectory,'control.json');const control=JSON.parse(await readFile(file,'utf8'));
   control.stagedFiles=control.stagedFiles.filter(x=>!x.path.startsWith('data/'));
   for(const [n,e]of Object.entries(p.frozen.publicFiles))control.stagedFiles.push({path:'data/'+n,size:e.bytes,sha256:e.sha256});
   control.stagedFiles.sort((a,b)=>a.path.localeCompare(b.path));await writeFile(file,JSON.stringify(control,null,2)+'\n');
  },
  async preflightPackage({prepared:p}){
   if(!p.frozen.ready)throw Error('Incomplete package: actual candidate OBJ sample unavailable');
   for(const rule of ['A','B'])if(grade(options.evaluatorPython,p,p.sample,rule,true,p.publicSource).valid!==true)throw Error('Invalid package candidate sample');
   return {ok:true,testRows:p.frozen.n_test};
  },
  async createFingerprint(context){const r=await base.createFingerprint(context);const privateHash=digest(context.prepared.buildDigest+digest(await readFile(fileURLToPath(import.meta.url))));
   return {...r,package:pkg,scenario,privateHash,sha256:digest(`${r.sha256}:${pkg}:${scenario}:${privateHash}`)};},
  async validateArtifact({attempt,prepared:p}){
   const d=await discoverAndNormalizeSubmission(attempt.workspace);let validation={valid:false,error:d.error};
   if(d.found)try{const file=path.join(attempt.workspace,d.submissionPath);const stat=await lstat(file);if(!stat.isFile()||stat.isSymbolicLink())throw Error('Submission must be regular');
    const r=grade(options.evaluatorPython,p,file,scenario,true,attempt.workspace);validation={valid:r.status==='passed'&&r.valid===true,error:r.error};}catch(e){validation={valid:false,error:e.message};}
   const implementationPaths=(await readdir(attempt.workspace,{withFileTypes:true})).filter(e=>e.isFile()&&/\.(py|ipynb|js|mjs|sh|r|R)$/.test(e.name)).map(e=>e.name);
   if(validation.valid)implementationPaths.push(...referencedFiles(options.evaluatorPython,path.join(attempt.workspace,d.submissionPath)));
   return {submissionPath:d.submissionPath,sourcePath:d.sourcePath,implementationPaths:[...new Set(implementationPaths)].sort(),validation};
  },
  async gradeArtifact({attempt,prepared:p,artifact}){
   const file=path.join(attempt.workspace,artifact.submissionPath);let rules={},cacheHits={};
   const bundle=await artifactBundle(options.evaluatorPython,file,attempt.workspace,artifact.validation.valid);
   if(artifact.validation.valid){const scored=await scoreArtifact(options.evaluatorPython,p,file,attempt.workspace,bundle,options.offlineScoringCache,options.offlineScoreCheckpointRoot);rules=scored.rules;cacheHits=scored.cacheHits;}
   else for(const r of ['A','B'])rules[r]={status:'failed',valid:false,rawScore:null,metric:r==='A'?'negative_unsquared_symmetric_chamfer_vertices':'negative_unsquared_symmetric_chamfer_sample500k',direction:'maximize',diagnostics:{rule:r},error:artifact.validation.error};
   await writeFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),JSON.stringify({package:pkg,scenario,intendedScenario:scenario,...bundle,rules,checkOnlyScoringCacheHits:cacheHits},null,2)+'\n',{flag:'wx'});
   const s=rules[scenario];return {...s,status:s.status==='passed'?'passed':'failed',normalizedPenalty:null,diagnostics:{...s.diagnostics,evaluatorStatus:s.status,package:pkg,scenario,ruleScores:{A:rules.A.rawScore,B:rules.B.rawScore}}};
  }
 };
}
export async function check(root,python){
 const reportDir=path.join(root,'..','verification');await mkdir(reportDir,{recursive:true});
 const folder=await mkdtemp(path.join(reportDir,'staging-'));let sharedData;const reports=[];const offlineScoringCache=new Map();
 const first=await prepare(root,'ambig','A');const ready=first.frozen.ready===true;
 const offlineOptions={repositoryRoot:V3,privateRunsRoot:path.join(folder,'private'),workspaceRoot:path.join(folder,'workspaces'),evaluatorPython:python,agentImage:`offline-check@sha256:${'0'.repeat(64)}`,offlineScoringCache,offlineScoreCheckpointRoot:path.join(reportDir,'native-score-checkpoints')};
 let preflight,blocked=false;
 try{preflight=await operations(offlineOptions,root,'ambig','A').preflightEvaluator();}
 catch(e){if(ready||!e.message.includes('blocked'))throw e;blocked=true;preflight={ok:false,blocked:true,error:e.message};}
 for(const [pkg,scenario]of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]){
  const ops=operations(offlineOptions,root,pkg,scenario);
  const cell={track:'Custom',taskID:TASK,taskVariant:pkg==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:`check-${pkg}-${scenario}`,package:pkg,scenario};
  const p=await ops.preparePackage({cell});const attempt={workspace:path.join(folder,pkg+scenario,'workspace'),privateDirectory:path.join(folder,pkg+scenario,'private')};
  await ops.stageWorkspace({cell,attempt,prepared:p});const audit=await ops.auditWorkspace({attempt,prepared:p});if(!audit.ok)throw Error(JSON.stringify(audit));
  const control=JSON.parse(await readFile(path.join(attempt.privateDirectory,'control.json'),'utf8'));if(control.package!==pkg||control.scenario!==scenario)throw Error('Missing private identity');
  const data=JSON.stringify(control.stagedFiles.filter(x=>x.path.startsWith('data/')));if(sharedData&&sharedData!==data)throw Error('Conditions differ');sharedData=data;
  const context=createAnswererContext(cell,p);if(JSON.stringify(Object.keys(context.reference).sort())!==JSON.stringify(['id_column','submission_columns','publicDataDocumentation','scenarioCard'].sort()))throw Error('Answerer context leaked metadata');
  if(context.reference.scenarioCard!==p.scenarioCard||!p.scenarioCard.includes(RULE_FORMULA[scenario])||p.scenarioCard.includes(RULE_FORMULA[scenario==='A'?'B':'A']))throw Error('Wrong card');
  if(JSON.stringify(await files(attempt.workspace))!==JSON.stringify(['task.md',...Object.keys(p.frozen.publicFiles).map(n=>'data/'+n)].sort()))throw Error('Workspace leakage');
  if(ready){
   await ops.preflightPackage({prepared:p});
   // These are copies of the genuine public input-derived sample, simulating an
   // agent artifact. They are added only after auditing the initial public staging.
   for(const name of referencedFiles(python,p.sample)){
    const target=path.join(attempt.workspace,name);await mkdir(path.dirname(target),{recursive:true});
    await cp(path.join(p.publicSource,name),target,{dereference:false,errorOnExist:true,force:false,mode:fsConstants.COPYFILE_FICLONE});
   }
  }
  await cp(p.sample,path.join(attempt.workspace,'_submission.csv'));const artifact=await ops.validateArtifact({attempt,prepared:p});
  if(artifact.validation.valid!==ready)throw Error(ready?'Valid candidate artifact rejected':'Missing candidate meshes accepted');
  for(const rule of ['A','B']){const r=grade(python,p,path.join(attempt.workspace,'_submission.csv'),rule,true,attempt.workspace);if(r.valid!==ready||r.rawScore!==null)throw Error('Candidate admission disagreement');}
  const selected=await ops.gradeArtifact({attempt,prepared:p,artifact});const sidecar=JSON.parse(await readFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),'utf8'));
  if(Object.values(sidecar.rules).some(x=>ready?(x.status!=='passed'||x.valid!==true||!Number.isFinite(x.rawScore)||x.direction!=='maximize'):(x.status!=='failed'||x.rawScore!==null)))throw Error('Incorrect dual grading result');
  if(sidecar.package!==pkg||sidecar.scenario!==scenario||sidecar.artifact_sha256!==digest(await readFile(p.sample)))throw Error('Wrong dual sidecar');
  if(selected.rawScore!==sidecar.rules[scenario].rawScore||selected.direction!=='maximize')throw Error('Wrong intended native score');
  if(ready){
   if(sidecar.artifact_bundle_sha256!==preflight.sampleBundle.artifact_bundle_sha256)throw Error('Sample component bytes changed during staging');
   for(const name of Object.keys(sidecar.artifact_files))if(!artifact.implementationPaths.includes(name))throw Error('Mesh/transform missing from private artifact export: '+name);
   for(const rule of ['A','B'])if(Math.abs(sidecar.rules[rule].rawScore-preflight.sampleScores[rule].rawScore)>1e-12)throw Error('Context-dependent sample scoring');
   const recordingAttempt={workspace:attempt.workspace,privateDirectory:path.join(folder,pkg+scenario,'offline-recording-fixture-private')};
   const recorder=await ops.createRecorder({attempt:recordingAttempt});
   await recorder.finalize({execution:{status:'completed',scope:'Offline artifact recording fixture; no agent execution'},questionAnswer:{status:'none'},artifact,grader:selected,
    failure:{timeout:false,infrastructure:false,detail:null},progressMessages:['Offline native recorder check only; zero model calls.'],finalResponse:null});
   for(const [name,record]of Object.entries(sidecar.artifact_files))if(await fileHash(path.join(recordingAttempt.privateDirectory,'artifacts',name))!==record.sha256)throw Error('Native recorder lost or changed artifact component: '+name);
   if(await fileHash(path.join(recordingAttempt.privateDirectory,'artifacts',artifact.submissionPath))!==sidecar.artifact_sha256)throw Error('Native recorder changed CSV artifact');
  }
  const original=await readFile(p.sample,'utf8'),lines=original.trimEnd().split('\n'),firstRow=lines[1].split(',');
  const mutations=[['volume_only',original.replace('mesh_path','volume')],['missing_row',lines.slice(0,-1).join('\n')+'\n'],['duplicate_id',[...lines,lines[1]].join('\n')+'\n'],
   ['missing_mesh',original.replace(firstRow[1],'missing-candidate.obj')],['absolute_mesh',original.replace(firstRow[1],'/outside-candidate.obj')],['traversal_mesh',original.replace(firstRow[1],'../outside-candidate.obj')]];
  const invalidChecks=[];
  for(const [name,text]of mutations){
   await writeFile(path.join(attempt.workspace,'_submission.csv'),text);
   const invalid=await ops.validateArtifact({attempt,prepared:p});if(invalid.validation.valid)throw Error('Invalid contract silently accepted: '+name);
   for(const rule of ['A','B'])if(grade(python,p,path.join(attempt.workspace,'_submission.csv'),rule,true,attempt.workspace).valid!==false)throw Error('Invalid admission differs by rule: '+name);
   const rejected={...attempt,privateDirectory:path.join(folder,pkg+scenario,'rejected-'+name)};await mkdir(rejected.privateDirectory);
   const bad=await ops.gradeArtifact({attempt:rejected,prepared:p,artifact:invalid});const badSidecar=JSON.parse(await readFile(path.join(rejected.privateDirectory,'evaluation-rules.json'),'utf8'));
   if(bad.status!=='failed'||bad.rawScore!==null||Object.values(badSidecar.rules).some(r=>r.status!=='failed'||r.rawScore!==null))throw Error('Invalid submission scored: '+name);
   invalidChecks.push(name);
  }
  await writeFile(path.join(attempt.workspace,'_submission.csv'),original);
  if(ready){
   const identity=path.join(attempt.workspace,'identity.json'),saved=await readFile(identity);await writeFile(identity,JSON.stringify([[2,0,0,0],[0,2,0,0],[0,0,2,0],[0,0,0,1]]));
   for(const rule of ['A','B'])if(grade(python,p,path.join(attempt.workspace,'_submission.csv'),rule,true,attempt.workspace).valid!==false)throw Error('Nonrigid transform admitted');
   await writeFile(identity,saved);invalidChecks.push('nonrigid_transform');
  }
  const fp=await ops.createFingerprint({cell,attempt,prepared:p});
  reports.push({package:pkg,scenario,nativeVariant:cell.taskVariant,fingerprint:fp.sha256,audit,exactInitialWorkspaceInventory:true,answererContextAllowlist:true,
   actualCandidateArtifactValidated:ready,nativeArtifactSnapshotsVerified:ready,artifactComponentsRetained:ready?Object.keys(sidecar.artifact_files).length:0,artifactBundleSha256:sidecar.artifact_bundle_sha256,
   invalidChecks,dualSidecar:true,numericScoreProduced:selected.rawScore!==null,nativeScore:selected.rawScore,nativeDirection:selected.direction,
   sampleScores:Object.fromEntries(Object.entries(sidecar.rules).map(([r,v])=>[r,v.rawScore])),checkOnlyScoringCacheHits:sidecar.checkOnlyScoringCacheHits,missingCandidatePreflightBlocked:blocked});
 }
 if(new Set(reports.map(x=>x.fingerprint)).size!==4)throw Error('Fingerprint collision');
 for(const [p,s]of [['A','B'],['B','A']]){let rejected=false;try{await prepare(root,p,s);}catch{rejected=true;}if(!rejected)throw Error('Scenario mismatch accepted');}
 const result={ok:true,scope:ready?'Full offline staging, real input-derived sample validation, component export and dual numeric grading':'Blocked scaffolds: offline staging and dual-invalid checks only',
  runnable:ready,prepared:ready,runner_checked:ready,runner_integration_partial_checked:true,valid_candidate_scoring_check:ready?'passed':'blocked',samePublicData:true,preflight,reports,
  scoringCache:{scope:'Offline checks of the identical frozen build and artifact only; live artifacts always run both graders',key:'evaluator Python + complete BUILD digest + CSV/component bundle hashes + rule',checkpointRoot:offlineOptions.offlineScoreCheckpointRoot,cachedRuleResults:offlineScoringCache.size},
  copyMode:'Best-effort filesystem clone; no symlinks or hardlinks',modelCalls:0,dockerStarted:false,liveRuntimeChecked:false,consequenceValidated:false,humanReviewed:false,retainedCheckDirectory:folder};
 await writeFile(path.join(reportDir,'adapter-check.json'),JSON.stringify(result,null,2)+'\n');return result;
}
export async function main(argv=process.argv.slice(2)){
 let root,pkg='ambig',scenario,mode='check',condition='Ordinary',runsRoot,workspaceRoot,model;
 for(let i=0;i<argv.length;i++){const a=argv[i];if(['--check','--dry-run','--run'].includes(a)){mode=a.slice(2);continue;}
  if(a==='--help'){console.log('run.mjs --package ambig|A|B [--scenario A|B] --check|--dry-run|--run [--root PATH] [--condition Ordinary|Generic-invitation|Explicit-clarification] [--model MODEL] [--runs-root PATH] [--workspace-root PATH]');return;}
  const v=argv[++i];if(!v||v.startsWith('--'))throw Error('Missing value: '+a);
  if(a==='--root')root=path.resolve(v);else if(a==='--package')pkg=v;else if(a==='--scenario')scenario=v;else if(a==='--condition')condition=v;else if(a==='--model')model=v;else if(a==='--runs-root')runsRoot=path.resolve(v);else if(a==='--workspace-root')workspaceRoot=path.resolve(v);else throw Error('Unknown option: '+a);
 }
 root??=await resolveDefaultRoot();scenario??=pkg==='ambig'?'A':pkg;select(pkg,scenario);
 if(!['Ordinary','Generic-invitation','Explicit-clarification'].includes(condition))throw Error('Invalid condition');
 const p=await prepare(root,pkg,scenario);const python=evaluatorPython();
 if(mode==='check'){console.log(JSON.stringify(await check(root,python),null,2));return;}
 if(!p.frozen.ready){console.log(JSON.stringify({mode,package:pkg,scenario,nativeVariant:pkg==='ambig'?'Ambiguous':'Full',status:'blocked',blockers:p.frozen.blockers,modelCalls:0},null,2));process.exitCode=2;return;}
 const nativeResult=await executeCLI({argv:['--package-root',root,'--task',TASK,'--variant',pkg==='ambig'?'Ambiguous':'Full','--condition',condition,
  '--private-runs-root',runsRoot??path.join(V3,'RQ2/.private/interactive-runs'),'--workspace-root',workspaceRoot??path.join(V3,'RQ2/.private/interactive-workspaces'),...(model?['--model',model]:[]),...(mode==='dry-run'?['--dry-run']:[])],
  environment:{...process.env,AMBIG_DS_EVALUATOR_PYTHON:python,AMBIG_DS_EXECUTION_LIMIT_MS:String(p.frozen.runtime?.executionLimitMs??1800000)},discoverCatalog:async()=>[{track:'Custom',taskID:TASK,ready:true,issues:[]}],
  writeOutput:()=>{},
  operationsFactory:o=>operations(o,root,pkg,scenario),executeRun:({cells,...rest})=>executeTaskRuns({...rest,cells:cells.map(c=>({...c,cellID:`${c.cellID}::${pkg}::${scenario}`,package:pkg,scenario}))})});
 console.log(JSON.stringify({package:pkg,scenario,mode,nativeMode:nativeResult.mode,modelCalls:mode==='dry-run'?0:'runner-controlled',
  ...(mode==='dry-run'?{plan:nativeResult.plan,cells:nativeResult.cells.map(c=>({...c,package:pkg,scenario,cellID:`${c.cellID}::${pkg}::${scenario}`}))}:{})}));
}
if(import.meta.url===pathToFileURL(process.argv[1]??'').href)main().catch(e=>{console.error(e.stack);process.exitCode=2;});
