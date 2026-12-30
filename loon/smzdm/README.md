# 什么值得买

[插件配置](smzdm.plugin) · [脚本](smzdm.js) · [上游 `enwaiax/smzdm-bot`](https://github.com/enwaiax/smzdm-bot/blob/main/src/smzdm_bot/tasks/checkin.py) · [参考 `hex-ci/smzdm_script`](https://github.com/hex-ci/smzdm_script/blob/main/smzdm_checkin.js)

适用于 Loon 3.5.1 (983) 及以上，支持多账号。

## 安装与登录

1. 用 Safari 打开 [什么值得买插件详情页](https://lineagelin.github.io/ruleaf/#rule/smzdm)，点击「导入」。若浏览器拦截跳转，可复制插件链接到 Loon 手动添加。
2. 在 Loon 中启用插件、脚本和 MitM。响应脚本仅匹配 `user-api.smzdm.com` 下的个人中心与签到接口响应，且仅保存已登录状态的原生 Cookie 与请求头。
3. 打开「什么值得买」（SMZDM）App（需保持已登录状态），进入「我的」或「签到」页面。收到「账号已添加」或「Cookie 已更新」通知后，凭证即保存到 Loon 本地。
4. 如需添加多个账号，在 App 中切换账号并重新进入「我的」页面即可，脚本会按账号 ID 自动识别并追加保存；同一账号重新进入时会自动原地更新凭证，不会重复添加。

请勿提交登录信息、抓包记录或个人配置。

## 签到与设置

在 Loon 的通用脚本中选择「什么值得买手动签到」即可立即运行，依次处理该服务的所有已保存账号。运行结束后单独通知结果，原定时计划保持不变。

每天按设备本地时间 00:00 触发，在前 300 秒内随机启动签到，依次执行每日签到、签到奖励查询、连签额外奖励领取与值会员经验核对；多账号之间自动间隔执行并合并推送汇总结果。

- 脚本直接复用 iOS 原生客户端签名协议与本机捕获的 Cookie，无需手动抓包提取或填写额外密钥；遇到安全验证或风控时会立即停止该账号，请前往 App 内手动完成签到。
- 当某个账号收到登录态过期提醒时，使用对应账号重新打开一次「什么值得买」App 并进入「我的」页面即可自动刷新凭证。
- 如需清空已保存的账号，可在 Loon 的「持久化数据」中删除 `smzdm_loon_auth_v1` 后重新获取。
