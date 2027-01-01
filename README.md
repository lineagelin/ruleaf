<div align="center">

<img src="loon/ruleaf/ruleaf.png" alt="Ruleaf" width="96">

# Ruleaf

**个人适配与维护的自用 Loon 插件合集**

[![Stars](https://img.shields.io/github/stars/lineagelin/ruleaf?style=flat-square)](https://github.com/lineagelin/ruleaf/stargazers)
[![Forks](https://img.shields.io/github/forks/lineagelin/ruleaf?style=flat-square)](https://github.com/lineagelin/ruleaf/network/members)
[![Last Commit](https://img.shields.io/github/last-commit/lineagelin/ruleaf?style=flat-square&label=last%20commit)](https://github.com/lineagelin/ruleaf/commits/main)

[使用方式](#使用方式) · [插件目录](#插件目录) · [合集自动聚合](#合集自动聚合) · [常见问题](#常见问题)

</div>

## 简介

这里收录个人修改、适配的 Loon 插件。

⚡ [**在线导入**](https://lineagelin.github.io/ruleaf/)

## 使用方式

1. **安装并信任证书**：Loon → 配置 → MitM，生成并安装根证书，随后前往系统「设置 → 通用 → 关于本机 → 证书信任设置」开启完全信任。
2. **开启核心开关**：确认 Loon 的「插件」「脚本」与「MitM」总开关均处于开启状态。
3. **导入并配置插件**：在 [在线导入页](https://lineagelin.github.io/ruleaf/) 点击「导入」，或复制 `.plugin` 远程地址在 Loon「配置 → 插件」中手动添加；按需在插件详情页调整开关与参数。
4. **首次获取凭证**　按插件说明打开目标 App 或小程序。收到凭证保存通知后，在 Loon 的「策略」中展开策略组，长按节点即可选择单项手动签到。使用 Ruleaf 合集时，还可以选择「全部手动签到」，在一个弹窗中查看所有已启用服务的结果。

## 插件目录

### 聚合合集

| 项目 | 目录 | 说明 |
|---|---|---|
| [Ruleaf](loon/ruleaf/README.md) | [`loon/ruleaf/`](loon/ruleaf/) | 自用广告过滤、界面精简及自动签到合集。通过 `config/subscriptions.yaml` 自动合并本地与远程插件。 |

### 签到与自动化

| 项目 | 目录 | 上游来源 | 说明 |
|---|---|---|---|
| [1点点](loon/alittletea/README.md) | [`loon/alittletea/`](loon/alittletea/) | [`ZenmoFeiShi/Qx`](https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js) | 「1点点 alittleTea+」小程序每日签到，支持连签奖励核对、使用已有次数补签、订阅保持与分享积分任务。获取 `openid` 和 `unionid` 后可自动刷新登录凭证。 |
| [三得利](loon/suntory/README.md) | [`loon/suntory/`](loon/suntory/) | [`xzxxn777/Surge`](https://github.com/xzxxn777/Surge/blob/main/Script/SDL/SDL.js) | 「逢三得利吧」小程序每日签到，支持多账号与积分变动核对。登录态过期时重新打开一次小程序即可自动更新凭证。 |
| [什么值得买](loon/smzdm/README.md) | [`loon/smzdm/`](loon/smzdm/) | [`enwaiax/smzdm-bot`](https://github.com/enwaiax/smzdm-bot/blob/main/src/smzdm_bot/tasks/checkin.py)、[`hex-ci/smzdm_script`](https://github.com/hex-ci/smzdm_script/blob/main/smzdm_checkin.js) | 「什么值得买」App 每日签到，支持多账号、连签奖励领取与会员经验核对。登录态过期时重新打开一次 App 进入「我的」页面即可自动更新凭证。 |
| [小黑盒](loon/heybox/README.md) | [`loon/heybox/`](loon/heybox/) | [`Cansiny0320/heybox-daily`](https://github.com/Cansiny0320/heybox-daily/blob/main/src/tasks.ts)、[`huututu939/heybox-checkin`](https://github.com/huututu939/heybox-checkin/blob/main/app/src/main/java/com/heybox/checkin/core/HeyboxSign.kt) | 「小黑盒」（HeyBox）App 每日签到与三个每日分享任务，支持多账号与经验、H币变动核对。登录态过期时重新打开一次 App 即可自动更新凭证。 |

## 合集自动聚合

只需编辑 [订阅清单](config/subscriptions.yaml) 并推送到 `main`，GitHub Actions 会自动生成并更新 `loon/ruleaf/ruleaf.plugin` 与网站服务列表（同时每天北京时间 06:00 自动检查远程订阅更新）。独立插件仍可单独安装。

如需在本地构建或校验（Python 3.11+）：

```bash
pip install -r requirements.txt
python scripts/build.py         # 构建合集插件与网站数据
python scripts/build.py --check # 仅校验配置与语法，不修改文件
python scripts/build.py --list  # 查看订阅及开关状态
```

详细配置说明、开关控制范围与常见问题，请参阅 [合集使用说明](loon/ruleaf/README.md)。

## 常见问题

**点击「导入」没有反应或无法跳转？**

微信、Telegram 等内置 WebView 通常会拦截 `loon://` 协议，请使用系统自带的 **Safari** 打开 [在线导入页](https://lineagelin.github.io/ruleaf/)，或复制 `.plugin` 链接到 Loon 手动添加。

**插件导入报错或脚本未触发？**

本仓库插件使用新版 `then script(...)` 语法，请先确认客户端版本为 **Loon ≥ 3.5.1 (983)**；同时检查插件、脚本与 MitM 总开关是否开启，以及 MitM 根证书是否已在系统设置中完成信任。

**签到提示「未获取到 Cookie」？**

请先开启插件、脚本与 MitM，重新打开对应的 App 或微信小程序，进入插件说明指定的页面（如「我的」）触发请求。收到「Cookie 已获取」通知后，再手动运行一次签到任务。

**会上传账号信息吗？**

所有脚本均在设备本地 Loon 环境内执行，登录态仅保存在本机 `$persistentStore` 持久化存储中，只与目标官方接口通信，不会上传至任何第三方。

## 说明

- App 或小程序接口变更可能导致脚本失效，失效时以最新适配版本为准
- 部分脚本基于上游作品适配 Loon 插件规范，已在对应插件目录及脚本头部注明原作者与出处
