import {
  createTask,
  exportJobAnnotations,
  findTasksByExactName,
  getCurrentUser,
  getJobAnnotations,
  importAnnotationsXml,
  uploadImagesToTask,
  verifyTaskAndGetJob,
} from './cvat_api.mjs';
import { analyzeCvatXml, inspectSubmissionBytes } from './qc.mjs';
import { inspectBundleZip, parseZip } from './zip.mjs';

const STYLE = `
  :host { all: initial; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  * { box-sizing: border-box; }
  .fab {
    position: fixed;
    right: 20px;
    bottom: 20px;
    z-index: 2147483000;
    background: #142b47;
    color: #fff;
    border: 2px solid #3c78d8;
    border-radius: 999px;
    padding: 10px 16px;
    font: 700 13px/1 system-ui, sans-serif;
    cursor: pointer;
    box-shadow: 0 6px 20px rgba(20, 43, 71, 0.35);
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .fab:hover { background: #1c3d66; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: #4ade80; }
  .drawer {
    position: fixed;
    top: 16px;
    right: 16px;
    bottom: 16px;
    width: min(420px, calc(100vw - 32px));
    z-index: 2147483001;
    background: #f5f8fc;
    color: #142235;
    border: 1px solid #c6d5e8;
    border-radius: 14px;
    box-shadow: 0 18px 48px rgba(10, 25, 47, 0.32);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .drawer[hidden] { display: none; }
  .head {
    background: #142b47;
    color: #fff;
    padding: 14px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .head small { display: block; font-size: 10px; letter-spacing: 0.1em; color: #a9c7ee; }
  .head h2 { margin: 2px 0 0; font-size: 16px; }
  .close-btn {
    background: rgba(255,255,255,0.14);
    color: #fff;
    border: none;
    border-radius: 8px;
    padding: 6px 10px;
    cursor: pointer;
    font-weight: 700;
  }
  .tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    background: #e6eef8;
    padding: 4px;
    gap: 4px;
  }
  .tab {
    border: none;
    background: transparent;
    color: #314866;
    font-weight: 700;
    font-size: 13px;
    padding: 8px;
    border-radius: 8px;
    cursor: pointer;
  }
  .tab.active { background: #fff; color: #142b47; box-shadow: 0 1px 2px rgba(0,0,0,0.08); }
  .body {
    flex: 1;
    overflow-y: auto;
    padding: 14px;
    display: grid;
    gap: 12px;
    align-content: start;
  }
  .card {
    background: #fff;
    border: 1px solid #d5e0ee;
    border-radius: 10px;
    padding: 12px;
    display: grid;
    gap: 8px;
  }
  .card h3 { margin: 0; font-size: 14px; color: #142b47; }
  .muted { margin: 0; font-size: 12.5px; color: #52657d; }
  label { display: grid; gap: 4px; font-size: 12.5px; font-weight: 600; color: #243852; }
  input[type=file] {
    font-size: 12.5px;
    padding: 6px;
    border: 1px dashed #9cb3cf;
    border-radius: 8px;
    background: #f8fbff;
    width: 100%;
  }
  .check-row { display: flex; align-items: center; gap: 6px; font-weight: 500; font-size: 12.5px; }
  .check-row input { width: auto; }
  button.primary, a.primary {
    display: inline-block;
    text-align: center;
    text-decoration: none;
    background: #1a56b0;
    color: #fff;
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  button.primary:hover, a.primary:hover { background: #14438a; }
  button.primary:disabled { opacity: 0.55; cursor: not-allowed; }
  button.success, a.success { background: #147a4b; color: #fff; }
  button.success:hover, a.success:hover { background: #0f613b; }
  .box {
    padding: 9px 10px;
    border-radius: 8px;
    font-size: 12.5px;
    line-height: 1.45;
    border: 1px solid #d5e0ee;
    background: #f8fafc;
  }
  .box.ok { background: #e7f7ef; border-color: #bce4cf; color: #0f5c37; }
  .box.warn { background: #fff5e0; border-color: #f1d49c; color: #8a5106; }
  .box.err { background: #fef0ef; border-color: #f5c2be; color: #a32016; }
  .box ul { margin: 5px 0 0 16px; padding: 0; }
  .log {
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 11.5px;
    background: #0f1c2e;
    color: #d6e4f7;
    border-radius: 8px;
    padding: 8px 10px;
    max-height: 150px;
    overflow-y: auto;
    white-space: pre-wrap;
  }
  .user-bar {
    font-size: 12px;
    padding: 7px 14px;
    background: #eef4fc;
    border-bottom: 1px solid #d5e0ee;
    color: #213854;
  }
  [hidden] { display: none !important; }
`;

