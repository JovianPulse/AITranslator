// 愛翻譯（AI 翻譯） — 自寫最小 QR Code 產生器（byte mode、EC level M、版本 1–10）
// 用途：Bilibili QR 掃碼登入在本機畫 QR，不把登入 URL 送第三方 QR 服務。
// 固定 mask 2（格式資訊照規格計算，任何 mask 皆合法）；不做最佳 mask 評分。
"use strict";
(function (root) {
  // [ecPerBlock, [[blocks, dataPerBlock], ...]] EC level M
  const EC_TABLE = {
    1: [10, [[1, 16]]], 2: [16, [[1, 28]]], 3: [26, [[1, 44]]],
    4: [18, [[2, 32]]], 5: [24, [[2, 43]]], 6: [16, [[4, 27]]],
    7: [18, [[4, 31]]], 8: [22, [[2, 38], [2, 39]]],
    9: [22, [[3, 36], [2, 37]]], 10: [26, [[4, 43], [1, 44]]]
  };
  const ALIGN = { 1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30],
                  6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50] };
  const REMAINDER = { 1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0 };
  const VERSION_INFO = { 7: 0x07C94, 8: 0x085BC, 9: 0x09A99, 10: 0x0A4D3 };
  const MASK = 2;

  // GF(256) primitive 0x11D
  const EXP = new Array(512), LOG = new Array(256);
  (function () {
    let x = 1;
    for (let i = 0; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 0x100) x ^= 0x11D; }
    for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  })();
  const gfMul = (a, b) => (a && b) ? EXP[LOG[a] + LOG[b]] : 0;

  function rsDivisor(degree) {
    const result = new Array(degree).fill(0);
    result[degree - 1] = 1;
    let root = 1;
    for (let i = 0; i < degree; i++) {
      for (let j = 0; j < result.length; j++) {
        result[j] = gfMul(result[j], root);
        if (j + 1 < result.length) result[j] ^= result[j + 1];
      }
      root = gfMul(root, 0x02);
    }
    return result;
  }
  function rsRemainder(data, divisor) {
    const result = new Array(divisor.length).fill(0);
    for (const b of data) {
      const factor = b ^ result.shift();
      result.push(0);
      divisor.forEach((coef, i) => { result[i] ^= gfMul(coef, factor); });
    }
    return result;
  }

  function dataCapacity(version) {
    return EC_TABLE[version][1].reduce((n, [blocks, per]) => n + blocks * per, 0);
  }
  function encodeDataCodewords(bytes, version) {
    const capacity = dataCapacity(version);
    const bits = [];
    const push = (val, len) => { for (let i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1); };
    push(0x4, 4); // byte mode
    push(bytes.length, version >= 10 ? 16 : 8);
    bytes.forEach((b) => push(b, 8));
    const capBits = capacity * 8;
    if (bits.length > capBits) throw new Error("QR 內容太長（版本 " + version + " 容量不足）");
    push(0, Math.min(4, capBits - bits.length)); // terminator
    while (bits.length % 8) bits.push(0);
    const out = [];
    for (let i = 0; i < bits.length; i += 8)
      out.push(bits.slice(i, i + 8).reduce((n, bit) => (n << 1) | bit, 0));
    for (let pad = 0xEC; out.length < capacity; pad ^= 0xEC ^ 0x11) out.push(pad);
    return out;
  }
  function interleave(data, version) {
    const [ecPerBlock, groups] = EC_TABLE[version];
    const divisor = rsDivisor(ecPerBlock);
    const blocks = [];
    let off = 0;
    for (const [count, per] of groups) {
      for (let i = 0; i < count; i++) {
        const chunk = data.slice(off, off + per); off += per;
        blocks.push({ data: chunk, ec: rsRemainder(chunk, divisor) });
      }
    }
    const out = [];
    const maxData = Math.max(...blocks.map((b) => b.data.length));
    for (let i = 0; i < maxData; i++)
      for (const b of blocks) if (i < b.data.length) out.push(b.data[i]);
    for (let i = 0; i < ecPerBlock; i++)
      for (const b of blocks) out.push(b.ec[i]);
    return out;
  }

  function formatBits() {
    const data = (0b00 << 3) | MASK; // EC M indicator 00
    let rem = data;
    for (let i = 0; i < 10; i++) rem = (rem << 1) ^ (((rem >>> 9) & 1) * 0x537);
    return ((data << 10) | rem) ^ 0x5412;
  }

  function makeMatrix(version, codewords) {
    const size = version * 4 + 17;
    const mod = Array.from({ length: size }, () => new Array(size).fill(null));
    const set = (x, y, v) => { if (x >= 0 && x < size && y >= 0 && y < size) mod[y][x] = v; };
    // timing
    for (let i = 0; i < size; i++) {
      if (mod[6][i] === null) mod[6][i] = i % 2 === 0;
      if (mod[i][6] === null) mod[i][6] = i % 2 === 0;
    }
    // finder patterns + separators
    const finder = (cx, cy) => {
      for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
        const d = Math.max(Math.abs(dx), Math.abs(dy));
        set(cx + dx, cy + dy, d !== 2 && d !== 4);
      }
    };
    finder(3, 3); finder(size - 4, 3); finder(3, size - 4);
    // alignment patterns
    const centers = ALIGN[version];
    for (const cy of centers) for (const cx of centers) {
      if (mod[cy][cx] !== null) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++)
        set(cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
    // reserve format info areas (fill later) + dark module
    const reserve = (x, y) => { if (mod[y][x] === null) mod[y][x] = false; };
    for (let i = 0; i < 9; i++) { reserve(8, i); reserve(i, 8); }
    for (let i = 0; i < 8; i++) { reserve(size - 1 - i, 8); reserve(8, size - 1 - i); }
    mod[size - 8][8] = true; // dark module
    // version info
    if (version >= 7) {
      const bits = VERSION_INFO[version];
      for (let i = 0; i < 18; i++) {
        const bit = ((bits >>> i) & 1) === 1;
        mod[Math.floor(i / 3)][size - 11 + (i % 3)] = bit;
        mod[size - 11 + (i % 3)][Math.floor(i / 3)] = bit;
      }
    }
    // data placement zigzag from bottom-right, skipping column 6
    const bits = [];
    codewords.forEach((b) => { for (let i = 7; i >= 0; i--) bits.push((b >>> i) & 1); });
    for (let i = 0; i < REMAINDER[version]; i++) bits.push(0);
    let idx = 0, upward = true;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert++) {
        const y = upward ? size - 1 - vert : vert;
        for (let j = 0; j < 2; j++) {
          const x = right - j;
          if (mod[y][x] !== null) continue;
          let bit = idx < bits.length ? bits[idx++] === 1 : false;
          if (x % 3 === 0) bit = !bit; // mask 2: column % 3 == 0
          mod[y][x] = bit;
        }
      }
      upward = !upward;
    }
    // format info
    const fmt = formatBits();
    const getBit = (i) => ((fmt >>> i) & 1) === 1;
    for (let i = 0; i <= 5; i++) mod[i][8] = getBit(i);
    mod[7][8] = getBit(6); mod[8][8] = getBit(7); mod[8][7] = getBit(8);
    for (let i = 9; i < 15; i++) mod[8][14 - i] = getBit(i);
    for (let i = 0; i < 8; i++) mod[8][size - 1 - i] = getBit(i);
    for (let i = 8; i < 15; i++) mod[size - 15 + i][8] = getBit(i);
    mod[size - 8][8] = true;
    return mod;
  }

  function encodeText(text) {
    const bytes = Array.from(new TextEncoder().encode(String(text || "")));
    for (let version = 1; version <= 10; version++) {
      const headerBits = 4 + (version >= 10 ? 16 : 8);
      if (headerBits + bytes.length * 8 <= dataCapacity(version) * 8) {
        const data = encodeDataCodewords(bytes, version);
        return { version, size: version * 4 + 17,
                 modules: makeMatrix(version, interleave(data, version)) };
      }
    }
    throw new Error("QR 內容太長（超過版本 10-M 容量）");
  }
  function drawToCanvas(canvas, text, scale) {
    const qr = encodeText(text);
    const quiet = 4, s = scale || 6;
    canvas.width = canvas.height = (qr.size + quiet * 2) * s;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000";
    qr.modules.forEach((row, y) => row.forEach((dark, x) => {
      if (dark) ctx.fillRect((x + quiet) * s, (y + quiet) * s, s, s);
    }));
    return qr;
  }

  const apiObj = { encodeText, drawToCanvas, _dataCapacity: dataCapacity,
                   _encodeDataCodewords: encodeDataCodewords, _formatBits: formatBits };
  root.AiltQr = apiObj;
  if (typeof module !== "undefined" && module.exports) module.exports = apiObj;
})(typeof globalThis !== "undefined" ? globalThis : this);
