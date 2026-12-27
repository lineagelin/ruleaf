# Ruleaf

[插件配置](ruleaf.plugin) · [订阅清单](../../config/subscriptions.yaml) · [来源锁定文件](../../config/subscriptions.lock.json) · [构建脚本](../../scripts/build.py)

适用于 **Loon ≥ 3.5.1 (983)**。

> **注意**：`loon/ruleaf/ruleaf.plugin`、`config/subscriptions.lock.json` 与 `docs/aggregate-data.js` 均由聚合工具根据 `config/subscriptions.yaml` 自动生成，请勿直接手动编辑。

## 使用方式

- **独立插件**（如 [`loon/alittletea/`](../alittletea/)）：各自独立安装与维护，仍可照常单独使用。
- **合集插件**（`loon/ruleaf/ruleaf.plugin`）：面向个人日常集中维护，通过单一清单 `config/subscriptions.yaml` 自动合并多个本地和远程插件，保留各自独立的 JS 文件和执行逻辑。
- **避免重复安装**：切勿同时启用合集与合集中已包含的独立插件，否则会导致定时任务、请求脚本或复写重复触发。

### 当前包含的服务

| 服务 | ID | 分类 | 运行时控制级别 | 原作者 / 来源 | 静态限制 |
|---|---|---|---|---|---|
| 1点点 | `alittletea` | 签到 | `full`（总开关 `alittleteaEnabled`，可控 Script 2/2） | [TG@ZenMoFiShi](https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js) | `[MitM]` 解密域名（`crmapi.alittle-group.cn`）无法动态关闭 |

## 服务总开关的真实控制范围

- **构建期开关（`enabled`）**：在 `config/subscriptions.yaml` 中设为 `enabled: false` 并重新构建，将彻底移除该服务的全部配置（含 Rule、MitM、Script、Rewrite、Argument）。
- **运行时开关（`default_enabled` / `<id>Enabled`）**：
  - 新版 `[Rewrite]`：自动组合 `${<id>Enabled} == true && (<原条件>)`。
  - `[Script]` 的 `enable` 合并策略：
    - 无 `enable` 或固定 `enable=true` → 自动绑定服务总开关；
    - 固定 `enable=false` → 保留原禁用状态，不因总开关开启而意外激活；
    - 动态 `enable=${原参数}` → 新版 `request`/`response` 脚本通过 `if` 条件联动并保留原 `with enable=`；`cron`/`network-changed`/`generic` 因 Loon 不支持复合 `enable` 表达式而保留原开关并在报告中列出；
    - 纯静态规则插件 → 不生成无效总开关。
  - 构建报告会列出服务开关的控制范围和无法联动的任务。静态规则与 MitM 域名仍然生效。

---

## 本地构建与命令说明

### 1. 安装依赖

需要 **Python 3.11+**：

```bash
pip install -r requirements.txt
pip install pytest   # 如需运行自动化测试
```

### 2. `--check`、`--update`、`--offline` 的准确区别

| 命令 | 网络请求 | 修改磁盘文件 / 缓存 | 主要用途 |
|---|---|---|---|
| `python scripts/build.py --list` | 无 | 否 | 列出订阅状态、来源类型及隐私标记 |
| `python scripts/build.py --check` | 远程订阅在线校验（加 `--offline` 则 0 网络请求） | **绝不修改任何产物或缓存** | 在内存中重算并与磁盘上的 `ruleaf.plugin`、`subscriptions.lock.json`、`docs/aggregate-data.js` 逐一核对；缺失、篡改或配置漂移即返回退出码 `3` |
| `python scripts/build.py` | 按需获取 | 仅在锁定摘要一致且内容变化时提交产物 | 默认锁定模式：上游变动时报错并保留旧产物与旧缓存 |
| `python scripts/build.py --update` | 获取允许更新的远程来源 | 全部校验通过后事务提交全部产物并写入新缓存 | 主动拉取上游最新内容，更新合集、锁定文件与网站数据 |
| `python scripts/build.py --offline` | **无** | 仅校验通过后提交产物 | 仅使用本地文件与 `.cache/subscriptions/<id>/<sha256>.plugin` 校验缓存构建 |
| `python scripts/build.py --check --offline` | **无** | **否** | 完全离线校验磁盘全部正式产物一致性 |

