const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const test = require("node:test");
const src = fs.readFileSync("loon/suntory/suntory.js", "utf8");
const storeKey = "suntory_loon_auth_v1";

function setup(ids = ["69", "33"]) {
  const accounts = ids.map(id => ({
    phone: "130******" + id, uid: "member" + id, token: "bearer old_token_value_" + id
  }));
  const storage = { [storeKey]: JSON.stringify({accounts}) };
  const notices = [];
  function capture(path, data, token) {
    const headers = {"HH-APP": "wxb33ed03c6c715482", Authorization: token || ""};
    vm.runInNewContext(src, {
      $request: {url: "https://xiaodian.miyatech.com/api/user/" + path, headers},
      $response: {body: JSON.stringify({code: 200, data})},
      $persistentStore: {read: k => storage[k], write: (v,k) => { storage[k] = v; }},
      $notification: {post: (_,message) => notices.push(message)},
      $done() {}
    });
    return JSON.parse(storage[storeKey]).accounts;
  }
  return {capture, notices};
}

test("刷新凭证时先收到不含会员资料的登录响应，不能误报新增账号", () => {
  const {capture, notices} = setup();
  const token = "new_token_value_33";
  const first = capture("login/wx-jc", {tokenInfo: {access_token: token}, id: "login33"});
  const final = capture("member/info", {phone: "130******33", oid: "member33"}, token);
  assert.equal(final.length, 2);
  assert.equal(final[1].token, "bearer " + token);
  assert.deepEqual(notices, ["Cookie 已更新（共 2 个）"]);
  assert.equal(first.length, 2);
  assert.equal(final[0].token, "bearer old_token_value_69");
});

test("真正的新会员在确认身份后只计入一次", () => {
  const {capture, notices} = setup();
  const token = "new_token_value_55";
  capture("login/wx-jc", {accessToken: token});
  const data = {phone: "130******55", oid: "member55"};
  capture("member/info", data, token);
  assert.equal(capture("member/info", data, token).length, 3);
  assert.deepEqual(notices, ["账号已添加（共 3 个）"]);
});

test("登录响应能匹配已有会员时直接刷新凭证", () => {
  const {capture, notices} = setup();
  const list = capture("login/wx-jc", {oid: "member33", token: "new_token_value_33"});
  assert.equal(list.length, 2);
  assert.equal(list[1].token, "bearer new_token_value_33");
  assert.deepEqual(notices, ["Cookie 已更新（共 2 个）"]);
});

test("首次登录仍可直接保存凭证", () => {
  const {capture, notices} = setup([]);
  const list = capture("login/wx-jc", {accessToken: "first_token_value_69"});
  assert.equal(list.length, 1);
  assert.deepEqual(notices, ["账号已添加（共 1 个）"]);
});
