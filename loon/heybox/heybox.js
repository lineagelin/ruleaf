/* 小黑盒 · Loon 脚本
 * 基于 Cansiny0320 适配 Loon
 * 上游来源：https://github.com/Cansiny0320/heybox-daily/blob/main/src/tasks.ts
 * 参考来源：https://github.com/huututu939/heybox-checkin/blob/main/app/src/main/java/com/heybox/checkin/core/HeyboxSign.kt
 * 配合 heybox.plugin 使用。支持多账号与本地离线签名。
 */
var HB_NAME = "小黑盒";
var HB_STORE = "heybox_loon_auth_v1";
var HB_STATE = "heybox_loon_state_v1";
var HB_DIGEST = "ruleaf_checkin_heybox_v1";
var HB_API_BASE = "https://api.xiaoheihe.cn";
var HB_DATA_BASE = "https://data.xiaoheihe.cn";
var HB_APP_VERSION = "1.3.402";
var HB_APP_BUILD = "1155";
var HB_SHADER_VERSION = "14";
var HB_DEFAULT_OS_VER = "14";
var HB_DEFAULT_MODEL = "PKJ110";
var HB_DEFAULT_DW = "360";
var HB_NATIVE_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko) Chrome/41.0.2272.118 Safari/537.36 ApiMaxJia/1.0";
var HB_NATIVE_REF = "http://api.maxjia.com/";
var HB_WEB_VERSION = "999.0.4";
var HB_WEB_ALPHA = "AB45STUVWZEFGJ6CH01D237IXYPQRKLMN89";
var HB_NONCE_ALPHA = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
var HB_SHARE_IDS = ["1", "19", "31"];
var HB_SHARE_NAMES = { "1": "分享帖子", "19": "分享游戏", "31": "分享评价" };
var HB_RSA_N_B64URL = "2YI1cAIik42eeZxvpluq900lOBArzWKgzCEv24Qo9kGh-RiPymW9kwafggb1I_UixZ5iUNJMx8x6BmQkPPFXrwn3xeyXjxhfXJikKqLZX0ym1eKMVeYi8-yUhum_1YOwF7a06JTbVrGvB4gdLSNGApWGkJTl5uFMS3ksUMEhRE8";

var HB_U64_MASK = BigInt("0xffffffffffffffff");
var HB_IV512 = [
  BigInt("0x6a09e667f3bcc908"), BigInt("0xbb67ae8584caa73b"),
  BigInt("0x3c6ef372fe94f82b"), BigInt("0xa54ff53a5f1d36f1"),
  BigInt("0x510e527fade682d1"), BigInt("0x9b05688c2b3e6c1f"),
  BigInt("0x1f83d9abfb41bd6b"), BigInt("0x5be0cd19137e2179")
];

var HB_K512_STD = [
  BigInt("0x428a2f98d728ae22"), BigInt("0x7137449123ef65cd"), BigInt("0xb5c0fbcfec4d3b2f"), BigInt("0xe9b5dba58189dbbc"),
  BigInt("0x3956c25bf348b538"), BigInt("0x59f111f1b605d019"), BigInt("0x923f82a4af194f9b"), BigInt("0xab1c5ed5da6d8118"),
  BigInt("0xd807aa98a3030242"), BigInt("0x12835b0145706fbe"), BigInt("0x243185be4ee4b28c"), BigInt("0x550c7dc3d5ffb4e2"),
  BigInt("0x72be5d74f27b896f"), BigInt("0x80deb1fe3b1696b1"), BigInt("0x9bdc06a725c71235"), BigInt("0xc19bf174cf692694"),
  BigInt("0xe49b69c19ef14ad2"), BigInt("0xefbe4786384f25e3"), BigInt("0x0fc19dc68b8cd5b5"), BigInt("0x240ca1cc77ac9c65"),
  BigInt("0x2de92c6f592b0275"), BigInt("0x4a7484aa6ea6e483"), BigInt("0x5cb0a9dcbd41fbd4"), BigInt("0x76f988da831153b5"),
  BigInt("0x983e5152ee66dfab"), BigInt("0xa831c66d2db43210"), BigInt("0xb00327c898fb213f"), BigInt("0xbf597fc7beef0ee4"),
  BigInt("0xc6e00bf33da88fc2"), BigInt("0xd5a79147930aa725"), BigInt("0x06ca6351e003826f"), BigInt("0x142929670a0e6e70"),
  BigInt("0x27b70a8546d22ffc"), BigInt("0x2e1b21385c26c926"), BigInt("0x4d2c6dfc5ac42aed"), BigInt("0x53380d139d95b3df"),
  BigInt("0x650a73548baf63de"), BigInt("0x766a0abb3c77b2a8"), BigInt("0x81c2c92e47edaee6"), BigInt("0x92722c851482353b"),
  BigInt("0xa2bfe8a14cf10364"), BigInt("0xa81a664bbc423001"), BigInt("0xc24b8b70d0f89791"), BigInt("0xc76c51a30654be30"),
  BigInt("0xd192e819d6ef5218"), BigInt("0xd69906245565a910"), BigInt("0xf40e35855771202a"), BigInt("0x106aa07032bbd1b8"),
  BigInt("0x19a4c116b8d2d0c8"), BigInt("0x1e376c085141ab53"), BigInt("0x2748774cdf8eeb99"), BigInt("0x34b0bcb5e19b48a8"),
  BigInt("0x391c0cb3c5c95a63"), BigInt("0x4ed8aa4ae3418acb"), BigInt("0x5b9cca4f7763e373"), BigInt("0x682e6ff3d6b2b8a3"),
  BigInt("0x748f82ee5defb2fc"), BigInt("0x78a5636f43172f60"), BigInt("0x84c87814a1f0ab72"), BigInt("0x8cc702081a6439ec"),
  BigInt("0x90befffa23631e28"), BigInt("0xa4506cebde82bde9"), BigInt("0xbef9a3f7b2c67915"), BigInt("0xc67178f2e372532b"),
  BigInt("0xca273eceea26619c"), BigInt("0xd186b8c721c0c207"), BigInt("0xeada7dd6cde0eb1e"), BigInt("0xf57d4f7fee6ed178"),
  BigInt("0x06f067aa72176fba"), BigInt("0x0a637dc5a2c898a6"), BigInt("0x113f9804bef90dae"), BigInt("0x1b710b35131c471b"),
  BigInt("0x28db77f523047d84"), BigInt("0x32caab7b40c72493"), BigInt("0x3c9ebe0a15c9bebc"), BigInt("0x431d67c49c100d4c"),
  BigInt("0x4cc5d4becb3e42b6"), BigInt("0x597f299cfc657e2a"), BigInt("0x5fcb6fab3ad6faec"), BigInt("0x6c44198c4a475817")
];

var HB_K512_CUSTOM = HB_K512_STD.slice(0, 60).concat([
  BigInt("0x7ba0ea2d98160007"), BigInt("0x7eabf2d0c21f964a"), BigInt("0x8dbe8d038b409545"), BigInt("0x90bb1721582e8285"),
  BigInt("0x99a2ad45936d4e61"), BigInt("0x9f86e289fe03e73a"), BigInt("0xa84c4472faa9a82f"), BigInt("0xb3df34fce89e0532"),
  BigInt("0xb99bb8d7b173534f"), BigInt("0xbc76cbab1aea1f9c"), BigInt("0xc226a69a780f3cc3"), BigInt("0xd304f19aa233957d"),
  BigInt("0xde1be20a212129dd"), BigInt("0xe39bb43755141950"), BigInt("0xee84927cea48ddd2"), BigInt("0xf3edd2773c523b67"),
  BigInt("0xfbfdfe53a8d32f2a"), BigInt("0x0bee2c7ab77e9e25"), BigInt("0x0e90181cf1b09e56"), BigInt("0x25f57204c725bed8")
]);

function hbRor64(x, bits) {
  return ((x >> BigInt(bits)) | (x << BigInt(64 - bits))) & HB_U64_MASK;
}

var HB_SHA_STD = {
  S0: function (x) { return hbRor64(x, 28) ^ hbRor64(x, 34) ^ hbRor64(x, 39); },
  S1: function (x) { return hbRor64(x, 14) ^ hbRor64(x, 18) ^ hbRor64(x, 41); },
  s0: function (x) { return hbRor64(x, 1) ^ hbRor64(x, 8) ^ (x >> BigInt(7)); },
  s1: function (x) { return hbRor64(x, 19) ^ hbRor64(x, 61) ^ (x >> BigInt(6)); },
  ch: function (x, y, z) { return (x & y) ^ ((HB_U64_MASK ^ x) & z); },
  maj: function (x, y, z) { return (x & y) ^ (x & z) ^ (y & z); }
};

var HB_SHA_CUSTOM = {
  S0: function (x) { return hbRor64(x, 21) ^ hbRor64(x, 31) ^ hbRor64(x, 39); },
  S1: function (x) { return hbRor64(x, 14) ^ hbRor64(x, 18) ^ hbRor64(x, 41); },
  s0: function (x) { return hbRor64(x, 1) ^ hbRor64(x, 8) ^ (x >> BigInt(7)); },
  s1: function (x) { return hbRor64(x, 38) ^ hbRor64(x, 55) ^ (x >> BigInt(6)); },
  ch: function (x, y, z) { return (x & (y ^ z)) ^ y; },
  maj: function (x, y, z) { return (x & (y | z)) | (y & z); }
};

function hbUtf8Bytes(str) {
  var s = String(str);
  var out = [];
  for (var i = 0; i < s.length; i++) {
    var c = s.charCodeAt(i);
    if (c < 0x80) {
      out.push(c);
    } else if (c < 0x800) {
      out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
    } else if (c < 0xd800 || c >= 0xe000) {
      out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    } else {
      i++;
      c = 0x10000 + (((c & 0x3ff) << 10) | (s.charCodeAt(i) & 0x3ff));
      out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 0x3f), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    }
  }
  return new Uint8Array(out);
}

var HB_HKEY_KEY = hbUtf8Bytes("LFEJGJJOKCEHODNMNFIKKONFBKIHJFKB");

function hbU64From(bytes, off) {
  var v = BigInt(0);
  for (var i = 0; i < 8; i++) v = (v << BigInt(8)) | BigInt(bytes[off + i]);
  return v;
}

