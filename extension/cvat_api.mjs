// Same-origin CVAT 2.74.1 REST + CVAT-TUS API client.
// Runs inside http://localhost:8080/* content script using the logged-in CVAT browser session.

const TUS_CHUNK_SIZE = 5 * 1024 * 1024;
const DATA_BATCH_MAX_BYTES = 35 * 1024 * 1024;
const DATA_BATCH_MAX_FILES = 50;

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function getCsrfToken() {
  for (const part of document.cookie.split(';')) {
    const [k, ...rest] = part.trim().split('=');
    if (k === 'csrftoken') return decodeURIComponent(rest.join('='));
  }
  return '';
}

function toBase64Utf8(str) {
  const bytes = new TextEncoder().encode(str);
  let bin = '';
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

async function cvatFetch(url, { method = 'GET', headers = {}, body, expect = null } = {}) {
  const reqHeaders = new Headers(headers);
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method.toUpperCase())) {
    const csrf = getCsrfToken();
    if (csrf && !reqHeaders.has('X-CSRFToken')) {
      reqHeaders.set('X-CSRFToken', csrf);
    }
  }
  const res = await fetch(url, {
    method,
    headers: reqHeaders,
    body,
    credentials: 'include',
  });
  if (expect !== null) {
    const allowed = Array.isArray(expect) ? expect : [expect];
    if (!allowed.includes(res.status)) {
      let detail = '';
      try { detail = (await res.text()).slice(0, 300); } catch { /* ignore */ }
      throw new Error(`CVAT ${method} ${url} thất bại (HTTP ${res.status})${detail ? `: ${detail}` : ''}`);
    }
  }
  return res;
}

export async function getCurrentUser() {
  const res = await cvatFetch('/api/users/self');
  if (res.status === 401 || res.status === 403) return null;
  if (!res.ok) throw new Error(`Không kiểm tra được phiên CVAT (HTTP ${res.status}).`);
  return res.json();
}

export async function findTasksByExactName(name) {
  const res = await cvatFetch(`/api/tasks?search=${encodeURIComponent(name)}&page_size=50`, { expect: 200 });
  const data = await res.json();
  const matches = (data.results || []).filter(t => t.name === name);
  const enriched = [];
  for (const t of matches) {
    const jobsRes = await cvatFetch(`/api/jobs?task_id=${t.id}&page_size=20`, { expect: 200 });
    const jobsData = await jobsRes.json();
    enriched.push({ task: t, jobs: jobsData.results || [] });
  }
  return enriched;
}

export async function createTask({ name, labels, frameCount }) {
  const sanitizedLabels = labels.map(l => {
    const item = {
      name: l.name,
      type: l.type || 'rectangle',
      attributes: Array.isArray(l.attributes) ? l.attributes : [],
    };
    if (l.color) item.color = l.color;
    return item;
  });
  const res = await cvatFetch('/api/tasks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name,
      labels: sanitizedLabels,
      overlap: 0,
      segment_size: frameCount,
    }),
    expect: 201,
  });
  return res.json();
}

export async function waitForRequest(rqId, onStatus = () => {}, intervalMs = 800, timeoutMs = 180000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const res = await cvatFetch(`/api/requests/${encodeURIComponent(rqId)}`, { expect: 200 });
    const req = await res.json();
    const status = String(req.status || '').toLowerCase();
    const progress = typeof req.progress === 'number' ? Math.round(req.progress * 100) : null;
    onStatus({ status, progress, message: req.message || '' });
    if (status === 'finished') return req;
    if (status === 'failed') {
      throw new Error(`Tác vụ nền CVAT thất bại: ${req.message || 'không rõ nguyên nhân'}`);
    }
    await sleep(intervalMs);
  }
  throw new Error('Hết thời gian chờ CVAT xử lý tác vụ nền.');
}

