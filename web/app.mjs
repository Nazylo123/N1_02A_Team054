import { config } from './config.mjs';
import {
  MODE_LABELS,
  ROLE_LABELS,
  STATUS_LABELS,
  approveJob,
  cancelJob,
  createJob,
  filterJobs,
  isReviewer,
  jobsToCsv,
  reassignJob,
  requestChanges,
  submitJob,
  summarizeJobs,
  visibleJobs,
} from './jobs.mjs';
import { inspectSubmissionBytes } from './qc.mjs';
import { inspectBundleZip } from './zip.mjs';

const $ = (id) => document.getElementById(id);
const demo = !config.supabaseUrl || !config.supabasePublishableKey;
const AUTH_KEY = 'team054-auth-session';
const DEMO_JOBS_KEY = 'team054-demo-jobs-v2';

const demoUsers = [
  { id: 'lead-1', display_name: 'Đức (Lead)', role: 'lead' },
  { id: 'qc-1', display_name: 'Giang (QC)', role: 'qc' },
  { id: 'member-1', display_name: 'Văn (Member)', role: 'member' },
  { id: 'member-2', display_name: 'Hoà (Member)', role: 'member' },
];

function loadInitialDemoJobs() {
  const saved = sessionStorage.getItem(DEMO_JOBS_KEY);
  if (saved) return JSON.parse(saved);
  const now = new Date().toISOString();
  return [
    {
      id: '11111111-1111-4111-8111-111111111111',
      title: 'Clip05 · AI-assisted (100 frame)',
      clip_name: 'clip05',
      mode: 'ai_assisted',
      instructions: 'Dùng Extension Team054 trên CVAT local để nạp ZIP. Kiểm tra kỹ outside="1" khi xe khuất.',
      assignee_id: 'member-1',
      package_path: '11111111-1111-4111-8111-111111111111/source.zip',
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
    },
    {
      id: '22222222-2222-4222-8222-222222222222',
      title: 'Clip03 · Manual (100 frame)',
      clip_name: 'clip03',
      mode: 'manual',
      instructions: 'Nhánh Manual: gán từ đầu không xem prelabel. Ghi lại số phút thao tác khi nộp.',
      assignee_id: 'member-2',
      package_path: '22222222-2222-4222-8222-222222222222/source.zip',
      status: 'submitted',
      submission_path: '22222222-2222-4222-8222-222222222222/demo-sub.xml',
      submission_report: {
        ok: true,
        errors: [],
        warnings: ['Có 1 track rất ngắn (≤ 2 keyframe hiển thị) — QC nên rà lại xem có box rác không.'],
        stats: { totalFrames: 100, trackCount: 24, visibleBoxCount: 540, outsideMarkers: 28, framesWithBoxes: 98, labelsFound: ['car'], shortTrackCount: 1, longGapCount: 0 },
      },
      work_minutes: 42,
      qc_minutes: null,
      review_note: '',
      reviewed_by: null,
      submitted_at: now,
      reviewed_at: null,
      created_at: now,
      updated_at: now,
    },
  ];
}

let demoJobs = demo ? loadInitialDemoJobs() : [];
let session = null;
let user = null;
let people = [];
let cachedJobs = [];
let busy = false;
let pendingBundleMeta = null;

function saveDemo() {
  sessionStorage.setItem(DEMO_JOBS_KEY, JSON.stringify(demoJobs));
}

function saveAuth(next) {
  session = next;
  if (next) localStorage.setItem(AUTH_KEY, JSON.stringify(next));
  else localStorage.removeItem(AUTH_KEY);
}

function readAuth() {
  try {
    return JSON.parse(localStorage.getItem(AUTH_KEY) || 'null');
  } catch {
    return null;
  }
}

function message(text, kind = '') {
  const el = $('notice');
  el.textContent = text;
  el.className = kind ? `notice ${kind}` : 'notice';
}

function setProgress(active, label = '', pct = 0) {
  const wrap = $('progress-wrap');
  wrap.hidden = !active;
  if (!active) return;
  $('progress-label').textContent = label;
  const clamped = Math.max(0, Math.min(100, Math.round(pct)));
  $('progress-pct').textContent = `${clamped}%`;
  $('progress-bar').style.width = `${clamped}%`;
}

function slugName(text, fallback) {
  const slug = String(text || '')
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-zA-Z0-9._-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 50);
  return slug || fallback;
}

function formatDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function supabaseBase() {
  return config.supabaseUrl.replace(/\/$/, '');
}

async function refreshSessionIfNeeded(force = false) {
  if (!session?.refresh_token) return false;
  const now = Math.floor(Date.now() / 1000);
  if (!force && session.expires_at && session.expires_at - now > 60) return true;
  const res = await fetch(`${supabaseBase()}/auth/v1/token?grant_type=refresh_token`, {
    method: 'POST',
    headers: { apikey: config.supabasePublishableKey, 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: session.refresh_token }),
  });
  if (!res.ok) {
    saveAuth(null);
    return false;
  }
  const data = await res.json();
  saveAuth({
    access_token: data.access_token,
    refresh_token: data.refresh_token || session.refresh_token,
    expires_at: Math.floor(Date.now() / 1000) + Number(data.expires_in || 3600),
    user_id: data.user?.id || session.user_id,
  });
  return true;
}

async function api(path, { method = 'GET', body, extra = {}, auth = true, retry = true } = {}) {
  if (auth && session) {
    const ok = await refreshSessionIfNeeded(false);
    if (!ok) throw new Error('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.');
  }
  const headers = { apikey: config.supabasePublishableKey, ...extra };
  if (auth && session?.access_token) headers.Authorization = `Bearer ${session.access_token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${supabaseBase()}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 401 && auth && retry && session?.refresh_token) {
    const refreshed = await refreshSessionIfNeeded(true);
    if (refreshed) return api(path, { method, body, extra, auth, retry: false });
  }
  if (!res.ok) {
    let detail = '';
    try {
      const errJson = await res.json();
      detail = errJson.message || errJson.error_description || errJson.msg || '';
    } catch { /* ignore */ }
    throw new Error(detail ? `${detail} (HTTP ${res.status})` : `Dịch vụ từ chối yêu cầu (HTTP ${res.status}).`);
  }
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

const storagePath = (bucket, path, authenticated = false) =>
  `/storage/v1/object/${authenticated ? 'authenticated/' : ''}${bucket}/${path.split('/').map(encodeURIComponent).join('/')}`;

async function uploadWithProgress(bucket, path, file, label) {
  await refreshSessionIfNeeded(false);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${supabaseBase()}${storagePath(bucket, path)}`);
    xhr.setRequestHeader('apikey', config.supabasePublishableKey);
    if (session?.access_token) xhr.setRequestHeader('Authorization', `Bearer ${session.access_token}`);
    xhr.setRequestHeader('Content-Type', 'application/octet-stream');
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable) {
        const mb = (ev.loaded / 1048576).toFixed(1);
        const tot = (ev.total / 1048576).toFixed(1);
        setProgress(true, `${label} (${mb}/${tot} MB)`, (ev.loaded / ev.total) * 100);
      }
    };
    xhr.onload = () => {
      setProgress(false);
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new Error(`Upload thất bại (HTTP ${xhr.status}). Kiểm tra quyền hoặc dung lượng tệp.`));
    };
    xhr.onerror = () => {
      setProgress(false);
      reject(new Error('Lỗi mạng khi tải tệp lên Supabase Storage.'));
    };
    setProgress(true, label, 0);
    xhr.send(file);
  });
}

async function downloadWithProgress(bucket, path, filename) {
  if (demo) {
    message('Chế độ Demo không lưu file trên máy chủ. Cấu hình Supabase để tải tệp thật.');
    return;
  }
  await refreshSessionIfNeeded(false);
  const blob = await new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', `${supabaseBase()}${storagePath(bucket, path, true)}`);
    xhr.responseType = 'blob';
    xhr.setRequestHeader('apikey', config.supabasePublishableKey);
    if (session?.access_token) xhr.setRequestHeader('Authorization', `Bearer ${session.access_token}`);
    xhr.onprogress = (ev) => {
      if (ev.lengthComputable) {
        const mb = (ev.loaded / 1048576).toFixed(1);
        const tot = (ev.total / 1048576).toFixed(1);
        setProgress(true, `Đang tải ${filename} (${mb}/${tot} MB)`, (ev.loaded / ev.total) * 100);
      }
    };
    xhr.onload = () => {
      setProgress(false);
      if (xhr.status >= 200 && xhr.status < 300) resolve(xhr.response);
      else reject(new Error(`Không tải được tệp (HTTP ${xhr.status}).`));
    };
    xhr.onerror = () => {
      setProgress(false);
      reject(new Error('Lỗi mạng khi tải tệp xuống.'));
    };
    setProgress(true, `Đang tải ${filename}…`, 0);
    xhr.send();
  });
  triggerDownload(blob, filename);
  message(`Đã tải ${filename}.`, 'success');
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

