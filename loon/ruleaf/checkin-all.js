// Ruleaf · 全部手动签到。由 scripts/build.py 生成，请修改模板和各服务源脚本。
(function () {
  var services = [];
  function register(service, run) {
    service.run = run;
    services.push(service);
  }

register({"id": "alittletea", "name": "1点点", "tag": "1点点手动签到", "switchName": "alittleteaEnabled", "params": {"autoResign": "autoResign", "shareTask": "shareTask"}, "timeout": 480}, function ($script, $argument, $done, $persistentStore, $notification, $request, $response) {
/* 1点点 · Loon 脚本
 * 原作 TG@ZenMoFiShi v1.0.0 (2026-12-24)
 * https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js
 * 配合 alittletea.plugin 使用。仅支持单账号。
 */
var AL_NAME = "1点点";
var AL_STORE = "alittle_loon_auth_v1";
var AL_STATE = "alittle_loon_state_v1";
var AL_DIGEST = "ruleaf_checkin_alittletea_v1";
var AL_API_URL = "https://crmapi.alittle-group.cn/open";
var AL_APP_ID = "202201129689";
var AL_KEY = "4645f747025858aa92bdf966eb3d3abc";
var AL_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 27_2_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.81(0x18005131) NetType/WIFI Language/zh_CN";
var AL_REF = "https://servicewechat.com/wxe87f500c8cef4c8a/342/page-frame.html";

function alMd5(str) {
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
  bytes.push(bitLen & 255, (bitLen >>> 8) & 255, (bitLen >>> 16) & 255, (bitLen >>> 24) & 255, hi & 255, (hi >>> 8) & 255, (hi >>> 16) & 255, (hi >>> 24) & 255);
  var a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
  var shifts = [7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21];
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

function alGet(key, def) {
  try {
    var s = $persistentStore.read(key);
    return s ? JSON.parse(s) : def;
  } catch (e) {
    return def;
  }
}

function alSet(key, val) {
  try { $persistentStore.write(JSON.stringify(val), key); } catch (e) {}
}

function alHeader(h, name) {
  h = h || {};
  var ks = Object.keys(h);
  for (var i = 0; i < ks.length; i++) if (ks[i].toLowerCase() === name.toLowerCase()) return String(h[ks[i]] || "");
  return "";
}

function alParseQuery(str) {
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
    out[k] = v;
  }
  return out;
}

function alMaskPhone(m) {
  m = String(m || "");
  return m.length >= 7 ? m.slice(0, 3) + "****" + m.slice(-4) : "";
}

function alPad(n) { return n < 10 ? "0" + n : String(n); }

function alNowParts() {
  var d = new Date();
  var y = d.getFullYear(), m = d.getMonth() + 1, day = d.getDate(), dow = d.getDay();
  return { ymd: "" + y + alPad(m) + alPad(day), ym: y + "-" + alPad(m), yyyymm: "" + y + alPad(m), month: m, dow: dow, daysInMonth: new Date(y, m, 0).getDate(), label: y + "-" + alPad(m) + "-" + alPad(day) };
}

function alWeekKey() {
  var d = new Date();
  var date = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  var dayNum = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - dayNum + 3);
  var firstThursday = new Date(date.getFullYear(), 0, 4);
  var diff = date - firstThursday;
  var week = 1 + Math.round(diff / (7 * 24 * 3600 * 1000));
  return date.getFullYear() + "-W" + alPad(week);
}

function alSleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }

function alArgs() {
  var def = { autoResign: true, shareTask: true, shareCap: 100, inRuleaf: false };
  if (typeof $argument === "undefined" || !$argument) return def;
  var params = typeof $argument === "string" ? alParseQuery($argument) : $argument;
  if (params && params.alittleteaEnabled !== undefined && params.alittleteaEnabled !== null && params.alittleteaEnabled !== "") {
    def.inRuleaf = true;
  }
  ["autoResign", "shareTask", "shareCap"].forEach(function (key) {
    var value = params[key];
    if (value == null || value === "") return;
    if (key === "shareCap") def[key] = parseInt(value, 10) || 100;
    else def[key] = value === true || value === "true";
  });
  return def;
}

var AL_MANUAL = typeof $script !== "undefined" && $script && $script.name === AL_NAME + "手动签到";

function alDone(popup) {
  if (popup) $done(popup);
  else $done();
}

function alReport(inRuleaf, ok, title, subtitle, body, summary, detailLines) {
  alSet(AL_DIGEST, {
    id: "alittletea",
    name: AL_NAME,
    date: alNowParts().label,
    updatedAt: Date.now(),
    ok: !!ok,
    summary: String(summary || subtitle || ""),
    lines: Array.isArray(detailLines) ? detailLines : []
  });
  if (AL_MANUAL) {
    var firstLine = String(body || "").split("\n")[0].replace(/^签到：/, "");
    var content = subtitle && subtitle !== firstLine ? [subtitle, body].filter(Boolean).join("\n") : body;
    return { title: title, content: content || summary || "执行完成" };
  }
  if (!inRuleaf) $notification.post(title, subtitle, body);
}

function alCompactDigest(phone, lines) {
  var out = [];
  for (var i = 0; i < lines.length; i++) {
    var line = String(lines[i] || "").trim();
    if (!line) continue;
    if (i === 0) {
      out.push(line.replace(/^签到：/, ""));
    } else if (/^(积分变动：|当前积分：)/.test(line)) {
      out.push(line);
    } else if (/^(补签：成功补|连签奖励：已随签到发放|订阅保持奖励：领取成功|分享积分：完成)/.test(line)) {
      out.push(line);
    }
  }
  var joined = out.length ? out.join("；") : "执行完成";
  return phone ? ("[" + phone + "] " + joined) : joined;
}

function alCapture() {
  try {
    var auth = alGet(AL_STORE, {}) || {};
    var st = alGet(AL_STATE, {}) || {};
    var q = alParseQuery($request.url || "");
    if (!q.token && $request.body) {
      try {
        var b = JSON.parse($request.body);
        if (b && typeof b === "object") {
          if (b.token) q.token = String(b.token);
          if (b.openid) q.openid = String(b.openid);
          if (b.unionid) q.unionid = String(b.unionid);
        }
      } catch (e) {}
    }
    var oldToken = auth.token || "";
    var changed = false;
    if (q.token && q.token.length >= 16) {
      if (q.token !== oldToken) changed = true;
      auth.token = q.token;
      auth.updatedAt = Date.now();
    }
    if (q.openid && q.openid !== auth.openid) auth.openid = q.openid;
    if (q.unionid && q.unionid !== auth.unionid) auth.unionid = q.unionid;
    var ua = alHeader($request.headers, "User-Agent");
    var ref = alHeader($request.headers, "Referer");
    if (ua && ref.indexOf("wxe87f500c8cef4c8a") >= 0) auth.ua = ua;
    else if (ua && /MicroMessenger/.test(ua)) auth.ua = ua;
    if (ref && ref.indexOf("servicewechat.com") >= 0) auth.referer = ref;
    alSet(AL_STORE, auth);
    var now = Date.now();
    if (changed && now - (st.lastCapNotify || 0) > 60000) {
      st.lastCapNotify = now;
      alSet(AL_STATE, st);
      $notification.post(AL_NAME, "Cookie 已获取", "登录凭证已自动保存，支持 token 失效自动刷新");
    }
    console.log("[" + AL_NAME + "] 捕获检查 token长度=" + (auth.token || "").length + " openid=" + (auth.openid ? "有" : "无") + " unionid=" + (auth.unionid ? "有" : "无"));
  } catch (e) {
    console.log("[" + AL_NAME + "] 捕获异常 " + String(e));
  }
  $done({});
}

function alMakeOpts(method, extra, token, openid, ua, referer) {
  var p = { method: method, app_id: AL_APP_ID, sign_type: "MD5", version: "1.0.0" };
  if (token) p.token = String(token);
  if (openid) p.openid = String(openid);
  if (extra) {
    for (var k in extra) {
      if (extra[k] !== undefined && extra[k] !== null) p[k] = String(extra[k]);
    }
  }
  var ks = Object.keys(p).sort();
  var s = ks.map(function (key) { return key + "=" + p[key]; }).join("&") + "&key=" + AL_KEY;
  p.sign = alMd5(s);
  var qs = Object.keys(p).map(function (key) { return encodeURIComponent(key) + "=" + encodeURIComponent(p[key]); }).join("&");
  return {
    url: AL_API_URL + "?" + qs,
    method: "GET",
    headers: { "Content-Type": "application/json", "User-Agent": ua || AL_UA, "Referer": referer || AL_REF },
    insecure: false, "auto-redirect": false
  };
}

function alFetchJson(opts, timeoutMs) {
  return new Promise(function (resolve) {
    opts.timeout = timeoutMs || 12000;
    $httpClient.get(opts, function (error, response, data) {
      if (error || !response) {
        resolve({ errCode: -501, errMsg: "网络异常或请求超时" });
        return;
      }
      var status = response.status || response.statusCode;
      try {
        var json = JSON.parse(data);
        json._http = status;
        resolve(json);
      } catch (e) {
        resolve({ errCode: -500, errMsg: "非JSON响应(" + status + ")" });
      }
    });
  });
}

function alCreateClient(auth) {
  var ctx = { auth: auth, token: auth.token || "", openid: auth.openid || "", unionid: auth.unionid || "" };

  function refresh() {
    if (!ctx.openid || !ctx.unionid) {
      return Promise.resolve({ ok: false, errMsg: "缺少openid或unionid，请打开一次小程序" });
    }
    var opts = alMakeOpts("crm.member.wechat.user.login", { openid: ctx.openid, unionid: ctx.unionid }, null, null, ctx.auth.ua, ctx.auth.referer);
    return alFetchJson(opts, 12000).then(function (j) {
      if (j && j.errCode === 10000 && j.data && j.data.token) {
        ctx.token = j.data.token;
        ctx.auth.token = ctx.token;
        if (j.data.member_id) ctx.auth.memberId = j.data.member_id;
        if (j.data.account && /^\d{11}$/.test(String(j.data.account))) ctx.auth.mobile = String(j.data.account);
        ctx.auth.isMember = j.data.is_member;
        ctx.auth.loginAt = Date.now();
        alSet(AL_STORE, ctx.auth);
        return { ok: true, data: j.data };
      }
      return { ok: false, errCode: j && j.errCode, errMsg: (j && j.errMsg) || "刷新 Cookie 失败" };
    });
  }

  function api(method, extra, retried) {
    var run = function () {
      var opts = alMakeOpts(method, extra, ctx.token, ctx.openid, ctx.auth.ua, ctx.auth.referer);
      return alFetchJson(opts, 12000);
    };
    var start = ctx.token ? run() : refresh().then(function (r) { return r.ok ? run() : { errCode: -401, errMsg: r.errMsg }; });
    return start.then(function (j) {
      var invalid = j && (j.errCode === 10004 || j.errMsg === "无效的token");
      if (invalid && !retried && ctx.openid && ctx.unionid) {
        return refresh().then(function (r) {
          if (r.ok) return api(method, extra, true);
          return j;
        });
      }
      return j;
    });
  }

  function detail() {
    return api("crm.member.detail", { mobile: "", platform: "WECHAT", thirdparty_type: ctx.unionid ? "unionid" : "openid", thirdparty_id: ctx.unionid || ctx.openid }).then(function (j) {
      if (j && j.errCode === 10000 && j.data) {
        if (j.data.mobile) ctx.auth.mobile = String(j.data.mobile);
        return { ok: true, d: j.data };
      }
      return { ok: false, errMsg: (j && j.errMsg) || "查询会员资料失败" };
    });
  }

  function signConfig() {
    return api("crm.activity.sign.in.config", {}).then(function (j) {
      if (j && j.errCode === 10000 && j.data) return { ok: true, d: j.data };
      return { ok: false, errMsg: (j && j.errMsg) || "查询签到状态失败" };
    });
  }

  return { ctx: ctx, refresh: refresh, api: api, detail: detail, signConfig: signConfig };
}

function alTierName(key, d, daysInMonth) {
  if (key === "sign_3") return "连签3天(" + (d.d_3 || 5) + "积分)";
  if (key === "sign_7") return "连签7天(" + (d.d_7 || 10) + "积分)";
  if (key === "sign_10") return "连签10天(" + (d.d_10 || "9折券") + ")";
  if (key === "sign_month") return "满签" + (daysInMonth || 30) + "天(" + (d.d_month || 20) + "积分)";
  return key;
}

function alRunSign(c, args, parts, lines) {
  return c.signConfig().then(function (cfg0) {
    if (!cfg0.ok) { lines.push("签到：状态查询失败（" + cfg0.errMsg + "）"); return; }
    var beforeTask = cfg0.d.task || {};
    var todayItem = (cfg0.d.list || []).filter(function (x) { return String(x.day) === parts.ymd; })[0];
    var isSigned = !!(todayItem && Number(todayItem.is_sgin) === 1);

    function afterDaily() {
      return c.signConfig().then(function (cfg1) {
        if (!cfg1.ok) return cfg0;
        return cfg1;
      }).then(function (cfgNow) {
        return alRunResign(c, args, parts, cfgNow, lines).then(function (fin) {
          var finalTask = (fin.d.task) || {};
          var d = fin.d || cfgNow.d || {};
          var newly = [];
          ["sign_3", "sign_7", "sign_10", "sign_month"].forEach(function (k) {
            if (Number(beforeTask[k] || 0) === 0 && Number(finalTask[k] || 0) !== 0) newly.push(alTierName(k, d, parts.daysInMonth));
          });
          var doneCount = ["sign_3", "sign_7", "sign_10", "sign_month"].filter(function (k) { return Number(finalTask[k] || 0) !== 0; }).length;
          if (newly.length) lines.push("连签奖励：已随签到发放 " + newly.join("、"));
          else lines.push("连签奖励：已达成 " + doneCount + "/4 档（当前连签 " + (d.sign_d || 0) + " 天）");
        });
      });
    }

    if (isSigned) {
      lines.push("签到：今日已签到（连续 " + (cfg0.d.sign_d || 0) + " 天）");
      return afterDaily();
    }
    return c.api("crm.activity.sign.in.sign", {}).then(function (sj) {
      if (sj && sj.errCode === 10000 && sj.data) {
        var sd = sj.data;
        var t = Number(sd.type || 1);
        var pt = Number(sd.bonus);
        var ptTxt = isFinite(pt) && pt > 0 ? "+" + pt + "积分" : "";
        var tagMap = { 1: "签到成功", 2: "签到成功并达成连签3天奖励", 3: "签到成功并达成连签7天奖励", 5: "签到成功并达成连签10天券奖励", 4: "签到成功并达成整月满签奖励" };
        var sub = sd.up_desc ? "（" + sd.up_desc + "）" : "";
        lines.push("签到：" + (tagMap[t] || sd.up_title || "签到成功") + " " + ptTxt + sub);
      } else {
        var msg = (sj && sj.errMsg) || "未知错误";
        if (/已签|重复|签到过/.test(msg)) lines.push("签到：今日已签到（" + msg + "）");
        else lines.push("签到：失败（" + msg + "）");
      }
      return alSleep(600).then(afterDaily);
    });
  });
}

function alRunResign(c, args, parts, cfgNow, lines) {
  if (!args.autoResign) return Promise.resolve(cfgNow);
  var wc = Number(cfgNow.d.week_count || 0);
  if (wc <= 0) {
    lines.push("补签：本周补签次数已用完（0次）");
    return Promise.resolve(cfgNow);
  }
  return c.api("crm.activity.sign.in.list", { month: parts.ym }).then(function (ml) {
    if (!ml || ml.errCode !== 10000 || !ml.data || !ml.data.list) {
      lines.push("补签：月历查询失败");
      return cfgNow;
    }
    var missed = ml.data.list.filter(function (x) {
      var dy = String(x.day || x.day2 || "").replace(/-/g, "");
      return dy.length === 8 && dy.slice(0, 6) === parts.yyyymm && dy < parts.ymd && Number(x.is_sgin) === 0;
    });
    missed.sort(function (a, b) { return String(a.day).localeCompare(String(b.day)); });
    var todo = missed.slice(0, wc);
    if (!todo.length) {
      lines.push("补签：本月无需补签（本周剩 " + wc + " 次）");
      return cfgNow;
    }
    var okDays = [], lastErr = "";
    var chain = Promise.resolve();
    todo.forEach(function (item) {
      chain = chain.then(function () {
        if (lastErr) return;
        var dy = String(item.day || item.day2 || "").replace(/-/g, "");
        return alSleep(700).then(function () {
          return c.api("crm.activity.sign.in.sign", { day: dy });
        }).then(function (rj) {
          if (rj && rj.errCode === 10000) okDays.push(String(item.day2 || dy).slice(5));
          else lastErr = (rj && rj.errMsg) || "补签失败";
        });
      });
    });
    return chain.then(function () {
      return alSleep(500).then(function () {
        return c.signConfig().then(function (cfg2) {
          var fin = cfg2.ok ? cfg2 : cfgNow;
          var txt = "补签：成功补 " + okDays.length + " 天";
          if (okDays.length) txt += "（" + okDays.join("、") + "）";
          if (lastErr) txt += "，中断：" + lastErr;
          txt += "；本周剩 " + Number(fin.d.week_count || 0) + " 次";
          lines.push(txt);
          return fin;
        });
      });
    });
  }).catch(function () {
    lines.push("补签：执行异常已跳过");
    return cfgNow;
  });
}

function alRunTasks(c, args, parts, lines) {
  return c.api("crm.activity.msg.check50", {}).then(function (c50) {
    if (c50 && c50.errCode === 10000 && c50.data) {
      var isSign = String(c50.data.is_sign);
      if (isSign === "2") {
        return alSleep(400).then(function () {
          return c.api("crm.activity.msg.get50", {}).then(function (g50) {
            if (g50 && g50.errCode === 10000) {
              var pt = g50.data && g50.data.integral !== undefined ? Number(g50.data.integral) : (Number(c50.data.integral) || 50);
              lines.push("订阅保持奖励：领取成功 +" + pt + "积分");
            } else {
              lines.push("订阅保持奖励：领取失败（" + ((g50 && g50.errMsg) || "") + "）");
            }
          });
        });
      }
      lines.push("订阅保持奖励：50积分已领取");
    } else {
      lines.push("订阅保持奖励：状态查询失败");
    }
  }).then(function () {
    if (!args.shareTask || parts.dow !== 1) return;
    return c.detail().then(function (d0) {
      if (!d0.ok) { lines.push("分享积分：余额查询失败"); return; }
      var st = alGet(AL_STATE, {}) || {};
      var wk = alWeekKey();
      if (!st.shareWeek || st.shareWeek.key !== wk) st.shareWeek = { key: wk, earned: 0, capped: false };
      if (Number(st.shareWeek.earned || 0) >= args.shareCap) st.shareWeek.capped = true;
      if (st.shareWeek.capped) {
        alSet(AL_STATE, Object.assign(alGet(AL_STATE, {}) || {}, { shareWeek: st.shareWeek }));
        lines.push("分享积分：本周奖励已领满（上限 " + args.shareCap + " 积分）");
        return;
      }
      return c.api("crm.activity.get.in.all", {}).then(function (ga) {
        var bp = ga && ga.data && ga.data.bonus_prize_info ? ga.data.bonus_prize_info : {};
        var actId = bp.id || "106";
        var actName = bp.name || "积分抽奖";
        var earnedRun = 0, cnt = 0, stopReason = "";
        var bal = Number(d0.d.bonus);
        var maxRounds = 12;
        var step = function (i) {
          if (i >= maxRounds) return Promise.resolve();
          if (Number(st.shareWeek.earned || 0) >= args.shareCap) { stopReason = "cap"; return Promise.resolve(); }
          var rnd = Math.random().toString(36).slice(2, 14);
          var memberPart = c.ctx.auth.memberId || "m";
          var sn = "pointlottery_" + memberPart + "_" + rnd;
          return c.api("crm.activity.share.integral", { sn: sn, activity_id: String(actId), activity_name: String(actName), type: "2" }).then(function (sh) {
            return alSleep(700).then(function () {
              return c.detail().then(function (dn) {
                if (sh && sh.errCode !== 10000) {
                  var m = sh.errMsg || "领取受限";
                  if (/上限|最多|已达|已获得/.test(m)) { st.shareWeek.capped = true; stopReason = "cap"; }
                  else stopReason = m;
                  return;
                }
                if (dn.ok && typeof dn.d.bonus === "number" && isFinite(bal) && dn.d.bonus > bal) {
                  var gain = dn.d.bonus - bal;
                  bal = dn.d.bonus;
                  earnedRun += gain;
                  cnt++;
                  st.shareWeek.earned = Number(st.shareWeek.earned || 0) + gain;
                  if (st.shareWeek.earned >= args.shareCap) { st.shareWeek.capped = true; stopReason = "cap"; return; }
                } else if (dn.ok && typeof dn.d.bonus === "number" && isFinite(bal) && dn.d.bonus <= bal) {
                  st.shareWeek.capped = true;
                  stopReason = "cap";
                  return;
                } else {
                  stopReason = "积分变动确认超时";
                  return;
                }
                return step(i + 1);
              });
            });
          });
        };
        return step(0).then(function () {
          alSet(AL_STATE, Object.assign(alGet(AL_STATE, {}) || {}, { shareWeek: st.shareWeek }));
          var txt = "分享积分：";
          if (cnt > 0) txt += "完成 " + cnt + " 次，+" + earnedRun + "积分";
          else if (st.shareWeek.capped) txt += "本周已领满";
          else txt += "未完成";
          if (st.shareWeek.capped) txt += "（本周 " + args.shareCap + " 积分上限已达）";
          else if (stopReason && cnt === 0) txt += "（" + stopReason + "）";
          lines.push(txt);
        });
      });
    });
  });
}

function alMain() {
  var finished = false;
  var popup;
  function finish() {
    if (finished) return;
    finished = true;
    alDone(popup);
  }

  var args = alArgs();
  var inRuleaf = !!args.inRuleaf;
  var parts = alNowParts();
  var auth = alGet(AL_STORE, {}) || {};
  var lines = [];

  if (!auth.token && !(auth.openid && auth.unionid)) {
    var noCookieBody = "请确认已启用请求脚本并开启 MitM，打开「1点点 alittleTea+」小程序进入我的页面后再运行";
    popup = alReport(inRuleaf, false, AL_NAME, "未获取到 Cookie", noCookieBody, "未获取到 Cookie，请打开小程序获取", []);
    console.log("[" + AL_NAME + "] 未获取到 Cookie" + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
    return;
  }

  var c = alCreateClient(auth);
  var pre = (auth.openid && auth.unionid) ? c.refresh() : Promise.resolve({ ok: !!auth.token, errMsg: "无openid/unionid，使用已存token" });

  pre.then(function (r) {
    if (!r.ok && !c.ctx.token) {
      var refMsg = r.errMsg || "请重新打开「1点点 alittleTea+」小程序更新 Cookie";
      popup = alReport(inRuleaf, false, AL_NAME, "Cookie 失效且刷新失败", refMsg, "Cookie 失效且刷新失败，请打开小程序更新", []);
      console.log("[" + AL_NAME + "] Cookie 失效且刷新失败：" + refMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
      finish();
      return null;
    }
    return c.detail().then(function (d0) {
      if (!d0.ok) {
        var authMsg = d0.errMsg || "无效的token";
        popup = alReport(inRuleaf, false, AL_NAME, "登录态校验失败", authMsg + "；请打开一次「1点点 alittleTea+」小程序刷新 Cookie", "登录态校验失败（" + authMsg + "）", []);
        console.log("[" + AL_NAME + "] 登录态校验失败：" + authMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
        finish();
        return null;
      }
      if (Number(c.ctx.auth.isMember) === 2) {
        popup = alReport(inRuleaf, false, AL_NAME, "非正式会员", "账号尚未开通1点点会员，请先在小程序完成入会", "账号尚未开通 1点点会员", []);
        console.log("[" + AL_NAME + "] 非正式会员" + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
        finish();
        return null;
      }
      var startBonus = Number(d0.d.bonus);
      var phone = alMaskPhone(d0.d.mobile || auth.mobile);
      var tag = phone || "会员账号";
      return alRunSign(c, args, parts, lines).then(function () {
        return alRunTasks(c, args, parts, lines);
      }).then(function () {
        return alSleep(800).then(function () { return c.detail(); });
      }).then(function (df) {
        var fin = df.ok ? df.d : null;
        if (fin && isFinite(startBonus) && typeof fin.bonus === "number" && fin.bonus !== startBonus) {
          var diff = fin.bonus - startBonus;
          lines.push("积分变动：" + (diff > 0 ? "+" : "") + diff + "（当前积分 " + fin.bonus + "）");
        } else if (fin && typeof fin.bonus === "number") {
          lines.push("当前积分：" + fin.bonus);
        }
        var signOk = !/^签到：(状态查询失败|失败)/.test(lines[0] || "");
        var summary = alCompactDigest(phone, lines);
        popup = alReport(
          inRuleaf,
          signOk,
          AL_NAME + " · " + tag,
          lines[0] ? lines[0].replace(/^签到：/, "") : "执行完成",
          lines.join("\n"),
          summary,
          []
        );
        console.log("[" + AL_NAME + "] 完成 " + lines.join(" | ").slice(0, 300) + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
        alSet(AL_STATE, Object.assign(alGet(AL_STATE, {}) || {}, { lastRun: Date.now(), lastLines: lines }));
        finish();
      });
    });
  }).catch(function (e) {
    var errMsg = String((e && e.message) || e).slice(0, 100);
    popup = alReport(inRuleaf, false, AL_NAME, "脚本异常", errMsg, "脚本异常：" + errMsg, []);
    console.log("[" + AL_NAME + "] 脚本异常：" + errMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
  });
}

(function () {
  try {
    var isCap = typeof $request !== "undefined" && $request && $request.headers;
    if (isCap) alCapture();
    else {
      // 手动签到即使在午夜的定时窗口内也直接启动。
      var now = new Date();
      var elapsed = now.getMinutes() * 60000 + now.getSeconds() * 1000 + now.getMilliseconds();
      var remaining = !AL_MANUAL && now.getHours() === 0 ? 300000 - elapsed : 0;
      var delay = remaining > 0 ? Math.floor(Math.random() * remaining) : 0;
      if (delay > 0) {
        console.log("[" + AL_NAME + "] 计划开始 " + new Date(now.getTime() + delay).toTimeString().slice(0, 8));
        setTimeout(function () {
          try { alMain(); } catch (e) {
            var errTxt = String(e);
            alDone(alReport(alArgs().inRuleaf, false, AL_NAME, "运行异常", errTxt, "运行异常：" + errTxt.slice(0, 80), []));
          }
        }, delay);
      } else alMain();
    }
  } catch (e) {
    if (typeof $response !== "undefined" || (typeof $request !== "undefined" && $request)) {
      try { $done({}); } catch (e2) {}
    } else {
      try {
        var topErr = String(e);
        alDone(alReport(alArgs().inRuleaf, false, AL_NAME, "运行异常", topErr, "运行异常：" + topErr.slice(0, 80), []));
      } catch (e3) {}
    }
  }
})();
});

register({"id": "suntory", "name": "三得利", "tag": "三得利手动签到", "switchName": "suntoryEnabled", "params": {}, "timeout": 480}, function ($script, $argument, $done, $persistentStore, $notification, $request, $response) {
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
});

register({"id": "smzdm", "name": "什么值得买", "tag": "什么值得买手动签到", "switchName": "smzdmEnabled", "params": {}, "timeout": 480}, function ($script, $argument, $done, $persistentStore, $notification, $request, $response) {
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
});

register({"id": "heybox", "name": "小黑盒", "tag": "小黑盒手动签到", "switchName": "heyboxEnabled", "params": {}, "timeout": 540}, function ($script, $argument, $done, $persistentStore, $notification, $request, $response) {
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

var HB_MANUAL = typeof $script !== "undefined" && $script && $script.name === HB_NAME + "手动签到";

function hbDone(popup) {
  if (popup) $done(popup);
  else $done();
}

function hbReport(inRuleaf, ok, title, subtitle, body, summary, detailLines) {
  hbSet(HB_DIGEST, {
    id: "heybox",
    name: HB_NAME,
    date: hbLocalYmd(),
    updatedAt: Date.now(),
    ok: !!ok,
    summary: String(summary || subtitle || ""),
    lines: Array.isArray(detailLines) ? detailLines : []
  });
  if (HB_MANUAL) {
    var firstLine = String(body || "").split("\n")[0].replace(/^签到：/, "");
    var content = subtitle && subtitle !== firstLine ? [subtitle, body].filter(Boolean).join("\n") : body;
    return { title: title, content: content || summary || "执行完成" };
  }
  if (!inRuleaf) $notification.post(title, subtitle, body);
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

function hbPollSignState(acc) {
  // 保留前四次快速确认，凌晨入账慢时再查三次。请求耗时也计入等待窗口。
  var delays = [1500, 2500, 4000, 6000, 10000, 15000, 21000];
  var deadline = Date.now() + 60000;
  function poll(attempt) {
    var remaining = deadline - Date.now();
    if (attempt >= delays.length || remaining <= 0) return Promise.resolve(null);
    return hbSleep(Math.min(delays[attempt], remaining)).then(function () {
      return hbNativeGet(acc, "/task/sign_v4/get_sign_state");
    }).then(function (stRes) {
      if (hbIsAuthError(stRes) || hbIsRiskError(stRes)) return stRes;
      if (stRes && stRes.status === "ok" && hbSignedToday(stRes.result, Date.now())) return stRes;
      return poll(attempt + 1);
    });
  }
  return poll(0);
}

function hbRunAccount(acc) {
  var lines = [];
  var resolvedNick = String(acc.nickname || "").trim();

  function signBlock(response) {
    if (hbIsAuthError(response)) {
      return {
        expired: true,
        signFailed: true,
        errMsg: response.msg || "登录凭证已过期",
        nickname: resolvedNick,
        headline: "登录凭证已过期",
        lines: ["登录凭证已过期，请打开小黑盒 App 刷新"]
      };
    }
    if (hbIsRiskError(response)) {
      return {
        expired: false,
        signFailed: true,
        errMsg: response.msg || "触发安全验证或风控",
        nickname: resolvedNick,
        headline: "触发安全验证",
        lines: ["签到：触发安全验证或风控，请在 App 内手动完成"]
      };
    }

    return null;
  }

  return hbWebGet(acc, "/task/list_v2/").then(function (task0) {
    var blocked = signBlock(task0);
    if (blocked) return blocked;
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
      var blocked = signBlock(st0);
      if (blocked) return blocked;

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
          var blocked = signBlock(sj);
          if (blocked) return { stop: true, result: blocked };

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
          return hbPollSignState(acc).then(function (polled) {
            var blocked = signBlock(polled);
            if (blocked) return { stop: true, result: blocked };
            if (polled) {
              lines.push(hbFormatSignResult(polled));
              var rw1 = hbExtractSignRewards(polled);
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
  var popup;
  function finish() {
    if (finished) return;
    finished = true;
    hbDone(popup);
  }

  var inRuleaf = hbInRuleaf();
  var store = hbLoadStore();
  var accounts = store.accounts;

  if (!accounts.length) {
    var noCookieBody = "请确认已启用插件脚本并开启 MitM，打开「小黑盒」App 进入首页或任务页面后再运行";
    popup = hbReport(inRuleaf, false, HB_NAME, "未获取到 Cookie", noCookieBody, "未获取到 Cookie，请打开小黑盒 App 获取", []);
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
        popup = hbReport(inRuleaf, false, HB_NAME + " · " + tag, "登录态校验失败", expBody, "[" + tag + "] 登录凭证已过期，请打开 App 刷新", []);
      } else {
        var compactSingle = "[" + tag + "] " + only.res.lines.map(hbStripSignPrefix).join("；");
        popup = hbReport(inRuleaf, !only.res.signFailed, HB_NAME + " · " + tag, only.res.headline, only.res.lines.join("\n"), compactSingle, []);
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
    popup = hbReport(inRuleaf, allOk, HB_NAME + " · 共 " + results.length + " 个账号", subtitle, bodyLines.join("\n"), subtitle, digestLines);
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
    popup = hbReport(inRuleaf, false, HB_NAME, "脚本异常", errMsg, "脚本异常：" + errMsg, []);
    console.log("[" + HB_NAME + "] 脚本异常：" + errMsg + (inRuleaf ? "（已记录至 Ruleaf 签到汇总）" : ""));
    finish();
  });
}

(function () {
  try {
    var isCap = typeof $request !== "undefined" && $request && $request.headers;
    if (isCap) hbCapture();
    else {
      // 手动签到即使在午夜的定时窗口内也直接启动。
      var now = new Date();
      var elapsed = now.getMinutes() * 60000 + now.getSeconds() * 1000 + now.getMilliseconds();
      var remaining = !HB_MANUAL && now.getHours() === 0 ? 300000 - elapsed : 0;
      var delay = remaining > 0 ? Math.floor(Math.random() * remaining) : 0;
      if (delay > 0) {
        console.log("[" + HB_NAME + "] 计划开始 " + new Date(now.getTime() + delay).toTimeString().slice(0, 8));
        setTimeout(function () {
          try { hbMain(); } catch (e) {
            var errTxt = String(e);
            hbDone(hbReport(hbInRuleaf(), false, HB_NAME, "运行异常", errTxt, "运行异常：" + errTxt.slice(0, 80), []));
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
        hbDone(hbReport(hbInRuleaf(), false, HB_NAME, "运行异常", topErr, "运行异常：" + topErr.slice(0, 80), []));
      } catch (e3) {}
    }
  }
})();
});

  function readOptions(value) {
    if (typeof value !== "string") return value || {};
    var options = {};
    value.split("&").forEach(function (part) {
      var index = part.indexOf("=");
      if (index > 0) options[decodeURIComponent(part.slice(0, index))] = decodeURIComponent(part.slice(index + 1));
    });
    return options;
  }

  function runOne(service, options) {
    return new Promise(function (resolve) {
      var finished = false;
      var record = null;
      var args = {};
      Object.keys(service.params).forEach(function (key) {
        args[key] = options[service.params[key]];
      });
      function finish(ok, text) {
        if (finished) return;
        finished = true;
        resolve({ ok: ok, text: "【" + service.name + "】" + (ok ? "" : " ⚠️ ") + text });
      }

      // 只收集本次执行写出的结果，避免误用同一天更早的签到记录。
      var store = {
        read: function (key) { return $persistentStore.read(key); },
        write: function (value, key) {
          if (finished) return false;
          if (key === "ruleaf_checkin_" + service.id + "_v1") record = JSON.parse(value);
          return $persistentStore.write(value, key);
        }
      };
      function done(popup) {
        if (!record) {
          finish(false, (popup && popup.content) || "未返回签到结果");
          return;
        }
        var lines = [record.summary || (popup && popup.content) || "执行完成"];
        (record.lines || []).forEach(function (line) { lines.push("· " + line); });
        finish(record.ok === true, lines.join("\n"));
      }
      setTimeout(function () { finish(false, "执行超时，请单独核对"); }, service.timeout * 1000);
      try {
        service.run({ name: service.tag }, args, done, store, { post: function () {} });
      } catch (e) {
        finish(false, "执行异常，请单独核对");
      }
    });
  }

  function show(message) {
    $done({ title: "Ruleaf · 全部手动签到", content: message });
  }
  var options;
  try {
    options = readOptions(typeof $argument === "undefined" ? null : $argument);
  } catch (e) {
    show("无法读取签到参数，请更新 Ruleaf 插件");
    return;
  }
  var enabled = services.filter(function (service) {
    return String(options[service.switchName]).trim().toLowerCase() === "true";
  });
  if (!enabled.length) {
    show("没有已启用的签到服务，请检查 Ruleaf 插件开关");
    return;
  }
  // 各服务并行运行，Promise.all 按订阅清单的顺序返回结果。
  Promise.all(enabled.map(function (service) { return runOne(service, options); })).then(function (results) {
    var count = results.filter(function (item) { return item.ok; }).length;
    var header = "成功 " + count + "/" + results.length + " 项服务";
    show(header + "\n\n" + results.map(function (item) { return item.text; }).join("\n\n"));
  });
})();
