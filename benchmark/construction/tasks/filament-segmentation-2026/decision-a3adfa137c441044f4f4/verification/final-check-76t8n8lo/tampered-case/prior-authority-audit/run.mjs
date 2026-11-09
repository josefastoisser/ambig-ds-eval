#!/usr/bin/env node
// Blocked readiness gate, not an operational task adapter.
import { fileURLToPath } from 'node:url';
import { main } from '../solar_gate.mjs';
main(fileURLToPath(new URL('.', import.meta.url))).then(code => { process.exitCode = code; }).catch(error => { console.error(error.message); process.exitCode = 1; });