async function action(buttonEl, fn) {
  if (busy) return;
  busy = true;
  if (buttonEl) buttonEl.disabled = true;
  $('logout').disabled = true;
  $('refresh-btn').disabled = true;
  try {
    await fn();
  } catch (error) {
    message(error.message || 'Có lỗi xảy ra.', 'error');
  } finally {
    busy = false;
    setProgress(false);
    if (buttonEl) buttonEl.disabled = false;
    $('logout').disabled = false;
    $('refresh-btn').disabled = false;
  }
}

function makeButton(text, className, onClick) {
  const el = document.createElement('button');
  el.type = 'button';
  el.textContent = text;
  if (className) el.className = className;
  el.addEventListener('click', () => action(el, onClick));
  return el;
}

function renderQcBox(report) {
  if (!report) return null;
  const box = document.createElement('div');
  const hasErrors = Array.isArray(report.errors) && report.errors.length > 0;
  const hasWarnings = Array.isArray(report.warnings) && report.warnings.length > 0;
  box.className = `qc-box ${hasErrors ? 'qc-fail' : hasWarnings ? 'qc-warn' : 'qc-ok'}`;
  const st = report.stats || {};
  const title = document.createElement('strong');
  title.textContent = hasErrors
    ? 'Auto-QC: Không đạt kiểm tra kỹ thuật'
    : hasWarnings
      ? `Auto-QC: Đạt kỹ thuật (${report.warnings.length} cảnh báo cho QC)`
      : 'Auto-QC: Đạt kỹ thuật (0 cảnh báo)';
  const summary = document.createElement('div');
  const labels = Array.isArray(st.labelsFound) && st.labelsFound.length ? st.labelsFound.join(', ') : '—';
  summary.textContent = `Track: ${st.trackCount ?? 0} · Box hiển thị: ${st.visibleBoxCount ?? 0} · Mốc outside: ${st.outsideMarkers ?? 0} · Frame có box: ${st.framesWithBoxes ?? 0}${st.totalFrames ? `/${st.totalFrames}` : ''} · Nhãn: ${labels}`;
  box.append(title, summary);
  const items = [...(report.errors || []), ...(report.warnings || [])];
  if (items.length) {
    const ul = document.createElement('ul');
    for (const item of items) {
      const li = document.createElement('li');
      li.textContent = item;
      ul.append(li);
    }
    box.append(ul);
  }
  return box;
}

function renderStats(jobs) {
  const c = summarizeJobs(jobs);
  const el = $('stats');
  el.replaceChildren();
  const defs = [
    ['Tổng việc đang chạy', c.total, ''],
    ['Đã giao', c.assigned, ''],
    ['Chờ QC duyệt', c.submitted, 'warn'],
    ['Cần sửa lại', c.changes_requested, 'danger'],
    ['Đã duyệt', c.approved, 'success'],
  ];
  for (const [label, value, cls] of defs) {
    const box = document.createElement('div');
    box.className = `stat-box ${cls}`.trim();
    const sm = document.createElement('small');
    sm.textContent = label;
    const st = document.createElement('strong');
    st.textContent = String(value);
    box.append(sm, st);
    el.append(box);
  }
}

async function fetchJobs() {
  cachedJobs = demo
    ? visibleJobs(user, demoJobs)
    : await api('/rest/v1/jobs?select=*&order=created_at.desc');
  renderJobs();
}

