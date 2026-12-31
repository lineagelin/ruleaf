/* 三得利 · Loon 脚本
 * 基于 TG@xzxxn777 适配 Loon
 * https://github.com/xzxxn777/Surge/blob/main/Script/SDL/SDL.js
 * 配合 suntory.plugin 使用。支持多账号。
 */
var SD_NAME = "三得利";
var SD_STORE = "suntory_loon_auth_v1";
var SD_STATE = "suntory_loon_state_v1";
var SD_DIGEST = "ruleaf_checkin_suntory_v1";
var SD_API_BASE = "https://xiaodian.miyatech.com/api";
var SD_WX_APP_ID = "wxb33ed03c6c715482";
var SD_MINIAPP_ID = 159;
var SD_HH_FROM = "20230130307725";
var SD_HH_VER = "0.6.4";
var SD_X_VER = "2.3.5";
var SD_HH_CI = "saas-wechat-app";
var SD_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 27_2_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.81(0x18005131) NetType/WIFI Language/zh_CN";
var SD_REF = "https://servicewechat.com/wxb33ed03c6c715482/28/page-frame.html";

function sdGet(key, def) {
  try {
    var s = $persistentStore.read(key);
    return s ? JSON.parse(s) : def;
  } catch (e) {
    return def;
  }
}

function sdSet(key, val) {
  try { $persistentStore.write(JSON.stringify(val), key); } catch (e) {}
}

function sdHeader(h, name) {
  h = h || {};
  var ks = Object.keys(h);
  for (var i = 0; i < ks.length; i++) {
    if (ks[i].toLowerCase() === name.toLowerCase()) return String(h[ks[i]] || "").trim();
  }
  return "";
}

function sdMaskPhone(m) {
  m = String(m || "").trim();
  if (!m) return "";
  if (m.indexOf("*") >= 0) return m;
  return m.length >= 7 ? m.slice(0, 3) + "****" + m.slice(-4) : "";
}

function sdSleep(ms) {
  return new Promise(function (resolve) { setTimeout(resolve, ms); });
}

function sdPad(n) { return n < 10 ? "0" + n : String(n); }

function sdLocalYmd() {
  var d = new Date();
  return d.getFullYear() + "-" + sdPad(d.getMonth() + 1) + "-" + sdPad(d.getDate());
}

