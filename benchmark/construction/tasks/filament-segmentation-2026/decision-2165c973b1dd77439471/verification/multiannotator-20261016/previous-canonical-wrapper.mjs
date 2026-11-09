#!/usr/bin/env node
// Relocation wrapper: reviewed adapter and construction lock remain unchanged.
import { realpathSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { main as adapterMain, prepare as adapterPrepare, operations as adapterOperations, check as adapterCheck } from '../adapter.mjs';

const packageRoot = path.dirname(fileURLToPath(import.meta.url));
const legacyRoot = path.resolve(packageRoot, '../pilot-refinement/packages-final');
const relocated = root => path.resolve(root) === legacyRoot ? packageRoot : root;
export const prepare = (root, ...args) => adapterPrepare(relocated(root), ...args);
export const operations = (options, root, ...args) => adapterOperations(options, relocated(root), ...args);
export const check = (root, ...args) => adapterCheck(relocated(root), ...args);
export function main(argv = process.argv.slice(2)) {
  const args = argv.map((arg, index) => index && argv[index - 1] === '--root' ? relocated(arg) : arg);
  return adapterMain(['--root', packageRoot, ...args]);
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.stack); process.exitCode = 2; });
}
