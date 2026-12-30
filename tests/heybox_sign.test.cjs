const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync("loon/heybox/heybox.js", "utf8");
const pending = {status: "ok", result: {state: "pending"}};
const success = {status: "ok", result: {state: "ok", sign_in_coin: 100}};

async function simulate({reply, latency = 0, submit = pending}) {
  let now = 0;
  let submittedAt;
  let submissions = 0;
  let shares = 0;
  const polls = [];
  // 无账号启动脚本，再用模拟时钟和接口单独运行一个账号。
  const ctx = { $done() {}, $notification: {post() {}}, setTimeout() {} };
  vm.runInNewContext(source, ctx);
  ctx.Date = {now: () => now};
  ctx.hbSleep = async ms => { now += ms; };
  ctx.hbWebGet = async () => ({status: "ok", result: {task_list: []}});
  ctx.hbNativeGet = async (_, path) => {
    if (path === "/task/sign_v3/sign") {
      submissions++;
      submittedAt = now;
      return submit;
    }
    assert.equal(path, "/task/sign_v4/get_sign_state");
    if (!submissions) return pending;
    polls.push(now - submittedAt);
    now += latency;
    return reply(now - submittedAt);
  };
  ctx.hbRunShareTasks = async () => {
    shares++;
    return {failed: false};
  };
  const result = await ctx.hbRunAccount({});
  assert.equal(submissions, 1);
  return {result, polls, shares};
}

test("直接到账时不轮询，快速到账时立即继续分享", async () => {
  const direct = await simulate({submit: success});
  assert.deepEqual(direct.polls, []);
  assert.equal(direct.shares, 1);
  const early = await simulate({reply: () => success});
  assert.deepEqual(early.polls, [1500]);
  assert.equal(early.shares, 1);
});

test("第 50 秒到账时最后一次确认成功，继续分享且不重复签到", async () => {
  const {result, polls, shares} = await simulate({reply: ms => ms >= 50000 ? success : pending});
  assert.deepEqual(polls, [1500, 4000, 8000, 14000, 24000, 39000, 60000]);
  assert.equal(result.signFailed, false);
  assert.match(result.headline, /100H币/);
  assert.equal(shares, 1);
});

test("慢请求耗时计入确认窗口，仍未到账时停止", async () => {
  const {result, polls, shares} = await simulate({latency: 5000, reply: () => pending});
  assert.deepEqual(polls, [1500, 9000, 18000, 29000, 44000, 60000]);
  assert.match(result.headline, /超时/);
  assert.equal(result.signFailed, true);
  assert.equal(shares, 0);
});

test("轮询遇到登录失效或限流时立即停止", async () => {
  for (const code of [401, 429]) {
    const {result, polls, shares} = await simulate({reply: () => ({_http: code})});
    assert.deepEqual(polls, [1500]);
    assert.equal(shares, 0);
    assert.equal(result.expired, code === 401);
    assert.match(result.headline, code === 401 ? /过期/ : /安全验证/);
  }
});
