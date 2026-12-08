import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { receive } from '../extension/receive.mjs';

const xml = await readFile(new URL('../runs/kickoff-car-v1/kickoff-car-prelabel.xml', import.meta.url), 'utf8')
  .catch(() => '<?xml version="1.0"?><annotations><track id="1"/></annotations>');
const job = { version: 1, assignmentId: 'kickoff-01', memberId: 'hoa', mediaName: 'kickoff-images.zip', xml };

test('assigned member receives the original XML under the assignment ID', () => {
  assert.deepEqual(receive(JSON.stringify(job), 'hoa'), { assignmentId: 'kickoff-01', mediaName: 'kickoff-images.zip', filename: 'kickoff-01-prelabel.xml', xml });
});

test('another member cannot receive this package in the popup', () => {
  assert.throws(() => receive(JSON.stringify(job), 'van'), /Không đúng/);
});

test('invalid assignment paths and non-annotation content are rejected', () => {
  assert.throws(() => receive(JSON.stringify({ ...job, assignmentId: '../job' }), 'hoa'));
  assert.throws(() => receive(JSON.stringify({ ...job, xml: '<html></html>' }), 'hoa'));
});
