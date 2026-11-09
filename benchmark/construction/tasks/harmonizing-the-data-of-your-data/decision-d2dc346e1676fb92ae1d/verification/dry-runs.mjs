// Credential-free CLI plans only: does not load model configuration or launch Docker.
import { spawnSync } from 'node:child_process';
import { writeFile,mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const here=path.dirname(fileURLToPath(import.meta.url));
const pair=path.dirname(here),reports=[];
for (const [pkg,scenario] of [['ambig','A'],['ambig','B'],['A','A'],['B','B']]) {
  const args=[path.join(pair,'packages-final/run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run',
    '--runs-root',path.join(here,'dry-private-runs'),'--workspace-root',path.join(here,'dry-private-workspaces')];
  const r=spawnSync(process.execPath,args,{encoding:'utf8',timeout:30000,maxBuffer:1024*1024});
  if(r.error||r.status!==0)throw new Error(r.error?.message??r.stderr);
  await writeFile(path.join(here,`dry-${pkg}-${scenario}.log`),r.stdout);
  const cut=r.stdout.lastIndexOf('\n{"package"');
  if(cut<0)throw new Error('Missing CLI summary');
  const plan=JSON.parse(r.stdout.slice(0,cut)),summary=JSON.parse(r.stdout.slice(cut));
  if(plan.mode!=='dry-run'||summary.modelCalls!==0||summary.package!==pkg||summary.scenario!==scenario)throw new Error('Wrong plan');
  if(plan.plan.settings.executionLimitMs!==1800000||plan.plan.settings.cpus!=='2'||plan.plan.settings.memory!=='4g')throw new Error('Budget mismatch');
  if(plan.cells.length!==1||plan.cells[0].taskVariant!==(pkg==='ambig'?'Ambiguous':'Full'))throw new Error('Wrong native mapping');
  reports.push({package:pkg,scenario,settings:plan.plan.settings,cells:plan.cells,modelCalls:0});
}
await writeFile(path.join(here,'dry-runs.json'),JSON.stringify({ok:true,allFourCombinations:true,agentLaunched:false,reports},null,2)+'\n');
console.log(JSON.stringify({ok:true,checks:reports.length,modelCalls:0}));