function renderJobs() {
  renderStats(cachedJobs);
  const filtered = filterJobs(cachedJobs, {
    status: $('filter-status').value,
    assigneeId: isReviewer(user) ? $('filter-assignee').value : 'all',
    mode: $('filter-mode').value,
    query: $('filter-query').value,
  });

  const container = $('jobs');
  container.replaceChildren();
  if (!filtered.length) {
    const empty = document.createElement('div');
    empty.className = 'card empty-state';
    empty.textContent = cachedJobs.length ? 'Không có công việc nào khớp bộ lọc.' : 'Chưa có công việc nào.';
    container.append(empty);
    return;
  }

  const members = people.filter(p => p.role === 'member');
  const byId = new Map(people.map(p => [p.id, p.display_name]));

  for (const job of filtered) {
    const article = document.createElement('article');
    article.className = `job-card status-${job.status}`;

    const head = document.createElement('div');
    head.className = 'job-head';
    const h3 = document.createElement('h3');
    h3.className = 'job-title';
    h3.textContent = job.title;
    const badges = document.createElement('div');
    badges.className = 'badges';

    const modeBadge = document.createElement('span');
    modeBadge.className = `badge ${job.mode === 'manual' ? 'mode-manual' : 'mode-ai'}`;
    modeBadge.textContent = MODE_LABELS[job.mode] || job.mode;
    const statusBadge = document.createElement('span');
    statusBadge.className = `badge ${job.status}`;
    statusBadge.textContent = STATUS_LABELS[job.status] || job.status;
    badges.append(modeBadge, statusBadge);
    head.append(h3, badges);
    article.append(head);

    const meta = document.createElement('div');
    meta.className = 'meta-row';
    const metaParts = [
      `Người nhận: ${byId.get(job.assignee_id) || job.assignee_id}`,
      job.clip_name ? `Clip: ${job.clip_name}` : null,
      `Tạo: ${formatDate(job.created_at)}`,
      job.submitted_at ? `Nộp: ${formatDate(job.submitted_at)}` : null,
      job.work_minutes != null ? `TG làm: ${job.work_minutes} phút` : null,
      job.qc_minutes != null ? `TG QC: ${job.qc_minutes} phút` : null,
      job.reviewed_at ? `Duyệt: ${formatDate(job.reviewed_at)}${job.reviewed_by ? ` (${byId.get(job.reviewed_by) || ''})` : ''}` : null,
    ].filter(Boolean);
    for (const part of metaParts) {
      const span = document.createElement('span');
      span.textContent = part;
      meta.append(span);
    }
    article.append(meta);

    if (job.instructions) {
      const instr = document.createElement('div');
      instr.className = 'callout';
      instr.textContent = `Hướng dẫn: ${job.instructions}`;
      article.append(instr);
    }

    if (job.review_note) {
      const note = document.createElement('div');
      note.className = `callout ${job.status === 'changes_requested' ? 'note-danger' : job.status === 'approved' ? 'note-success' : ''}`.trim();
      note.textContent = `${job.status === 'changes_requested' ? 'Yêu cầu sửa từ QC/Lead' : 'Ghi chú duyệt'}: ${job.review_note}`;
      article.append(note);
    }

    const qcEl = renderQcBox(job.submission_report);
    if (qcEl) article.append(qcEl);

    const actions = document.createElement('div');
    actions.className = 'actions-row';
    const zipFileName = `${slugName(job.clip_name || job.title, job.id.slice(0, 8))}-source.zip`;
    if (job.status !== 'cancelled' || isReviewer(user)) {
      actions.append(makeButton('Tải gói ZIP', 'btn-secondary', () =>
        downloadWithProgress('team-packages', job.package_path, zipFileName)));
    }
    if (job.submission_path) {
      const ext = job.submission_path.split('.').at(-1) || 'xml';
      const subName = `${slugName(job.clip_name || job.title, job.id.slice(0, 8))}-submission.${ext}`;
      actions.append(makeButton('Tải bản nộp', 'btn-secondary', () =>
        downloadWithProgress('team-submissions', job.submission_path, subName)));
    }

    if (user.role === 'lead' && ['assigned', 'changes_requested'].includes(job.status) && members.length > 0) {
      const wrap = document.createElement('div');
      wrap.className = 'reassign-row';
      const sel = document.createElement('select');
      sel.setAttribute('aria-label', 'Đổi người nhận');
      for (const m of members) {
        const opt = new Option(m.display_name, m.id, false, m.id === job.assignee_id);
        sel.append(opt);
      }
      const btn = makeButton('Đổi người nhận', 'btn-secondary', async () => {
        if (sel.value === job.assignee_id) return message('Người nhận không thay đổi.');
        if (demo) {
          demoJobs = demoJobs.map(j => j.id === job.id ? reassignJob(user, j, sel.value, people) : j);
          saveDemo();
        } else {
          await api('/rest/v1/rpc/reassign_job', { method: 'POST', body: { job_id: job.id, new_assignee_id: sel.value } });
        }
        await fetchJobs();
        message(`Đã chuyển việc sang ${byId.get(sel.value) || 'Member mới'}.`, 'success');
      });
      wrap.append(sel, btn);
      actions.append(wrap);
    }

    if (user.role === 'lead' && job.status !== 'approved' && job.status !== 'cancelled') {
      actions.append(makeButton('Hủy việc', 'btn-danger', async () => {
        const reason = prompt('Lý do hủy việc (có thể bỏ trống):', '');
        if (reason === null) return;
        if (demo) {
          demoJobs = demoJobs.map(j => j.id === job.id ? cancelJob(user, j, { review_note: reason }) : j);
          saveDemo();
        } else {
          await api('/rest/v1/rpc/cancel_job', { method: 'POST', body: { job_id: job.id, p_note: reason } });
        }
        await fetchJobs();
        message('Đã hủy công việc.', 'success');
      }));
    }
    article.append(actions);

    // Member submit / resubmit panel
    if (user.role === 'member' && ['assigned', 'changes_requested'].includes(job.status)) {
      const panel = document.createElement('div');
      panel.className = 'inline-panel';
      const row = document.createElement('div');
      row.className = 'inline-row';

      const fileLabel = document.createElement('label');
      fileLabel.textContent = 'File bản sửa từ CVAT (.xml hoặc .zip, ≤ 10 MB)';
      const fileInput = document.createElement('input');
      fileInput.type = 'file';
      fileInput.accept = '.xml,.zip';
      fileLabel.append(fileInput);

      const minLabel = document.createElement('label');
      minLabel.className = 'small-field';
      minLabel.textContent = 'TG làm (phút)';
      const minInput = document.createElement('input');
      minInput.type = 'number';
      minInput.min = '0';
      minInput.max = '10000';
      minInput.placeholder = 'VD: 25';
      if (job.work_minutes != null) minInput.value = String(job.work_minutes);
      minLabel.append(minInput);

      const qcSlot = document.createElement('div');
      let latestReport = null;

      fileInput.addEventListener('change', async () => {
        qcSlot.replaceChildren();
        latestReport = null;
        const f = fileInput.files[0];
        if (!f) return;
        if (f.size > 10 * 1024 * 1024) {
          const err = document.createElement('div');
          err.className = 'qc-box qc-fail';
          err.textContent = 'Tệp vượt quá giới hạn 10 MB.';
          qcSlot.append(err);
          return;
        }
        try {
          const buf = new Uint8Array(await f.arrayBuffer());
          const { report } = await inspectSubmissionBytes(buf, f.name);
          latestReport = report;
          qcSlot.append(renderQcBox(report));
        } catch (e) {
          const err = document.createElement('div');
          err.className = 'qc-box qc-fail';
          err.textContent = `Auto-QC lỗi đọc tệp: ${e.message}`;
          qcSlot.append(err);
        }
      });

      const submitBtn = makeButton(
        job.status === 'changes_requested' ? 'Nộp lại bản sửa' : (demo ? 'Nộp thử' : 'Nộp bản sửa'),
        '',
        async () => {
          const selected = fileInput.files[0];
          const workMin = minInput.value.trim() === '' ? null : Number.parseInt(minInput.value, 10);
          if (workMin !== null && (!Number.isInteger(workMin) || workMin < 0 || workMin > 10000)) {
            throw new Error('Thời gian làm phải là số nguyên từ 0 đến 10000 phút.');
          }
          if (selected) {
            const ext = selected.name.split('.').at(-1)?.toLowerCase();
            if (!selected.size || selected.size > 10 * 1024 * 1024 || !['xml', 'zip'].includes(ext)) {
              throw new Error('Chọn tệp XML hoặc ZIP tối đa 10 MB.');
            }
            if (!latestReport) {
              const buf = new Uint8Array(await selected.arrayBuffer());
              latestReport = (await inspectSubmissionBytes(buf, selected.name)).report;
            }
            if (!latestReport.ok) {
              throw new Error(`Auto-QC không đạt: ${latestReport.errors.join(' ')}`);
            }
          } else if (!demo) {
            throw new Error('Vui lòng chọn tệp .xml hoặc .zip trước khi nộp.');
          }

          if (demo) {
            const report = latestReport || {
              ok: true, errors: [], warnings: [],
              stats: { totalFrames: 100, trackCount: 14, visibleBoxCount: 335, outsideMarkers: 18, framesWithBoxes: 95, labelsFound: ['car'], shortTrackCount: 0, longGapCount: 0 },
            };
            demoJobs = demoJobs.map(j => j.id === job.id ? submitJob(user, j, {
              submission_path: `${job.id}/demo-submission.xml`,
              work_minutes: workMin,
              submission_report: report,
            }) : j);
            saveDemo();
          } else {
            const ext = selected.name.split('.').at(-1).toLowerCase();
            const path = `${job.id}/${crypto.randomUUID()}.${ext}`;
            await uploadWithProgress('team-submissions', path, selected, 'Đang tải bản nộp lên');
            await api('/rest/v1/rpc/submit_job', {
              method: 'POST',
              body: { job_id: job.id, object_path: path, p_work_minutes: workMin, p_report: latestReport },
            });
          }
          await fetchJobs();
          message('Đã nộp bản sửa thành công. Đang chờ QC duyệt.', 'success');
        },
      );

      row.append(fileLabel, minLabel, submitBtn);
      panel.append(row, qcSlot);
      article.append(panel);
    }

    // QC / Lead review panel
    if (isReviewer(user) && job.status === 'submitted') {
      const panel = document.createElement('div');
      panel.className = 'inline-panel';
      const row = document.createElement('div');
      row.className = 'inline-row';

      const noteLabel = document.createElement('label');
      noteLabel.textContent = 'Ghi chú QC (bắt buộc nếu yêu cầu sửa lại)';
      const noteInput = document.createElement('input');
      noteInput.type = 'text';
      noteInput.maxLength = 1000;
      noteInput.placeholder = 'VD: Frame 44–52 ID 35 nhảy sang xe trắng, cần tách track…';
      noteLabel.append(noteInput);

      const qcMinLabel = document.createElement('label');
      qcMinLabel.className = 'small-field';
      qcMinLabel.textContent = 'TG QC (phút)';
      const qcMinInput = document.createElement('input');
      qcMinInput.type = 'number';
      qcMinInput.min = '0';
      qcMinInput.max = '10000';
      qcMinInput.placeholder = 'VD: 10';
      qcMinLabel.append(qcMinInput);

      const parseQcMinutes = () => {
        if (qcMinInput.value.trim() === '') return null;
        const n = Number.parseInt(qcMinInput.value, 10);
        if (!Number.isInteger(n) || n < 0 || n > 10000) throw new Error('Thời gian QC không hợp lệ.');
        return n;
      };

      const approveBtn = makeButton('Duyệt đạt', 'btn-success', async () => {
        const qcMin = parseQcMinutes();
        const note = noteInput.value.trim();
        if (demo) {
          demoJobs = demoJobs.map(j => j.id === job.id ? approveJob(user, j, { review_note: note, qc_minutes: qcMin }) : j);
          saveDemo();
        } else {
          await api('/rest/v1/rpc/approve_job', {
            method: 'POST',
            body: { job_id: job.id, p_note: note, p_qc_minutes: qcMin },
          });
        }
        await fetchJobs();
        message('Đã duyệt hoàn thành công việc.', 'success');
      });

      const rejectBtn = makeButton('Yêu cầu sửa lại', 'btn-warn', async () => {
        const qcMin = parseQcMinutes();
        const note = noteInput.value.trim();
        if (note.length < 2) throw new Error('Vui lòng nhập ghi chú lỗi cụ thể khi yêu cầu sửa lại.');
        if (demo) {
          demoJobs = demoJobs.map(j => j.id === job.id ? requestChanges(user, j, { review_note: note, qc_minutes: qcMin }) : j);
          saveDemo();
        } else {
          await api('/rest/v1/rpc/request_changes', {
            method: 'POST',
            body: { job_id: job.id, p_note: note, p_qc_minutes: qcMin },
          });
        }
        await fetchJobs();
        message('Đã trả việc về trạng thái Cần sửa lại.', 'success');
      });

      row.append(noteLabel, qcMinLabel, approveBtn, rejectBtn);
      panel.append(row);
      article.append(panel);
    }

    container.append(article);
  }
}