function hbU64To(bytes, off, v) {
  for (var i = 7; i >= 0; i--) {
    bytes[off + i] = Number(v & BigInt(255));
    v = v >> BigInt(8);
  }
}

function hbSha512Core(data, F, K) {
  var len = data.length;
  var size = Math.ceil((len + 1 + 16) / 128) * 128;
  var padded = new Uint8Array(size);
  padded.set(data);
  padded[len] = 0x80;
  var bits = BigInt(len) * BigInt(8);
  hbU64To(padded, size - 16, bits >> BigInt(64));
  hbU64To(padded, size - 8, bits & HB_U64_MASK);

  var h = HB_IV512.slice();
  var W = new Array(80);
  for (var off = 0; off < size; off += 128) {
    for (var i = 0; i < 16; i++) W[i] = hbU64From(padded, off + i * 8);
    for (i = 16; i < 80; i++) {
      W[i] = (F.s1(W[i - 2]) + W[i - 7] + F.s0(W[i - 15]) + W[i - 16]) & HB_U64_MASK;
    }
    var a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
    for (i = 0; i < 80; i++) {
      var t1 = (hh + F.S1(e) + F.ch(e, f, g) + K[i] + W[i]) & HB_U64_MASK;
      var t2 = (F.S0(a) + F.maj(a, b, c)) & HB_U64_MASK;
      hh = g; g = f; f = e; e = (d + t1) & HB_U64_MASK;
      d = c; c = b; b = a; a = (t1 + t2) & HB_U64_MASK;
    }
    h[0] = (h[0] + a) & HB_U64_MASK; h[1] = (h[1] + b) & HB_U64_MASK;
    h[2] = (h[2] + c) & HB_U64_MASK; h[3] = (h[3] + d) & HB_U64_MASK;
    h[4] = (h[4] + e) & HB_U64_MASK; h[5] = (h[5] + f) & HB_U64_MASK;
    h[6] = (h[6] + g) & HB_U64_MASK; h[7] = (h[7] + hh) & HB_U64_MASK;
  }
  var out = new Uint8Array(64);
  for (i = 0; i < 8; i++) hbU64To(out, i * 8, h[i]);
  return out;
}

function hbHmacSha512(keyBytes, msgBytes, F, padIn, padOut, K) {
  var key = keyBytes;
  if (key.length > 128) key = hbSha512Core(key, F, K);
  var ipad = new Uint8Array(128);
  var opad = new Uint8Array(128);
  for (var i = 0; i < 128; i++) {
    var kb = i < key.length ? key[i] : 0;
    ipad[i] = (kb ^ padIn) & 0xff;
    opad[i] = (kb ^ padOut) & 0xff;
  }
  var inner = new Uint8Array(128 + msgBytes.length);
  inner.set(ipad);
  inner.set(msgBytes, 128);
  var innerHash = hbSha512Core(inner, F, K);
  var outer = new Uint8Array(128 + 64);
  outer.set(opad);
  outer.set(innerHash, 128);
  return hbSha512Core(outer, F, K);
}

function hbMd5(str) {
  function rotl(x, c) { return (x << c) | (x >>> (32 - c)); }
  var raw = hbUtf8Bytes(str);
  var bytes = [];
  for (var idx = 0; idx < raw.length; idx++) bytes.push(raw[idx]);
  var bitLen = bytes.length * 8;
  var hi = Math.floor(bitLen / 4294967296) >>> 0;
  bytes.push(0x80);
  while (bytes.length % 64 !== 56) bytes.push(0);
  bytes.push(
    bitLen & 255, (bitLen >>> 8) & 255, (bitLen >>> 16) & 255, (bitLen >>> 24) & 255,
    hi & 255, (hi >>> 8) & 255, (hi >>> 16) & 255, (hi >>> 24) & 255
  );
  var a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
  var shifts = [
    7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
    5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
    4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
    6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21
  ];
  var K = [], i;
  for (i = 0; i < 64; i++) K.push(Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296));
  for (var off = 0; off < bytes.length; off += 64) {
    var M = [], j;
    for (j = 0; j < 16; j++) {
      var p = off + j * 4;
      M[j] = (bytes[p] | (bytes[p + 1] << 8) | (bytes[p + 2] << 16) | (bytes[p + 3] << 24)) >>> 0;
    }
    var A = a0, B = b0, C = c0, D = d0;
    for (var k = 0; k < 64; k++) {
      var F, g;
      if (k < 16) { F = (B & C) | (~B & D); g = k; }
      else if (k < 32) { F = (D & B) | (~D & C); g = (5 * k + 1) % 16; }
      else if (k < 48) { F = B ^ C ^ D; g = (3 * k + 5) % 16; }
      else { F = C ^ (B | ~D); g = (7 * k) % 16; }
      var tmp = D;
      D = C;
      C = B;
      B = (B + rotl((A + F + K[k] + M[g]) >>> 0, shifts[k])) >>> 0;
      A = tmp;
    }
    a0 = (a0 + A) >>> 0; b0 = (b0 + B) >>> 0; c0 = (c0 + C) >>> 0; d0 = (d0 + D) >>> 0;
  }
  function leHex(n) {
    var s = "", q;
    for (q = 0; q < 4; q++) {
      var b = (n >>> (q * 8)) & 0xff;
      s += (b < 16 ? "0" : "") + b.toString(16);
    }
    return s;
  }
  return leHex(a0) + leHex(b0) + leHex(c0) + leHex(d0);
}

function hbBytesToHexLower(bytes) {
  var s = "";
  for (var i = 0; i < bytes.length; i++) {
    var h = bytes[i].toString(16);
    s += h.length < 2 ? "0" + h : h;
  }
  return s;
}

function hbHexNoPad(val) {
  return (val >>> 0).toString(16).toUpperCase();
}

