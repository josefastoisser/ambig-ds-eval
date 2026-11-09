#!/usr/bin/env node
// Compatibility entry for the package's historical location.
import { realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { main } from '../../packages-final/run.mjs';
export { main, prepare, operations, check } from '../../packages-final/run.mjs';
if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.stack); process.exitCode = 2; });
}