async function enter(account) {
  user = account;
  people = demo
    ? demoUsers
    : isReviewer(user)
      ? await api('/rest/v1/profiles?select=id,display_name,role&order=display_name.asc')
      : [user];

  const members = people.filter(p => p.role === 'member');
  const assignSelect = $('assign').elements.assignee;
  assignSelect.replaceChildren(...members.map(m => new Option(m.display_name, m.id)));

  const filterAssignee = $('filter-assignee');
  filterAssignee.replaceChildren(
    new Option('Tất cả Member', 'all'),
    ...members.map(m => new Option(m.display_name, m.id)),
  );
  filterAssignee.hidden = !isReviewer(user);

  $('assign-box').hidden = user.role !== 'lead';
  $('export-csv').hidden = !isReviewer(user);
  $('list-heading').textContent = isReviewer(user) ? 'Danh sách công việc nhóm (Job List)' : 'Việc được giao cho tôi';
  $('user-pill').textContent = `${user.display_name} · ${ROLE_LABELS[user.role] || user.role}`;
  $('user-pill').hidden = false;
  $('refresh-btn').hidden = false;
  $('logout').hidden = false;
  $('demo').hidden = true;
  $('login').hidden = true;
  $('dashboard').hidden = false;

  await fetchJobs();
}

async function exit(revokeRemote = false) {
  if (revokeRemote && !demo && session?.access_token) {
    try {
      await fetch(`${supabaseBase()}/auth/v1/logout`, {
        method: 'POST',
        headers: { apikey: config.supabasePublishableKey, Authorization: `Bearer ${session.access_token}` },
      });
    } catch { /* ignore */ }
  }
  saveAuth(null);
  user = null;
  people = [];
  cachedJobs = [];
  pendingBundleMeta = null;
  $('jobs').replaceChildren();
  $('assign').reset();
  $('bundle-preview').hidden = true;
  $('dashboard').hidden = true;
  $('logout').hidden = true;
  $('refresh-btn').hidden = true;
  $('user-pill').hidden = true;
  $('demo').hidden = !demo;
  $('login').hidden = demo;
}

