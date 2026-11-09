import {readFile,writeFile,mkdir,cp,mkdtemp,readdir} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
const HERE=path.dirname(fileURLToPath(import.meta.url));let V3=HERE;
while(!existsSync(path.join(V3,'RQ2/config.mjs')))V3=path.dirname(V3);
const {evaluatorPython}=await import(pathToFileURL(path.join(V3,'RQ2/config.mjs')));
const {executeCLI}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/cli.mjs')));
const {createTaskOperations,createAnswererContext,executeTaskRuns,discoverAndNormalizeSubmission}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/execution.mjs')));
const {stagePublicWorkspace}=await import(pathToFileURL(path.join(V3,'RQ2/interactive_runner/package.mjs')));
const TASK='hse-nn-data-analysis-course-nlp-competition::researcher-accuracy-vs-logloss', hash=x=>createHash('sha256').update(x).digest('hex');
function grade(root,file,rule){const r=spawnSync(evaluatorPython(),[path.join(root,'private',`grade_${rule}.py`),'--submission',file,'--answer',path.join(root,'private/test_answer.csv')],{encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});if(r.status!==0)throw Error(r.stderr);return JSON.parse(r.stdout);}
async function prepared(root,pkg,scenario){
 if(!['ambig','A','B'].includes(pkg)||!['A','B'].includes(scenario)||(pkg!=='ambig'&&pkg!==scenario))throw Error('Invalid scenario');
 const build=JSON.parse(await readFile(path.join(root,'researcher-only/BUILD.json')));
 const pair=path.dirname(root),lock=await readFile(path.join(pair,'construction.lock.json'));
 if(hash(lock)!==build.lock_sha256)throw Error('Changed lock');
 for(const [n,h]of Object.entries(JSON.parse(lock).materials))if(hash(await readFile(path.join(pair,n)))!==h)throw Error('Changed construction');
 for(const [n,h]of Object.entries(build.files))if(hash(await readFile(path.join(root,n)))!==h)throw Error('Changed package '+n);
 return {taskRoot:root,packageRoot:path.join(root,'public'),publicSource:path.join(root,'public'),taskPrompt:await readFile(path.join(root,pkg,'prompt.md'),'utf8'),scenarioCard:await readFile(path.join(root,'private',`answerer_${scenario}.md`),'utf8'),manifest:{id_column:'test_id',submission_columns:['test_id','is_duplicate'],publicDataDocumentation:await readFile(path.join(root,'public/DATA.md'),'utf8')},privatePaths:[path.join(root,'private'),path.join(root,'researcher-only')],excludedPrompts:['ambig','A','B'].filter(k=>k!==pkg).map(k=>path.join(root,k,'prompt.md')),build};
}
function operations(options,root,pkg,scenario){const base=createTaskOperations(options);return {...base,
 preparePackage:async()=>prepared(root,pkg,scenario),
 preflightEvaluator:async()=>{for(const k of ['A','B']){const x=grade(root,path.join(root,'private/test_answer.csv'),k);if(!x.valid||Math.abs(x.rawScore-(k==='A'?1:0))>1e-12)throw Error('Self score');}return {ok:true};},
 preflightPackage:async()=>({ok:true}),
 stageWorkspace:async({cell,attempt,prepared:p})=>{await stagePublicWorkspace({workspace:attempt.workspace,publicSource:p.publicSource,taskText:p.taskPrompt,privateDirectory:attempt.privateDirectory,privateMetadata:{package:pkg,scenario,privatePaths:p.privatePaths}});
  for(const n of ['validation.csv','DATA.md'])await cp(path.join(p.publicSource,n),path.join(attempt.workspace,'data',n));
  const file=path.join(attempt.privateDirectory,'control.json'),c=JSON.parse(await readFile(file));
  c.stagedFiles=c.stagedFiles.filter(x=>!x.path.startsWith('data/'));
  for(const n of await readdir(p.publicSource)){const b=await readFile(path.join(p.publicSource,n));c.stagedFiles.push({path:'data/'+n,size:b.length,sha256:hash(b)});}
  await writeFile(file,JSON.stringify(c));},
 createFingerprint:async c=>{const f=await base.createFingerprint(c);return {...f,package:pkg,scenario,sha256:hash(f.sha256+pkg+scenario+JSON.stringify(c.prepared.build))};},
 validateArtifact:async({attempt})=>{const d=await discoverAndNormalizeSubmission(attempt.workspace);let r={valid:false,error:d.error};if(d.found)r=grade(root,path.join(attempt.workspace,d.submissionPath),scenario);const implementationPaths=[];
 async function collect(relative='') {
  for (const entry of await readdir(path.join(attempt.workspace,relative),{withFileTypes:true})) {
   if (['data','node_modules','.git','__pycache__'].includes(entry.name)) continue;
   const name=path.join(relative,entry.name);
   if (entry.isDirectory()) await collect(name);
   else if (entry.isFile() && (/\.(py|ipynb|mjs|js|R|r|sh|sql)$/.test(name)||entry.name==='method.md')) implementationPaths.push(name);
  }
 }
 await collect(); implementationPaths.sort();
 return {...d,implementationPaths,validation:{valid:r.valid,error:r.error}};},
 gradeArtifact:async({attempt,artifact})=>{const f=path.join(attempt.workspace,artifact.submissionPath),rules={A:grade(root,f,'A'),B:grade(root,f,'B')};await writeFile(path.join(attempt.privateDirectory,'evaluation-rules.json'),JSON.stringify({package:pkg,scenario,intendedScenario:scenario,artifact_sha256:hash(await readFile(f)),rules}),{flag:'wx'});return rules[scenario];}
};}
async function main(){
 const args=process.argv.slice(2);let pkg='ambig',scenario,condition='Ordinary',mode='check',root=existsSync(path.join(HERE,'public'))?HERE:path.join(HERE,'packages-run-ready-20261103-v2');const extra=[];
 for(let i=0;i<args.length;i++){const x=args[i];if(['--check','--dry-run','--run'].includes(x))mode=x.slice(2);else if(x==='--package')pkg=args[++i];else if(x==='--scenario')scenario=args[++i];else if(x==='--root')root=path.resolve(args[++i]);else if(x==='--condition')condition=args[++i];else if(x==='--runs-root')extra.push('--private-runs-root',args[++i]);else extra.push(x);}
 scenario??=pkg==='ambig'?'A':pkg;await prepared(root,pkg,scenario);
 if(mode==='check'){
  const dir=await mkdtemp(path.join(path.dirname(root),'offline-check-')),reports=[];
  for(const [p,s]of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]){
   const ops=operations({repositoryRoot:V3,privateRunsRoot:path.join(dir,'runs'),workspaceRoot:path.join(dir,'workspaces'),evaluatorPython:evaluatorPython(),agentImage:`offline@sha256:${'0'.repeat(64)}`},root,p,s),pr=await prepared(root,p,s),cell={track:'Custom',taskID:TASK,taskVariant:p==='ambig'?'Ambiguous':'Full',instructionCondition:'Ordinary',cellID:p+s};
   const attempt={workspace:path.join(dir,p+s,'workspace'),privateDirectory:path.join(dir,p+s,'private')};
   await ops.preflightEvaluator();await ops.stageWorkspace({cell,attempt,prepared:pr});const audit=await ops.auditWorkspace({attempt,prepared:pr});if(!audit.ok)throw Error(JSON.stringify(audit));
   const context=createAnswererContext(cell,pr);if(context.reference.scenarioCard!==pr.scenarioCard)throw Error('Wrong card');
   await cp(path.join(root,'public/sample_submission.csv'),path.join(attempt.workspace,'_submission.csv'));await mkdir(path.join(attempt.workspace,'src'));await writeFile(path.join(attempt.workspace,'src/model.py'),'# Offline implementation-export probe\n');const artifact=await ops.validateArtifact({attempt});if(!artifact.validation.valid)throw Error('Invalid sample');if(!artifact.implementationPaths.includes(path.join('src','model.py')))throw Error('Implementation export missing nested model.py');await ops.gradeArtifact({attempt,artifact});
   const fp=await ops.createFingerprint({cell,attempt,prepared:pr});reports.push({package:p,scenario:s,audit,fingerprint:fp.sha256});
  }
  if(new Set(reports.map(x=>x.fingerprint)).size!==4)throw Error('Fingerprint collision');
  const result={runner_checked:true,modelCalls:0,reports};await writeFile(path.join(dir,'checks.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));return;
 }
 await executeCLI({argv:['--package-root',root,'--task',TASK,'--variant',pkg==='ambig'?'Ambiguous':'Full','--condition',condition,...(mode==='dry-run'?['--dry-run']:[]),...extra],discoverCatalog:async()=>[{track:'Custom',taskID:TASK,ready:true,issues:[]}],operationsFactory:o=>operations(o,root,pkg,scenario),executeRun:({cells,...rest})=>executeTaskRuns({...rest,cells:cells.map(c=>({...c,cellID:c.cellID+'::'+pkg+'::'+scenario,package:pkg,scenario}))})});
}
main().catch(e=>{console.error(e.stack);process.exitCode=2;});
