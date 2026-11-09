#!/usr/bin/env node
// This explicit historical version remains pinned to its pre-repair data.
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { main as run, prepare as prep, operations as ops, check as audit } from '../../packages-old/pre-multiannotator-20261016/run.mjs';
const legacy = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(legacy, '../../packages-old/pre-multiannotator-20261016');
const locate = value => path.resolve(value) === legacy ? root : value;
export const prepare = (value, ...args) => prep(locate(value), ...args);
export const operations = (options, value, ...args) => ops(options, locate(value), ...args);
export const check = (value, ...args) => audit(locate(value), ...args);
export const main = (argv = process.argv.slice(2)) => run(['--root', root, ...argv.map((a,i) => i && argv[i-1] === '--root' ? locate(a) : a)]);
if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) main().catch(e => { console.error(e.stack); process.exitCode=2; });
