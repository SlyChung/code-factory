// v18.3 (K4): Efficiency shows the vault's work beside tokens per task done: per day, its own calls by kind, its
// context (median and largest), weighted tokens by the vault and each worker type, and workers sent (the scribes that
// ended without a check line named). A day with no worker reads zero.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const E = require('../static/efficiency-logic.js');

const doc = { vault_work: { workers: ['reader', 'second-reader', 'scribe', 'mail-clerk'], days: [
  { day: '2026-10-12', calls: { reads: 7, writes: 3, shell: 3, sends: 4, other: 1 },
    context: { median: 80000, largest: 120000 },
    weighted: { vault: 1000, reader: 20, 'second-reader': 0, scribe: 300, 'mail-clerk': 50 },
    workers: { reader: { sent: 1, no_check: null }, 'second-reader': { sent: 0, no_check: null },
               scribe: { sent: 2, no_check: 1 }, 'mail-clerk': { sent: 1, no_check: null } } },
  { day: '2026-10-13', calls: { reads: 2, writes: 0, shell: 0, sends: 0, other: 0 },
    context: { median: null, largest: null },
    weighted: { vault: 400, reader: 0, 'second-reader': 0, scribe: 0, 'mail-clerk': 0 },
    workers: { reader: { sent: 0, no_check: null }, 'second-reader': { sent: 0, no_check: null },
               scribe: { sent: 0, no_check: 0 }, 'mail-clerk': { sent: 0, no_check: null } } }] } };

test('the head names each worker type', () => {
  assert.deepEqual(E.vaultWork(doc).head,
    ['Day', 'Its own calls', 'Its context', 'The vault', 'reader', 'second-reader', 'scribe', 'mail-clerk', 'Workers sent']);
});

test('a day with workers', () => {
  assert.deepEqual(E.vaultWork(doc).rows[0], ['10-12', '7 reads · 3 writes · 3 shell · 4 sends · 1 other',
    '80k median · 120k largest', '1k', '20', '0', '300', '50',
    'reader 1 · second-reader 0 · scribe 2 (1 without a check line) · mail-clerk 1']);
});

test('a day with none reads zero, and a day with no context sample says so', () => {
  const r = E.vaultWork(doc).rows[1];
  assert.deepEqual(r.slice(3, 8), ['400', '0', '0', '0', '0']);
  assert.equal(r[2], '—');
  assert.equal(r[8], 'reader 0 · second-reader 0 · scribe 0 · mail-clerk 0');
});

test('no vault work, no rows', () => {
  assert.deepEqual(E.vaultWork({}).rows, []);
});
