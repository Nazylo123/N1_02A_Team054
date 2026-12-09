import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import {
  approveJob,
  cancelJob,
  createJob,
  filterJobs,
  jobsToCsv,
  reassignJob,
  requestChanges,
  submitJob,
  summarizeJobs,
  visibleJobs,
} from '../web/jobs.mjs';
import { analyzeCvatXml, inspectSubmissionBytes } from '../web/qc.mjs';
import { inspectBundleZip } from '../web/zip.mjs';

const users = [
  { id: 'lead-1', display_name: 'Đức', role: 'lead' },
  { id: 'qc-1', display_name: 'Giang', role: 'qc' },
  { id: 'm-1', display_name: 'Văn', role: 'member' },
  { id: 'm-2', display_name: 'Hoà', role: 'member' },
];
const [lead, qc, m1, m2] = users;

test('Job RBAC & full workflow: create -> reassign -> submit -> request_changes -> resubmit -> approve', () => {
  assert.throws(() => createJob(m1, { id: 'j1', title: 'X', assignee_id: m1.id, package_path: 'j1/source.zip' }, users));
  assert.throws(() => createJob(qc, { id: 'j1', title: 'X', assignee_id: m1.id, package_path: 'j1/source.zip' }, users));

  let job = createJob(lead, {
    id: 'j1',
    title: 'Clip05 AI',
    clip_name: 'clip05',
    mode: 'ai_assisted',
    assignee_id: m1.id,
    package_path: 'j1/source.zip',
  }, users);
  assert.equal(job.status, 'assigned');
  assert.equal(visibleJobs(m1, [job]).length, 1);
  assert.equal(visibleJobs(m2, [job]).length, 0);
  assert.equal(visibleJobs(qc, [job]).length, 1);

  // Reassign from m1 to m2
  assert.throws(() => reassignJob(qc, job, m2.id, users));
  job = reassignJob(lead, job, m2.id, users);
  assert.equal(job.assignee_id, m2.id);
  assert.equal(visibleJobs(m1, [job]).length, 0);
  assert.equal(visibleJobs(m2, [job]).length, 1);

  // Submit by wrong member fails
  assert.throws(() => submitJob(m1, job, { submission_path: 'j1/a.xml' }));
  job = submitJob(m2, job, { submission_path: 'j1/a.xml', work_minutes: 30 });
  assert.equal(job.status, 'submitted');
  assert.equal(job.work_minutes, 30);

  // Cannot reassign while submitted
  assert.throws(() => reassignJob(lead, job, m1.id, users));

  // QC request changes requires note
  assert.throws(() => requestChanges(qc, job, { review_note: '' }));
  assert.throws(() => requestChanges(m2, job, { review_note: 'Loi' }));
  job = requestChanges(qc, job, { review_note: 'Frame 45 bi nhay ID', qc_minutes: 8 });
  assert.equal(job.status, 'changes_requested');
  assert.equal(job.review_note, 'Frame 45 bi nhay ID');
  assert.equal(job.qc_minutes, 8);

  // Member resubmits
  job = submitJob(m2, job, { submission_path: 'j1/b.xml', work_minutes: 35 });
  assert.equal(job.status, 'submitted');

  // QC approves
  assert.throws(() => approveJob(m2, job, {}));
  job = approveJob(qc, job, { review_note: 'OK', qc_minutes: 10 });
  assert.equal(job.status, 'approved');
  assert.equal(job.reviewed_by, qc.id);

  // Cannot cancel approved job
  assert.throws(() => cancelJob(lead, job, {}));
});

test('Cancel job hides it from member and exports clean CSV', () => {
  const j1 = createJob(lead, { id: 'j1', title: 'Clip05', clip_name: 'clip05', assignee_id: m1.id, package_path: 'j1/source.zip' }, users);
  const j2 = cancelJob(lead, createJob(lead, { id: 'j2', title: 'Clip03', clip_name: 'clip03', assignee_id: m1.id, package_path: 'j2/source.zip' }, users), { review_note: 'Giao nham' });
  assert.equal(visibleJobs(m1, [j1, j2]).length, 1);
  assert.equal(visibleJobs(lead, [j1, j2]).length, 2);
  assert.deepEqual(summarizeJobs([j1, j2]), { total: 1, assigned: 1, submitted: 0, changes_requested: 0, approved: 0, cancelled: 1 });
  assert.equal(filterJobs([j1, j2], { status: 'cancelled' }).length, 1);

  const csv = jobsToCsv([j1, j2], users);
  assert.ok(csv.startsWith('\uFEFFjob_id,title,clip_name'));
  assert.ok(csv.includes('Clip05'));
  assert.ok(csv.includes('Giao nham'));
});

