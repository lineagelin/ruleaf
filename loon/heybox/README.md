# 小黑盒

[插件配置](heybox.plugin) · [脚本](heybox.js) · [上游 `Cansiny0320/heybox-daily`](https://github.com/Cansiny0320/heybox-daily/blob/main/src/tasks.ts) · [参考 `huututu939/heybox-checkin`](https://github.com/huututu939/heybox-checkin/blob/main/app/src/main/java/com/heybox/checkin/core/HeyboxSign.kt)

适用于 Loon 3.5.1 (983) 及以上，支持多账号与本地离线签名。

## 安装与登录

1. 用 Safari 打开 [小黑盒插件详情页](https://lineagelin.github.io/ruleaf/#rule/heybox)，点击「导入」。若浏览器拦截跳转，可复制插件链接到 Loon 手动添加。
2. 在 Loon 中启用插件、脚本和 MitM。请求脚本仅匹配 `api.xiaoheihe.cn` 下包含登录态的接口请求，只读提取 `pkey`、`x_xhh_tokenid`、`heybox_id` 与 `device_id`，不修改或缓存响应体。
3. 打开「小黑盒」（HeyBox）App（需保持已登录状态），进入首页或「我 → 我的任务」页面。收到「账号已添加」或「Cookie 已更新」通知后，凭证即保存到 Loon 本地。
4. 如需添加多个账号，在 App 中切换账号并重新浏览首页或任务页面即可，脚本会按盒友 ID 自动识别并追加保存；同一账号重新打开时会自动原地更新凭证，不会重复添加。

请勿提交登录信息、抓包记录或个人配置。

## 签到与设置

每天按设备本地时间 00:00 触发，在前 300 秒内随机启动，在设备本地离线生成官方签名与上报加密数据，依次完成签到状态核对、每日签到、到账确认、每日三个分享任务（分享帖子、分享游戏、分享游戏评价，当日已完成项自动跳过）与经验/H币变动核对；多账号之间自动间隔执行。

- 单独安装本插件时，签到完成后即时推送结果；通过 [Ruleaf 合集](../ruleaf/README.md) 安装时，签到结果自动写入汇总并在每日 `00:10` 合并推送。
- 所有签名均在 Loon 本地离线计算，只与小黑盒官方接口通信，不经过任何第三方签名服务器；如遇人机验证或风控限流会立即停止该账号，请前往 App 内手动完成签到。
- 当某个账号收到登录态过期提醒时，使用对应账号重新打开一次「小黑盒」App 即可自动刷新凭证。
- 如需清空已保存的账号，可在 Loon 的「持久化数据」中删除 `heybox_loon_auth_v1` 后重新获取。
