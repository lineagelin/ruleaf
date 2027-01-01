// Ruleaf · 全部手动签到。由 scripts/build.py 生成，请修改模板和各服务源脚本。
(function () {
  var services = [];
  function register(service, run) {
    service.run = run;
    services.push(service);
  }

/* SERVICES */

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
