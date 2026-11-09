import {operations} from '../../adapter.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
const build=path.resolve(here,'../../packages-ready-20261022-v2');
const result=[];
for(const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]){
 const attempt={workspace:path.join(here,pkg+scenario,'workspace'),privateDirectory:path.join(here,pkg+scenario,'private')};
 await mkdir(attempt.workspace,{recursive:true});await mkdir(attempt.privateDirectory,{recursive:true});
 const v3=path.resolve(here,'../../../../../..');
 const ops=operations({repositoryRoot:v3,evaluatorPython:path.resolve(v3,'../.venv/bin/python'),privateRunsRoot:path.join(here,'private-runs'),workspaceRoot:path.join(here,'workspaces')},build,pkg,scenario);
 const artifact=await ops.validateArtifact({attempt,prepared:{}});
 if(artifact.validation.valid||artifact.submissionPath!=='_submission.csv')throw Error('Wrong missing-artifact validation');
 const grade=await ops.gradeArtifact({attempt,prepared:{},artifact});
 if(grade.status!=='failed'||grade.rawScore!==null||grade.normalizedPenalty!==null)throw Error('Missing artifact scored');
 result.push({package:pkg,scenario,artifact,grade});
}
await writeFile(path.join(here,'receipt.json'),JSON.stringify({ok:true,scope:'Actual native discovery, validation and dual-grade missing-output paths; no staging, source mutation, model/API calls or training',results:result},null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({ok:true,missing_output_native_contexts:result.length}));