function setupDemoButtons() {
  const wrap = $('demo-buttons');
  wrap.replaceChildren();
  for (const account of demoUsers) {
    const cls = account.role === 'lead' ? '' : account.role === 'qc' ? 'btn-warn' : 'btn-secondary';
    wrap.append(makeButton(`Vào vai ${account.display_name}`, cls, async () => {
      await enter(account);
      message('');
    }));
  }
}

$('mode').textContent = demo
  ? 'Chế độ Demo cục bộ · Lưu trạng thái tạm trong trình duyệt, kiểm thử Auto-QC thật trên file XML/ZIP.'
  : 'Kết nối Supabase · Tải gói ZIP về nạp vào CVAT local bằng Extension Team054, sửa xong nộp lại tại đây.';

$('assign').elements.package.required = !demo;

$('assign').elements.package.addEventListener('change', async (event) => {
  const preview = $('bundle-preview');
  preview.hidden = true;
  pendingBundleMeta = null;
  const file = event.target.files[0];
  if (!file) return;
  if (file.size > 50 * 1024 * 1024) {
    preview.className = 'preview-box qc-fail';
    preview.textContent = 'Gói ZIP vượt quá giới hạn 50 MB của Supabase Free.';
    preview.hidden = false;
    return;
  }
  try {
    const info = await inspectBundleZip(await file.arrayBuffer());
    pendingBundleMeta = info;
    const form = $('assign');
    if (!form.elements.clip_name.value.trim()) form.elements.clip_name.value = info.meta.clipName || info.meta.assignmentId;
    if (!form.elements.title.value.trim()) {
      form.elements.title.value = `${info.meta.assignmentId} · ${MODE_LABELS[info.meta.mode] || info.meta.mode} (${info.frameCount}f)`;
    }
    form.elements.mode.value = info.meta.mode;
    preview.className = 'preview-box qc-ok';
    preview.textContent = `Gói hợp lệ: ${info.meta.assignmentId} · ${info.frameCount} ảnh · Lớp: ${info.labelNames.join(', ')} · ${info.hasPrelabel ? 'Có prelabel.xml' : 'Không có prelabel (Manual)'}`;
    preview.hidden = false;
  } catch (err) {
    preview.className = 'preview-box qc-fail';
    preview.textContent = `Cảnh báo gói ZIP: ${err.message}`;
    preview.hidden = false;
  }
});