function sdParseQuery(str) {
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

function sdInRuleaf() {
  if (typeof $argument === "undefined" || !$argument) return false;
  var params = typeof $argument === "string" ? sdParseQuery($argument) : $argument;
  return !!(params && params.suntoryEnabled !== undefined && params.suntoryEnabled !== null && params.suntoryEnabled !== "");
}

function sdStripSignPrefix(line) {
  return String(line || "").replace(/^签到：/, "");
}

var SD_MANUAL = typeof $script !== "undefined" && $script && $script.name === SD_NAME + "手动签到";

function sdDone(popup) {
  if (popup) $done(popup);
  else $done();
}

function sdReport(inRuleaf, ok, title, subtitle, body, summary, detailLines) {
  sdSet(SD_DIGEST, {
    id: "suntory",
    name: SD_NAME,
    date: sdLocalYmd(),
    updatedAt: Date.now(),
    ok: !!ok,
    summary: String(summary || subtitle || ""),
    lines: Array.isArray(detailLines) ? detailLines : []
  });
  if (SD_MANUAL) {
    var firstLine = String(body || "").split("\n")[0].replace(/^签到：/, "");
    var content = subtitle && subtitle !== firstLine ? [subtitle, body].filter(Boolean).join("\n") : body;
    return { title: title, content: content || summary || "执行完成" };
  }
  if (!inRuleaf) $notification.post(title, subtitle, body);
}

function sdBareToken(raw) {
  var s = String(raw || "").trim();
  if (!s) return "";
  return s.replace(/^bearer\s+/i, "").trim();
}

function sdNormalizeAuth(raw) {
  var s = String(raw || "").trim();
  if (!s) return "";
  var m = /^bearer\s+(.+)$/i.exec(s);
  var bare = m ? m[1].trim() : s;
  if (!bare || bare.length < 16 || /^(null|undefined)$/i.test(bare)) return "";
  return m ? (s.slice(0, 6) + " " + bare) : ("bearer " + bare);
}

function sdLoadStore() {
  var raw = sdGet(SD_STORE, null);
  var accounts = [];
  if (raw && Array.isArray(raw.accounts)) {
    for (var i = 0; i < raw.accounts.length; i++) {
      var item = raw.accounts[i];
      if (item && typeof item === "object" && sdNormalizeAuth(item.token)) {
        accounts.push(Object.assign({}, item));
      }
    }
  } else if (raw && typeof raw === "object" && sdNormalizeAuth(raw.token)) {
    // 自动兼容旧版单账号存储结构
    accounts.push(Object.assign({}, raw));
  }
  return { accounts: accounts };
}

function sdSaveStore(accounts) {
  sdSet(SD_STORE, { accounts: accounts });
}

function sdAccountLabel(acc, idx) {
  var masked = sdMaskPhone(acc && acc.phone);
  if (masked) return masked;
  var idPart = String((acc && (acc.uid || acc.oneId)) || "").trim();
  if (idPart) return "账号" + (idx + 1) + "(" + idPart.slice(-4) + ")";
  return "账号" + (idx + 1);
}

function sdUpsertAccount(accounts, incoming) {
  var list = Array.isArray(accounts) ? accounts.slice() : [];
  var inBare = sdBareToken(incoming.token);
  var matchIdxs = [];
  for (var i = 0; i < list.length; i++) {
    var a = list[i] || {};
    var hit =
      (incoming.phone && a.phone && incoming.phone === a.phone) ||
      (incoming.oneId && a.oneId && incoming.oneId === a.oneId) ||
      (incoming.uid && a.uid && incoming.uid === a.uid) ||
      (inBare && sdBareToken(a.token) === inBare);
    if (hit) matchIdxs.push(i);
  }

  if (matchIdxs.length === 0) {
    var created = {
      phone: incoming.phone || "",
      oneId: incoming.oneId || "",
      uid: incoming.uid || "",
      token: incoming.token,
      hhVersion: incoming.hhVersion || "",
      xVersion: incoming.xVersion || "",
      hhFrom: incoming.hhFrom || "",
      hhCi: incoming.hhCi || "",
      ua: incoming.ua || "",
      referer: incoming.referer || "",
      updatedAt: Date.now(),
      lastCapNotify: 0
    };
    list.push(created);
    return { accounts: list, index: list.length - 1, action: "added", dirty: true };
  }

  var primaryIdx = matchIdxs[0];
  var target = Object.assign({}, list[primaryIdx]);
  var oldBare = sdBareToken(target.token);
  var dirty = false;

  for (var m = 1; m < matchIdxs.length; m++) {
    var sec = list[matchIdxs[m]] || {};
    if (!target.phone && sec.phone) target.phone = sec.phone;
    if (!target.oneId && sec.oneId) target.oneId = sec.oneId;
    if (!target.uid && sec.uid) target.uid = sec.uid;
    if (sec.lastCapNotify && sec.lastCapNotify > (target.lastCapNotify || 0)) {
      target.lastCapNotify = sec.lastCapNotify;
    }
    dirty = true;
  }

  var fields = ["phone", "oneId", "uid", "hhVersion", "xVersion", "hhFrom", "hhCi", "ua", "referer"];
  for (var f = 0; f < fields.length; f++) {
    var k = fields[f];
    if (incoming[k] && incoming[k] !== target[k]) {
      target[k] = incoming[k];
      dirty = true;
    }
  }

  var tokenChanged = false;
  if (incoming.token) {
    if (inBare !== oldBare) {
      tokenChanged = true;
      target.updatedAt = Date.now();
    }
    if (incoming.token !== target.token) {
      target.token = incoming.token;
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
    action: tokenChanged ? "updated" : "unchanged",
    dirty: dirty || tokenChanged
  };
}

function sdCapture() {
  try {
    var hhApp = sdHeader($request.headers, "HH-APP");
    var ref = sdHeader($request.headers, "Referer");
    if ((hhApp && hhApp.toLowerCase() !== SD_WX_APP_ID) || (!hhApp && ref.toLowerCase().indexOf(SD_WX_APP_ID) < 0)) {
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
    if (!body || String(body.code) !== "200" || !body.data || typeof body.data !== "object") {
      $done({});
      return;
    }

    var normAuth = sdNormalizeAuth(sdHeader($request.headers, "Authorization"));
    if (!normAuth) {
      var respTok =
        (body.data.tokenInfo && body.data.tokenInfo.access_token) ||
        body.data.accessToken ||
        body.data.access_token ||
        body.data.token ||
        "";
      normAuth = sdNormalizeAuth(respTok);
    }
    if (!normAuth) {
      $done({});
      return;
    }

    var usr = (body.data.thirdUsrIf && typeof body.data.thirdUsrIf === "object") ? body.data.thirdUsrIf : body.data;
    var phone = String(body.data.phone || body.data.mobile || usr.phone || usr.mobile || "").trim();
    var oneId = String(body.data.oneId || usr.oneId || sdHeader($request.headers, "ONE-ID") || "").trim();
    var uid = String(usr.oid || body.data.oid || body.data.memberId || body.data.userId || body.data.id || usr.id || "").trim();
    var ua = sdHeader($request.headers, "User-Agent");

    var incoming = {
      phone: phone,
      oneId: oneId,
      uid: uid,
      token: normAuth,
      hhVersion: sdHeader($request.headers, "HH-VERSION"),
      xVersion: sdHeader($request.headers, "X-VERSION"),
      hhFrom: sdHeader($request.headers, "HH-FROM"),
      hhCi: sdHeader($request.headers, "HH-CI"),
      ua: (ua && (ref.toLowerCase().indexOf(SD_WX_APP_ID) >= 0 || /MicroMessenger/.test(ua))) ? ua : "",
      referer: (ref && ref.indexOf("servicewechat.com") >= 0) ? ref : ""
    };

    var store = sdLoadStore();
    var res = sdUpsertAccount(store.accounts, incoming);
    // 登录响应可能只有新令牌和登录 ID。已有账号时，等会员资料确认归属再新增。
    if (res.action === "added" && store.accounts.length &&
        /\/user\/login\/wx-jc(?:[/?#]|$)/i.test($request.url || "")) {
      console.log("[" + SD_NAME + "] 登录凭证尚未匹配已有账号，等待会员资料确认");
      $done({});
      return;
    }
    var acc = res.accounts[res.index];
    var tag = sdAccountLabel(acc, res.index);
    var now = Date.now();
    var notified = false;

    if (res.action === "added" && now - (acc.lastCapNotify || 0) > 5000) {
      acc.lastCapNotify = now;
      sdSaveStore(res.accounts);
      $notification.post(SD_NAME + " · " + tag, "账号已添加（共 " + res.accounts.length + " 个）", "登录凭证已自动保存，可手动运行一次签到确认状态");
      notified = true;
    } else if (res.action === "updated" && now - (acc.lastCapNotify || 0) > 60000) {
      acc.lastCapNotify = now;
      sdSaveStore(res.accounts);
      $notification.post(SD_NAME + " · " + tag, "Cookie 已更新（共 " + res.accounts.length + " 个）", "登录凭证已自动刷新");
      notified = true;
    } else if (res.dirty) {
      sdSaveStore(res.accounts);
    }

    console.log(
      "[" + SD_NAME + "] 捕获检查 action=" + res.action +
      " 账号=" + tag +
      " 总数=" + res.accounts.length +
      " token长度=" + sdBareToken(acc.token).length +
      " hhVer=" + (acc.hhVersion || SD_HH_VER) +
      " xVer=" + (acc.xVersion || SD_X_VER) +
      (notified ? " 已通知" : "")
    );
  } catch (e) {
    console.log("[" + SD_NAME + "] 捕获异常 " + String(e));
  }
  $done({});
}

function sdBuildHeaders(auth, isPost) {
  var headers = {
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh-Hans;q=0.9",
    "Authorization": sdNormalizeAuth(auth.token),
    "HH-FROM": auth.hhFrom || SD_HH_FROM,
    "HH-APP": SD_WX_APP_ID,
    "HH-VERSION": auth.hhVersion || SD_HH_VER,
    "X-VERSION": auth.xVersion || SD_X_VER,
    "HH-CI": auth.hhCi || SD_HH_CI,
    "componentSend": "1",
    "appPublishType": "1",
    "xweb_xhr": "1",
    "User-Agent": auth.ua || SD_UA,
    "Referer": auth.referer || SD_REF
  };
  if (auth.oneId) headers["ONE-ID"] = String(auth.oneId);
  if (isPost) headers["Content-Type"] = "application/json;charset=UTF-8";
  return headers;
}

function sdFetchJson(method, path, bodyObj, auth, timeoutMs) {
  return new Promise(function (resolve) {
    var isPost = String(method || "GET").toUpperCase() === "POST";
    var opts = {
      url: SD_API_BASE + (path.charAt(0) === "/" ? path : "/" + path),
      headers: sdBuildHeaders(auth, isPost),
      timeout: timeoutMs || 12000,
      insecure: false,
      "auto-redirect": false
    };
    if (isPost) opts.body = JSON.stringify(bodyObj || {});
    var fn = isPost ? $httpClient.post : $httpClient.get;
    fn.call($httpClient, opts, function (error, response, data) {
      if (error || !response) {
        resolve({ _http: 0, code: -501, msg: "网络异常或请求超时" });
        return;
      }
      var status = Number(response.status || response.statusCode || 0);
      try {
        var json = JSON.parse(data);
        if (!json || typeof json !== "object") {
          resolve({ _http: status, code: -500, msg: "非对象JSON响应(" + status + ")" });
          return;
        }
        json._http = status;
        resolve(json);
      } catch (e) {
        if (status === 401 || status === 403) {
          resolve({ _http: status, status: status, code: status, msg: "登录凭证已过期(" + status + ")" });
        } else {
          resolve({ _http: status, code: -500, msg: "非JSON响应(" + status + ")" });
        }
      }
    });
  });
}

function sdIsAuthError(j) {
  if (!j || typeof j !== "object") return false;
  if (j._http === 401 || j._http === 403 || Number(j.status) === 401 || Number(j.status) === 403) return true;
  if (/^(401|403|M401|M403)$/i.test(String(j.code || ""))) return true;
  var msg = String(j.msg || j.message || j.error || "");
  return /token.*(过期|失效|无效)|未登录|请先登录|重新登录|登录已过期|授权(过期|失效|无效)|unauthorized/i.test(msg);
}

function sdPickScore(d) {
  if (!d || typeof d !== "object") return null;
  var keys = ["currentScore", "totalScore", "score", "integral"];
  for (var i = 0; i < keys.length; i++) {
    var v = d[keys[i]];
    if (v !== undefined && v !== null && v !== "" && isFinite(Number(v))) return Number(v);
  }
  return null;
}

function sdGetProfile(auth) {
  return sdFetchJson("POST", "/user/member/info", {}, auth, 12000).then(function (j) {
    if (sdIsAuthError(j)) {
      return { ok: false, authExpired: true, errMsg: j.msg || j.message || "登录凭证已过期" };
    }
    var phone = (j && j.data && (j.data.phone || j.data.mobile)) ? String(j.data.phone || j.data.mobile) : "";
    var score = sdPickScore(j && j.data);
    if (j && String(j.code) === "200" && score !== null) {
      return { ok: true, phone: phone, score: score };
    }
    return sdFetchJson("GET", "/user/auth/member/integral/union/flow/list?pageNo=1&pageSize=1&dataType=SCORE", null, auth, 12000).then(function (f) {
      if (sdIsAuthError(f)) {
        return { ok: false, authExpired: true, errMsg: f.msg || f.message || "登录凭证已过期" };
      }
      if (f && String(f.code) === "200" && f.data) {
        return { ok: true, phone: phone, score: sdPickScore(f.data) };
      }
      if (j && String(j.code) === "200") {
        return { ok: true, phone: phone, score: score };
      }
      return { ok: false, authExpired: false, errMsg: (j && (j.msg || j.message)) || (f && (f.msg || f.message)) || "查询会员信息失败" };
    });
  });
}

function sdRunSign(auth, lines) {
  return sdFetchJson("POST", "/coupon/auth/signIn", { miniappId: SD_MINIAPP_ID }, auth, 12000).then(function (sj) {
    if (sdIsAuthError(sj)) {
      return { authExpired: true, signFailed: true, errMsg: (sj && (sj.msg || sj.message)) || "登录凭证已过期" };
    }
    if (sj && String(sj.code) === "200") {
      var toast = sj.data && (sj.data.integralToastText || sj.data.toastText || sj.data.desc);
      lines.push(toast ? ("签到：签到成功（" + toast + "）") : "签到：签到成功");
      return { authExpired: false, signFailed: false };
    }
    var msg = String((sj && (sj.msg || sj.message)) || "未知错误");
    if (/已签到|已签|重复|今日已/.test(msg)) {
      lines.push("签到：今日已签到");
      return { authExpired: false, signFailed: false };
    }
    lines.push("签到：失败（" + msg + "）");
    return { authExpired: false, signFailed: true };
  });
}

function sdRunAccount(acc) {
  var lines = [];
  var resolvedPhone = acc.phone || "";
  return sdGetProfile(acc).then(function (p0) {
    if (p0 && p0.authExpired) {
      return {
        expired: true,
        signFailed: true,
        errMsg: p0.errMsg || "登录凭证已过期",
        phone: resolvedPhone,
        headline: "登录凭证已过期",
        lines: ["登录凭证已过期，请打开小程序刷新"]
      };
    }
    if (p0 && p0.phone) resolvedPhone = p0.phone;
    var startScore = (p0 && p0.ok && p0.score !== null) ? p0.score : null;

    return sdRunSign(acc, lines).then(function (sr) {
      if (sr && sr.authExpired) {
        return {
          expired: true,
          signFailed: true,
          errMsg: sr.errMsg || "登录凭证已过期",
          phone: resolvedPhone,
          headline: "登录凭证已过期",
          lines: ["登录凭证已过期，请打开小程序刷新"]
        };
      }
      return sdSleep(600).then(function () {
        return sdGetProfile(acc);
      }).then(function (pf) {
        if (pf && pf.phone) resolvedPhone = pf.phone;
        var endScore = (pf && pf.ok && pf.score !== null) ? pf.score : null;
        if (startScore !== null && endScore !== null && endScore !== startScore) {
          var diff = endScore - startScore;
          lines.push("积分变动：" + (diff > 0 ? "+" : "") + diff + "（当前积分 " + endScore + "）");
        } else if (endScore !== null) {
          lines.push("当前积分：" + endScore);
        } else if (startScore !== null) {
          lines.push("当前积分：" + startScore);
        }
        return {
          expired: false,
          signFailed: !!(sr && sr.signFailed),
          errMsg: "",
          phone: resolvedPhone,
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
      phone: resolvedPhone,
      headline: "执行异常",
      lines: ["执行异常：" + msg]
    };
  });
}

function sdMain() {
  var finished = false;
  var popup;
  function finish() {
    if (finished) return;
    finished = true;
    sdDone(popup);
  }

  var inRuleaf = sdInRuleaf();
  var store = sdLoadStore();
  var accounts = store.accounts;

  if (!accounts.length) {
    var noCookieBody = "请确认已启用插件脚本并开启 MitM，打开微信「逢三得利吧」小程序进入我的页面后再运行";
    popup = sdReport(inRuleaf, false, SD_NAME, "未获取到 Cookie", noCookieBody, "未获取到 Cookie，请打开小程序获取", []);
    console.log("[" + SD_NAME + "] 未获取到 Cookie" + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
    return;
  }

  var results = [];
  var storeDirty = false;
  var chain = Promise.resolve();

  accounts.forEach(function (acc, idx) {
    chain = chain.then(function () {
      var wait = idx > 0 ? sdSleep(1500 + Math.floor(Math.random() * 1500)) : Promise.resolve();
      return wait.then(function () {
        return sdRunAccount(acc);
      }).then(function (r) {
        if (r.phone && r.phone !== acc.phone) {
          acc.phone = r.phone;
          storeDirty = true;
        }
        results.push({ acc: acc, idx: idx, res: r });
      });
    });
  });

  chain.then(function () {
    if (storeDirty) sdSaveStore(accounts);

    if (results.length === 1) {
      var only = results[0];
      var tag = sdAccountLabel(only.acc, 0);
      if (only.res.expired) {
        var expBody = (only.res.errMsg || "登录凭证已过期") + "；请打开一次「逢三得利吧」小程序刷新 Cookie";
        popup = sdReport(inRuleaf, false, SD_NAME + " · " + tag, "登录态校验失败", expBody, "[" + tag + "] 登录凭证已过期，请打开小程序刷新", []);
      } else {
        var compactSingle = "[" + tag + "] " + only.res.lines.map(sdStripSignPrefix).join("；");
        popup = sdReport(inRuleaf, !only.res.signFailed, SD_NAME + " · " + tag, only.res.headline, only.res.lines.join("\n"), compactSingle, []);
      }
      console.log("[" + SD_NAME + "] 完成 [" + tag + "] " + only.res.lines.join("；") + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
      sdSet(SD_STATE, Object.assign(sdGet(SD_STATE, {}) || {}, {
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
      var label = sdAccountLabel(item.acc, item.idx);
      if (item.res.expired) {
        expCount++;
        var expLine = "[" + label + "] 登录凭证已过期，请打开小程序刷新";
        bodyLines.push(expLine);
        digestLines.push(expLine);
      } else {
        if (!item.res.signFailed) okCount++;
        bodyLines.push("[" + label + "] " + item.res.lines.join("；"));
        digestLines.push("[" + label + "] " + item.res.lines.map(sdStripSignPrefix).join("；"));
      }
    }
    var subtitle = expCount > 0
      ? ("完成 " + okCount + "/" + results.length + "（" + expCount + " 个凭证过期）")
      : ("完成 " + okCount + "/" + results.length + " 个账号");
    var allOk = expCount === 0 && okCount === results.length;
    popup = sdReport(inRuleaf, allOk, SD_NAME + " · 共 " + results.length + " 个账号", subtitle, bodyLines.join("\n"), subtitle, digestLines);
    console.log("[" + SD_NAME + "] 多账号完成：" + subtitle + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    for (var k = 0; k < bodyLines.length; k++) {
      console.log("[" + SD_NAME + "] " + bodyLines[k]);
    }
    sdSet(SD_STATE, Object.assign(sdGet(SD_STATE, {}) || {}, {
      lastRun: Date.now(),
      accountCount: results.length,
      lastLines: bodyLines
    }));
    finish();
  }).catch(function (e) {
    var errMsg = String((e && e.message) || e).slice(0, 100);
    popup = sdReport(inRuleaf, false, SD_NAME, "脚本异常", errMsg, "脚本异常：" + errMsg, []);
    console.log("[" + SD_NAME + "] 脚本异常：" + errMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
  });
}

(function () {
  try {
    var isCap = typeof $request !== "undefined" && $request && $request.headers;
    if (isCap) sdCapture();
    else {
      // 手动签到即使在午夜的定时窗口内也直接启动。
      var now = new Date();
      var elapsed = now.getMinutes() * 60000 + now.getSeconds() * 1000 + now.getMilliseconds();
      var remaining = !SD_MANUAL && now.getHours() === 0 ? 300000 - elapsed : 0;
      var delay = remaining > 0 ? Math.floor(Math.random() * remaining) : 0;
      if (delay > 0) {
        console.log("[" + SD_NAME + "] 计划开始 " + new Date(now.getTime() + delay).toTimeString().slice(0, 8));
        setTimeout(function () {
          try { sdMain(); } catch (e) {
            var errTxt = String(e);
            sdDone(sdReport(sdInRuleaf(), false, SD_NAME, "运行异常", errTxt, "运行异常：" + errTxt.slice(0, 80), []));
          }
        }, delay);
      } else sdMain();
    }
  } catch (e) {
    if (typeof $response !== "undefined" || (typeof $request !== "undefined" && $request)) {
      try { $done({}); } catch (e2) {}
    } else {
      try {
        var topErr = String(e);
        sdDone(sdReport(sdInRuleaf(), false, SD_NAME, "运行异常", topErr, "运行异常：" + topErr.slice(0, 80), []));
      } catch (e3) {}
    }
  }
})();