export async function uploadImagesToTask(taskId, imageList, onStep = () => {}) {
  const url = `/api/tasks/${taskId}/data/`;
  onStep('Bắt đầu phiên đẩy ảnh lên CVAT…');
  await cvatFetch(url, { method: 'POST', headers: { 'Upload-Start': '' }, expect: 202 });

  // Split into safe multipart batches
  const batches = [];
  let cur = [];
  let curBytes = 0;
  for (const img of imageList) {
    if (cur.length >= DATA_BATCH_MAX_FILES || (cur.length > 0 && curBytes + img.bytes.byteLength > DATA_BATCH_MAX_BYTES)) {
      batches.push(cur);
      cur = [];
      curBytes = 0;
    }
    cur.push(img);
    curBytes += img.bytes.byteLength;
  }
  if (cur.length) batches.push(cur);

  let sent = 0;
  for (let b = 0; b < batches.length; b++) {
    const batch = batches[b];
    const form = new FormData();
    form.append('image_quality', '100');
    for (let i = 0; i < batch.length; i++) {
      const mime = /\.png$/i.test(batch[i].name) ? 'image/png' : 'image/jpeg';
      const file = new File([batch[i].bytes], batch[i].name, { type: mime });
      form.append(`client_files[${i}]`, file, batch[i].name);
    }
    onStep(`Đang tải lên ảnh (${sent + 1}–${sent + batch.length}/${imageList.length})…`);
    await cvatFetch(url, { method: 'POST', headers: { 'Upload-Multiple': '' }, body: form, expect: 200 });
    sent += batch.length;
  }

  onStep('Đang hoàn tất khởi tạo dữ liệu ảnh trên CVAT…');
  const finishForm = new FormData();
  finishForm.append('image_quality', '100');
  finishForm.append('sorting_method', 'lexicographical');
  const finishRes = await cvatFetch(url, {
    method: 'POST',
    headers: { 'Upload-Finish': '' },
    body: finishForm,
    expect: 202,
  });
  const finishJson = await finishRes.json();
  if (!finishJson.rq_id) throw new Error('CVAT không trả về rq_id sau khi đẩy ảnh.');
  await waitForRequest(finishJson.rq_id, ({ status, progress }) => {
    onStep(`CVAT đang xử lý ảnh: ${status}${progress !== null ? ` (${progress}%)` : ''}…`);
  });
}

export async function verifyTaskAndGetJob(taskId, expectedFrames) {
  const metaRes = await cvatFetch(`/api/tasks/${taskId}/data/meta`, { expect: 200 });
  const meta = await metaRes.json();
  const actualFrames = (meta.frames || []).map(f => f.name);
  if (actualFrames.length !== expectedFrames.length ||
      actualFrames.some((name, idx) => name !== expectedFrames[idx])) {
    throw new Error('Thứ tự ảnh trên CVAT khác với assignment.json; dừng trước khi nhập nhãn.');
  }

  const jobsRes = await cvatFetch(`/api/jobs?task_id=${taskId}&page_size=20`, { expect: 200 });
  const jobs = (await jobsRes.json()).results || [];
  if (jobs.length !== 1 || jobs[0].start_frame !== 0 || jobs[0].stop_frame !== expectedFrames.length - 1) {
    throw new Error('CVAT không tạo đúng 1 job phủ toàn bộ frame; dừng trước khi nhập nhãn.');
  }

  const annRes = await cvatFetch(`/api/tasks/${taskId}/annotations/`, { expect: 200 });
  const ann = await annRes.json();
  if ((ann.tracks && ann.tracks.length) || (ann.shapes && ann.shapes.length) || (ann.tags && ann.tags.length)) {
    throw new Error('Task không còn trống; từ chối ghi đè nhãn.');
  }

  return jobs[0];
}

