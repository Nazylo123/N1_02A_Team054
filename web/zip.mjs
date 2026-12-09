// Zero-dependency ZIP reader using native DecompressionStream('deflate-raw').
// Works in Chrome/Edge MV3, modern browsers, and Node.js 18+.

const EOCD_SIG = 0x06054b50;
const CD_SIG = 0x02014b50;
const LFH_SIG = 0x04034b50;
const textDecoder = new TextDecoder('utf-8', { fatal: false });

function toUint8Array(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  throw new Error('Dữ liệu ZIP không hợp lệ.');
}

async function inflateRaw(compressed) {
  if (typeof DecompressionStream === 'undefined') {
    throw new Error('Trình duyệt không hỗ trợ DecompressionStream để giải nén ZIP.');
  }
  const ds = new DecompressionStream('deflate-raw');
  const writer = ds.writable.getWriter();
  const writePromise = writer.write(compressed).then(() => writer.close());
  const reader = ds.readable.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      chunks.push(value);
      total += value.byteLength;
    }
    await writePromise;
  } finally {
    reader.releaseLock();
  }
  const out = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    out.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return out;
}

function validateEntryPath(name) {
  if (!name || /[\x00-\x1f\\]/.test(name) || name.startsWith('/') || name.includes('..')) {
    throw new Error(`Đường dẫn không an toàn trong ZIP: ${name}`);
  }
}

export function parseZip(input, { maxFiles = 600, maxTotalBytes = 260 * 1024 * 1024 } = {}) {
  const bytes = toUint8Array(input);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.byteLength < 22) throw new Error('File không phải định dạng ZIP hợp lệ.');

  const minEocd = Math.max(0, bytes.byteLength - 65557);
  let eocdOffset = -1;
  for (let i = bytes.byteLength - 22; i >= minEocd; i--) {
    if (view.getUint32(i, true) === EOCD_SIG) {
      const commentLen = view.getUint16(i + 20, true);
      if (i + 22 + commentLen === bytes.byteLength) {
        eocdOffset = i;
        break;
      }
    }
  }
  if (eocdOffset < 0) throw new Error('Không tìm thấy cấu trúc cuối file ZIP (EOCD).');

  const entryCount = view.getUint16(eocdOffset + 10, true);
  const cdSize = view.getUint32(eocdOffset + 12, true);
  const cdOffset = view.getUint32(eocdOffset + 16, true);
  if (entryCount === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) {
    throw new Error('Không hỗ trợ file ZIP64.');
  }
  if (entryCount > maxFiles) {
    throw new Error(`Gói ZIP chứa quá nhiều tệp (${entryCount} > ${maxFiles}).`);
  }
  if (cdOffset + cdSize > eocdOffset) {
    throw new Error('Bảng mục lục ZIP bị lỗi hoặc không đầy đủ.');
  }

  const entries = new Map();
  let cursor = cdOffset;
  let totalUncompressed = 0;

  for (let i = 0; i < entryCount; i++) {
    if (cursor + 46 > cdOffset + cdSize || view.getUint32(cursor, true) !== CD_SIG) {
      throw new Error('Mục lục ZIP bị hỏng.');
    }
    const method = view.getUint16(cursor + 10, true);
    const compressedSize = view.getUint32(cursor + 20, true);
    const uncompressedSize = view.getUint32(cursor + 24, true);
    const nameLen = view.getUint16(cursor + 28, true);
    const extraLen = view.getUint16(cursor + 30, true);
    const commentLen = view.getUint16(cursor + 32, true);
    const localHeaderOffset = view.getUint32(cursor + 42, true);
    const name = textDecoder.decode(bytes.subarray(cursor + 46, cursor + 46 + nameLen));
    cursor += 46 + nameLen + extraLen + commentLen;

    if (name.endsWith('/')) continue;
    validateEntryPath(name);
    if (entries.has(name)) throw new Error(`ZIP có tệp trùng tên: ${name}`);
    totalUncompressed += uncompressedSize;
    if (totalUncompressed > maxTotalBytes) {
      throw new Error('Dung lượng giải nén ZIP vượt quá giới hạn an toàn.');
    }

    const entry = {
      name,
      method,
      compressedSize,
      uncompressedSize,
      async readBytes() {
        if (localHeaderOffset + 30 > bytes.byteLength || view.getUint32(localHeaderOffset, true) !== LFH_SIG) {
          throw new Error(`Header tệp trong ZIP bị hỏng: ${name}`);
        }
        const lNameLen = view.getUint16(localHeaderOffset + 26, true);
        const lExtraLen = view.getUint16(localHeaderOffset + 28, true);
        const dataStart = localHeaderOffset + 30 + lNameLen + lExtraLen;
        const dataEnd = dataStart + compressedSize;
        if (dataEnd > bytes.byteLength) throw new Error(`Dữ liệu tệp bị cắt cụt: ${name}`);
        const slice = bytes.subarray(dataStart, dataEnd);
        let out;
        if (method === 0) out = new Uint8Array(slice);
        else if (method === 8) out = await inflateRaw(slice);
        else throw new Error(`Phương thức nén ZIP (${method}) không được hỗ trợ cho ${name}.`);
        if (out.byteLength !== uncompressedSize) {
          throw new Error(`Kích thước giải nén không khớp cho ${name}.`);
        }
        return out;
      },
      async readText() {
        return textDecoder.decode(await this.readBytes());
      },
    };
    entries.set(name, entry);
  }
  return entries;
}

