// Auto-QC technical validator for CVAT for video 1.1 XML/ZIP submissions.
// Pure JS (no DOMParser dependency) so it runs identically in Web, Extension, and Node tests.

import { parseZip } from './zip.mjs';

function parseAttrs(raw) {
  const attrs = {};
  const re = /([A-Za-z_][\w:.-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
  let match;
  while ((match = re.exec(raw)) !== null) {
    attrs[match[1]] = match[2] ?? match[3] ?? '';
  }
  return attrs;
}

function readTagText(xml, tagName) {
  const re = new RegExp(`<${tagName}(?:\\s[^>]*)?>\\s*([^<]*)\\s*</${tagName}>`, 'i');
  const m = xml.match(re);
  return m ? m[1].trim() : null;
}

export function analyzeCvatXml(xmlText, options = {}) {
  const {
    expectedFrames = null,
    expectedLabels = null,
    allowEmpty = false,
    longGapThreshold = 5,
  } = options;

  const errors = [];
  const warnings = [];
  const stats = {
    totalFrames: 0,
    trackCount: 0,
    visibleBoxCount: 0,
    outsideMarkers: 0,
    framesWithBoxes: 0,
    labelsFound: [],
    shortTrackCount: 0,
    longGapCount: 0,
  };

  if (typeof xmlText !== 'string' || !xmlText.trim()) {
    return { ok: false, errors: ['Nội dung XML rỗng.'], warnings, stats, checkedAt: new Date().toISOString() };
  }
  if (/<!\s*(?:DOCTYPE|ENTITY)/i.test(xmlText) || xmlText.includes('\0')) {
    return { ok: false, errors: ['XML chứa cấu trúc không được phép (DOCTYPE/ENTITY/NUL).'], warnings, stats, checkedAt: new Date().toISOString() };
  }
  if (!/^\s*(?:<\?xml[^?]*\?>\s*)?<annotations(?:\s|>)/.test(xmlText) || !/<\/annotations>\s*$/.test(xmlText)) {
    return { ok: false, errors: ['File không đúng định dạng CVAT 1.1 XML (<annotations>...</annotations>).'], warnings, stats, checkedAt: new Date().toISOString() };
  }

  const sizeText = readTagText(xmlText, 'size');
  const parsedSize = sizeText !== null && /^\d+$/.test(sizeText) ? Number(sizeText) : null;
  const widthText = readTagText(xmlText, 'width');
  const heightText = readTagText(xmlText, 'height');
  const imgWidth = widthText && /^\d+$/.test(widthText) ? Number(widthText) : null;
  const imgHeight = heightText && /^\d+$/.test(heightText) ? Number(heightText) : null;

  if (expectedFrames !== null && parsedSize !== null && parsedSize !== expectedFrames) {
    errors.push(`Số frame trong XML (${parsedSize}) không khớp gói gốc (${expectedFrames}).`);
  }
  const totalFrames = expectedFrames ?? parsedSize ?? 0;
  stats.totalFrames = totalFrames;

  if (/<image\b[^>]*>/.test(xmlText)) {
    warnings.push('File có thẻ <image> (định dạng ảnh tĩnh) thay vì chỉ dùng <track> (CVAT for video 1.1).');
  }

  const allowedLabelSet = Array.isArray(expectedLabels) && expectedLabels.length
    ? new Set(expectedLabels)
    : null;

  const trackRe = /<track\b([^>]*)>([\s\S]*?)<\/track>/g;
  const boxRe = /<box\b([^>]*?)(?:\/>|>[\s\S]*?<\/box>)/g;
  const labelsFound = new Set();
  const framesWithBoxes = new Set();
  const trackIds = new Set();

  let trackMatch;
  let invalidCoordsCount = 0;
  let outOfBoundsFrameCount = 0;
  let duplicateFrameCount = 0;
  let unknownLabels = new Set();

  while ((trackMatch = trackRe.exec(xmlText)) !== null) {
    const tAttrs = parseAttrs(trackMatch[1]);
    const trackId = tAttrs.id ?? String(stats.trackCount);
    const label = (tAttrs.label || '').trim();
    if (!label) {
      errors.push(`Track ${trackId} thiếu tên nhãn (label).`);
      continue;
    }
    if (trackIds.has(trackId)) {
      errors.push(`Trùng track id="${trackId}" trong XML.`);
    }
    trackIds.add(trackId);
    labelsFound.add(label);
    if (allowedLabelSet && !allowedLabelSet.has(label)) {
      unknownLabels.add(label);
    }

    const boxes = [];
    const seenFrames = new Set();
    let boxMatch;
    boxRe.lastIndex = 0;
    while ((boxMatch = boxRe.exec(trackMatch[2])) !== null) {
      const b = parseAttrs(boxMatch[1]);
      const frame = Number(b.frame);
      const outside = b.outside === '1' || b.outside === 'true';
      const xtl = Number(b.xtl);
      const ytl = Number(b.ytl);
      const xbr = Number(b.xbr);
      const ybr = Number(b.ybr);

      if (!Number.isInteger(frame) || frame < 0 || (totalFrames > 0 && frame >= totalFrames)) {
        outOfBoundsFrameCount++;
      }
      if (seenFrames.has(frame)) duplicateFrameCount++;
      seenFrames.add(frame);

      const coordsInvalid = !Number.isFinite(xtl) || !Number.isFinite(ytl) ||
        !Number.isFinite(xbr) || !Number.isFinite(ybr) ||
        xtl >= xbr || ytl >= ybr || xtl < -1 || ytl < -1 ||
        (imgWidth !== null && xbr > imgWidth + 1) ||
        (imgHeight !== null && ybr > imgHeight + 1);
      if (coordsInvalid) invalidCoordsCount++;

      boxes.push({ frame, outside });
      if (outside) {
        stats.outsideMarkers++;
      } else {
        stats.visibleBoxCount++;
        framesWithBoxes.add(frame);
      }
    }

    if (!boxes.length) {
      errors.push(`Track ${trackId} không chứa box nào.`);
      continue;
    }

    boxes.sort((a, b) => a.frame - b.frame);
    const visibleInTrack = boxes.filter(b => !b.outside).length;
    if (visibleInTrack > 0 && visibleInTrack <= 2) {
      stats.shortTrackCount++;
    }
    for (let i = 0; i + 1 < boxes.length; i++) {
      const cur = boxes[i];
      const next = boxes[i + 1];
      if (!cur.outside && !next.outside && next.frame - cur.frame > longGapThreshold) {
        stats.longGapCount++;
      }
    }
    stats.trackCount++;
  }

  stats.framesWithBoxes = framesWithBoxes.size;
  stats.labelsFound = [...labelsFound].sort();

  if (stats.trackCount === 0 && !allowEmpty) {
    errors.push('File nộp không có track nào (0 track). Kiểm tra xem bạn đã bấm Save (Ctrl+S) trên CVAT trước khi xuất chưa.');
  }
  if (unknownLabels.size > 0) {
    errors.push(`Nhãn không thuộc schema của job: ${[...unknownLabels].join(', ')}.`);
  }
  if (outOfBoundsFrameCount > 0) {
    errors.push(`Có ${outOfBoundsFrameCount} box nằm ngoài phạm vi frame hợp lệ.`);
  }
  if (duplicateFrameCount > 0) {
    errors.push(`Có ${duplicateFrameCount} cặp (track, frame) bị trùng lặp.`);
  }
  if (invalidCoordsCount > 0) {
    errors.push(`Có ${invalidCoordsCount} box có tọa độ không hợp lệ hoặc vượt khung ảnh.`);
  }

  if (stats.shortTrackCount > 0) {
    warnings.push(`Có ${stats.shortTrackCount} track rất ngắn (≤ 2 keyframe hiển thị) — QC nên rà lại xem có box rác không.`);
  }
  if (stats.longGapCount > 0) {
    warnings.push(`Phát hiện ${stats.longGapCount} khoảng nhảy > ${longGapThreshold} frame giữa 2 keyframe bật (outside=0) — kiểm tra nguy cơ quên đặt outside="1" gây nội suy ảo.`);
  }
  if (totalFrames >= 20 && stats.framesWithBoxes > 0 && stats.framesWithBoxes / totalFrames < 0.15) {
    warnings.push(`Chỉ có ${stats.framesWithBoxes}/${totalFrames} frame chứa keyframe hiển thị — kiểm tra xem có bị thiếu đoạn nào không.`);
  }

  return {
    ok: errors.length === 0,
    errors,
    warnings,
    stats,
    checkedAt: new Date().toISOString(),
  };
}

export async function inspectSubmissionBytes(bytes, filename, options = {}) {
  const lower = String(filename || '').toLowerCase();
  let xmlText;
  if (lower.endsWith('.zip')) {
    const entries = parseZip(bytes, { maxFiles: 50, maxTotalBytes: 60 * 1024 * 1024 });
    const xmlEntry = [...entries.values()].find(e => e.name.toLowerCase().endsWith('.xml'));
    if (!xmlEntry) {
      throw new Error('File ZIP nộp không chứa tệp .xml nào bên trong.');
    }
    xmlText = await xmlEntry.readText();
  } else if (lower.endsWith('.xml')) {
    xmlText = new TextDecoder('utf-8').decode(bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes));
  } else {
    throw new Error('Chỉ nhận tệp bản sửa định dạng .xml hoặc .zip.');
  }
  const report = analyzeCvatXml(xmlText, options);
  return { xmlText, report };
}