export async function importAnnotationsXml(taskId, xmlBytes, filename = 'prelabel.xml', onStep = () => {}) {
  const baseUrl = `/api/tasks/${taskId}/annotations/`;
  const startQuery = new URLSearchParams({ format: 'CVAT 1.1', filename });
  onStep(`Bắt đầu nhập ${filename} vào Task #${taskId}…`);
  await cvatFetch(`${baseUrl}?${startQuery.toString()}`, {
    method: 'POST',
    headers: { 'Upload-Start': '' },
    expect: 202,
  });

  // TUS create
  const createRes = await cvatFetch(baseUrl, {
    method: 'POST',
    headers: {
      'Tus-Resumable': '1.0.0',
      'Upload-Length': String(xmlBytes.byteLength),
      'Upload-Metadata': `filename ${toBase64Utf8(filename)}`,
    },
    expect: [200, 201],
  });
  const realFilename = createRes.headers.get('Upload-Filename') || filename;
  const locationHeader = createRes.headers.get('Location');
  if (!locationHeader) throw new Error('CVAT TUS không trả về Location để tải XML.');
  const uploadUrl = new URL(locationHeader, window.location.origin).pathname +
    new URL(locationHeader, window.location.origin).search;

  // TUS PATCH chunks
  let offset = 0;
  while (offset < xmlBytes.byteLength) {
    const chunk = xmlBytes.subarray(offset, Math.min(offset + TUS_CHUNK_SIZE, xmlBytes.byteLength));
    const patchRes = await cvatFetch(uploadUrl, {
      method: 'PATCH',
      headers: {
        'Tus-Resumable': '1.0.0',
        'Content-Type': 'application/offset+octet-stream',
        'Upload-Offset': String(offset),
      },
      body: chunk,
      expect: [200, 204],
    });
    const nextOffset = Number(patchRes.headers.get('Upload-Offset'));
    if (!Number.isFinite(nextOffset) || nextOffset < offset + chunk.byteLength) {
      throw new Error('CVAT TUS trả về Upload-Offset không hợp lệ.');
    }
    offset = nextOffset;
  }

  // Finish upload
  const finishQuery = new URLSearchParams({ format: 'CVAT 1.1', filename: realFilename });
  const finishRes = await cvatFetch(`${baseUrl}?${finishQuery.toString()}`, {
    method: 'POST',
    headers: { 'Upload-Finish': '' },
    expect: 202,
  });
  const finishJson = await finishRes.json();
  if (!finishJson.rq_id) throw new Error('CVAT không trả về rq_id sau khi nhập XML.');

  await waitForRequest(finishJson.rq_id, ({ status, progress }) => {
    onStep(`CVAT đang nhập nhãn XML: ${status}${progress !== null ? ` (${progress}%)` : ''}…`);
  });
}

export async function getJobAnnotations(jobId) {
  const res = await cvatFetch(`/api/jobs/${jobId}/annotations/`, { expect: 200 });
  return res.json();
}

export async function getJobInfo(jobId) {
  const res = await cvatFetch(`/api/jobs/${jobId}`, { expect: 200 });
  return res.json();
}

export async function exportJobAnnotations(jobId, onStep = () => {}) {
  const query = new URLSearchParams({
    format: 'CVAT for video 1.1',
    save_images: 'false',
    location: 'local',
  });
  onStep(`Đang yêu cầu CVAT xuất nhãn Job #${jobId} (CVAT for video 1.1)…`);
  const res = await cvatFetch(`/api/jobs/${jobId}/dataset/export?${query.toString()}`, {
    method: 'POST',
    expect: 202,
  });
  const data = await res.json();
  if (!data.rq_id) throw new Error('CVAT không trả về rq_id khi xuất nhãn.');
  const req = await waitForRequest(data.rq_id, ({ status, progress }) => {
    onStep(`Đang đóng gói nhãn: ${status}${progress !== null ? ` (${progress}%)` : ''}…`);
  });
  if (!req.result_url) throw new Error('CVAT không trả về đường dẫn tải kết quả export.');
  onStep('Đang tải file nhãn từ CVAT…');
  const dlUrl = new URL(req.result_url, window.location.origin);
  const dlRes = await cvatFetch(dlUrl.pathname + dlUrl.search, { expect: 200 });
  return new Uint8Array(await dlRes.arrayBuffer());
}