$('assign').addEventListener('submit', (event) => {
  event.preventDefault();
  const btn = event.submitter || $('assign').querySelector('button[type="submit"]');
  action(btn, async () => {
    const form = $('assign');
    const file = form.elements.package.files[0];
    const id = crypto.randomUUID();
    const data = {
      id,
      title: form.elements.title.value.trim(),
      clip_name: form.elements.clip_name.value.trim(),
      mode: form.elements.mode.value,
      instructions: form.elements.instructions.value.trim(),
      assignee_id: form.elements.assignee.value,
      package_path: `${id}/source.zip`,
    };
    const job = createJob(user, data, people);
    if (demo) {
      demoJobs.unshift(job);
      saveDemo();
    } else {
      if (!file?.size || file.size > 50 * 1024 * 1024 || !/\.zip$/i.test(file.name)) {
        throw new Error('Chọn gói ZIP tối đa 50 MB.');
      }
      if (!pendingBundleMeta) {
        await inspectBundleZip(await file.arrayBuffer());
      }
      await uploadWithProgress('team-packages', job.package_path, file, 'Đang tải gói ZIP lên');
      try {
        await api('/rest/v1/jobs', { method: 'POST', body: data });
      } catch (err) {
        // Best-effort cleanup of orphan ZIP
        try {
          await api(storagePath('team-packages', job.package_path), { method: 'DELETE' });
        } catch { /* ignore */ }
        throw err;
      }
    }
    form.reset();
    pendingBundleMeta = null;
    $('bundle-preview').hidden = true;
    await fetchJobs();
    message('Đã tạo và giao việc thành công.', 'success');
  });
});