test('Auto-QC validates CVAT 1.1 XML errors and soft warnings', () => {
  const validXml = `<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <meta><task><size>10</size><original_size><width>1280</width><height>720</height></original_size></task></meta>
  <track id="0" label="car">
    <box frame="0" outside="0" occluded="0" keyframe="1" xtl="10" ytl="20" xbr="100" ybr="120"/>
    <box frame="1" outside="0" occluded="0" keyframe="1" xtl="12" ytl="20" xbr="102" ybr="120"/>
    <box frame="2" outside="0" occluded="0" keyframe="1" xtl="14" ytl="20" xbr="104" ybr="120"/>
    <box frame="3" outside="1" occluded="0" keyframe="1" xtl="14" ytl="20" xbr="104" ybr="120"/>
  </track>
</annotations>`;
  const rOk = analyzeCvatXml(validXml, { expectedFrames: 10, expectedLabels: ['car'] });
  assert.equal(rOk.ok, true);
  assert.equal(rOk.errors.length, 0);
  assert.equal(rOk.warnings.length, 0);
  assert.equal(rOk.stats.trackCount, 1);
  assert.equal(rOk.stats.visibleBoxCount, 3);
  assert.equal(rOk.stats.outsideMarkers, 1);

  // Empty tracks -> error
  const emptyXml = `<annotations><meta><task><size>10</size></task></meta></annotations>`;
  const rEmpty = analyzeCvatXml(emptyXml);
  assert.equal(rEmpty.ok, false);
  assert.ok(rEmpty.errors.some(e => e.includes('0 track')));

  // Unknown label + out of bounds frame + inverted coords -> errors
  const badXml = `<annotations><meta><task><size>5</size></task></meta>
    <track id="1" label="spaceship">
      <box frame="7" outside="0" xtl="100" ytl="20" xbr="50" ybr="10"/>
    </track></annotations>`;
  const rBad = analyzeCvatXml(badXml, { expectedFrames: 5, expectedLabels: ['car'] });
  assert.equal(rBad.ok, false);
  assert.ok(rBad.errors.length >= 3);

  // Long gap + short track -> soft warnings (still ok)
  const warnXml = `<annotations><meta><task><size>30</size></task></meta>
    <track id="0" label="car">
      <box frame="0" outside="0" xtl="10" ytl="10" xbr="50" ybr="50"/>
      <box frame="15" outside="0" xtl="20" ytl="10" xbr="60" ybr="50"/>
    </track></annotations>`;
  const rWarn = analyzeCvatXml(warnXml);
  assert.equal(rWarn.ok, true);
  assert.equal(rWarn.stats.shortTrackCount, 1);
  assert.equal(rWarn.stats.longGapCount, 1);
  assert.ok(rWarn.warnings.length >= 2);
});

test('ZIP reader parses real pilot bundle and CVAT prelabel ZIP if present', async () => {
  const bundlePath = path.resolve('runs/extension-pilot/kickoff-01-hoa.zip');
  if (fs.existsSync(bundlePath)) {
    const buf = fs.readFileSync(bundlePath);
    const info = await inspectBundleZip(buf);
    assert.equal(info.frameCount, 60);
    assert.equal(info.hasPrelabel, true);
    assert.deepEqual(info.labelNames, ['car']);
  }

  const prelabelZip = path.resolve('annotations/prelabel/clip05_prelabel_m640.zip');
  if (fs.existsSync(prelabelZip)) {
    const buf = fs.readFileSync(prelabelZip);
    const { report } = await inspectSubmissionBytes(buf, 'clip05_prelabel_m640.zip', {
      expectedFrames: 100,
      expectedLabels: ['car'],
    });
    assert.equal(report.ok, true);
    assert.equal(report.stats.trackCount, 22);
    assert.equal(report.stats.visibleBoxCount, 258);
  }
});