const ASSIGNMENT_RE = /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$/;
const IMAGE_RE = /^[A-Za-z0-9._-]+\.(?:jpg|jpeg|png)$/i;

export async function inspectBundleZip(input) {
  const entries = parseZip(input);
  const manifestEntry = entries.get('assignment.json');
  if (!manifestEntry) {
    throw new Error('Gói ZIP thiếu assignment.json. Hãy đóng gói bằng src/pack_bundle.py.');
  }
  let meta;
  try {
    meta = JSON.parse(await manifestEntry.readText());
  } catch {
    throw new Error('assignment.json không phải JSON hợp lệ.');
  }

  if (!meta || ![1, 2].includes(meta.version)) {
    throw new Error('Phiên bản assignment.json không được hỗ trợ.');
  }
  if (typeof meta.assignmentId !== 'string' || !ASSIGNMENT_RE.test(meta.assignmentId)) {
    throw new Error('assignmentId trong assignment.json không hợp lệ.');
  }
  if (!Array.isArray(meta.labels) || !meta.labels.length ||
      meta.labels.some(l => !l || typeof l.name !== 'string' || !l.name.trim())) {
    throw new Error('Danh sách labels trong assignment.json không hợp lệ.');
  }
  if (!Array.isArray(meta.frames) || meta.frames.length < 1 || meta.frames.length > 500) {
    throw new Error('Danh sách frames phải có từ 1 đến 500 ảnh.');
  }
  const uniqueFrames = [...new Set(meta.frames)].sort();
  if (meta.frames.length !== uniqueFrames.length ||
      meta.frames.some((f, idx) => typeof f !== 'string' || !IMAGE_RE.test(f) || f !== uniqueFrames[idx])) {
    throw new Error('Thứ tự frames trong assignment.json phải duy nhất và sắp xếp tăng dần.');
  }

  for (const frame of meta.frames) {
    if (!entries.has(`images/${frame}`)) {
      throw new Error(`Gói ZIP thiếu ảnh images/${frame}.`);
    }
  }

  const allowedKeys = new Set(['assignment.json', ...meta.frames.map(f => `images/${f}`)]);
  const hasPrelabel = entries.has('prelabel.xml');
  if (hasPrelabel) allowedKeys.add('prelabel.xml');
  for (const key of entries.keys()) {
    if (!allowedKeys.has(key)) {
      throw new Error(`Gói ZIP chứa tệp lạ không nằm trong manifest: ${key}`);
    }
  }

  const mode = meta.mode || (hasPrelabel ? 'ai_assisted' : 'manual');
  return {
    meta: { ...meta, mode },
    entries,
    hasPrelabel,
    frameCount: meta.frames.length,
    labelNames: meta.labels.map(l => l.name),
  };
}
