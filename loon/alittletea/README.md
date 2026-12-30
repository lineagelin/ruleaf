# 1点点

[插件配置](alittletea.plugin) · [脚本](alittletea.js) · [原作者 ZenMoFiShi 的 QX 版本](https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js)

适用于 Loon 3.5.1 (983) 及以上，仅支持单账号。

## 安装与登录

1. 用 Safari 打开 [1点点插件详情页](https://lineagelin.github.io/ruleaf/#rule/alittletea)，点击「导入」。若浏览器拦截跳转，可复制插件链接到 Loon 手动添加。
2. 在 Loon 中启用插件、脚本和 MitM。请求脚本只匹配 `crmapi.alittle-group.cn`。
3. 打开微信「1点点 alittleTea+」小程序，进入「我的」页面。收到「Cookie 已获取」通知后，凭证即保存到 Loon 本地。

请勿提交登录信息、抓包记录或个人配置。

## 签到与设置

在 Loon 的通用脚本中选择「1点点手动签到」即可立即运行，沿用补签和分享开关。运行结束后单独通知结果，原定时计划保持不变。

每天按设备本地时间 00:00 触发，在前 300 秒内随机启动签到。

- **补签**默认开启，仅使用已有次数，不会自动下单。
- **分享积分任务**默认开启，仅每周一执行，可在插件设置中关闭。
