// Shared CSV validation; structured tasks provide their own validation hook.
import path from 'node:path';

// Read only the small public submission template; all large inputs are copied byte-for-byte.
function parseCsvLine(line) {
  const cells = []; let value = '', quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') { if (quoted && line[i + 1] === '"') { value += '"'; i++; } else quoted = !quoted; }
    else if (ch === ',' && !quoted) { cells.push(value); value = ''; }
    else value += ch;
  }
  if (quoted) throw new Error('unterminated CSV quote');
  cells.push(value);
  return cells;
}

async function* fileLines(file) {
  const { createReadStream } = await import('node:fs');
  let buffer = '';
  for await (const chunk of createReadStream(file, { encoding: 'utf8' })) {
    buffer += chunk;
    let start = 0;
    for (let i = 0; i < buffer.length; i++) {
      if (buffer[i] !== '\r' && buffer[i] !== '\n') continue;
      if (buffer[i] === '\r' && i === buffer.length - 1) break;
      yield buffer.slice(start, i);
      if (buffer[i] === '\r' && buffer[i + 1] === '\n') i++;
      start = i + 1;
    }
    buffer = buffer.slice(start);
  }
  if (buffer) yield buffer.endsWith('\r') ? buffer.slice(0, -1) : buffer;
}

async function* records(file) {
  let pending = '';
  for await (const line of fileLines(file)) {
    pending += `${pending ? '\n' : ''}${line}`;
    // Quotes in CSV are escaped by doubling; only a balanced record is complete.
    if ((pending.match(/"/g)?.length ?? 0) % 2 !== 0) continue;
    if (pending) yield parseCsvLine(pending);
    pending = '';
  }
  if (pending) throw new Error(`unterminated CSV quote in ${file}`);
}

export async function validateTabularPackage(prepared) {
  const sample = records(prepared.sample);
  const test = prepared.idSource === 'sample' ? null : records(path.join(prepared.publicSource, 'test.csv'));
  let count = 0;
  const ids = new Set();
  try {
    const header = (await sample.next()).value;
    if (JSON.stringify(header) !== JSON.stringify(prepared.manifest.submission_columns)) throw new Error('sample schema mismatch');
    if (test) {
      const testHeader = (await test.next()).value;
      const index = testHeader.indexOf(header[0]);
      if (index < 0) throw new Error('test ID column is missing');
      for await (const row of test) {
        if (row.length !== testHeader.length || !row[index] || ids.has(row[index])) throw new Error('test IDs must be non-empty and unique');
        ids.add(row[index]); count++;
      }
    } else {
      for await (const row of sample) {
        if (row.length !== header.length || !row[0] || ids.has(row[0])) throw new Error('sample IDs must be non-empty and unique');
        ids.add(row[0]); count++;
      }
    }
  } finally { await sample.return(); if (test) await test.return(); }
  if (!count) throw new Error('sample IDs must be non-empty and unique');
  return { ok: true, testRows: count };
}

export async function validateTabularSubmission({ prepared, submission }) {
  const expected = prepared.idSource === 'sample' ? records(prepared.sample) : records(path.join(prepared.publicSource, 'test.csv'));
  const actual = records(submission);
  try {
    const testHeader = (await expected.next()).value;
    const header = prepared.manifest.submission_columns;
    if (JSON.stringify((await actual.next()).value) !== JSON.stringify(header)) throw new Error('submission header disagrees with sample');
    const idIndex = prepared.idSource === 'sample' ? 0 : testHeader.indexOf(header[0]);
    let count = 0;
    for await (const row of expected) {
      const candidate = (await actual.next()).value;
      if (!candidate || candidate.length !== header.length || candidate[0] !== row[idIndex]) throw new Error('submission IDs disagree with sample');
      if (candidate.slice(1).some(value => value.trim() === '' || !Number.isFinite(Number(value)))) throw new Error('predictions must be finite numbers');
      count++;
    }
    if ((await actual.next()).done !== true) throw new Error('submission has extra IDs');
    if (!count) throw new Error('empty submission');
    return { valid: true, error: null };
  } finally { await expected.return(); await actual.return(); }
}

