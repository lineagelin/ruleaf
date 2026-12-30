const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");

class Midnight extends Date {
  constructor(...args) {
    super(...(args.length ? args : [2026, 11, 31, 0, 1]));
  }
}

// 用空账号模拟首次运行，验证入口、通知和汇总记录，不访问真实服务。
function run(id, name, argument) {
  const notices = [];
  const timers = [];
  const records = {};
  const ctx = {
    Date: Midnight,
    Math: Object.assign(Object.create(Math), {random: () => 0.5}),
    $script: {name},
    $argument: argument,
    $persistentStore: {
      read: key => records[key],
      write: (value, key) => { records[key] = value; return true; }
    },
    $notification: {post: (...args) => notices.push(args)},
    setTimeout: (fn, delay) => timers.push({fn, delay}),
    $done() {}
  };
  vm.runInNewContext(fs.readFileSync(`loon/${id}/${id}.js`, "utf8"), ctx);
  return {notices, timers, records, ctx};
}

for (const [id, title] of Object.entries({
  alittletea: "1点点", suntory: "三得利", smzdm: "什么值得买", heybox: "小黑盒"
})) {
  test(title + "手动签到跳过午夜等待，定时签到仍延时并静默记录", () => {
    const options = id === "alittletea" ? {autoResign: false, shareTask: false} : undefined;
    const manual = run(id, title + "手动签到", options);
    assert.equal(manual.timers.length, 0);
    assert.equal(manual.notices.length, 1);
    assert.equal(manual.notices[0][0], title);
    assert.ok(manual.records["ruleaf_checkin_" + id + "_v1"]);
    if (options) {
      assert.equal(manual.ctx.alArgs().autoResign, false);
      assert.equal(manual.ctx.alArgs().shareTask, false);
    }

    const cron = run(id, title + "签到", {...options, [id + "Enabled"]: true});
    assert.equal(cron.timers.length, 1);
    assert.equal(cron.timers[0].delay, 120000);
    cron.timers[0].fn();
    assert.equal(cron.notices.length, 0);
    assert.ok(cron.records["ruleaf_checkin_" + id + "_v1"]);
  });
}
