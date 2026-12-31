/* 什么值得买 · Loon 脚本
 * 基于 enwaiax 适配 Loon
 * 上游来源：https://github.com/enwaiax/smzdm-bot/blob/main/src/smzdm_bot/tasks/checkin.py
 * 参考来源：https://github.com/hex-ci/smzdm_script/blob/main/smzdm_checkin.js
 * 配合 smzdm.plugin 使用。支持多账号。
 */
var SZ_NAME = "什么值得买";
var SZ_STORE = "smzdm_loon_auth_v1";
var SZ_STATE = "smzdm_loon_state_v1";
var SZ_DIGEST = "ruleaf_checkin_smzdm_v1";
var SZ_API_BASE = "https://user-api.smzdm.com";
var SZ_TIME_URL = "https://app-api.smzdm.com/get_server_time";
var SZ_IOS_VERSION = "11.1.92";
var SZ_IOS_VC = "172.4";
var SZ_IOS_SIGN_KEY = "zok5JtAq3$QixaA%mncn*jGWlEpSL3E1";
var SZ_DEFAULT_UA = "smzdm_iphone_V" + SZ_IOS_VERSION + " rv:" + SZ_IOS_VC + " (iPhone;iPhone18.0;zh)smzdmapp";

function szMd5(str) {
  function rotl(x, c) { return (x << c) | (x >>> (32 - c)); }
  function toBytes(s) {
    var out = [], i, c;
    for (i = 0; i < s.length; i++) {
      c = s.charCodeAt(i);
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
    return out;
  }
  var bytes = toBytes(String(str));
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

function szGet(key, def) {
  try {
    var s = $persistentStore.read(key);
    return s ? JSON.parse(s) : def;
  } catch (e) {
    return def;
  }
}

function szSet(key, val) {
  try { $persistentStore.write(JSON.stringify(val), key); } catch (e) {}
}

function szHeader(h, name) {
  h = h || {};
  var ks = Object.keys(h);
  for (var i = 0; i < ks.length; i++) {
    if (ks[i].toLowerCase() === name.toLowerCase()) return String(h[ks[i]] || "").trim();
  }
  return "";
}

function szSleep(ms) {
  return new Promise(function (resolve) { setTimeout(resolve, ms); });
}

function szPad(n) { return n < 10 ? "0" + n : String(n); }

function szLocalYmd() {
  var d = new Date();
  return d.getFullYear() + "-" + szPad(d.getMonth() + 1) + "-" + szPad(d.getDate());
}

function szParseQuery(str) {
  var out = {};
  if (!str) return out;
  var parts = String(str).split("&");
  for (var i = 0; i < parts.length; i++) {
    if (!parts[i]) continue;
    var eq = parts[i].indexOf("=");
    var k = eq >= 0 ? parts[i].slice(0, eq) : parts[i];
    var v = eq >= 0 ? parts[i].slice(eq + 1) : "";
    try { k = decodeURIComponent(k.replace(/\+/g, " ")); v = decodeURIComponent(v.replace(/\+/g, " ")); } catch (e) {}
    out[k] = v;
  }
  return out;
}

function szInRuleaf() {
  if (typeof $argument === "undefined" || !$argument) return false;
  var params = typeof $argument === "string" ? szParseQuery($argument) : $argument;
  return !!(params && params.smzdmEnabled !== undefined && params.smzdmEnabled !== null && params.smzdmEnabled !== "");
}

function szStripSignPrefix(line) {
  return String(line || "").replace(/^签到：/, "");
}

var SZ_MANUAL = typeof $script !== "undefined" && $script && $script.name === SZ_NAME + "手动签到";

function szDone(popup) {
  if (popup) $done(popup);
  else $done();
}

function szReport(inRuleaf, ok, title, subtitle, body, summary, detailLines) {
  szSet(SZ_DIGEST, {
    id: "smzdm",
    name: SZ_NAME,
    date: szLocalYmd(),
    updatedAt: Date.now(),
    ok: !!ok,
    summary: String(summary || subtitle || ""),
    lines: Array.isArray(detailLines) ? detailLines : []
  });
  if (SZ_MANUAL) {
    var firstLine = String(body || "").split("\n")[0].replace(/^签到：/, "");
    var content = subtitle && subtitle !== firstLine ? [subtitle, body].filter(Boolean).join("\n") : body;
    return { title: title, content: content || summary || "执行完成" };
  }
  if (!inRuleaf) $notification.post(title, subtitle, body);
}

function szStripTags(str) {
  return String(str || "").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
}

function szSanitizeCookie(raw) {
  return String(raw || "").replace(/[\r\n]+/g, " ").trim();
}

function szParseCookies(cookieStr) {
  var map = {};
  var lower = {};
  var s = szSanitizeCookie(cookieStr);
  if (!s) return { map: map, lower: lower };
  var parts = s.split(";");
  for (var i = 0; i < parts.length; i++) {
    var seg = parts[i].trim();
    if (!seg) continue;
    var eq = seg.indexOf("=");
    if (eq <= 0) continue;
    var k = seg.slice(0, eq).trim();
    var v = seg.slice(eq + 1).trim();
    try { v = decodeURIComponent(v); } catch (e) {}
    if (k) {
      map[k] = v;
      lower[k.toLowerCase()] = v;
    }
  }
  return { map: map, lower: lower };
}

function szCookieVal(parsed, name) {
  if (!parsed) return "";
  if (parsed.map && parsed.map[name] !== undefined) return String(parsed.map[name]).trim();
  if (parsed.lower && parsed.lower[name.toLowerCase()] !== undefined) return String(parsed.lower[name.toLowerCase()]).trim();
  return "";
}

function szValidSess(sess) {
  var s = String(sess || "").trim();
  if (!s || s.length < 16 || /^(0|null|undefined)$/i.test(s)) return "";
  return s;
}

function szCleanUid(val) {
  var s = String(val === undefined || val === null ? "" : val).trim();
  if (!s || s === "0" || /^(null|undefined)$/i.test(s)) return "";
  return s;
}

function szLoadStore() {
  var raw = szGet(SZ_STORE, null);
  var accounts = [];
  if (raw && Array.isArray(raw.accounts)) {
    for (var i = 0; i < raw.accounts.length; i++) {
      var item = raw.accounts[i];
      if (!item || typeof item !== "object") continue;
      var cookie = szSanitizeCookie(item.cookie);
      var parsed = szParseCookies(cookie);
      var sess = szValidSess(item.sess || szCookieVal(parsed, "sess"));
      if (cookie && sess) {
        var copy = Object.assign({}, item);
        copy.cookie = cookie;
        copy.sess = sess;
        copy.uid = szCleanUid(copy.uid || szCookieVal(parsed, "smzdm_id"));
        accounts.push(copy);
      }
    }
  }
  return { accounts: accounts };
}

function szSaveStore(accounts) {
  szSet(SZ_STORE, { accounts: accounts });
}

function szAccountLabel(acc, idx) {
  var nick = String((acc && acc.nickname) || "").trim();
  if (nick) return nick.length > 12 ? nick.slice(0, 12) : nick;
  var uid = szCleanUid(acc && acc.uid);
  if (uid) return "账号" + (idx + 1) + "(" + uid.slice(-4) + ")";
  return "账号" + (idx + 1);
}

function szUpsertAccount(accounts, incoming) {
  var list = Array.isArray(accounts) ? accounts.slice() : [];
  var inUid = szCleanUid(incoming.uid);
  var inSess = szValidSess(incoming.sess);
  var matchIdxs = [];

  for (var i = 0; i < list.length; i++) {
    var a = list[i] || {};
    var aUid = szCleanUid(a.uid);
    var sameUid = !!(inUid && aUid && inUid === aUid);
    var conflictUid = !!(inUid && aUid && inUid !== aUid);
    var sameSess = !conflictUid && !!(inSess && a.sess && a.sess === inSess);
    if (sameUid || sameSess) matchIdxs.push(i);
  }

  if (matchIdxs.length === 0) {
    var created = {
      uid: inUid,
      nickname: String(incoming.nickname || "").trim(),
      sess: inSess,
      cookie: szSanitizeCookie(incoming.cookie),
      ua: String(incoming.ua || "").trim(),
      appVersion: String(incoming.appVersion || "").trim(),
      updatedAt: Date.now(),
      lastCapNotify: 0
    };
    list.push(created);
    return { accounts: list, index: list.length - 1, action: "added", dirty: true };
  }

  var primaryIdx = matchIdxs[0];
  var target = Object.assign({}, list[primaryIdx]);
  var oldSess = String(target.sess || "");
  var dirty = false;

  for (var m = 1; m < matchIdxs.length; m++) {
    var sec = list[matchIdxs[m]] || {};
    if (!target.uid && sec.uid) target.uid = szCleanUid(sec.uid);
    if (!target.nickname && sec.nickname) target.nickname = String(sec.nickname).trim();
    if (sec.lastCapNotify && sec.lastCapNotify > (target.lastCapNotify || 0)) {
      target.lastCapNotify = sec.lastCapNotify;
    }
    dirty = true;
  }

  if (inUid && inUid !== target.uid) {
    target.uid = inUid;
    dirty = true;
  }
  var fields = ["nickname", "cookie", "ua", "appVersion"];
  for (var f = 0; f < fields.length; f++) {
    var k = fields[f];
    var val = String(incoming[k] || "").trim();
    if (val && val !== target[k]) {
      target[k] = val;
      dirty = true;
    }
  }

  var sessChanged = false;
  if (inSess) {
    if (inSess !== oldSess) {
      sessChanged = true;
      target.updatedAt = Date.now();
    }
    if (inSess !== target.sess) {
      target.sess = inSess;
      dirty = true;
    }
  }

  list[primaryIdx] = target;
  for (var r = matchIdxs.length - 1; r >= 1; r--) {
    list.splice(matchIdxs[r], 1);
  }

  return {
    accounts: list,
    index: primaryIdx,
    action: sessChanged ? "updated" : "unchanged",
    dirty: dirty || sessChanged
  };
}

function szExtractProfileFromBody(body, parsedCookie) {
  var uid = szCleanUid(szCookieVal(parsedCookie, "smzdm_id"));
  if (!uid && body && typeof body === "object") {
    uid = szCleanUid(body.smzdm_id);
    if (!uid && body.data && typeof body.data === "object") {
      uid = szCleanUid(body.data.smzdm_id || (body.data.base && body.data.base.user_smzdm_id));
    }
  }
  var nickname = "";
  if (body && body.data && typeof body.data === "object") {
    nickname = String(
      body.data.nickname ||
      (body.data.base && (body.data.base.nickname || body.data.base.user_name)) ||
      ""
    ).trim();
  }
  if (!nickname && parsedCookie) {
    nickname = szCookieVal(parsedCookie, "c_name") || szCookieVal(parsedCookie, "user_name") || "";
  }
  return { uid: uid, nickname: nickname };
}

function szCapture() {
  try {
    var cookie = szSanitizeCookie(szHeader($request.headers, "Cookie"));
    if (!cookie) {
      $done({});
      return;
    }
    var parsed = szParseCookies(cookie);
    var sess = szValidSess(szCookieVal(parsed, "sess"));
    if (!sess) {
      $done({});
      return;
    }

    var rawBody = (typeof $response !== "undefined" && $response && $response.body) ? $response.body : "";
    if (!rawBody) {
      $done({});
      return;
    }

    var body = null;
    try { body = JSON.parse(rawBody); } catch (e) {}
    if (!body || typeof body !== "object" || String(body.error_code) !== "0") {
      $done({});
      return;
    }

    var prof = szExtractProfileFromBody(body, parsed);
    var ua = szHeader($request.headers, "User-Agent");
    var appVersion = szCookieVal(parsed, "device_smzdm_version") || szCookieVal(parsed, "v") || "";

    var incoming = {
      uid: prof.uid,
      nickname: prof.nickname,
      sess: sess,
      cookie: cookie,
      ua: ua,
      appVersion: appVersion
    };

    var store = szLoadStore();
    var res = szUpsertAccount(store.accounts, incoming);
    var acc = res.accounts[res.index];
    var tag = szAccountLabel(acc, res.index);
    var now = Date.now();
    var notified = false;

    if (res.action === "added" && now - (acc.lastCapNotify || 0) > 5000) {
      acc.lastCapNotify = now;
      szSaveStore(res.accounts);
      $notification.post(SZ_NAME + " · " + tag, "账号已添加（共 " + res.accounts.length + " 个）", "登录凭证已自动保存，可手动运行一次签到确认状态");
      notified = true;
    } else if (res.action === "updated" && now - (acc.lastCapNotify || 0) > 60000) {
      acc.lastCapNotify = now;
      szSaveStore(res.accounts);
      $notification.post(SZ_NAME + " · " + tag, "Cookie 已更新（共 " + res.accounts.length + " 个）", "登录凭证已自动刷新");
      notified = true;
    } else if (res.dirty) {
      szSaveStore(res.accounts);
    }

    console.log(
      "[" + SZ_NAME + "] 捕获检查 action=" + res.action +
      " 账号=" + tag +
      " 总数=" + res.accounts.length +
      " sess长度=" + acc.sess.length +
      " ver=" + (acc.appVersion || SZ_IOS_VERSION) +
      (notified ? " 已通知" : "")
    );
  } catch (e) {
    console.log("[" + SZ_NAME + "] 捕获异常 " + String(e));
  }
  $done({});
}

function szSignForm(extraFields, acc, nowMs) {
  var parsed = szParseCookies(acc.cookie);
  var rawPlatform = szCookieVal(parsed, "device_smzdm").toLowerCase();
  var platform = (rawPlatform === "iphone" || rawPlatform === "ipad") ? rawPlatform : "iphone";
  var ver = acc.appVersion || szCookieVal(parsed, "device_smzdm_version") || szCookieVal(parsed, "v") || SZ_IOS_VERSION;
  var tsMs = isFinite(Number(nowMs)) ? Number(nowMs) : Date.now();

  var fields = {
    weixin: "1",
    basic_v: "0",
    f: platform,
    v: ver,
    time: String(Math.floor(tsMs / 1000)) + "000",
    zhuanzai_ab: "d"
  };

  if (extraFields && typeof extraFields === "object") {
    var eks = Object.keys(extraFields);
    for (var i = 0; i < eks.length; i++) {
      var ek = eks[i];
      if (extraFields[ek] !== undefined && extraFields[ek] !== null) {
        fields[ek] = String(extraFields[ek]);
      }
    }
  }

  var keys = Object.keys(fields).sort();
  var parts = [];
  for (var j = 0; j < keys.length; j++) {
    var k = keys[j];
    var norm = String(fields[k]).replace(/ /g, "");
    if (norm !== "") {
      parts.push(k + "=" + norm);
    }
  }

  var signPayload = parts.join("&") + "&key=" + SZ_IOS_SIGN_KEY;
  fields.sign = szMd5(signPayload).toUpperCase();
  return fields;
}

function szSerializeForm(form) {
  var keys = Object.keys(form);
  var out = [];
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    out.push(encodeURIComponent(k) + "=" + encodeURIComponent(String(form[k])));
  }
  return out.join("&");
}

function szRequestKey(nowMs) {
  var rnd = Math.floor(Math.random() * 90000000) + 10000000;
  var sec = Math.floor((isFinite(Number(nowMs)) ? Number(nowMs) : Date.now()) / 1000);
  return String(rnd) + String(sec);
}

function szBuildHeaders(acc, nowMs) {
  var ua = acc.ua || SZ_DEFAULT_UA;
  return {
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh-Hans;q=0.9",
    "Content-Type": "application/x-www-form-urlencoded",
    "request_key": szRequestKey(nowMs),
    "User-Agent": ua,
    "Cookie": acc.cookie
  };
}

function szSyncServerTime() {
  return new Promise(function (resolve) {
    var opts = {
      url: SZ_TIME_URL,
      headers: {
        "Accept": "*/*",
        "User-Agent": SZ_DEFAULT_UA
      },
      timeout: 4000,
      insecure: false,
      "auto-redirect": false
    };
    $httpClient.get(opts, function (error, response) {
      if (error || !response || !response.headers) {
        resolve(0);
        return;
      }
      var dateHdr = szHeader(response.headers, "Date");
      var serverMs = dateHdr ? Date.parse(dateHdr) : NaN;
      if (isFinite(serverMs) && serverMs > 0) {
        var diff = serverMs - Date.now();
        resolve(Math.abs(diff) > 60000 ? diff : 0);
        return;
      }
      resolve(0);
    });
  });
}

function szPostApi(path, extraFields, acc, offsetMs, timeoutMs) {
  return new Promise(function (resolve) {
    var nowMs = Date.now() + (Number(offsetMs) || 0);
    var form = szSignForm(extraFields, acc, nowMs);
    var opts = {
      url: SZ_API_BASE + (path.charAt(0) === "/" ? path : "/" + path),
      headers: szBuildHeaders(acc, nowMs),
      body: szSerializeForm(form),
      timeout: timeoutMs || 12000,
      insecure: false,
      "auto-redirect": false
    };
    $httpClient.post(opts, function (error, response, data) {
      if (error || !response) {
        resolve({ _http: 0, error_code: "-501", error_msg: "网络异常或请求超时" });
        return;
      }
      var status = Number(response.status || response.statusCode || 0);
      try {
        var json = JSON.parse(data);
        if (!json || typeof json !== "object") {
          resolve({ _http: status, error_code: "-500", error_msg: "非对象JSON响应(" + status + ")" });
          return;
        }
        json._http = status;
        resolve(json);
      } catch (e) {
        if (status === 401 || status === 403) {
          resolve({ _http: status, error_code: String(status), error_msg: "登录凭证已过期(" + status + ")" });
        } else if (status === 429) {
          resolve({ _http: status, error_code: "429", error_msg: "请求过于频繁(429)" });
        } else {
          resolve({ _http: status, error_code: "-500", error_msg: "非JSON响应(" + status + ")" });
        }
      }
    });
  });
}

function szIsAuthError(j) {
  if (!j || typeof j !== "object") return false;
  if (j._http === 401 || j._http === 403) return true;
  if (String(j.error_code) === "0") return false;
  var code = String(j.error_code || "");
  var msg = String(j.error_msg || j.msg || j.message || "");
  if (/未登录|请先登录|登录.*(过期|失效|超时)|重新登录|sess.*(过期|失效|无效)|token.*(过期|失效|无效)|unauthorized/i.test(msg)) {
    return true;
  }
  if ((code === "11111" || code === "99") && /登录|凭证|会话/i.test(msg)) {
    return true;
  }
  return false;
}

function szIsRiskError(j) {
  if (!j || typeof j !== "object") return false;
  if (j._http === 429) return true;
  if (String(j.error_code) === "0") return false;
  var msg = String(j.error_msg || j.msg || j.message || "");
  return /验证码|安全验证|风控|操作频繁|请求过于频繁|geetest|captcha/i.test(msg);
}

function szHasExtraReward(cardResp) {
  var rows = cardResp && cardResp.data && Array.isArray(cardResp.data.rows) ? cardResp.data.rows : [];
  for (var i = 0; i < rows.length; i++) {
    var item = rows[i];
    if (
      item &&
      item.cell_data &&
      item.cell_data.checkin_continue &&
      item.cell_data.checkin_continue.continue_checkin_reward_show
    ) {
      return true;
    }
  }
  return false;
}

function szFormatNormalReward(ar) {
  if (!ar || String(ar.error_code) !== "0" || !ar.data || !ar.data.normal_reward) return "";
  var normal = ar.data.normal_reward;
  var parts = [];
  var add = normal.reward_add || {};
  var gift = normal.gift || {};

  if (add.title || add.content) {
    var addTxt = [szStripTags(add.title), szStripTags(add.content)].filter(function (s) { return !!s; }).join(" ");
    if (addTxt) parts.push(addTxt);
  } else if (gift.content) {
    var giftContent = szStripTags(gift.content);
    if (giftContent) parts.push(giftContent);
  }

  var second = "";
  if (gift.title && gift.content_str) {
    second = szStripTags(gift.title) + " " + szStripTags(gift.content_str);
  } else if (gift.content_str) {
    second = szStripTags(gift.content_str);
  } else if (gift.sub_content) {
    second = szStripTags(gift.sub_content);
  } else if (gift.title) {
    second = szStripTags(gift.title);
  }
  if (second && parts.indexOf(second) < 0) parts.push(second);

  return parts.join("，");
}

function szFormatCheckinLine(data) {
  var days = data && data.daily_num !== undefined && data.daily_num !== null && data.daily_num !== ""
    ? String(data.daily_num)
    : "";
  var head = days ? ("签到：已连签 " + days + " 天") : "签到：签到成功";
  var details = [];
  if (data && data.cgold !== undefined && data.cgold !== null && data.cgold !== "") details.push("金币 " + data.cgold);
  if (data && data.pre_re_silver !== undefined && data.pre_re_silver !== null && data.pre_re_silver !== "") details.push("碎银 " + data.pre_re_silver);
  else if (data && data.cpoints !== undefined && data.cpoints !== null && data.cpoints !== "") details.push("积分 " + data.cpoints);
  if (data && data.cards !== undefined && data.cards !== null && data.cards !== "") details.push("补签卡 " + data.cards);
  return details.length ? (head + "（" + details.join("，") + "）") : head;
}

function szFormatVipLine(vipData) {
  var vip = vipData && vipData.vip && typeof vipData.vip === "object" ? vipData.vip : null;
  if (!vip) return "";
  var parts = [];
  if (vip.exp_level !== undefined && vip.exp_level !== null && vip.exp_level !== "") {
    parts.push("V" + vip.exp_level);
  }
  var expVal = (vip.exp_current_level !== undefined && vip.exp_current_level !== null && vip.exp_current_level !== "")
    ? vip.exp_current_level
    : vip.exp_current;
  if (expVal !== undefined && expVal !== null && expVal !== "") {
    parts.push("经验 " + expVal);
  }
  if (vip.exp_level_expire) {
    parts.push("有效期至 " + String(vip.exp_level_expire).trim());
  }
  return parts.length ? ("值会员：" + parts.join("，")) : "";
}

function szRunAccount(acc, offsetMs) {
  var lines = [];
  var resolvedUid = szCleanUid(acc.uid);
  var resolvedNick = String(acc.nickname || "").trim();

  function jitter(minMs, maxMs) {
    return szSleep(minMs + Math.floor(Math.random() * (maxMs - minMs + 1)));
  }

  return szPostApi("/checkin/show_view_v2", { is_install_zhangdama: "0" }, acc, offsetMs, 12000).then(function (card0) {
    if (szIsAuthError(card0)) {
      return {
        expired: true,
        signFailed: true,
        errMsg: card0.error_msg || "登录凭证已过期",
        uid: resolvedUid,
        nickname: resolvedNick,
        headline: "登录凭证已过期",
        lines: ["登录凭证已过期，请打开什么值得买 App 刷新"]
      };
    }
    if (szIsRiskError(card0)) {
      return {
        expired: false,
        signFailed: true,
        errMsg: card0.error_msg || "触发安全验证或风控",
        uid: resolvedUid,
        nickname: resolvedNick,
        headline: "触发安全验证",
        lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
      };
    }

    return jitter(400, 900).then(function () {
      return szPostApi("/checkin", {}, acc, offsetMs, 12000);
    }).then(function (cj) {
      if (szIsAuthError(cj)) {
        return {
          expired: true,
          signFailed: true,
          errMsg: cj.error_msg || "登录凭证已过期",
          uid: resolvedUid,
          nickname: resolvedNick,
          headline: "登录凭证已过期",
          lines: ["登录凭证已过期，请打开什么值得买 App 刷新"]
        };
      }
      if (szIsRiskError(cj)) {
        return {
          expired: false,
          signFailed: true,
          errMsg: cj.error_msg || "触发安全验证或风控",
          uid: resolvedUid,
          nickname: resolvedNick,
          headline: "触发安全验证",
          lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
        };
      }

      var signFailed = false;
      if (cj && String(cj.error_code) === "0" && cj.data) {
        if (!resolvedUid && cj.smzdm_id) resolvedUid = szCleanUid(cj.smzdm_id);
        lines.push(szFormatCheckinLine(cj.data));
      } else {
        var errMsg = String((cj && (cj.error_msg || cj.msg || cj.message)) || "未知错误");
        if (/已签到|已签|重复|今日已/.test(errMsg)) {
          lines.push("签到：今日已签到");
        } else {
          lines.push("签到：失败（" + errMsg + "）");
          signFailed = true;
          return {
            expired: false,
            signFailed: true,
            errMsg: errMsg,
            uid: resolvedUid,
            nickname: resolvedNick,
            headline: "签到失败",
            lines: lines
          };
        }
      }

      return jitter(400, 800).then(function () {
        return szPostApi("/checkin/all_reward", {}, acc, offsetMs, 12000);
      }).then(function (ar) {
        if (ar && String(ar.error_code) === "0") {
          var rewardTxt = szFormatNormalReward(ar);
          if (rewardTxt) lines.push("签到奖励：" + rewardTxt);
        }
        return jitter(400, 800);
      }).then(function () {
        return szPostApi("/checkin/show_view_v2", { is_install_zhangdama: "0" }, acc, offsetMs, 12000);
      }).then(function (card1) {
        if (!szHasExtraReward(card1)) return null;
        return jitter(500, 900).then(function () {
          return szPostApi("/checkin/extra_reward", {}, acc, offsetMs, 12000);
        }).then(function (er) {
          if (er && String(er.error_code) === "0" && er.data) {
            var title = szStripTags(er.data.title);
            var giftTxt = er.data.gift ? szStripTags(er.data.gift.content || er.data.gift.content_str) : "";
            var extraMsg = [title, giftTxt].filter(function (s) { return !!s; }).join("：");
            lines.push("连签奖励：" + (extraMsg || "已领取"));
          } else if (er && er.error_msg) {
            lines.push("连签奖励：领取失败（" + szStripTags(er.error_msg) + "）");
          }
        });
      }).then(function () {
        return jitter(400, 800);
      }).then(function () {
        return szPostApi("/vip", {
          activity_is_new_user: "0",
          create_center_view: "empty",
          with_is_create: "1"
        }, acc, offsetMs, 12000);
      }).then(function (vj) {
        if (vj && String(vj.error_code) === "0") {
          var p = szExtractProfileFromBody(vj, null);
          if (p.uid) resolvedUid = p.uid;
          if (p.nickname) resolvedNick = p.nickname;
          var vipLine = szFormatVipLine(vj.data);
          if (vipLine) lines.push(vipLine);
        }
        return {
          expired: false,
          signFailed: signFailed,
          errMsg: "",
          uid: resolvedUid,
          nickname: resolvedNick,
          headline: lines[0] ? lines[0].replace(/^签到：/, "") : "执行完成",
          lines: lines
        };
      });
    });
  }).catch(function (e) {
    var msg = String((e && e.message) || e).slice(0, 80);
    return {
      expired: false,
      signFailed: true,
      errMsg: msg,
      uid: resolvedUid,
      nickname: resolvedNick,
      headline: "执行异常",
      lines: ["执行异常：" + msg]
    };
  });
}

function szMain() {
  var finished = false;
  var popup;
  function finish() {
    if (finished) return;
    finished = true;
    szDone(popup);
  }

  var inRuleaf = szInRuleaf();
  var store = szLoadStore();
  var accounts = store.accounts;

  if (!accounts.length) {
    var noCookieBody = "请确认已启用插件脚本并开启 MitM，打开「什么值得买」App 进入我的或签到页面后再运行";
    popup = szReport(inRuleaf, false, SZ_NAME, "未获取到 Cookie", noCookieBody, "未获取到 Cookie，请打开什么值得买 App 获取", []);
    console.log("[" + SZ_NAME + "] 未获取到 Cookie" + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
    return;
  }

  szSyncServerTime().then(function (offsetMs) {
    var results = [];
    var storeDirty = false;
    var chain = Promise.resolve();

    accounts.forEach(function (acc, idx) {
      chain = chain.then(function () {
        var wait = idx > 0 ? szSleep(1500 + Math.floor(Math.random() * 1500)) : Promise.resolve();
        return wait.then(function () {
          return szRunAccount(acc, offsetMs);
        }).then(function (r) {
          if (r.uid && r.uid !== acc.uid) {
            acc.uid = r.uid;
            storeDirty = true;
          }
          if (r.nickname && r.nickname !== acc.nickname) {
            acc.nickname = r.nickname;
            storeDirty = true;
          }
          results.push({ acc: acc, idx: idx, res: r });
        });
      });
    });

    return chain.then(function () {
      if (storeDirty) szSaveStore(accounts);

      if (results.length === 1) {
        var only = results[0];
        var tag = szAccountLabel(only.acc, 0);
        if (only.res.expired) {
          var expBody = (only.res.errMsg || "登录凭证已过期") + "；请打开一次「什么值得买」App 进入我的页面刷新 Cookie";
          popup = szReport(inRuleaf, false, SZ_NAME + " · " + tag, "登录态校验失败", expBody, "[" + tag + "] 登录凭证已过期，请打开 App 刷新", []);
        } else {
          var compactSingle = "[" + tag + "] " + only.res.lines.map(szStripSignPrefix).join("；");
          popup = szReport(inRuleaf, !only.res.signFailed, SZ_NAME + " · " + tag, only.res.headline, only.res.lines.join("\n"), compactSingle, []);
        }
        console.log("[" + SZ_NAME + "] 完成 [" + tag + "] " + only.res.lines.join("；") + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
        szSet(SZ_STATE, Object.assign(szGet(SZ_STATE, {}) || {}, {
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
        var label = szAccountLabel(item.acc, item.idx);
        if (item.res.expired) {
          expCount++;
          var expLine = "[" + label + "] 登录凭证已过期，请打开什么值得买 App 刷新";
          bodyLines.push(expLine);
          digestLines.push(expLine);
        } else {
          if (!item.res.signFailed) okCount++;
          bodyLines.push("[" + label + "] " + item.res.lines.join("；"));
          digestLines.push("[" + label + "] " + item.res.lines.map(szStripSignPrefix).join("；"));
        }
      }
      var subtitle = expCount > 0
        ? ("完成 " + okCount + "/" + results.length + "（" + expCount + " 个凭证过期）")
        : ("完成 " + okCount + "/" + results.length + " 个账号");
      var allOk = expCount === 0 && okCount === results.length;
      popup = szReport(inRuleaf, allOk, SZ_NAME + " · 共 " + results.length + " 个账号", subtitle, bodyLines.join("\n"), subtitle, digestLines);
      console.log("[" + SZ_NAME + "] 多账号完成：" + subtitle + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
      for (var k = 0; k < bodyLines.length; k++) {
        console.log("[" + SZ_NAME + "] " + bodyLines[k]);
      }
      szSet(SZ_STATE, Object.assign(szGet(SZ_STATE, {}) || {}, {
        lastRun: Date.now(),
        accountCount: results.length,
        lastLines: bodyLines
      }));
      finish();
    });
  }).catch(function (e) {
    var errMsg = String((e && e.message) || e).slice(0, 100);
    popup = szReport(inRuleaf, false, SZ_NAME, "脚本异常", errMsg, "脚本异常：" + errMsg, []);
    console.log("[" + SZ_NAME + "] 脚本异常：" + errMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
  });
}

(function () {
  try {
    var isCap = typeof $request !== "undefined" && $request && $request.headers;
    if (isCap) szCapture();
    else {
      // 手动签到即使在午夜的定时窗口内也直接启动。
      var now = new Date();
      var elapsed = now.getMinutes() * 60000 + now.getSeconds() * 1000 + now.getMilliseconds();
      var remaining = !SZ_MANUAL && now.getHours() === 0 ? 300000 - elapsed : 0;
      var delay = remaining > 0 ? Math.floor(Math.random() * remaining) : 0;
      if (delay > 0) {
        console.log("[" + SZ_NAME + "] 计划开始 " + new Date(now.getTime() + delay).toTimeString().slice(0, 8));
        setTimeout(function () {
          try { szMain(); } catch (e) {
            var errTxt = String(e);
            szDone(szReport(szInRuleaf(), false, SZ_NAME, "运行异常", errTxt, "运行异常：" + errTxt.slice(0, 80), []));
          }
        }, delay);
      } else szMain();
    }
  } catch (e) {
    if (typeof $response !== "undefined" || (typeof $request !== "undefined" && $request)) {
      try { $done({}); } catch (e2) {}
    } else {
      try {
        var topErr = String(e);
        szDone(szReport(szInRuleaf(), false, SZ_NAME, "运行异常", topErr, "运行异常：" + topErr.slice(0, 80), []));
      } catch (e3) {}
    }
  }
})();