当 `--check` 报告生成文件不一致时，请先核查差异来源（是否修改了 `subscriptions.yaml`、本地插件或手工改坏了生成物），确认无误后运行 `python scripts/build.py --update` 重新生成一致产物，切勿手工修补自动生成的文件。

### 3. 添加公开第三方插件

在 `config/subscriptions.yaml` 的 `subscriptions` 中新增条目（建议固定 Commit URL 并填写 `sha256`）：

```yaml
  - id: demo_adblock
    name: 示例去广告
    source: https://raw.githubusercontent.com/example-org/loon-plugins/<commit-sha>/demo_adblock.plugin
    enabled: true
    default_enabled: true
    category: 广告过滤
    author: ExampleAuthor
    homepage: https://github.com/example-org/loon-plugins
    commit: <commit-sha>
```

含 `[General]`、`[Host]`、`[IP Rewrite]` 或 `[MitM]` 非 `hostname` 指令的插件默认拒绝聚合，审查确认安全后可通过 `allow_sections` 显式放行。含 `#!source` 来源限制的插件禁止绕过，请单独安装。

### 4. 添加私人订阅、环境变量与 GitHub Secrets

对于包含 Token、签名或私密链接的订阅，请使用 `source_env` 与 `private: true`（`source` 与 `source_env` 互斥）：

```yaml
  - id: privateexample
    name: 私人订阅
    source_env: RULEAF_PRIVATE_EXAMPLE_URL
    enabled: true
    default_enabled: true
    private: true
    category: 自用
```

- **本地配置环境变量**：
  - PowerShell：`$env:RULEAF_PRIVATE_EXAMPLE_URL = "https://..."`
  - Bash / Zsh：`export RULEAF_PRIVATE_EXAMPLE_URL="https://..."`
- **GitHub Secrets**：仅在仓库 Settings → Secrets and variables → Actions 中为受控私有工作流配置；默认 PR 校验 Job 仅拥有只读权限且绝不向不可信 PR 暴露 Secrets。
- **安全隔离**：禁用状态下不要求环境变量存在；只要任一已启用订阅标记了 `private: true`、使用 `source_env`，或在脚本 URL/脚本参数/复写/元数据中检测到凭据，将**统一采用私有构建流程**，合集直接输出至已被 `.gitignore` 忽略的 `local/ruleaf/ruleaf.plugin`（不写入公开插件路径），路径与查询凭据绝不进入锁文件、网站数据或日志；私有产物在 `--check` 时不输出原始内容差异。

### 5. 内容寻址缓存与失败回滚恢复

- **内容寻址缓存与自愈**：在排他构建锁保护下，更新时**先准备并验证** `.cache/subscriptions/<id>/<sha256>.plugin` 与 `.meta.json`（含持久化敏感状态），再事务提交正式产物；若缓存写入失败则直接中止并保留上一版可用产物与缓存。已有缓存若发生磁盘损坏，`--offline` 会拒绝使用，重新执行 `--update` 会校验摘要并自动原子修复。
- **多文件事务式提交与回滚**：先预写全部临时文件并为已有目标保留权限备份，随后逐一替换 `ruleaf.plugin`、`subscriptions.lock.json` 和 `docs/aggregate-data.js`。任意一步失败自动按原存在性完整回滚（恢复旧版或删除首次新建文件）；若回滚自身异常会明示文件并保留备份。
- **代理边界说明**：访问非中国大陆站点默认继承系统/环境变量代理并强制 TLS 校验与逐跳重定向校验；在代理模式下仍严格拦截受限主机名与字面量 IPv4/IPv6，远端域名 DNS 由代理侧解析。
- **Git 回滚错误更新**：使用 `git revert <commit-sha>` 或恢复 `config/subscriptions.yaml` 与 `config/subscriptions.lock.json` 后执行 `python scripts/build.py --check --offline` 验证。

### 6. 自动更新

[GitHub Actions](../../.github/workflows/build-aggregate.yml) 每天北京时间 06:00 检查上游。测试和构建通过后，有变更时默认创建或更新 PR。手动运行时可以选择直接提交。私人订阅和含敏感凭据的合集不会自动发布。

自动创建 PR 需要在仓库 Settings → Actions → General → Workflow permissions 中开启 **Allow GitHub Actions to create and approve pull requests**。

锁文件只记录插件配置的摘要。若要固定远程脚本版本，请使用指向具体提交的脚本地址。