function parseCurrentJobUrl() {
  const m = window.location.pathname.match(/\/tasks\/(\d+)\/jobs\/(\d+)/);
  return m ? { taskId: Number(m[1]), jobId: Number(m[2]) } : null;
}

function downloadBytes(bytes, filename, mime = 'application/xml') {
  const blob = new Blob([bytes], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

function renderQcSummary(container, report) {
  container.replaceChildren();
  if (!report) { container.hidden = true; return; }
  const hasErr = report.errors.length > 0;
  const hasWarn = report.warnings.length > 0;
  container.className = `box ${hasErr ? 'err' : hasWarn ? 'warn' : 'ok'}`;
  const st = report.stats;
  const header = document.createElement('strong');
  header.textContent = hasErr
    ? 'Auto-QC: Không đạt kiểm tra kỹ thuật'
    : hasWarn
      ? `Auto-QC: Đạt (${report.warnings.length} cảnh báo)`
      : 'Auto-QC: Đạt kỹ thuật (0 cảnh báo)';
  const line = document.createElement('div');
  line.textContent = `Track: ${st.trackCount} · Box hiển thị: ${st.visibleBoxCount} · Outside: ${st.outsideMarkers} · Frame có box: ${st.framesWithBoxes}${st.totalFrames ? `/${st.totalFrames}` : ''}`;
  container.append(header, line);
  const list = [...report.errors, ...report.warnings];
  if (list.length) {
    const ul = document.createElement('ul');
    for (const msg of list) {
      const li = document.createElement('li');
      li.textContent = msg;
      ul.append(li);
    }
    container.append(ul);
  }
  container.hidden = false;
}

export function mountTeam054Panel() {
  const host = document.createElement('div');
  host.id = 'team054-cvat-host';
  const shadow = host.attachShadow({ mode: 'open' });
  shadow.innerHTML = `
    <style>${STYLE}</style>
    <button class="fab" id="fab" type="button"><span class="dot"></span>Team054 · CVAT</button>
    <aside class="drawer" id="drawer" hidden>
      <div class="head">
        <div>
          <small>TEAM054 / N1-02A</small>
          <h2>CVAT Workflow Bridge</h2>
        </div>
        <button class="close-btn" id="close" type="button" aria-label="Đóng">✕</button>
      </div>
      <div class="user-bar" id="user-bar">Đang kiểm tra phiên CVAT…</div>
      <div class="tabs">
        <button class="tab active" id="tab-member" type="button">Nhận &amp; Xuất việc</button>
        <button class="tab" id="tab-qc" type="button">Soi bài (QC)</button>
      </div>
      <div class="body">
        <div id="pane-member">
          <div class="card">
            <h3>1. Nạp gói source.zip vào CVAT</h3>
            <p class="muted">Tự động tạo Task, gắn nhãn, tải ảnh và nhập prelabel (nếu có). Chống tạo trùng và không ghi đè task cũ.</p>
            <label>Chọn gói source.zip tải từ Web Team054
              <input id="m-zip" type="file" accept=".zip">
            </label>
            <div class="box" id="m-preview" hidden></div>
            <button class="primary" id="m-import" type="button" disabled>Tạo Task &amp; Nạp tự động</button>
            <div class="box" id="m-result" hidden></div>
            <a class="primary success" id="m-open-job" hidden>Mở Job ngay</a>
          </div>

          <div class="card" style="margin-top:12px;">
            <h3>2. Xuất bản sửa từ Job đang mở</h3>
            <p class="muted" id="job-detect">Hãy mở một trang Job (/tasks/.../jobs/...) để xuất.</p>
            <div class="box warn"><strong>Lưu ý:</strong> Hãy bấm <strong>Save (Ctrl+S)</strong> trong CVAT trước khi bấm Xuất bản sửa.</div>
            <button class="primary" id="m-export" type="button" disabled>Xuất XML &amp; Chạy Auto-QC</button>
            <div class="box" id="m-export-qc" hidden></div>
          </div>
        </div>

        <div id="pane-qc" hidden>
          <div class="card">
            <h3>Nạp bản nộp của Member để QC trên CVAT</h3>
            <p class="muted">Tạo một Task [QC] riêng biệt trên máy QC với ảnh gốc và bản nhãn Member đã nộp.</p>
            <label>1. Gói ảnh gốc (source.zip)
              <input id="qc-zip" type="file" accept=".zip">
            </label>
            <label>2. Bản nộp của Member (.xml hoặc .zip)
              <input id="qc-sub" type="file" accept=".xml,.zip">
            </label>
            <label class="check-row">
              <input id="qc-new-rev" type="checkbox">
              <span>Tạo Task QC mới theo thời gian (dùng khi chấm vòng sửa lại)</span>
            </label>
            <div class="box" id="qc-preview" hidden></div>
            <button class="primary" id="qc-import" type="button" disabled>Tạo Task QC &amp; Nạp bản nộp</button>
            <div class="box" id="qc-result" hidden></div>
            <a class="primary success" id="qc-open-job" hidden>Mở Job QC ngay</a>
          </div>
        </div>

        <div class="log" id="log" hidden></div>
      </div>
    </aside>
  `;
  document.body.appendChild(host);

  const el = (id) => shadow.getElementById(id);
  let busy = false;
  let memberBundle = null;
  let qcBundle = null;
  let qcSubmission = null;
  let currentJob = null;

  function appendLog(line) {
    const logEl = el('log');
    logEl.hidden = false;
    const ts = new Date().toLocaleTimeString('vi-VN', { hour12: false });
    logEl.textContent += `[${ts}] ${line}\n`;
    logEl.scrollTop = logEl.scrollHeight;
  }

  function clearLog() {
    el('log').textContent = '';
    el('log').hidden = true;
  }

  async function refreshUserBar() {
    const bar = el('user-bar');
    try {
      const me = await getCurrentUser();
      if (me) {
        bar.textContent = `CVAT local đã đăng nhập: ${me.username} (sẵn sàng)`;
        bar.style.color = '#0f5c37';
      } else {
        bar.textContent = 'Chưa đăng nhập CVAT local. Hãy đăng nhập trên trang CVAT trước khi nạp gói.';
        bar.style.color = '#a32016';
      }
      return me;
    } catch (err) {
      bar.textContent = `Không kết nối được API CVAT: ${err.message}`;
      bar.style.color = '#a32016';
      return null;
    }
  }

  function refreshDetectedJob() {
    currentJob = parseCurrentJobUrl();
    const label = el('job-detect');
    const btn = el('m-export');
    if (currentJob) {
      label.textContent = `Đang mở Task #${currentJob.taskId} · Job #${currentJob.jobId}.`;
      btn.disabled = busy;
    } else {
      label.textContent = 'Chưa ở trong trang Job (/tasks/.../jobs/...). Mở Job cần nộp để bật nút xuất.';
      btn.disabled = true;
    }
  }

  // Watch SPA route changes inside CVAT
  let lastPath = window.location.pathname;
  setInterval(() => {
    if (window.location.pathname !== lastPath) {
      lastPath = window.location.pathname;
      refreshDetectedJob();
    }
  }, 800);

  el('fab').addEventListener('click', () => {
    el('drawer').hidden = false;
    refreshUserBar();
    refreshDetectedJob();
  });
  el('close').addEventListener('click', () => { el('drawer').hidden = true; });

  el('tab-member').addEventListener('click', () => {
    el('tab-member').classList.add('active');
    el('tab-qc').classList.remove('active');
    el('pane-member').hidden = false;
    el('pane-qc').hidden = true;
  });
  el('tab-qc').addEventListener('click', () => {
    el('tab-qc').classList.add('active');
    el('tab-member').classList.remove('active');
    el('pane-qc').hidden = false;
    el('pane-member').hidden = true;
  });

  // Member ZIP selection
  el('m-zip').addEventListener('change', async (ev) => {
    memberBundle = null;
    el('m-import').disabled = true;
    el('m-result').hidden = true;
    el('m-open-job').hidden = true;
    const prev = el('m-preview');
    prev.hidden = true;
    const file = ev.target.files[0];
    if (!file) return;
    try {
      const info = await inspectBundleZip(await file.arrayBuffer());
      let prelabelTrackCount = 0;
      let prelabelBytes = null;
      if (info.hasPrelabel) {
        const xmlText = await info.entries.get('prelabel.xml').readText();
        const qc = analyzeCvatXml(xmlText, {
          expectedFrames: info.frameCount,
          expectedLabels: info.labelNames,
          allowEmpty: false,
        });
        if (!qc.ok) throw new Error(`prelabel.xml lỗi: ${qc.errors.join(' ')}`);
        prelabelTrackCount = qc.stats.trackCount;
        prelabelBytes = await info.entries.get('prelabel.xml').readBytes();
      }
      memberBundle = { ...info, prelabelTrackCount, prelabelBytes };
      prev.className = 'box ok';
      prev.textContent = `Gói hợp lệ: ${info.meta.assignmentId} · ${info.frameCount} ảnh · Lớp: ${info.labelNames.join(', ')} · ${info.hasPrelabel ? `Prelabel: ${prelabelTrackCount} track` : 'Nhánh Manual (không có prelabel)'}`;
      prev.hidden = false;
      el('m-import').disabled = false;
    } catch (err) {
      prev.className = 'box err';
      prev.textContent = `Gói không hợp lệ: ${err.message}`;
      prev.hidden = false;
    }
  });

  async function runImportWorkflow({ taskName, bundle, xmlBytes, expectedTrackCount, xmlFilename, resultEl, openBtn }) {
    const me = await refreshUserBar();
    if (!me) throw new Error('Bạn chưa đăng nhập CVAT local. Đăng nhập trên CVAT trước rồi thử lại.');

    appendLog(`Kiểm tra task trùng tên "${taskName}"…`);
    const existing = await findTasksByExactName(taskName);
    if (existing.length > 0) {
      const first = existing[0];
      const job = first.jobs[0];
      const href = job ? `/tasks/${first.task.id}/jobs/${job.id}` : `/tasks/${first.task.id}`;
      resultEl.className = 'box warn';
      resultEl.textContent = `Task đã tồn tại trên CVAT (Task #${first.task.id}${job ? `, Job #${job.id}` : ''}). Không tạo trùng hay ghi đè — mở lại task cũ để làm tiếp.`;
      resultEl.hidden = false;
      openBtn.href = href;
      openBtn.textContent = job ? `Mở lại Job #${job.id}` : `Mở lại Task #${first.task.id}`;
      openBtn.hidden = false;
      appendLog(`Đã tìm thấy Task #${first.task.id}; dừng an toàn để tránh trùng.`);
      return;
    }

    appendLog(`Giải nén ${bundle.frameCount} ảnh từ ZIP…`);
    const images = [];
    for (const fname of bundle.meta.frames) {
      const bytes = await bundle.entries.get(`images/${fname}`).readBytes();
      images.push({ name: fname, bytes });
    }

    appendLog(`Tạo Task "${taskName}" (${bundle.labelNames.join(', ')})…`);
    const task = await createTask({
      name: taskName,
      labels: bundle.meta.labels,
      frameCount: bundle.frameCount,
    });
    appendLog(`CVAT đã cấp Task #${task.id}. Nếu có lỗi giữa chừng, hãy kiểm tra Task này trước khi thử lại.`);

    await uploadImagesToTask(task.id, images, appendLog);
    appendLog('Đối chiếu thứ tự frame và trạng thái job trống…');
    const job = await verifyTaskAndGetJob(task.id, bundle.meta.frames);

    if (xmlBytes) {
      await importAnnotationsXml(task.id, xmlBytes, xmlFilename, appendLog);
      appendLog('Đọc lại track từ CVAT để xác minh…');
      const saved = await getJobAnnotations(job.id);
      const savedCount = (saved.tracks || []).length;
      if (expectedTrackCount !== null && savedCount !== expectedTrackCount) {
        throw new Error(`Số track đọc lại (${savedCount}) khác XML (${expectedTrackCount}). Kiểm tra Task #${task.id} thủ công, không nhập lại tự động.`);
      }
      appendLog(`Xác minh thành công: ${savedCount} track trong Job #${job.id}.`);
    } else {
      appendLog(`Nhánh Manual: Job #${job.id} sẵn sàng với ${bundle.frameCount} ảnh trống.`);
    }

    resultEl.className = 'box ok';
    resultEl.textContent = xmlBytes
      ? `Hoàn tất! Task #${task.id} / Job #${job.id}: ${bundle.frameCount} ảnh, ${expectedTrackCount} track đã xác minh.`
      : `Hoàn tất! Task #${task.id} / Job #${job.id}: ${bundle.frameCount} ảnh (Manual).`;
    resultEl.hidden = false;
    openBtn.href = `/tasks/${task.id}/jobs/${job.id}`;
    openBtn.textContent = `Mở Job #${job.id} ngay`;
    openBtn.hidden = false;
  }

  // Member import click
  el('m-import').addEventListener('click', async () => {
    if (busy || !memberBundle) return;
    busy = true;
    el('m-import').disabled = true;
    el('m-result').hidden = true;
    el('m-open-job').hidden = true;
    clearLog();
    try {
      const taskName = `Team054 | ${memberBundle.meta.assignmentId}`;
      await runImportWorkflow({
        taskName,
        bundle: memberBundle,
        xmlBytes: memberBundle.prelabelBytes,
        expectedTrackCount: memberBundle.hasPrelabel ? memberBundle.prelabelTrackCount : null,
        xmlFilename: 'prelabel.xml',
        resultEl: el('m-result'),
        openBtn: el('m-open-job'),
      });
    } catch (err) {
      el('m-result').className = 'box err';
      el('m-result').textContent = `Lỗi: ${err.message}`;
      el('m-result').hidden = false;
      appendLog(`LỖI: ${err.message}`);
    } finally {
      busy = false;
      el('m-import').disabled = !memberBundle;
      refreshDetectedJob();
    }
  });

  // Member export current job
  el('m-export').addEventListener('click', async () => {
    if (busy || !currentJob) return;
    busy = true;
    el('m-export').disabled = true;
    el('m-export-qc').hidden = true;
    clearLog();
    try {
      const me = await refreshUserBar();
      if (!me) throw new Error('Bạn chưa đăng nhập CVAT local.');
      const zipBytes = await exportJobAnnotations(currentJob.jobId, appendLog);
      const entries = parseZip(zipBytes, { maxFiles: 30, maxTotalBytes: 60 * 1024 * 1024 });
      const xmlEntry = [...entries.values()].find(e => e.name.toLowerCase().endsWith('.xml'));
      if (!xmlEntry) throw new Error('Gói xuất từ CVAT không chứa tệp XML.');
      const xmlBytes = await xmlEntry.readBytes();
      const xmlText = new TextDecoder('utf-8').decode(xmlBytes);
      const report = analyzeCvatXml(xmlText);
      renderQcSummary(el('m-export-qc'), report);
      const filename = `task-${currentJob.taskId}-job-${currentJob.jobId}-corrected.xml`;
      downloadBytes(xmlBytes, filename, 'application/xml');
      appendLog(`Đã tải xuống ${filename} (${report.stats.trackCount} track, ${report.stats.visibleBoxCount} box).`);
    } catch (err) {
      const box = el('m-export-qc');
      box.className = 'box err';
      box.textContent = `Lỗi xuất nhãn: ${err.message}`;
      box.hidden = false;
      appendLog(`LỖI: ${err.message}`);
    } finally {
      busy = false;
      refreshDetectedJob();
    }
  });

  // QC tab handlers
  function updateQcReady() {
    el('qc-import').disabled = busy || !(qcBundle && qcSubmission && qcSubmission.report.ok);
  }

  async function refreshQcPreview() {
    const prev = el('qc-preview');
    prev.hidden = true;
    if (!qcBundle && !qcSubmission) return;
    const lines = [];
    if (qcBundle) lines.push(`Gói ảnh: ${qcBundle.meta.assignmentId} (${qcBundle.frameCount} ảnh, lớp: ${qcBundle.labelNames.join(', ')})`);
    if (qcSubmission) {
      const r = qcSubmission.report;
      lines.push(`Bản nộp: ${r.stats.trackCount} track, ${r.stats.visibleBoxCount} box (${r.ok ? 'Đạt kỹ thuật' : `Lỗi: ${r.errors.join(' ')}`})`);
    }
    prev.className = `box ${qcSubmission && !qcSubmission.report.ok ? 'err' : 'ok'}`;
    prev.textContent = lines.join(' · ');
    prev.hidden = false;
  }

  el('qc-zip').addEventListener('change', async (ev) => {
    qcBundle = null;
    const f = ev.target.files[0];
    if (!f) { updateQcReady(); return; }
    try {
      qcBundle = await inspectBundleZip(await f.arrayBuffer());
      // Re-validate submission against bundle schema if already selected
      if (qcSubmission) {
        qcSubmission.report = analyzeCvatXml(qcSubmission.xmlText, {
          expectedFrames: qcBundle.frameCount,
          expectedLabels: qcBundle.labelNames,
        });
      }
      await refreshQcPreview();
    } catch (err) {
      const prev = el('qc-preview');
      prev.className = 'box err';
      prev.textContent = `Lỗi gói ảnh: ${err.message}`;
      prev.hidden = false;
    }
    updateQcReady();
  });

  el('qc-sub').addEventListener('change', async (ev) => {
    qcSubmission = null;
    const f = ev.target.files[0];
    if (!f) { updateQcReady(); return; }
    try {
      const bytes = new Uint8Array(await f.arrayBuffer());
      const res = await inspectSubmissionBytes(bytes, f.name, qcBundle ? {
        expectedFrames: qcBundle.frameCount,
        expectedLabels: qcBundle.labelNames,
      } : {});
      qcSubmission = {
        xmlText: res.xmlText,
        xmlBytes: new TextEncoder().encode(res.xmlText),
        report: res.report,
      };
      await refreshQcPreview();
    } catch (err) {
      const prev = el('qc-preview');
      prev.className = 'box err';
      prev.textContent = `Lỗi bản nộp: ${err.message}`;
      prev.hidden = false;
    }
    updateQcReady();
  });

  el('qc-import').addEventListener('click', async () => {
    if (busy || !qcBundle || !qcSubmission || !qcSubmission.report.ok) return;
    busy = true;
    updateQcReady();
    el('qc-result').hidden = true;
    el('qc-open-job').hidden = true;
    clearLog();
    try {
      const suffix = el('qc-new-rev').checked
        ? ` #${new Date().toISOString().slice(5, 16).replace(/[-:T]/g, '')}`
        : '';
      const taskName = `Team054 [QC] | ${qcBundle.meta.assignmentId}${suffix}`;
      await runImportWorkflow({
        taskName,
        bundle: qcBundle,
        xmlBytes: qcSubmission.xmlBytes,
        expectedTrackCount: qcSubmission.report.stats.trackCount,
        xmlFilename: 'submission.xml',
        resultEl: el('qc-result'),
        openBtn: el('qc-open-job'),
      });
    } catch (err) {
      el('qc-result').className = 'box err';
      el('qc-result').textContent = `Lỗi: ${err.message}`;
      el('qc-result').hidden = false;
      appendLog(`LỖI: ${err.message}`);
    } finally {
      busy = false;
      updateQcReady();
    }
  });
}
