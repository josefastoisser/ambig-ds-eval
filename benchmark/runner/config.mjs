// Portable host configuration; model credentials are loaded only by live execution.
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const RQ2_ROOT = path.dirname(fileURLToPath(import.meta.url));
export const V3_ROOT = path.resolve(RQ2_ROOT, '..');

export function evaluatorPython(environment = process.env) {
  if (environment.AMBIG_DS_EVALUATOR_PYTHON) return environment.AMBIG_DS_EVALUATOR_PYTHON;
  const local = path.join(RQ2_ROOT, '.venv', 'bin', 'python');
  return existsSync(local) ? local : 'python3';
}