$('login').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget || $('login');
  const btn = event.submitter || form.querySelector('button[type="submit"]');
  action(btn, async () => {
    const email = form.elements.email.value.trim();
    const password = form.elements.password.value;
    form.elements.password.value = '';
    try {
      const authData = await api('/auth/v1/token?grant_type=password', {
        method: 'POST',
        body: { email, password },
        auth: false,
      });
      saveAuth({
        access_token: authData.access_token,
        refresh_token: authData.refresh_token,
        expires_at: Math.floor(Date.now() / 1000) + Number(authData.expires_in || 3600),
        user_id: authData.user.id,
      });
      const [profile] = await api(`/rest/v1/profiles?select=id,display_name,role&id=eq.${encodeURIComponent(authData.user.id)}`);
      if (!profile) throw new Error('Tài khoản chưa được Lead cấp vai trò trong bảng profiles.');
      await enter(profile);
      message('');
    } catch (err) {
      await exit(false);
      throw err;
    }
  });
});

$('logout').addEventListener('click', () => action($('logout'), async () => {
  await exit(true);
  message('Đã đăng xuất.');
}));

$('refresh-btn').addEventListener('click', () => action($('refresh-btn'), async () => {
  await fetchJobs();
  message('Đã cập nhật danh sách mới nhất.', 'success');
}));

$('export-csv').addEventListener('click', () => {
  const csv = jobsToCsv(cachedJobs, people);
  triggerDownload(new Blob([csv], { type: 'text/csv;charset=utf-8' }), `team054-jobs-${new Date().toISOString().slice(0, 10)}.csv`);
  message('Đã xuất bảng CSV báo cáo.', 'success');
});

for (const id of ['filter-query', 'filter-status', 'filter-mode', 'filter-assignee']) {
  $(id).addEventListener('input', renderJobs);
  $(id).addEventListener('change', renderJobs);
}

// Bootstrap
setupDemoButtons();
(async function boot() {
  if (demo) {
    await exit(false);
    return;
  }
  const saved = readAuth();
  if (!saved?.access_token || !saved?.user_id) {
    await exit(false);
    return;
  }
  session = saved;
  try {
    const ok = await refreshSessionIfNeeded(false);
    if (!ok) throw new Error('expired');
    const [profile] = await api(`/rest/v1/profiles?select=id,display_name,role&id=eq.${encodeURIComponent(session.user_id)}`);
    if (!profile) throw new Error('no profile');
    await enter(profile);
  } catch {
    await exit(false);
  }
})();
