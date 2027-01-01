const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");

const bundle = fs.readFileSync("loon/ruleaf/checkin-all.js", "utf8");
const flush = () => new Promise(resolve => setImmediate(resolve));
const auth = JSON.stringify({accounts: [{phone: "130******69", token: "test_token_for_130******69"}]});

async function run(options, records = {}, http = {}) {
  const results = [], timers = [], notices = [];
  vm.runInNewContext(bundle, {
    $argument: options,
    $httpClient: http,
    $persistentStore: {
      read: key => records[key],
      write: (value, key) => { records[key] = value; return true; }
    },
    $notification: {post: (...args) => notices.push(args)},
    $done: popup => results.push(popup),
    setTimeout: (fn, ms) => ms < 1000 ? queueMicrotask(fn) : timers.push({fn, ms})
  });
  await flush();
  assert.equal(notices.length, 0);
  return {results, timers, records};
}

test("全部关闭时只提示检查开关", async () => {
  const {results, timers, records} = await run({heyboxEnabled: "false"});
  assert.equal(results.length, 1);
  assert.match(results[0].content, /没有已启用/);
  assert.equal(timers.length, 0);
  assert.deepEqual(records, {});
});

test("四项均无凭证时分别记录并一次展示", async () => {
  const {results, timers, records} = await run({
    alittleteaEnabled: true, suntoryEnabled: true, smzdmEnabled: true, heyboxEnabled: true
  });
  assert.equal(results.length, 1);
  assert.match(results[0].content, /成功 0\/4.*【1点点】.*【三得利】.*【什么值得买】.*【小黑盒】/s);
  assert.equal(Object.keys(records).filter(key => key.startsWith("ruleaf_checkin_")).length, 4);
  assert.deepEqual(timers.map(t => t.ms), [480000, 480000, 480000, 540000]);
});

test("只运行开启的服务，部分失败仍按订阅顺序汇总", async () => {
  let score = 10;
  const {results, records} = await run(
    "suntoryEnabled=true&heyboxEnabled=true&smzdmEnabled=false",
    {suntory_loon_auth_v1: auth},
    {post(opts, callback) {
      const sign = opts.url.includes("signIn");
      if (sign) score += 3;
      const data = sign ? {integralToastText: "获得3积分"} : {phone: "130******69", score};
      callback(null, {status: 200}, JSON.stringify({code: 200, data}));
    }}
  );
  assert.equal(results.length, 1);
  assert.match(results[0].content, /成功 1\/2.*【三得利】.*\+3.*【小黑盒】.*未获取到 Cookie/s);
  assert.doesNotMatch(results[0].content, /1点点|什么值得买/);
  assert.equal(JSON.parse(records.ruleaf_checkin_suntory_v1).ok, true);
  assert.equal(JSON.parse(records.ruleaf_checkin_heybox_v1).ok, false);
});

test("超时不复用旧记录，迟到的回调不会重复弹窗或覆盖记录", async () => {
  let respond;
  const oldResult = JSON.stringify({ok: true, summary: "旧结果"});
  const {results, timers, records} = await run(
    {suntoryEnabled: true},
    {suntory_loon_auth_v1: auth, ruleaf_checkin_suntory_v1: oldResult},
    {post(opts, callback) { respond = callback; }}
  );
  assert.equal(results.length, 0);
  timers[0].fn();
  await flush();
  assert.match(results[0].content, /成功 0\/1.*执行超时/s);
  assert.doesNotMatch(results[0].content, /旧结果/);
  respond(null, {status: 401}, '{"code":401}');
  await flush();
  assert.equal(results.length, 1);
  assert.equal(records.ruleaf_checkin_suntory_v1, oldResult);
});
