export const ROLES = ['lead', 'qc', 'member'];

export const ROLE_LABELS = {
  lead: 'Lead',
  qc: 'QC',
  member: 'Member',
};

export const STATUS_LABELS = {
  assigned: 'Đã giao',
  submitted: 'Chờ QC duyệt',
  changes_requested: 'Cần sửa lại',
  approved: 'Đã duyệt',
  cancelled: 'Đã hủy',
};

export const MODE_LABELS = {
  ai_assisted: 'AI-assisted',
  manual: 'Manual',
};

export function isReviewer(user) {
  return Boolean(user && (user.role === 'lead' || user.role === 'qc'));
}

export function visibleJobs(user, jobs) {
  if (!user) return [];
  if (isReviewer(user)) return [...jobs];
  return jobs.filter(job => job.assignee_id === user.id && job.status !== 'cancelled');
}

export function createJob(user, data, users) {
  const title = data?.title?.trim();
  const mode = data?.mode || 'ai_assisted';
  if (user?.role !== 'lead') throw new Error('Chỉ Lead được giao việc.');
  if (!title || title.length > 120) throw new Error('Tên việc phải từ 1 đến 120 ký tự.');
  if (!['ai_assisted', 'manual'].includes(mode)) throw new Error('Nhánh thực hiện không hợp lệ.');
  if (!users.some(u => u.role === 'member' && u.id === data.assignee_id)) {
    throw new Error('Người nhận việc phải là Member hợp lệ.');
  }
  const now = new Date().toISOString();
  return {
    id: data.id,
    title,
    clip_name: (data.clip_name || '').trim().slice(0, 80),
    mode,
    instructions: (data.instructions || '').trim().slice(0, 1000),
    assignee_id: data.assignee_id,
    package_path: data.package_path,
    status: 'assigned',
    submission_path: null,
    submission_report: null,
    work_minutes: null,
    qc_minutes: null,
    review_note: '',
    reviewed_by: null,
    submitted_at: null,
    reviewed_at: null,
    created_at: now,
    updated_at: now,
  };
}

export function reassignJob(user, job, newAssigneeId, users) {
  if (user?.role !== 'lead') throw new Error('Chỉ Lead được đổi người nhận việc.');
  if (!['assigned', 'changes_requested'].includes(job.status)) {
    throw new Error('Chỉ đổi người nhận khi việc ở trạng thái Đã giao hoặc Cần sửa lại.');
  }
  if (!users.some(u => u.role === 'member' && u.id === newAssigneeId)) {
    throw new Error('Người nhận mới phải là Member hợp lệ.');
  }
  return { ...job, assignee_id: newAssigneeId, updated_at: new Date().toISOString() };
}

export function submitJob(user, job, { submission_path, work_minutes = null, submission_report = null } = {}) {
  if (user?.role !== 'member' || user.id !== job.assignee_id) {
    throw new Error('Chỉ Member được giao mới có quyền nộp bài.');
  }
  if (!['assigned', 'changes_requested'].includes(job.status)) {
    throw new Error('Việc này hiện không thể nộp.');
  }
  const now = new Date().toISOString();
  return {
    ...job,
    status: 'submitted',
    submission_path: submission_path ?? job.submission_path,
    work_minutes: work_minutes ?? job.work_minutes,
    submission_report: submission_report ?? job.submission_report,
    submitted_at: now,
    updated_at: now,
  };
}

export function approveJob(user, job, { review_note = '', qc_minutes = null } = {}) {
  if (!isReviewer(user)) throw new Error('Chỉ Lead hoặc QC được duyệt việc.');
  if (job.status !== 'submitted') throw new Error('Chỉ duyệt được việc đang chờ QC duyệt.');
  const now = new Date().toISOString();
  return {
    ...job,
    status: 'approved',
    review_note: String(review_note || '').trim().slice(0, 1000),
    qc_minutes: qc_minutes ?? job.qc_minutes,
    reviewed_by: user.id,
    reviewed_at: now,
    updated_at: now,
  };
}

export function requestChanges(user, job, { review_note = '', qc_minutes = null } = {}) {
  if (!isReviewer(user)) throw new Error('Chỉ Lead hoặc QC được yêu cầu sửa lại.');
  if (job.status !== 'submitted') throw new Error('Chỉ yêu cầu sửa lại được việc đang chờ QC duyệt.');
  const note = String(review_note || '').trim();
  if (note.length < 2) throw new Error('Cần nhập ghi chú lỗi khi yêu cầu sửa lại.');
  const now = new Date().toISOString();
  return {
    ...job,
    status: 'changes_requested',
    review_note: note.slice(0, 1000),
    qc_minutes: qc_minutes ?? job.qc_minutes,
    reviewed_by: user.id,
    reviewed_at: now,
    updated_at: now,
  };
}

export function cancelJob(user, job, { review_note = '' } = {}) {
  if (user?.role !== 'lead') throw new Error('Chỉ Lead được hủy việc.');
  if (job.status === 'approved') throw new Error('Không thể hủy việc đã duyệt.');
  const note = String(review_note || '').trim();
  return {
    ...job,
    status: 'cancelled',
    review_note: note ? note.slice(0, 1000) : job.review_note,
    updated_at: new Date().toISOString(),
  };
}

export function filterJobs(jobs, { status = 'all', assigneeId = 'all', mode = 'all', query = '' } = {}) {
  const needle = String(query || '').trim().toLowerCase();
  return jobs.filter(job => {
    if (status !== 'all' && job.status !== status) return false;
    if (assigneeId !== 'all' && job.assignee_id !== assigneeId) return false;
    if (mode !== 'all' && job.mode !== mode) return false;
    if (needle) {
      const hay = `${job.title} ${job.clip_name || ''} ${job.instructions || ''} ${job.review_note || ''}`.toLowerCase();
      if (!hay.includes(needle)) return false;
    }
    return true;
  });
}

export function summarizeJobs(jobs) {
  const counts = { total: 0, assigned: 0, submitted: 0, changes_requested: 0, approved: 0, cancelled: 0 };
  for (const job of jobs) {
    if (job.status !== 'cancelled') counts.total++;
    if (job.status in counts) counts[job.status]++;
  }
  return counts;
}

function csvCell(value) {
  const s = value === null || value === undefined ? '' : String(value);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function jobsToCsv(jobs, people = []) {
  const byId = new Map(people.map(p => [p.id, p.display_name]));
  const header = [
    'job_id', 'title', 'clip_name', 'mode', 'assignee', 'status',
    'tracks', 'visible_boxes', 'auto_qc_warnings', 'work_minutes', 'qc_minutes',
    'reviewer', 'review_note', 'created_at', 'submitted_at', 'reviewed_at',
  ];
  const rows = [header.join(',')];
  for (const j of jobs) {
    const stats = j.submission_report?.stats || {};
    const warnCount = Array.isArray(j.submission_report?.warnings) ? j.submission_report.warnings.length : '';
    rows.push([
      j.id,
      j.title,
      j.clip_name || '',
      j.mode || 'ai_assisted',
      byId.get(j.assignee_id) || j.assignee_id,
      j.status,
      stats.trackCount ?? '',
      stats.visibleBoxCount ?? '',
      warnCount,
      j.work_minutes ?? '',
      j.qc_minutes ?? '',
      j.reviewed_by ? (byId.get(j.reviewed_by) || j.reviewed_by) : '',
      j.review_note || '',
      j.created_at || '',
      j.submitted_at || '',
      j.reviewed_at || '',
    ].map(csvCell).join(','));
  }
  return '\uFEFF' + rows.join('\r\n');
}