function hbCrc32(bytes, poly) {
  var crc = 0xffffffff;
  for (var i = 0; i < bytes.length; i++) {
    crc ^= bytes[i];
    for (var bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ ((crc & 1) ? poly : 0);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function hbEE2(input) {
  var bytes = hbUtf8Bytes(input);
  var nul = -1;
  for (var i = 0; i < bytes.length; i++) {
    if (bytes[i] === 0) { nul = i; break; }
  }
  var n = Math.min(127, nul < 0 ? bytes.length : nul);
  var out = new Uint8Array(n);
  for (i = 0; i < n; i++) {
    var c = bytes[i];
    var x = (c & 0x7f) ^ 0x37;
    out[i] = (x === 0 || (i + 1) % 3 === 0) ? (((c & 7) << 4) ^ 0x37) & 0xff : x;
  }
  return out;
}

function hbEE3(input) {
  var b = hbEE2(input);
  var n = b.length;
  var out = new Uint8Array(n);
  for (var i = 0; i < n; i++) {
    var c = b[i];
    var x = (c & 0x7f) ^ 0x46;
    out[i] = (x === 0 || (i + 1) % 5 === 0) ? (((c & 31) << 2) ^ 0x46) & 0xff : x;
  }
  return out;
}

function hbNormalizePath(path) {
  var parts = String(path || "").split("/").filter(function (x) { return !!x; });
  return "/" + parts.join("/") + "/";
}

function hbMakeNativeNonce(timeStr, randIdxFn) {
  var d = new Date(Number(timeStr) * 1000);
  var day = d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
  var alpha = "";
  for (var i = 0; i < 32; i++) {
    alpha += HB_NONCE_ALPHA.charAt((day + 705 + i * 7) % 62);
  }
  var out = "";
  for (i = 0; i < 32; i++) {
    var idx = randIdxFn ? randIdxFn(32) : Math.floor(Math.random() * 32);
    out += alpha.charAt(idx);
  }
  return out;
}

function hbSignNative(rawPath, timeStr, debugInfo, osVersion, version, shaderVersion, skipPathNormalize) {
  var signPath = skipPathNormalize ? String(rawPath || "") : hbNormalizePath(rawPath);
  var tStr = String(timeStr);
  var stdDigest = hbHmacSha512(HB_HKEY_KEY, hbUtf8Bytes(signPath + tStr + debugInfo), HB_SHA_STD, 0x36, 0x5c, HB_K512_STD);
  var hkey = hbHexNoPad(hbCrc32(stdDigest, 0x88a4b5a0));

  var customDigest = hbHmacSha512(hbEE2(signPath + tStr), hbEE3(debugInfo + osVersion + version), HB_SHA_CUSTOM, 0x52, 0x6c, HB_K512_CUSTOM);
  var customHex = hbBytesToHexLower(customDigest);
  var rnd = (shaderVersion || HB_SHADER_VERSION) + ":" + hbHexNoPad(hbCrc32(hbUtf8Bytes(customHex), 0xad350290));

  return {
    _time: tStr,
    nonce: hbMakeNativeNonce(tStr),
    hkey: hkey,
    _rnd: rnd
  };
}

function hbMapChars(text, chars) {
  var out = "";
  var s = String(text);
  for (var i = 0; i < s.length; i++) {
    out += chars.charAt(s.charCodeAt(i) % chars.length);
  }
  return out;
}

function hbRandomHex32() {
  var hex = "0123456789ABCDEF";
  var out = "";
  for (var i = 0; i < 32; i++) out += hex.charAt(Math.floor(Math.random() * 16));
  return out;
}

function hbSignWeb(path, timeSec, nonceHex) {
  var t = isFinite(Number(timeSec)) ? Math.floor(Number(timeSec)) : Math.floor(Date.now() / 1000);
  var nonce = nonceHex || hbRandomHex32();
  var parts = [
    hbMapChars(String(t + 1), HB_WEB_ALPHA.slice(0, -2)),
    hbMapChars(hbNormalizePath(path), HB_WEB_ALPHA),
    hbMapChars(nonce, HB_WEB_ALPHA)
  ];
  var mixed = "";
  var maxLen = Math.max(parts[0].length, parts[1].length, parts[2].length);
  for (var i = 0; i < maxLen; i++) {
    for (var p = 0; p < 3; p++) {
      if (i < parts[p].length) mixed += parts[p].charAt(i);
    }
  }
  var digest = hbMd5(mixed.slice(0, 20));
  var input = [];
  for (var j = 0; j < 6; j++) input.push(digest.charCodeAt(digest.length - 6 + j));

  function dbl(n) { return (n & 128) ? (((n << 1) ^ 27) & 255) : (n << 1); }
  function triple(n) { return dbl(n) ^ n; }
  function kk(n) { return triple(dbl(n)); }
  function cc(n) { return kk(triple(dbl(n))); }
  function ss(n) { return cc(n) ^ kk(n) ^ triple(n); }
  var transforms = [ss, cc, kk, triple];

  var total = input[4] + input[5];
  for (var row = 0; row < 4; row++) {
    var acc = 0;
    for (var col = 0; col < 4; col++) {
      acc ^= transforms[(col - row + 4) % 4](input[col]);
    }
    total += acc;
  }
  var suffix = String(total % 100);
  if (suffix.length < 2) suffix = "0" + suffix;
  return {
    hkey: hbMapChars(digest.slice(0, 5), HB_WEB_ALPHA.slice(0, -4)) + suffix,
    _time: String(t),
    nonce: nonce
  };
}

function hbBase64DecodeAscii(b64) {
  var table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  var clean = String(b64 || "").replace(/[^A-Za-z0-9+/=]/g, "");
  var out = "";
  for (var i = 0; i < clean.length; i += 4) {
    var c0 = table.indexOf(clean.charAt(i));
    var c1 = table.indexOf(clean.charAt(i + 1));
    var c2 = clean.charAt(i + 2) === "=" ? -1 : table.indexOf(clean.charAt(i + 2));
    var c3 = clean.charAt(i + 3) === "=" ? -1 : table.indexOf(clean.charAt(i + 3));
    if (c0 < 0 || c1 < 0) break;
    var n = (c0 << 18) | (c1 << 12) | ((c2 >= 0 ? c2 : 0) << 6) | (c3 >= 0 ? c3 : 0);
    out += String.fromCharCode((n >> 16) & 255);
    if (c2 >= 0) out += String.fromCharCode((n >> 8) & 255);
    if (c3 >= 0) out += String.fromCharCode(n & 255);
  }
  return out;
}

function hbRandBytes(n) {
  var out = new Uint8Array(n);
  if (typeof crypto !== "undefined" && crypto && typeof crypto.getRandomValues === "function") {
    crypto.getRandomValues(out);
    return out;
  }
  for (var i = 0; i < n; i++) out[i] = Math.floor(Math.random() * 256);
  return out;
}

function hbUuidV4() {
  var b = hbRandBytes(16);
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  var h = hbBytesToHexLower(b);
  return h.slice(0, 8) + "-" + h.slice(8, 12) + "-" + h.slice(12, 16) + "-" + h.slice(16, 20) + "-" + h.slice(20);
}

function hbBase64EncodeBytes(bytes) {
  var table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  var out = "";
  for (var i = 0; i < bytes.length; i += 3) {
    var b0 = bytes[i];
    var has1 = i + 1 < bytes.length;
    var has2 = i + 2 < bytes.length;
    var b1 = has1 ? bytes[i + 1] : 0;
    var b2 = has2 ? bytes[i + 2] : 0;
    var n = (b0 << 16) | (b1 << 8) | b2;
    out += table.charAt((n >>> 18) & 63);
    out += table.charAt((n >>> 12) & 63);
    out += has1 ? table.charAt((n >>> 6) & 63) : "=";
    out += has2 ? table.charAt(n & 63) : "=";
  }
  return out;
}

function hbBase64ToBytes(b64) {
  var table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  var clean = String(b64 || "").replace(/-/g, "+").replace(/_/g, "/").replace(/[^A-Za-z0-9+/=]/g, "");
  while (clean.length % 4) clean += "=";
  var out = [];
  for (var i = 0; i < clean.length; i += 4) {
    var c0 = table.indexOf(clean.charAt(i));
    var c1 = table.indexOf(clean.charAt(i + 1));
    var c2 = clean.charAt(i + 2) === "=" ? -1 : table.indexOf(clean.charAt(i + 2));
    var c3 = clean.charAt(i + 3) === "=" ? -1 : table.indexOf(clean.charAt(i + 3));
    if (c0 < 0 || c1 < 0) break;
    var n = (c0 << 18) | (c1 << 12) | ((c2 >= 0 ? c2 : 0) << 6) | (c3 >= 0 ? c3 : 0);
    out.push((n >> 16) & 255);
    if (c2 >= 0) out.push((n >> 8) & 255);
    if (c3 >= 0) out.push(n & 255);
  }
  return new Uint8Array(out);
}

function hbAndroidBase64(bytes) {
  var s = hbBase64EncodeBytes(bytes);
  if (!s) return "";
  var lines = [];
  for (var i = 0; i < s.length; i += 76) lines.push(s.slice(i, i + 76));
  return lines.join("\n") + "\n";
}

function hbGzipStore(bytes) {
  var n = bytes.length;
  if (n > 65535) throw new Error("上报内容过长");
  var out = new Uint8Array(10 + 5 + n + 8);
  out.set([0x1f, 0x8b, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xff], 0);
  out[10] = 0x01;
  out[11] = n & 0xff;
  out[12] = (n >>> 8) & 0xff;
  var inv = (~n) & 0xffff;
  out[13] = inv & 0xff;
  out[14] = (inv >>> 8) & 0xff;
  out.set(bytes, 15);
  var crc = hbCrc32(bytes, 0xedb88320);
  var p = 15 + n;
  for (var i = 0; i < 4; i++) out[p + i] = (crc >>> (8 * i)) & 0xff;
  var isize = n >>> 0;
  for (var j = 0; j < 4; j++) out[p + 4 + j] = (isize >>> (8 * j)) & 0xff;
  return out;
}

var HB_AES_SBOX = (function () {
  function xtime(a) { return ((a << 1) ^ ((a & 0x80) ? 0x1b : 0)) & 0xff; }
  function mul(a, b) {
    var p = 0;
    for (var i = 0; i < 8; i++) {
      if (b & 1) p ^= a;
      a = xtime(a);
      b >>= 1;
    }
    return p;
  }
  function rotl8(v, n) { return ((v << n) | (v >>> (8 - n))) & 0xff; }
  function inv(a) {
    if (!a) return 0;
    var r = 1;
    for (var i = 0; i < 254; i++) r = mul(r, a);
    return r;
  }
  var box = [];
  for (var x = 0; x < 256; x++) {
    var s = inv(x);
    box.push((s ^ rotl8(s, 1) ^ rotl8(s, 2) ^ rotl8(s, 3) ^ rotl8(s, 4) ^ 0x63) & 0xff);
  }
  return box;
})();

var HB_AES_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36];

function hbAesExpandKey(keyBytes) {
  var w = new Uint8Array(176);
  w.set(keyBytes, 0);
  for (var i = 16; i < 176; i += 4) {
    var t0 = w[i - 4], t1 = w[i - 3], t2 = w[i - 2], t3 = w[i - 1];
    if (i % 16 === 0) {
      var tmp = t0;
      t0 = HB_AES_SBOX[t1] ^ HB_AES_RCON[i / 16 - 1];
      t1 = HB_AES_SBOX[t2];
      t2 = HB_AES_SBOX[t3];
      t3 = HB_AES_SBOX[tmp];
    }
    w[i] = w[i - 16] ^ t0;
    w[i + 1] = w[i - 15] ^ t1;
    w[i + 2] = w[i - 14] ^ t2;
    w[i + 3] = w[i - 13] ^ t3;
  }
  return w;
}

function hbAesGfMul(a, b) {
  var p = 0;
  for (var i = 0; i < 8; i++) {
    if (b & 1) p ^= a;
    var hi = a & 0x80;
    a = (a << 1) & 0xff;
    if (hi) a ^= 0x1b;
    b >>= 1;
  }
  return p;
}

function hbAesEncryptBlock(input, rk) {
  var s = new Uint8Array(16);
  s.set(input);
  for (var i = 0; i < 16; i++) s[i] ^= rk[i];
  for (var round = 1; round <= 10; round++) {
    for (var j = 0; j < 16; j++) s[j] = HB_AES_SBOX[s[j]];
    var t;
    t = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = t;
    t = s[2]; s[2] = s[10]; s[10] = t; t = s[6]; s[6] = s[14]; s[14] = t;
    t = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = t;
    if (round !== 10) {
      for (var c = 0; c < 4; c++) {
        var i0 = 4 * c;
        var a0 = s[i0], a1 = s[i0 + 1], a2 = s[i0 + 2], a3 = s[i0 + 3];
        s[i0] = hbAesGfMul(a0, 2) ^ hbAesGfMul(a1, 3) ^ a2 ^ a3;
        s[i0 + 1] = a0 ^ hbAesGfMul(a1, 2) ^ hbAesGfMul(a2, 3) ^ a3;
        s[i0 + 2] = a0 ^ a1 ^ hbAesGfMul(a2, 2) ^ hbAesGfMul(a3, 3);
        s[i0 + 3] = hbAesGfMul(a0, 3) ^ a1 ^ a2 ^ hbAesGfMul(a3, 2);
      }
    }
    for (var k = 0; k < 16; k++) s[k] ^= rk[round * 16 + k];
  }
  return s;
}

function hbAes128CbcEncrypt(keyBytes, ivBytes, dataBytes) {
  var rk = hbAesExpandKey(keyBytes);
  var pad = 16 - (dataBytes.length % 16);
  var total = dataBytes.length + pad;
  var out = new Uint8Array(total);
  var prev = new Uint8Array(ivBytes);
  var block = new Uint8Array(16);
  for (var off = 0; off < total; off += 16) {
    for (var j = 0; j < 16; j++) {
      var v = (off + j < dataBytes.length) ? dataBytes[off + j] : pad;
      block[j] = v ^ prev[j];
    }
    var enc = hbAesEncryptBlock(block, rk);
    out.set(enc, off);
    prev = enc;
  }
  return out;
}

function hbBytesToBigInt(bytes) {
  var x = BigInt(0);
  for (var i = 0; i < bytes.length; i++) x = (x << BigInt(8)) | BigInt(bytes[i]);
  return x;
}

function hbBigIntToBytes(x, n) {
  var out = new Uint8Array(n);
  for (var i = n - 1; i >= 0; i--) {
    out[i] = Number(x & BigInt(255));
    x = x >> BigInt(8);
  }
  return out;
}

function hbModPow(base, exp, mod) {
  var r = BigInt(1);
  var b = base % mod;
  var e = exp;
  while (e > BigInt(0)) {
    if (e & BigInt(1)) r = (r * b) % mod;
    b = (b * b) % mod;
    e = e >> BigInt(1);
  }
  return r;
}

function hbRsaPkcs1Encrypt(msgBytes, customModulusBytes) {
  var modulusBytes = customModulusBytes || hbBase64ToBytes(HB_RSA_N_B64URL);
  var k = modulusBytes.length;
  var psLen = k - msgBytes.length - 3;
  var ps = new Uint8Array(psLen);
  var pos = 0;
  while (pos < psLen) {
    var chunk = hbRandBytes(Math.min(64, psLen - pos));
    for (var i = 0; i < chunk.length && pos < psLen; i++) {
      if (chunk[i] !== 0) ps[pos++] = chunk[i];
    }
  }
  var em = new Uint8Array(k);
  em[0] = 0x00;
  em[1] = 0x02;
  em.set(ps, 2);
  em[2 + psLen] = 0x00;
  em.set(msgBytes, 3 + psLen);
  var c = hbModPow(hbBytesToBigInt(em), BigInt(65537), hbBytesToBigInt(modulusBytes));
  return hbBigIntToBytes(c, k);
}

function hbEncryptReport(events, timeStr, fixedAesKeyHex) {
  var tStr = timeStr ? String(timeStr) : String(Math.floor(Date.now() / 1000));
  var aesKey = fixedAesKeyHex || hbBytesToHexLower(hbRandBytes(8));
  var gz = hbGzipStore(hbUtf8Bytes(JSON.stringify({ events: events })));
  var enc = hbAes128CbcEncrypt(hbUtf8Bytes(aesKey), hbUtf8Bytes("abcdefghijklmnop"), gz);
  var data = hbAndroidBase64(enc);
  var key = hbAndroidBase64(hbRsaPkcs1Encrypt(hbUtf8Bytes(aesKey)));
  return {
    data: data,
    key: key,
    sid: hbMd5(key + tStr) + hbMd5(data),
    time: tStr
  };
}

function hbBuildShareEvent(action, content, sessionId, timeSec) {
  var addition = {};
  var ks = Object.keys(content);
  for (var i = 0; i < ks.length; i++) addition[ks[i]] = content[ks[i]];
  if (action !== "show") addition.plat = "WechatSession";
  addition.h_session_id = sessionId;
  return {
    type: action === "tap" ? "4" : "3",
    path: "/share/behavior/" + action,
    time: String(timeSec),
    addition: addition
  };
}

function hbDecodePkeyUid(pkey) {
  if (!pkey) return "";
  var encoded = String(pkey).trim();
  try { encoded = decodeURIComponent(encoded); } catch (e) {}
  var compact = encoded.replace(/_+$/, "") || encoded;
  if (!/^[A-Za-z0-9+/_-]+={0,2}$/.test(compact)) return "";
  if (compact.replace(/=+$/, "").length % 4 === 1) return "";
  var padLen = (4 - (compact.length % 4)) % 4;
  var padded = compact + (padLen === 1 ? "=" : padLen === 2 ? "==" : padLen === 3 ? "===" : "");
  var b64 = padded.replace(/-/g, "+").replace(/_/g, "/");
  var plain = hbBase64DecodeAscii(b64);
  var m = /_(\d{5,})/.exec(plain);
  return m && /^[1-9]\d{4,}$/.test(m[1]) ? m[1] : "";
}

function hbGet(key, def) {
  try {
    var s = $persistentStore.read(key);
    return s ? JSON.parse(s) : def;
  } catch (e) {
    return def;
  }
}

function hbSet(key, val) {
  try { $persistentStore.write(JSON.stringify(val), key); } catch (e) {}
}

function hbHeader(h, name) {
  h = h || {};
  var ks = Object.keys(h);
  for (var i = 0; i < ks.length; i++) {
    if (ks[i].toLowerCase() === name.toLowerCase()) return String(h[ks[i]] || "").trim();
  }
  return "";
}

function hbSleep(ms) {
  return new Promise(function (resolve) { setTimeout(resolve, ms); });
}

function hbPad(n) { return n < 10 ? "0" + n : String(n); }

function hbLocalYmd() {
  var d = new Date();
  return d.getFullYear() + "-" + hbPad(d.getMonth() + 1) + "-" + hbPad(d.getDate());
}

function hbParseQuery(str) {
  var out = {};
  if (!str) return out;
  var q = String(str);
  var qi = q.indexOf("?");
  if (qi >= 0) q = q.slice(qi + 1);
  var hi = q.indexOf("#");
  if (hi >= 0) q = q.slice(0, hi);
  var parts = q.split("&");
  for (var i = 0; i < parts.length; i++) {
    if (!parts[i]) continue;
    var eq = parts[i].indexOf("=");
    var k = eq >= 0 ? parts[i].slice(0, eq) : parts[i];
    var v = eq >= 0 ? parts[i].slice(eq + 1) : "";
    try { k = decodeURIComponent(k.replace(/\+/g, " ")); v = decodeURIComponent(v.replace(/\+/g, " ")); } catch (e) {}
    if (k) out[k] = v;
  }
  return out;
}

function hbParseCookies(cookieStr) {
  var out = {};
  var parts = String(cookieStr || "").replace(/[\r\n]+/g, " ").split(";");
  for (var i = 0; i < parts.length; i++) {
    var seg = parts[i].trim();
    if (!seg) continue;
    var eq = seg.indexOf("=");
    if (eq <= 0) continue;
    var k = seg.slice(0, eq).trim();
    var v = seg.slice(eq + 1).trim();
    if (k) out[k] = v;
  }
  return out;
}

function hbCleanUid(val) {
  var s = String(val === undefined || val === null ? "" : val).trim();
  return /^[1-9]\d{4,}$/.test(s) ? s : "";
}

function hbSerializeQuery(params) {
  var keys = Object.keys(params);
  var parts = [];
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    if (params[k] === undefined || params[k] === null || params[k] === "") continue;
    parts.push(encodeURIComponent(k) + "=" + encodeURIComponent(String(params[k])));
  }
  return parts.join("&");
}

function hbInRuleaf() {
  if (typeof $argument === "undefined" || !$argument) return false;
  var params = typeof $argument === "string" ? hbParseQuery($argument) : $argument;
  return !!(params && params.heyboxEnabled !== undefined && params.heyboxEnabled !== null && params.heyboxEnabled !== "");
}

function hbStripSignPrefix(line) {
  return String(line || "").replace(/^签到：/, "");
}

function hbFinishNotify(inRuleaf, ok, title, subtitle, body, summary, detailLines) {
  hbSet(HB_DIGEST, {
    id: "heybox",
    name: HB_NAME,
    date: hbLocalYmd(),
    updatedAt: Date.now(),
    ok: !!ok,
    summary: String(summary || subtitle || ""),
    lines: Array.isArray(detailLines) ? detailLines : []
  });
  if (!inRuleaf) {
    $notification.post(title, subtitle, body);
  }
}

function hbLoadStore() {
  var raw = hbGet(HB_STORE, null);
  var accounts = [];
  if (raw && Array.isArray(raw.accounts)) {
    for (var i = 0; i < raw.accounts.length; i++) {
      var item = raw.accounts[i];
      if (!item || typeof item !== "object") continue;
      var uid = hbCleanUid(item.uid);
      var pkey = String(item.pkey || "").trim();
      var tokenid = String(item.tokenid || "").trim();
      var deviceId = String(item.deviceId || "").trim();
      if (uid && pkey && tokenid && deviceId) {
        accounts.push(Object.assign({}, item, {
          uid: uid,
          pkey: pkey,
          tokenid: tokenid,
          deviceId: deviceId
        }));
      }
    }
  }
  return { accounts: accounts };
}

function hbSaveStore(accounts) {
  hbSet(HB_STORE, { accounts: accounts });
}

function hbAccountLabel(acc, idx) {
  var nick = String((acc && acc.nickname) || "").trim();
  if (nick) return nick.length > 12 ? nick.slice(0, 12) : nick;
  var uid = hbCleanUid(acc && acc.uid);
  if (uid) return "账号" + (idx + 1) + "(" + uid.slice(-4) + ")";
  return "账号" + (idx + 1);
}

function hbUpsertAccount(accounts, incoming) {
  var list = Array.isArray(accounts) ? accounts.slice() : [];
  var inUid = hbCleanUid(incoming.uid);
  if (!inUid || !incoming.pkey || !incoming.tokenid) {
    return { accounts: list, index: -1, action: "ignored", dirty: false };
  }

  var matchIdx = -1;
  for (var i = 0; i < list.length; i++) {
    if (list[i] && hbCleanUid(list[i].uid) === inUid) {
      matchIdx = i;
      break;
    }
  }

  if (matchIdx < 0) {
    if (!incoming.deviceId) {
      return { accounts: list, index: -1, action: "incomplete", dirty: false };
    }
    list.push({
      uid: inUid,
      nickname: String(incoming.nickname || "").trim(),
      pkey: incoming.pkey,
      tokenid: incoming.tokenid,
      deviceId: incoming.deviceId,
      deviceModel: String(incoming.deviceModel || "").trim(),
      osVersion: String(incoming.osVersion || "").trim(),
      dw: String(incoming.dw || "").trim(),
      updatedAt: Date.now(),
      lastCapNotify: 0
    });
    return { accounts: list, index: list.length - 1, action: "added", dirty: true };
  }

  var target = Object.assign({}, list[matchIdx]);
  var credChanged = false;
  var dirty = false;

  if (incoming.pkey !== target.pkey) {
    target.pkey = incoming.pkey;
    credChanged = true;
    dirty = true;
  }
  if (incoming.tokenid !== target.tokenid) {
    target.tokenid = incoming.tokenid;
    credChanged = true;
    dirty = true;
  }
  if (credChanged) target.updatedAt = Date.now();

  var optFields = ["deviceId", "nickname", "deviceModel", "osVersion", "dw"];
  for (var f = 0; f < optFields.length; f++) {
    var k = optFields[f];
    var v = String(incoming[k] || "").trim();
    if (v && v !== target[k]) {
      target[k] = v;
      dirty = true;
    }
  }

  list[matchIdx] = target;
  return {
    accounts: list,
    index: matchIdx,
    action: credChanged ? "updated" : "unchanged",
    dirty: dirty
  };
}

function hbCapture() {
  try {
    var url = $request.url || "";
    var cookie = hbHeader($request.headers, "Cookie");
    if (!cookie) { $done({}); return; }

    var cookies = hbParseCookies(cookie);
    var query = hbParseQuery(url);
    var pkey = String(cookies.pkey || "").trim();
    var tokenid = String(cookies.x_xhh_tokenid || query.x_xhh_tokenid || "").trim();
    if (!pkey || !tokenid) { $done({}); return; }

    var uid = hbCleanUid(cookies.x_heybox_id) || hbCleanUid(query.heybox_id) || hbDecodePkeyUid(pkey);
    if (!uid) { $done({}); return; }

    var deviceId = String(query.device_id || query.imei || cookies.imei || "").trim();
    var incoming = {
      uid: uid,
      pkey: pkey,
      tokenid: tokenid,
      deviceId: deviceId,
      deviceModel: String(query.device_info || query.device_model || "").trim(),
      osVersion: String(query.os_version || "").trim(),
      dw: String(query.dw || "").trim()
    };

    var store = hbLoadStore();
    var res = hbUpsertAccount(store.accounts, incoming);
    if (res.index < 0) { $done({}); return; }

    var acc = res.accounts[res.index];
    var tag = hbAccountLabel(acc, res.index);
    var now = Date.now();
    var notified = false;

    if (res.action === "added" && now - (acc.lastCapNotify || 0) > 5000) {
      acc.lastCapNotify = now;
      hbSaveStore(res.accounts);
      $notification.post(HB_NAME + " · " + tag, "账号已添加（共 " + res.accounts.length + " 个）", "登录凭证已自动保存，可手动运行一次签到确认状态");
      notified = true;
    } else if (res.action === "updated" && now - (acc.lastCapNotify || 0) > 60000) {
      acc.lastCapNotify = now;
      hbSaveStore(res.accounts);
      $notification.post(HB_NAME + " · " + tag, "Cookie 已更新（共 " + res.accounts.length + " 个）", "登录凭证已自动刷新");
      notified = true;
    } else if (res.dirty) {
      hbSaveStore(res.accounts);
    }

    if (res.dirty || notified) {
      console.log(
        "[" + HB_NAME + "] 捕获检查 action=" + res.action +
        " 账号=" + tag +
        " 总数=" + res.accounts.length +
        " pkey长度=" + acc.pkey.length +
        (notified ? " 已通知" : "")
      );
    }
  } catch (e) {
    console.log("[" + HB_NAME + "] 捕获异常 " + String(e));
  }
  $done({});
}

function hbHttpGetJson(url, headers, timeoutMs) {
  return new Promise(function (resolve) {
    var opts = {
      url: url,
      headers: headers,
      timeout: timeoutMs || 15000,
      insecure: false,
      "auto-redirect": false
    };
    $httpClient.get(opts, function (error, response, data) {
      if (error || !response) {
        resolve({ _http: 0, status: "network_error", msg: "网络异常或请求超时" });
        return;
      }
      var status = Number(response.status || response.statusCode || 0);
      try {
        var json = JSON.parse(data);
        if (!json || typeof json !== "object") {
          resolve({ _http: status, status: "protocol_error", msg: "非对象JSON响应(" + status + ")" });
          return;
        }
        json._http = status;
        resolve(json);
      } catch (e) {
        if (status === 401 || status === 403) {
          resolve({ _http: status, status: "relogin", msg: "登录凭证已过期(" + status + ")" });
        } else if (status === 429) {
          resolve({ _http: status, status: "rate_limited", msg: "请求过于频繁(429)" });
        } else {
          resolve({ _http: status, status: "protocol_error", msg: "非JSON响应(" + status + ")" });
        }
      }
    });
  });
}

function hbNativeGet(acc, endpoint, extra) {
  var nowStr = String(Math.floor(Date.now() / 1000));
  var sig = hbSignNative(endpoint, nowStr, acc.deviceId + acc.uid, HB_DEFAULT_OS_VER, HB_APP_VERSION, HB_SHADER_VERSION);
  var params = {
    heybox_id: acc.uid,
    imei: acc.deviceId,
    device_info: HB_DEFAULT_MODEL,
    os_type: "Android",
    x_os_type: "Android",
    x_client_type: "mobile",
    os_version: HB_DEFAULT_OS_VER,
    version: HB_APP_VERSION,
    build: HB_APP_BUILD,
    dw: HB_DEFAULT_DW,
    channel: "heybox",
    x_app: "heybox",
    time_zone: "Asia/Shanghai",
    nonce: sig.nonce,
    hkey: sig.hkey,
    _time: sig._time,
    _rnd: sig._rnd
  };
  if (extra) {
    var ks = Object.keys(extra);
    for (var i = 0; i < ks.length; i++) params[ks[i]] = extra[ks[i]];
  }
  var headers = {
    "User-Agent": HB_NATIVE_UA,
    "Accept": "application/json",
    "Referer": HB_NATIVE_REF,
    "Cookie": "pkey=" + acc.pkey + "; x_xhh_tokenid=" + acc.tokenid
  };
  return hbHttpGetJson(HB_API_BASE + endpoint + "?" + hbSerializeQuery(params), headers, 15000);
}

function hbWebGet(acc, endpoint, extra) {
  var sig = hbSignWeb(endpoint);
  var params = {
    app: "heybox",
    os_type: "web",
    x_app: "heybox",
    x_client_type: "web",
    x_os_type: "Android",
    x_client_version: HB_APP_VERSION,
    version: HB_WEB_VERSION,
    heybox_id: acc.uid,
    hkey: sig.hkey,
    _time: sig._time,
    nonce: sig.nonce
  };
  if (extra) {
    var ks = Object.keys(extra);
    for (var i = 0; i < ks.length; i++) params[ks[i]] = extra[ks[i]];
  }
  var headers = {
    "User-Agent": "Mozilla/5.0 (Linux; Android " + HB_DEFAULT_OS_VER + "; " + HB_DEFAULT_MODEL + "; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.7499.192 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://web.xiaoheihe.cn",
    "Referer": "https://web.xiaoheihe.cn/",
    "X-Requested-With": "com.max.xiaoheihe",
    "Cookie": "pkey=" + acc.pkey + "; x_xhh_tokenid=" + acc.tokenid + "; x_pkey=" + acc.pkey + "; x_heybox_id=" + acc.uid
  };
  return hbHttpGetJson(HB_API_BASE + endpoint + "?" + hbSerializeQuery(params), headers, 15000);
}

function hbHttpPostJson(url, headers, bodyStr, timeoutMs) {
  return new Promise(function (resolve) {
    var opts = {
      url: url,
      headers: headers,
      body: bodyStr,
      timeout: timeoutMs || 15000,
      insecure: false,
      "auto-redirect": false
    };
    $httpClient.post(opts, function (error, response, data) {
      if (error || !response) {
        resolve({ _http: 0, status: "network_error", msg: "网络异常或请求超时" });
        return;
      }
      var status = Number(response.status || response.statusCode || 0);
      try {
        var json = JSON.parse(data);
        if (!json || typeof json !== "object") {
          resolve({ _http: status, status: "protocol_error", msg: "非对象JSON响应(" + status + ")" });
          return;
        }
        json._http = status;
        resolve(json);
      } catch (e) {
        if (status === 401 || status === 403) {
          resolve({ _http: status, status: "relogin", msg: "登录凭证已过期(" + status + ")" });
        } else if (status === 429) {
          resolve({ _http: status, status: "rate_limited", msg: "请求过于频繁(429)" });
        } else {
          resolve({ _http: status, status: "protocol_error", msg: "非JSON响应(" + status + ")" });
        }
      }
    });
  });
}

function hbPostShareReport(acc, event, sessionId) {
  var payload = hbEncryptReport([event]);
  var endpoint = "/account/data_report/";
  var sig = hbSignWeb(endpoint);
  var params = {
    app: "heybox",
    os_type: "web",
    x_app: "heybox",
    x_client_type: "web",
    x_os_type: "Android",
    x_client_version: HB_APP_VERSION,
    version: HB_WEB_VERSION,
    heybox_id: acc.uid,
    type: "104",
    time_: payload.time,
    session_id: sessionId,
    hkey: sig.hkey,
    _time: sig._time,
    nonce: sig.nonce
  };
  var headers = {
    "User-Agent": "Mozilla/5.0 (Linux; Android " + HB_DEFAULT_OS_VER + "; " + HB_DEFAULT_MODEL + "; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.7499.192 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://web.xiaoheihe.cn",
    "Referer": "https://web.xiaoheihe.cn/",
    "X-Requested-With": "com.max.xiaoheihe",
    "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
    "Cookie": "pkey=" + acc.pkey + "; x_xhh_tokenid=" + acc.tokenid + "; x_pkey=" + acc.pkey + "; x_heybox_id=" + acc.uid
  };
  var bodyStr = hbSerializeQuery({ data: payload.data, key: payload.key, sid: payload.sid });
  return hbHttpPostJson(HB_DATA_BASE + endpoint + "?" + hbSerializeQuery(params), headers, bodyStr, 15000);
}

function hbIsAuthError(j) {
  if (!j || typeof j !== "object") return false;
  if (j._http === 401 || j._http === 403) return true;
  var st = String(j.status || "").toLowerCase();
  if (st === "relogin" || st === "lack_token") return true;
  var msg = String(j.msg || "");
  return /登录.*(过期|失效)|重新登录|未登录|请先登录/.test(msg);
}

function hbIsRiskError(j) {
  if (!j || typeof j !== "object") return false;
  if (j._http === 429) return true;
  var st = String(j.status || "").toLowerCase();
  if (st === "show_captcha" || st === "rate_limited") return true;
  var msg = String(j.msg || "");
  return /频繁|次数.*限制|人机验证|安全验证|验证码/.test(msg);
}

function hbSignedToday(stateObj, nowMs) {
  if (!stateObj || typeof stateObj !== "object") return false;
  var st = String(stateObj.state || "");
  if (st !== "ok" && st !== "ignore") return false;
  if (stateObj.signed_date !== undefined && stateObj.signed_date !== null && stateObj.signed_date !== "") {
    var cstDay = Math.floor(((isFinite(Number(nowMs)) ? Number(nowMs) : Date.now()) / 1000 + 8 * 3600) / 86400);
    return Number(stateObj.signed_date) === cstDay;
  }
  return true;
}

function hbParseTaskSnapshot(j) {
  if (!j || j.status !== "ok" || !j.result || typeof j.result !== "object") return null;
  var user = j.result.user && typeof j.result.user === "object" ? j.result.user : {};
  var li = user.level_info && typeof user.level_info === "object" ? user.level_info : {};
  var signTaskState = "";
  var shareStates = { "1": "", "19": "", "31": "" };
  var groups = Array.isArray(j.result.task_list) ? j.result.task_list : [];
  for (var i = 0; i < groups.length; i++) {
    if (!groups[i] || groups[i].title !== "每日任务") continue;
    var tasks = Array.isArray(groups[i].tasks) ? groups[i].tasks : [];
    for (var k = 0; k < tasks.length; k++) {
      var t = tasks[k];
      if (!t || typeof t !== "object") continue;
      if (t.type === "sign" || t.title === "签到") {
        signTaskState = String(t.state || "");
      }
      var tid = String((t.report_extra && t.report_extra.task_id) || "");
      if (HB_SHARE_NAMES[tid]) {
        shareStates[tid] = String(t.state || "");
      }
    }
  }
  return {
    userid: hbCleanUid(user.userid),
    nickname: String(user.username || "").trim(),
    level: isFinite(Number(li.level)) ? Number(li.level) : null,
    exp: isFinite(Number(li.exp)) ? Number(li.exp) : null,
    maxExp: isFinite(Number(li.max_exp)) && Number(li.max_exp) > 0 ? Number(li.max_exp) : null,
    coin: isFinite(Number(li.coin)) ? Number(li.coin) : null,
    battery: (user.battery !== undefined && user.battery !== null && isFinite(Number(user.battery))) ? Number(user.battery) : null,
    signTaskState: signTaskState,
    shareStates: shareStates
  };
}

function hbPickRandom(arr, maxCount) {
  if (!Array.isArray(arr) || !arr.length) return null;
  var limit = maxCount && maxCount > 0 ? Math.min(arr.length, maxCount) : arr.length;
  return arr[Math.floor(Math.random() * limit)];
}

function hbShuffleCopy(arr) {
  var copy = arr.slice();
  for (var i = copy.length - 1; i > 0; i--) {
    var j = Math.floor(Math.random() * (i + 1));
    var tmp = copy[i];
    copy[i] = copy[j];
    copy[j] = tmp;
  }
  return copy;
}

function hbExtractGames(node, out, seen) {
  out = out || [];
  seen = seen || {};
  if (!node || typeof node !== "object") return out;
  if (Array.isArray(node)) {
    for (var i = 0; i < node.length; i++) hbExtractGames(node[i], out, seen);
    return out;
  }
  if (node.appid && node.h_src) {
    var aid = String(node.appid);
    if (!seen[aid]) {
      seen[aid] = true;
      out.push({ app_id: aid, h_src: String(node.h_src) });
    }
  }
  var ks = Object.keys(node);
  for (var k = 0; k < ks.length; k++) hbExtractGames(node[ks[k]], out, seen);
  return out;
}

function hbGetRecommendedGames(acc, cache) {
  if (cache.gamesResult) return Promise.resolve(cache.gamesResult);
  return hbWebGet(acc, "/game/all_recommend/v2").then(function (res) {
    if (hbIsAuthError(res)) {
      cache.gamesResult = { ok: false, authErr: true, riskErr: false, msg: res.msg || "登录凭证已过期" };
      return cache.gamesResult;
    }
    if (hbIsRiskError(res)) {
      cache.gamesResult = { ok: false, authErr: false, riskErr: true, msg: res.msg || "推荐接口受限" };
      return cache.gamesResult;
    }
    var games = (res && res.status === "ok" && res.result) ? hbExtractGames(res.result, [], {}) : [];
    if (!games.length) {
      cache.gamesResult = { ok: false, authErr: false, riskErr: false, msg: "无可用游戏" };
      return cache.gamesResult;
    }
    cache.gamesResult = { ok: true, games: games };
    return cache.gamesResult;
  });
}

function hbSelectShareContent(acc, taskId, cache) {
  if (taskId === "1") {
    return hbWebGet(acc, "/bbs/app/feeds", { offset: "0", limit: "20", pull: "1", last_pull: "1" }).then(function (res) {
      if (hbIsAuthError(res)) return { ok: false, authErr: true, riskErr: false, msg: res.msg || "登录凭证已过期" };
      if (hbIsRiskError(res)) return { ok: false, authErr: false, riskErr: true, msg: res.msg || "帖子流受限" };
      var links = (res && res.status === "ok" && res.result && Array.isArray(res.result.links)) ? res.result.links : [];
      var candidates = [];
      for (var i = 0; i < links.length; i++) {
        var it = links[i];
        if (it && (it.linkid || it.link_id) && it.h_src) candidates.push(it);
      }
      var post = hbPickRandom(candidates, 20);
      if (!post) return { ok: false, authErr: false, riskErr: false, msg: "无可用帖子" };
      return {
        ok: true,
        content: {
          src: "link",
          link_id: String(post.linkid || post.link_id),
          h_src: String(post.h_src)
        }
      };
    });
  }

  return hbGetRecommendedGames(acc, cache).then(function (gr) {
    if (!gr.ok) return gr;
    if (taskId === "19") {
      var game = hbPickRandom(gr.games, 10);
      if (!game) return { ok: false, authErr: false, riskErr: false, msg: "无可用游戏" };
      return {
        ok: true,
        content: {
          src: "game_detail",
          app_id: game.app_id,
          h_src: game.h_src
        }
      };
    }

    if (taskId !== "31") {
      return { ok: false, authErr: false, riskErr: false, msg: "不支持的任务" };
    }

    var picks = hbShuffleCopy(gr.games.slice(0, 6)).slice(0, 3);
    function tryGame(idx) {
      if (idx >= picks.length) {
        return Promise.resolve({ ok: false, authErr: false, riskErr: false, msg: "无可用评价" });
      }
      var g = picks[idx];
      return hbWebGet(acc, "/bbs/app/link/game/comments", {
        appid: g.app_id,
        api_version: "4",
        offset: "0",
        limit: "20"
      }).then(function (cRes) {
        if (hbIsAuthError(cRes)) return { ok: false, authErr: true, riskErr: false, msg: cRes.msg || "登录凭证已过期" };
        if (hbIsRiskError(cRes)) return { ok: false, authErr: false, riskErr: true, msg: cRes.msg || "评论接口受限" };
        var links = (cRes && cRes.status === "ok" && cRes.result && Array.isArray(cRes.result.links)) ? cRes.result.links : [];
        var reviews = [];
        for (var i = 0; i < links.length; i++) {
          var rv = links[i];
          if (rv && (rv.linkid || rv.link_id) && rv.userid) reviews.push(rv);
        }
        var review = hbPickRandom(reviews, 8);
        if (!review) {
          if (idx + 1 < picks.length) {
            return hbSleep(800 + Math.floor(Math.random() * 700)).then(function () { return tryGame(idx + 1); });
          }
          return { ok: false, authErr: false, riskErr: false, msg: "无可用评价" };
        }
        return hbWebGet(acc, "/game/comment/share_data/", {
          appid: g.app_id,
          userid: String(review.userid)
        }).then(function (dRes) {
          if (hbIsAuthError(dRes)) return { ok: false, authErr: true, riskErr: false, msg: dRes.msg || "登录凭证已过期" };
          if (hbIsRiskError(dRes)) return { ok: false, authErr: false, riskErr: true, msg: dRes.msg || "评价分享接口受限" };
          var lid = dRes && dRes.status === "ok" && dRes.result && dRes.result.comment_detail && dRes.result.comment_detail.linkid;
          if (lid) {
            return { ok: true, content: { src: "game_comment", link_id: String(lid) } };
          }
          if (idx + 1 < picks.length) {
            return hbSleep(800 + Math.floor(Math.random() * 700)).then(function () { return tryGame(idx + 1); });
          }
          return { ok: false, authErr: false, riskErr: false, msg: "无可用评价" };
        });
      });
    }
    return tryGame(0);
  });
}

function hbPollShareSettle(acc, taskId, getCurSnap, absorbSnap, attempt) {
  var delays = [2000, 3000, 5000, 8000];
  if (attempt >= delays.length) return Promise.resolve({ settled: false, authErr: null, riskErr: false });
  return hbSleep(delays[attempt] + Math.floor(Math.random() * 600)).then(function () {
    return hbWebGet(acc, "/task/list_v2/");
  }).then(function (tRes) {
    if (hbIsAuthError(tRes)) return { settled: false, authErr: tRes.msg || "登录凭证已过期", riskErr: false };
    if (hbIsRiskError(tRes)) return { settled: false, authErr: null, riskErr: true };
    var nextSnap = hbParseTaskSnapshot(tRes);
    if (nextSnap) absorbSnap(nextSnap);
    var latest = getCurSnap();
    if (latest && latest.shareStates && latest.shareStates[taskId] === "finish") {
      return { settled: true, authErr: null, riskErr: false };
    }
    return hbPollShareSettle(acc, taskId, getCurSnap, absorbSnap, attempt + 1);
  });
}

function hbRunShareTasks(acc, getCurSnap, absorbSnap) {
  var initSnap = getCurSnap();
  if (!initSnap || !initSnap.shareStates) {
    return Promise.resolve({ abortedAuth: null, failed: false, errMsg: "", line: "" });
  }

  var presentIds = [];
  for (var i = 0; i < HB_SHARE_IDS.length; i++) {
    var tid = HB_SHARE_IDS[i];
    var st = initSnap.shareStates[tid];
    if (st === "finish" || st === "waiting") presentIds.push(tid);
  }
  if (!presentIds.length) {
    return Promise.resolve({ abortedAuth: null, failed: false, errMsg: "", line: "" });
  }

  var cache = {};
  var doneMap = {};
  var newlyDone = 0;
  var failedNotes = [];
  var abortedAuth = null;
  var abortedRisk = false;

  var chain = Promise.resolve();
  presentIds.forEach(function (id) {
    chain = chain.then(function () {
      if (abortedAuth || abortedRisk) return;
      var latest = getCurSnap();
      var curState = latest && latest.shareStates ? latest.shareStates[id] : "";
      if (curState === "finish") {
        doneMap[id] = true;
        return;
      }
      if (curState !== "waiting") return;

      return hbSelectShareContent(acc, id, cache).then(function (sel) {
        if (!sel.ok) {
          if (sel.authErr) {
            abortedAuth = sel.msg || "登录凭证已过期";
            return;
          }
          if (sel.riskErr) {
            failedNotes.push(HB_SHARE_NAMES[id] + "受限");
            abortedRisk = true;
            return;
          }
          failedNotes.push(HB_SHARE_NAMES[id] + "无素材");
          return;
        }

        var sessionId = hbUuidV4();
        var actions = ["show", "tap", "success"];
        var reportErr = "";
        var reportChain = Promise.resolve();

        actions.forEach(function (action) {
          reportChain = reportChain.then(function () {
            if (abortedAuth || abortedRisk || reportErr) return;
            var evt = hbBuildShareEvent(action, sel.content, sessionId, Math.floor(Date.now() / 1000));
            return hbPostShareReport(acc, evt, sessionId).then(function (rep) {
              if (hbIsAuthError(rep)) {
                abortedAuth = rep.msg || "登录凭证已过期";
                return;
              }
              if (hbIsRiskError(rep)) {
                failedNotes.push(HB_SHARE_NAMES[id] + "受限");
                abortedRisk = true;
                return;
              }
              if (!rep || rep.status !== "ok") {
                reportErr = HB_SHARE_NAMES[id] + "上报失败";
                return;
              }
              if (action === "show") return hbSleep(1200 + Math.floor(Math.random() * 1500));
              if (action === "tap") return hbSleep(2500 + Math.floor(Math.random() * 2000));
            });
          });
        });

        return reportChain.then(function () {
          if (abortedAuth || abortedRisk) return;
          if (reportErr) {
            failedNotes.push(reportErr);
            return;
          }
          return hbPollShareSettle(acc, id, getCurSnap, absorbSnap, 0).then(function (polled) {
            if (polled.authErr) {
              abortedAuth = polled.authErr;
              return;
            }
            if (polled.riskErr) {
              failedNotes.push(HB_SHARE_NAMES[id] + "受限");
              abortedRisk = true;
              return;
            }
            if (polled.settled) {
              doneMap[id] = true;
              newlyDone++;
            } else {
              failedNotes.push(HB_SHARE_NAMES[id] + "未结算");
            }
          });
        });
      });
    });
  });

  return chain.then(function () {
    if (abortedAuth) {
      return { abortedAuth: abortedAuth, failed: true, errMsg: abortedAuth, line: "" };
    }
    var totalTarget = presentIds.length;
    var totalDone = Object.keys(doneMap).length;
    var line;
    if (failedNotes.length === 0 && totalDone === totalTarget) {
      line = newlyDone === 0
        ? ("每日分享：今日已完成（" + totalDone + "/" + totalTarget + "）")
        : ("每日分享：完成 " + totalDone + "/" + totalTarget + " 项");
    } else {
      line = "每日分享：完成 " + totalDone + "/" + totalTarget + (failedNotes.length ? ("（" + failedNotes.join("、") + "）") : "");
    }
    var hasFail = failedNotes.length > 0 || totalDone < totalTarget;
    return {
      abortedAuth: null,
      failed: hasFail,
      errMsg: hasFail ? (failedNotes.join("、") || "部分分享任务未完成") : "",
      line: line
    };
  });
}

function hbExpDelta(before, after) {
  if (!before || !after || before.exp === null || after.exp === null) return null;
  var delta = after.exp - before.exp;
  if (before.level !== null && after.level !== null) {
    if (after.level === before.level + 1 && before.maxExp !== null && before.exp <= before.maxExp) {
      delta += before.maxExp;
    } else if (after.level !== before.level) {
      return null;
    }
  }
  return isFinite(delta) && delta >= 0 ? delta : null;
}

function hbFormatAssetLine(before, after, expDeltaOverride, expFallback, coinFallback) {
  var cur = after || before;
  if (!cur) return "";
  var expD = (expDeltaOverride !== undefined && expDeltaOverride !== null)
    ? expDeltaOverride
    : hbExpDelta(before, after);
  if ((expD === null || expD === 0) && expFallback && expFallback > 0) expD = expFallback;
  var coinD = (before && after && before.coin !== null && after.coin !== null)
    ? Math.round((after.coin - before.coin) * 100) / 100
    : null;
  if ((coinD === null || coinD <= 0) && coinFallback && coinFallback > 0) coinD = coinFallback;
  var batD = (before && after && before.battery !== null && after.battery !== null)
    ? (after.battery - before.battery)
    : null;

  var deltas = [];
  if (expD !== null && expD > 0) deltas.push("+" + expD + "经验");
  if (coinD !== null && coinD > 0) deltas.push("+" + coinD + "H币");
  if (batD !== null && batD > 0) deltas.push("+" + batD + "盒电");

  var bal = [];
  if (cur.level !== null) bal.push("Lv." + cur.level);
  if (cur.exp !== null) bal.push("经验 " + cur.exp);
  if (cur.coin !== null) bal.push("H币 " + cur.coin);
  if (cur.battery !== null && cur.battery > 0) bal.push("盒电 " + cur.battery);

  if (deltas.length) {
    return "资产变动：" + deltas.join(" ") + (bal.length ? ("（" + bal.join("，") + "）") : "");
  }
  return bal.length ? ("当前资产：" + bal.join("，")) : "";
}

function hbExtractSignRewards(resObj) {
  var r = (resObj && resObj.result) || {};
  var pd = (r.popup && r.popup.data) || r;
  var exp = Number(pd.sign_in_exp || 0);
  var coin = Number(pd.sign_in_coin || 0);
  return {
    exp: isFinite(exp) && exp > 0 ? exp : 0,
    coin: isFinite(coin) && coin > 0 ? coin : 0
  };
}

function hbFormatSignResult(resObj) {
  var r = (resObj && resObj.result) || {};
  var pd = (r.popup && r.popup.data) || r;
  var parts = [];
  if (pd.sign_in_exp && Number(pd.sign_in_exp) > 0) parts.push("+" + Number(pd.sign_in_exp) + "经验");
  if (pd.sign_in_coin && Number(pd.sign_in_coin) > 0) parts.push("+" + Number(pd.sign_in_coin) + "H币");
  var streak = pd.sign_in_streak || r.sign_in_streak;
  if (streak && Number(streak) > 0) parts.push("连签" + Number(streak) + "天");
  return parts.length ? ("签到：签到成功（" + parts.join("，") + "）") : "签到：签到成功";
}

function hbPollSignState(acc, attempt) {
  var delays = [1500, 2500, 4000, 6000];
  if (attempt >= delays.length) return Promise.resolve({ confirmed: false, stateObj: null });
  return hbSleep(delays[attempt]).then(function () {
    return hbNativeGet(acc, "/task/sign_v4/get_sign_state");
  }).then(function (stRes) {
    if (stRes && stRes.status === "ok" && hbSignedToday(stRes.result, Date.now())) {
      return { confirmed: true, stateObj: stRes };
    }
    return hbPollSignState(acc, attempt + 1);
  });
}

function hbRunAccount(acc) {
  var lines = [];
  var resolvedNick = String(acc.nickname || "").trim();

  return hbWebGet(acc, "/task/list_v2/").then(function (task0) {
    if (hbIsAuthError(task0)) {
      return {
        expired: true,
        signFailed: true,
        errMsg: task0.msg || "登录凭证已过期",
        nickname: resolvedNick,
        headline: "登录凭证已过期",
        lines: ["登录凭证已过期，请打开小黑盒 App 刷新"]
      };
    }
    if (hbIsRiskError(task0)) {
      return {
        expired: false,
        signFailed: true,
        errMsg: task0.msg || "触发安全验证或风控",
        nickname: resolvedNick,
        headline: "触发安全验证",
        lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
      };
    }

    var snap0 = hbParseTaskSnapshot(task0);
    if (snap0 && snap0.nickname) resolvedNick = snap0.nickname;
    var curSnap = snap0;
    var expAcc = 0;
    function absorbSnap(nextSnap) {
      if (!nextSnap) return;
      if (nextSnap.nickname) resolvedNick = nextSnap.nickname;
      if (curSnap && expAcc !== null) {
        var stepGain = hbExpDelta(curSnap, nextSnap);
        expAcc = stepGain === null ? null : (expAcc + stepGain);
      }
      curSnap = nextSnap;
    }

    return hbNativeGet(acc, "/task/sign_v4/get_sign_state").then(function (st0) {
      if (hbIsAuthError(st0)) {
        return {
          expired: true,
          signFailed: true,
          errMsg: st0.msg || "登录凭证已过期",
          nickname: resolvedNick,
          headline: "登录凭证已过期",
          lines: ["登录凭证已过期，请打开小黑盒 App 刷新"]
        };
      }
      if (hbIsRiskError(st0)) {
        return {
          expired: false,
          signFailed: true,
          errMsg: st0.msg || "触发安全验证或风控",
          nickname: resolvedNick,
          headline: "触发安全验证",
          lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
        };
      }

      var alreadySigned = (st0 && st0.status === "ok" && hbSignedToday(st0.result, Date.now())) ||
        (snap0 && snap0.signTaskState === "finish");

      var signPhasePromise;
      if (alreadySigned) {
        var streak0 = st0 && st0.result && st0.result.sign_in_streak;
        lines.push(streak0 && Number(streak0) > 0 ? ("签到：今日已签到（连签" + Number(streak0) + "天）") : "签到：今日已签到");
        signPhasePromise = Promise.resolve({
          stop: false,
          confirmed: true,
          didFreshSign: false,
          obsExp: 0,
          obsCoin: 0
        });
      } else {
        signPhasePromise = hbSleep(400 + Math.floor(Math.random() * 400)).then(function () {
          return hbNativeGet(acc, "/task/sign_v3/sign");
        }).then(function (sj) {
          if (hbIsAuthError(sj)) {
            return {
              stop: true,
              result: {
                expired: true,
                signFailed: true,
                errMsg: sj.msg || "登录凭证已过期",
                nickname: resolvedNick,
                headline: "登录凭证已过期",
                lines: ["登录凭证已过期，请打开小黑盒 App 刷新"]
              }
            };
          }
          if (hbIsRiskError(sj)) {
            return {
              stop: true,
              result: {
                expired: false,
                signFailed: true,
                errMsg: sj.msg || "触发安全验证或风控",
                nickname: resolvedNick,
                headline: "触发安全验证",
                lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
              }
            };
          }

          if (!sj || sj.status !== "ok") {
            var em = String((sj && (sj.msg || sj.status)) || "未知错误");
            lines.push("签到：失败（" + em + "）");
            var balErr = hbFormatAssetLine(snap0, null);
            if (balErr) lines.push(balErr);
            return {
              stop: true,
              result: {
                expired: false,
                signFailed: true,
                errMsg: em,
                nickname: resolvedNick,
                headline: "签到失败",
                lines: lines
              }
            };
          }

          var signState = sj.result && String(sj.result.state || "");
          var rw0 = hbExtractSignRewards(sj);
          if (signState === "ignore") {
            lines.push("签到：今日已签到");
            return { stop: false, confirmed: true, didFreshSign: false, obsExp: 0, obsCoin: 0 };
          }
          if (signState === "ok") {
            lines.push(hbFormatSignResult(sj));
            return { stop: false, confirmed: true, didFreshSign: true, obsExp: rw0.exp, obsCoin: rw0.coin };
          }
          return hbPollSignState(acc, 0).then(function (polled) {
            if (polled.confirmed) {
              lines.push(hbFormatSignResult(polled.stateObj));
              var rw1 = hbExtractSignRewards(polled.stateObj);
              return {
                stop: false,
                confirmed: true,
                didFreshSign: true,
                obsExp: Math.max(rw0.exp, rw1.exp),
                obsCoin: Math.max(rw0.coin, rw1.coin)
              };
            }
            lines.push("签到：已提交，到账确认超时");
            var balTimeout = hbFormatAssetLine(snap0, null);
            if (balTimeout) lines.push(balTimeout);
            return {
              stop: true,
              result: {
                expired: false,
                signFailed: true,
                errMsg: "签到到账未确认",
                nickname: resolvedNick,
                headline: lines[0].replace(/^签到：/, ""),
                lines: lines
              }
            };
          });
        });
      }

      return signPhasePromise.then(function (phase) {
        if (phase.stop) return phase.result;

        return hbRunShareTasks(acc, function () { return curSnap; }, absorbSnap).then(function (shareRes) {
          if (shareRes.abortedAuth) {
            return {
              expired: true,
              signFailed: true,
              errMsg: shareRes.abortedAuth,
              nickname: resolvedNick,
              headline: "登录凭证已过期",
              lines: ["登录凭证已过期，请打开小黑盒 App 刷新"]
            };
          }
          if (shareRes.line) lines.push(shareRes.line);

          var finalSnapPromise = (phase.didFreshSign && curSnap === snap0)
            ? hbSleep(600).then(function () {
                return hbWebGet(acc, "/task/list_v2/");
              }).then(function (task1) {
                var s1 = hbParseTaskSnapshot(task1);
                if (s1) absorbSnap(s1);
              })
            : Promise.resolve();

          return finalSnapPromise.then(function () {
            var changedSnap = curSnap !== snap0;
            var assetLine = hbFormatAssetLine(
              snap0,
              changedSnap ? curSnap : null,
              changedSnap ? expAcc : null,
              phase.didFreshSign ? phase.obsExp : 0,
              phase.didFreshSign ? phase.obsCoin : 0
            );
            if (assetLine) lines.push(assetLine);
            var failed = !phase.confirmed || shareRes.failed;
            return {
              expired: false,
              signFailed: failed,
              errMsg: shareRes.failed ? shareRes.errMsg : (phase.confirmed ? "" : "签到到账未确认"),
              nickname: resolvedNick,
              headline: lines[0] ? lines[0].replace(/^签到：/, "") : "执行完成",
              lines: lines
            };
          });
        });
      });
    });
  }).catch(function (e) {
    var msg = String((e && e.message) || e).slice(0, 80);
    return {
      expired: false,
      signFailed: true,
      errMsg: msg,
      nickname: resolvedNick,
      headline: "执行异常",
      lines: ["执行异常：" + msg]
    };
  });
}

function hbMain() {
  var finished = false;
  function finish() {
    if (finished) return;
    finished = true;
    $done();
  }

  var inRuleaf = hbInRuleaf();
  var store = hbLoadStore();
  var accounts = store.accounts;

  if (!accounts.length) {
    var noCookieBody = "请确认已启用插件脚本并开启 MitM，打开「小黑盒」App 进入首页或任务页面后再运行";
    hbFinishNotify(inRuleaf, false, HB_NAME, "未获取到 Cookie", noCookieBody, "未获取到 Cookie，请打开小黑盒 App 获取", []);
    console.log("[" + HB_NAME + "] 未获取到 Cookie" + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
    return;
  }

  var results = [];
  var storeDirty = false;
  var chain = Promise.resolve();

  accounts.forEach(function (acc, idx) {
    chain = chain.then(function () {
      var wait = idx > 0 ? hbSleep(1500 + Math.floor(Math.random() * 1500)) : Promise.resolve();
      return wait.then(function () {
        return hbRunAccount(acc);
      }).then(function (r) {
        if (r.nickname && r.nickname !== acc.nickname) {
          acc.nickname = r.nickname;
          storeDirty = true;
        }
        results.push({ acc: acc, idx: idx, res: r });
      });
    });
  });

  chain.then(function () {
    if (storeDirty) hbSaveStore(accounts);

    if (results.length === 1) {
      var only = results[0];
      var tag = hbAccountLabel(only.acc, 0);
      if (only.res.expired) {
        var expBody = (only.res.errMsg || "登录凭证已过期") + "；请打开一次「小黑盒」App 刷新 Cookie";
        hbFinishNotify(inRuleaf, false, HB_NAME + " · " + tag, "登录态校验失败", expBody, "[" + tag + "] 登录凭证已过期，请打开 App 刷新", []);
      } else {
        var compactSingle = "[" + tag + "] " + only.res.lines.map(hbStripSignPrefix).join("；");
        hbFinishNotify(inRuleaf, !only.res.signFailed, HB_NAME + " · " + tag, only.res.headline, only.res.lines.join("\n"), compactSingle, []);
      }
      console.log("[" + HB_NAME + "] 完成 [" + tag + "] " + only.res.lines.join("；") + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
      hbSet(HB_STATE, Object.assign(hbGet(HB_STATE, {}) || {}, {
        lastRun: Date.now(),
        accountCount: 1,
        lastLines: only.res.lines
      }));
      finish();
      return;
    }

    var okCount = 0;
    var expCount = 0;
    var bodyLines = [];
    var digestLines = [];
    for (var i = 0; i < results.length; i++) {
      var item = results[i];
      var label = hbAccountLabel(item.acc, item.idx);
      if (item.res.expired) {
        expCount++;
        var expLine = "[" + label + "] 登录凭证已过期，请打开小黑盒 App 刷新";
        bodyLines.push(expLine);
        digestLines.push(expLine);
      } else {
        if (!item.res.signFailed) okCount++;
        bodyLines.push("[" + label + "] " + item.res.lines.join("；"));
        digestLines.push("[" + label + "] " + item.res.lines.map(hbStripSignPrefix).join("；"));
      }
    }
    var subtitle = expCount > 0
      ? ("完成 " + okCount + "/" + results.length + "（" + expCount + " 个凭证过期）")
      : ("完成 " + okCount + "/" + results.length + " 个账号");
    var allOk = expCount === 0 && okCount === results.length;
    hbFinishNotify(inRuleaf, allOk, HB_NAME + " · 共 " + results.length + " 个账号", subtitle, bodyLines.join("\n"), subtitle, digestLines);
    console.log("[" + HB_NAME + "] 多账号完成：" + subtitle + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    for (var k = 0; k < bodyLines.length; k++) {
      console.log("[" + HB_NAME + "] " + bodyLines[k]);
    }
    hbSet(HB_STATE, Object.assign(hbGet(HB_STATE, {}) || {}, {
      lastRun: Date.now(),
      accountCount: results.length,
      lastLines: bodyLines
    }));
    finish();
  }).catch(function (e) {
    var errMsg = String((e && e.message) || e).slice(0, 100);
    hbFinishNotify(inRuleaf, false, HB_NAME, "脚本异常", errMsg, "脚本异常：" + errMsg, []);
    console.log("[" + HB_NAME + "] 脚本异常：" + errMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
  });
}

(function () {
  try {
    var isCap = typeof $request !== "undefined" && $request && $request.headers;
    if (isCap) hbCapture();
    else {
      // 以设备本地午夜为起点。窗口外手动运行无需等待。
      var now = new Date();
      var elapsed = now.getMinutes() * 60000 + now.getSeconds() * 1000 + now.getMilliseconds();
      var remaining = now.getHours() === 0 ? 300000 - elapsed : 0;
      var delay = remaining > 0 ? Math.floor(Math.random() * remaining) : 0;
      if (delay > 0) {
        console.log("[" + HB_NAME + "] 计划开始 " + new Date(now.getTime() + delay).toTimeString().slice(0, 8));
        setTimeout(function () {
          try { hbMain(); } catch (e) {
            var errTxt = String(e);
            hbFinishNotify(hbInRuleaf(), false, HB_NAME, "运行异常", errTxt, "运行异常：" + errTxt.slice(0, 80), []);
            $done();
          }
        }, delay);
      } else hbMain();
    }
  } catch (e) {
    if (typeof $response !== "undefined" || (typeof $request !== "undefined" && $request)) {
      try { $done({}); } catch (e2) {}
    } else {
      try {
        var topErr = String(e);
        hbFinishNotify(hbInRuleaf(), false, HB_NAME, "运行异常", topErr, "运行异常：" + topErr.slice(0, 80), []);
        $done();
      } catch (e3) {}
    }
  }
})();
