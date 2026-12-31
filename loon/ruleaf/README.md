# <img src="ruleaf.png" alt="" width="36" align="absmiddle"> Ruleaf

[插件配置](ruleaf.plugin) · [订阅清单](../../config/subscriptions.yaml) · [构建脚本](../../scripts/build.py)

适用于 **Loon ≥ 3.5.1 (983)**。

> **注意**：`loon/ruleaf/ruleaf.plugin` 与 `docs/aggregate-data.js` 均由聚合工具根据 `config/subscriptions.yaml` 自动生成，请勿直接手动编辑。

## 使用方式

- **独立插件**（如 [`loon/alittletea/`](../alittletea/)）：仍可按需单独安装与使用。
- **合集插件**（`loon/ruleaf/ruleaf.plugin`）：通过单一清单 `config/subscriptions.yaml` 自动合并多个本地和远程 Loon 插件，保留各插件独立 JS 文件与执行逻辑。
- **内置签到合并推送**：合集内的本地内置签到服务在每日 `00:00` 起随机执行签到后不单独弹窗，统一由 `loon/ruleaf/ruleaf.js` 于 `00:10` 合并推送单条汇总通知（已在设置中关闭开关的服务不会纳入汇总；单独安装独立插件时仍即时推送）。
- **手动签到**：在 Loon 的通用脚本中选择「1点点手动签到」「三得利手动签到」「什么值得买手动签到」或「小黑盒手动签到」。每次只运行所选服务，使用现有账号和参数，完成后在弹窗中显示结果，不另发系统通知。手动入口跟随服务开关，运行结果更新该服务当天的记录，不会重发已推送的汇总。
- **避免重复安装**：切勿同时启用合集与合集中已包含的独立插件，否则会导致脚本或定时任务重复触发。

### 当前包含的服务

| 服务 | ID | 分类 | 默认运行时开关 | 原作者 / 上游来源 | 静态限制 |
|---|---|---|---|---|---|
| 1点点 | `alittletea` | 签到 | 开启（`alittleteaEnabled`） | [`ZenmoFeiShi/Qx`](https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js) | `[MitM]` 解密域名（`crmapi.alittle-group.cn`）无法动态关闭 |
| 三得利 | `suntory` | 签到 | 开启（`suntoryEnabled`） | [`xzxxn777/Surge`](https://github.com/xzxxn777/Surge/blob/main/Script/SDL/SDL.js) | `[MitM]` 解密域名（`xiaodian.miyatech.com`）无法动态关闭 |
| 什么值得买 | `smzdm` | 签到 | 开启（`smzdmEnabled`） | [`enwaiax/smzdm-bot`](https://github.com/enwaiax/smzdm-bot/blob/main/src/smzdm_bot/tasks/checkin.py)、[`hex-ci/smzdm_script`](https://github.com/hex-ci/smzdm_script/blob/main/smzdm_checkin.js) | `[MitM]` 解密域名（`user-api.smzdm.com`）无法动态关闭 |
| 小黑盒 | `heybox` | 签到 | 开启（`heyboxEnabled`） | [`Cansiny0320/heybox-daily`](https://github.com/Cansiny0320/heybox-daily/blob/main/src/tasks.ts)、[`huututu939/heybox-checkin`](https://github.com/huututu939/heybox-checkin/blob/main/app/src/main/java/com/heybox/checkin/core/HeyboxSign.kt) | `[MitM]` 解密域名（`api.xiaoheihe.cn`）无法动态关闭 |

## 服务开关说明

- **构建期开关（`enabled`）**：在 `config/subscriptions.yaml` 中设为 `enabled: false`，该服务的全部配置（含 `[Rule]` 与 `[MitM]`）都会彻底从合集中排除。
- **运行时开关（`default_enabled` / `<id>Enabled`）**：
  - 自动控制该服务的新版 `[Rewrite]`，以及无 `enable` 或固定 `enable=true` 的 `[Script]`；
  - 上游显式 `enable=false` 的脚本保留禁用状态；
  - 已自带动态 `enable=${原参数}` 的 `request`/`response` 脚本通过 `if` 条件联动总开关，非 HTTP 脚本保留原开关并在日志提示；
  - 静态 `[Rule]`、`[MitM]` 与旧版 `[Rewrite]` 无法在 Loon 运行时动态关闭。

## 如何添加 / 更新插件

### 方式一：直接修改 `subscriptions.yaml` 并推送（推荐）

编辑 `config/subscriptions.yaml` 的 `subscriptions` 列表后直接推送至 `main`（或在 GitHub 网页端直接编辑提交），[GitHub Actions](../../.github/workflows/build-aggregate.yml) 会自动运行测试、重新生成 `loon/ruleaf/ruleaf.plugin` 与 `docs/aggregate-data.js`，并提交回 `main`（同时每天北京时间 06:00 定时拉取上游更新）：

```yaml
  # 本地插件示例
  - id: alittletea
    name: 1点点
    source: loon/alittletea/alittletea.plugin
    enabled: true
    default_enabled: true
    category: 签到
    author: TG@ZenMoFiShi

  # 远程插件示例
  - id: demo_adblock
    name: 示例去广告
    source: https://raw.githubusercontent.com/example-org/loon-plugins/main/demo_adblock.plugin
    enabled: true
    default_enabled: true
    category: 广告过滤
    author: ExampleAuthor
```

> 含 `[General]`、`[Host]`、`[IP Rewrite]` 等全局网络模块的插件默认不自动聚合，确认安全后可在对应订阅添加 `allow_sections: [Host]` 显式放行。含 `#!source` 来源校验限制的插件不支持聚合，请单独安装。

### 方式二：本地手动构建（Python 3.11+）

```bash
pip install -r requirements.txt
python scripts/build.py          # 构建并更新 loon/ruleaf/ruleaf.plugin 与 docs/aggregate-data.js
python scripts/build.py --check  # 仅验证解析、冲突与语法，不写文件
python scripts/build.py --list   # 查看订阅列表与开关状态
```

本地访问非中国大陆站点时，默认继承操作系统当前配置的系统代理。如更新出错需要回退，直接使用 `git revert <commit>` 即可。
