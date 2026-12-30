/* Ruleaf · 内置签到汇总推送脚本
 * 每日 00:10 聚合读取当日各已启用内置签到服务的结果，合并推送单条通知。
 * 配合 ruleaf.plugin 使用。
 */
var RF_NAME = "Ruleaf";
var RF_TASK_NAME = "签到汇总";
var RF_STATE = "ruleaf_checkin_digest_state_v1";
var RF_KEY_PREFIX = "ruleaf_checkin_";
var RF_KEY_SUFFIX = "_v1";
var RF_KNOWN_NAMES = {
  alittletea: "1点点",
  suntory: "三得利",
  smzdm: "什么值得买",
  heybox: "小黑盒"
};
var RF_DEFAULT_IDS = ["alittletea", "suntory", "smzdm", "heybox"];

function rfPad(n) { return n < 10 ? "0" + n : String(n); }

function rfLocalYmd() {
  var d = new Date();
  return d.getFullYear() + "-" + rfPad(d.getMonth() + 1) + "-" + rfPad(d.getDate());
}

function rfGet(key, def) {
  try {
    var s = $persistentStore.read(key);
    return s ? JSON.parse(s) : def;
  } catch (e) {
    return def;
  }
}

function rfSet(key, val) {
  try { $persistentStore.write(JSON.stringify(val), key); } catch (e) {}
}

function rfParseQuery(str) {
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

function rfIsTrue(val) {
  return val === true || String(val).trim().toLowerCase() === "true";
}

function rfResolveEnabledServices() {
  if (typeof $argument === "undefined" || !$argument) {
    return RF_DEFAULT_IDS.slice();
  }
  var params = typeof $argument === "string" ? rfParseQuery($argument) : $argument;
  if (!params || typeof params !== "object") {
    return RF_DEFAULT_IDS.slice();
  }
  var keys = Object.keys(params);
  var switchKeys = [];
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    if (k.length > 7 && k.slice(-7) === "Enabled") {
      switchKeys.push(k);
    }
  }
  if (!switchKeys.length) {
    return RF_DEFAULT_IDS.slice();
  }
  var enabled = [];
  for (var j = 0; j < switchKeys.length; j++) {
    var sw = switchKeys[j];
    if (rfIsTrue(params[sw])) {
      enabled.push(sw.slice(0, -7));
    }
  }
  return enabled;
}

function rfMain() {
  var enabledIds = rfResolveEnabledServices();
  if (!enabledIds.length) {
    console.log("[" + RF_TASK_NAME + "] 所有内置签到服务均已关闭，跳过汇总推送");
    $done();
    return;
  }

  var today = rfLocalYmd();
  var okCount = 0;
  var issueCount = 0;
  var bodyLines = [];
  var logLines = [];

  for (var i = 0; i < enabledIds.length; i++) {
    var id = enabledIds[i];
    var rec = rfGet(RF_KEY_PREFIX + id + RF_KEY_SUFFIX, null);
    var name = (rec && rec.name) || RF_KNOWN_NAMES[id] || id;

    if (!rec || rec.date !== today) {
      issueCount++;
      bodyLines.push("【" + name + "】今日尚未执行签到");
      logLines.push("[" + name + "] 今日尚未执行签到");
      continue;
    }

    if (rec.ok) okCount++;
    else issueCount++;

    if (Array.isArray(rec.lines) && rec.lines.length > 1) {
      var multiSummary = rec.summary || ("共 " + rec.lines.length + " 个账号");
      bodyLines.push("【" + name + "】" + multiSummary);
      logLines.push("[" + name + "] " + multiSummary);
      for (var j = 0; j < rec.lines.length; j++) {
        var sub = String(rec.lines[j] || "").trim();
        if (sub) {
          bodyLines.push("· " + sub);
          logLines.push("[" + name + "] " + sub);
        }
      }
    } else {
      var single = String(rec.summary || (rec.lines && rec.lines[0]) || "执行完成").trim();
      bodyLines.push("【" + name + "】" + single);
      logLines.push("[" + name + "] " + single);
    }
  }

  var title = RF_NAME + " · " + RF_TASK_NAME;
  var subtitle = "完成 " + okCount + "/" + enabledIds.length + " 项服务" + (issueCount > 0 ? " ⚠️" : "");

  $notification.post(title, subtitle, bodyLines.join("\n"));
  console.log("[" + RF_TASK_NAME + "] " + today + "：" + subtitle);
  for (var k = 0; k < logLines.length; k++) {
    console.log(logLines[k]);
  }
  rfSet(RF_STATE, {
    date: today,
    pushedAt: Date.now(),
    services: enabledIds,
    okCount: okCount,
    issueCount: issueCount,
    lines: bodyLines
  });
  $done();
}

(function () {
  try {
    rfMain();
  } catch (e) {
    var msg = String((e && e.message) || e).slice(0, 100);
    try {
      $notification.post(RF_NAME + " · " + RF_TASK_NAME, "汇总脚本异常", msg);
      console.log("[" + RF_TASK_NAME + "] 脚本异常：" + msg);
      $done();
    } catch (e2) {}
  }
})();
