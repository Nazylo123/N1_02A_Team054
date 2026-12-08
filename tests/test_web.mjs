import { test } from 'node:test';
import assert from 'node:assert/strict';
import { visibleJobs, createJob, setStatus } from '../web/jobs.mjs';
const users = [{id:'lead', role:'lead'}, {id:'m1',role:'member'}, {id:'m2',role:'member'}];
const data = {id:'a', title:'Clip 1', assignee_id:'m1', package_path:'a/source.zip'};
test('lead creates; only assigned member and lead see it', () => {
 const job = createJob(users[0], data, users);
 assert.equal(job.status, 'assigned');
 assert.deepEqual(visibleJobs(users[1], [job]), [job]);
 assert.deepEqual(visibleJobs(users[2], [job]), []);
 assert.deepEqual(visibleJobs(users[0], [job]), [job]);
 assert.throws(() => createJob(users[1], data, users));
});
test('only assignee submits and lead approves after submission', () => {
 const job = createJob(users[0], data, users);
 assert.throws(() => setStatus(users[2], job, 'submitted'));
 assert.throws(() => setStatus(users[0], job, 'approved'));
 const submitted = setStatus(users[1], job, 'submitted');
 assert.equal(setStatus(users[0], submitted, 'approved').status, 'approved');
});
