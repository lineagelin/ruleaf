const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");

class Midnight extends Date {
  constructor(...args) {
    super(...(args.length ? args : [2026, 11, 31, 0, 1]));
  }
}

// 所有读写和通知都留在测试环境内。
function run(id, name, argument, records = {}) {
  const notices = [];
  const timers = [];
  const results = [];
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
    $done(result) { results.push(result); }
  };
  vm.runInNewContext(fs.readFileSync(`loon/${id}/${id}.js`, "utf8"), ctx);
  return {notices, timers, records, results, ctx};
}

for (const [id, title] of Object.entries({
  alittletea: "1点点", suntory: "三得利", smzdm: "什么值得买", heybox: "小黑盒"
})) {
  test(title + "手动签到跳过午夜等待，定时签到仍延时并静默记录", () => {
    const options = id === "alittletea" ? {autoResign: false, shareTask: false} : undefined;
    const manual = run(id, title + "手动签到", options);
    assert.equal(manual.timers.length, 0);
    assert.equal(manual.notices.length, 0);
    assert.equal(manual.results.length, 1);
    assert.equal(manual.results[0].title, title);
    assert.match(manual.results[0].content, /^未获取到 Cookie\n.+/);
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
    assert.deepEqual(cron.results, [undefined]);
    assert.ok(cron.records["ruleaf_checkin_" + id + "_v1"]);

    const standalone = run(id, title + "签到", options);
    standalone.timers[0].fn();
    assert.deepEqual(standalone.results, [undefined]);
    assert.equal(standalone.notices.length, 1);
    assert.equal(standalone.notices[0][0], title);
  });
}

async function runSuntory(phones, runAccount) {
  const accounts = phones.map(phone => ({phone, token: "test_token_for_" + phone}));
  const manual = run("suntory", "三得利手动签到", undefined, {
    suntory_loon_auth_v1: JSON.stringify({accounts})
  });
  // 脚本按 Promise 链逐账号运行，替换真实请求和账号间等待。
  manual.ctx.sdRunAccount = runAccount;
  manual.ctx.sdSleep = async () => {};
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(manual.notices.length, 0);
  assert.equal(manual.results.length, 1);
  return manual.results[0];
}

test("单账号弹窗保留积分明细，签到结果不重复", async () => {
  const popup = await runSuntory(["130******69"], async () => ({
    headline: "签到成功", lines: ["签到：签到成功", "积分变动：+3"]
  }));
  assert.equal(popup.title, "三得利 · 130******69");
  assert.equal(popup.content, "签到：签到成功\n积分变动：+3");
});

test("多账号弹窗显示总数和每个账号的结果", async () => {
  const popup = await runSuntory(["130******69", "130******33"], async account =>
    account.phone.endsWith("69") ? {lines: ["签到：签到成功"]} : {expired: true}
  );
  assert.match(popup.title, /共 2 个账号/);
  assert.match(popup.content, /^完成 1\/2.*\n.*69.*签到成功\n.*33.*已过期/);
});

test("异常也通过结果窗口返回", async () => {
  const popup = await runSuntory(["130******69"], async () => { throw new Error("请求超时"); });
  assert.equal(popup.content, "脚本异常\n请求超时");
});
