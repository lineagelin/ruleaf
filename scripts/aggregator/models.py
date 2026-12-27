"""聚合系统核心数据模型与异常定义。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


class AggregatorError(Exception):
    """聚合系统基础异常。"""

    exit_code: int = 1


class ConfigError(AggregatorError):
    """订阅清单或命令行参数错误。"""

    exit_code: int = 2


class FetchError(AggregatorError):
    """本地或远程插件获取失败。"""

    exit_code: int = 1


class ParseError(AggregatorError):
    """Loon 插件解析错误。"""

    exit_code: int = 1


class ConflictError(AggregatorError):
    """参数冲突或不兼容来源错误。"""

    exit_code: int = 1


class ValidationError(AggregatorError):
    """聚合结果校验错误。"""

    exit_code: int = 1


class LockMismatchError(AggregatorError):
    """锁定模式或一致性检查检测到差异。"""

    exit_code: int = 3


class PublishBlockedError(AggregatorError):
    """存在私人订阅或敏感内容，阻止公开输出。"""

    exit_code: int = 4


@dataclass(slots=True)
class Diagnostic:
    """构建过程中的诊断消息（警告、冲突、兼容性提示或错误）。"""

    level: str  # "info" | "warning" | "error"
    code: str
    service_id: str
    message: str
    line_no: int | None = None


@dataclass(slots=True)
class AggregateMeta:
    """合集插件自身元数据配置。"""

    id: str
    name: str
    description: str
    author: str
    homepage: str
    icon: str
    output: str
    private_output: str = "local/ruleaf/ruleaf.plugin"
    min_loon_version: str = "3.5.1(983)"
    repo_raw_base: str = "https://raw.githubusercontent.com/lineagelin/ruleaf/main"


@dataclass(slots=True)
class SubscriptionItem:
    """单条插件订阅配置。"""

    id: str
    name: str
    source: str = ""
    source_env: str = ""
    enabled: bool = True
    default_enabled: bool = True
    private: bool = False
    category: str = "其他"
    author: str = ""
    homepage: str = ""
    description: str = ""
    sha256: str | None = None
    commit: str | None = None
    allow_sections: list[str] = field(default_factory=list)
    argument_map: dict[str, str] = field(default_factory=dict)
    compatible_prefixed_args: bool = False


@dataclass(slots=True)
class SubscriptionsConfig:
    """完整订阅清单配置。"""

    version: int
    aggregate: AggregateMeta
    subscriptions: list[SubscriptionItem]
    config_path: Path | None = None


@dataclass(slots=True)
class FetchedPlugin:
    """获取到的原始插件内容。

    严格区分：
    - actual_source：仅在运行时使用的真实来源地址/路径（可能含凭据，绝不写入公开产物）。
    - display_source：脱敏后的展示地址（用于注释、日志、网站和锁文件）。
    - resolved_base_url：用于解析相对脚本路径的基准地址（远程为重定向后最终 URL，本地为相对仓库路径）。
    - source_fingerprint：规范化真实来源的 SHA-256 摘要（用于无泄露地检测来源变更）。
    """

    subscription: SubscriptionItem
    source_type: str  # "local" | "remote"
    content: str
    sha256: str
    resolved_source: str  # 运行时用于相对脚本解析的真实基准地址
    display_source: str = ""
    resolved_base_display: str = ""  # 可安全写入公开锁文件的脱敏基准地址（私人订阅不含路径）
    cache_base_url: str = ""  # 仅存入本地 .cache 元数据的去 query 基准地址（供离线相对脚本解析）
    source_fingerprint: str = ""
    has_sensitive_source: bool = False
    from_cache: bool = False
    pending_cache_commit: bool = False
    proxy_used: bool = False


@dataclass(slots=True)
class ArgumentDef:
    """[Argument] 模块中的单条参数定义。"""

    service_id: str
    service_name: str
    orig_name: str
    final_name: str
    control: str  # "input" | "select" | "switch"
    values: list[str]
    value_type: str | None  # "string" | "number" | "boolean" | None
    tag: str | None
    desc: str | None
    raw_line: str
    line_no: int
    comments: list[str] = field(default_factory=list)
    used_in_js_object: bool = False
    is_generated_switch: bool = False


@dataclass(slots=True)
class RuleItem:
    """[Rule] 模块中的单条规则。"""

    service_id: str
    service_name: str
    rule_type: str
    matcher: str
    policy: str
    options: list[str]
    raw_line: str
    line_no: int
    comments: list[str] = field(default_factory=list)
    policy_omitted: bool = False


@dataclass(slots=True)
class RewriteItem:
    """[Rewrite] 模块中的单条复写规则。"""

    service_id: str
    service_name: str
    syntax_version: str  # "v2" | "legacy"
    phase: str  # "request" | "response" | "legacy"
    condition: str
    actions: str
    raw_line: str
    line_no: int
    comments: list[str] = field(default_factory=list)
    controlled_by_switch: bool = False


@dataclass(slots=True)
class ScriptItem:
    """[Script] 模块中的单条脚本规则。"""

    service_id: str
    service_name: str
    syntax_version: str  # "v2" | "legacy"
    event_type: str  # "request" | "response" | "cron" | "network-changed" | "generic"
    condition: str
    cron_expr: str
    pattern: str  # legacy 规则的正则匹配部分
    script_path: str
    resolved_script_path: str
    script_arg_kind: str  # "none" | "string" | "object"
    script_arg_raw: str
    object_arg_names: list[str]
    with_options: list[tuple[str, str]]  # 有序 (key, raw_value)
    raw_line: str
    line_no: int
    comments: list[str] = field(default_factory=list)
    controlled_by_switch: bool = False
    preserved_original_enable: bool = False
    intentionally_disabled: bool = False


@dataclass(slots=True)
class MitmHostname:
    """[MitM] 中的单个域名条目。"""

    service_id: str
    service_name: str
    raw: str
    domain: str
    is_exclude: bool
    line_no: int


@dataclass(slots=True)
class RawSectionItem:
    """[Host]、[General]、[IP Rewrite] 等原始行条目。"""

    service_id: str
    service_name: str
    section: str
    raw_line: str
    line_no: int
    comments: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParsedPlugin:
    """单个插件解析后的结构化模型。"""

    subscription: SubscriptionItem
    source_type: str
    resolved_source: str
    sha256: str
    display_source: str = ""
    resolved_base_display: str = ""
    source_fingerprint: str = ""
    has_sensitive_source: bool = False
    metadata: dict[str, str] = field(default_factory=dict)
    raw_metadata_lines: list[str] = field(default_factory=list)
    source_restriction: str | None = None
    select_directives: list[str] = field(default_factory=list)
    arguments: list[ArgumentDef] = field(default_factory=list)
    rules: list[RuleItem] = field(default_factory=list)
    rewrites: list[RewriteItem] = field(default_factory=list)
    scripts: list[ScriptItem] = field(default_factory=list)
    mitm_hostnames: list[MitmHostname] = field(default_factory=list)
    mitm_other_directives: list[RawSectionItem] = field(default_factory=list)
    hosts: list[RawSectionItem] = field(default_factory=list)
    generals: list[RawSectionItem] = field(default_factory=list)
    ip_rewrites: list[RawSectionItem] = field(default_factory=list)
    unknown_sections: list[tuple[str, int]] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)


@dataclass(slots=True)
class ServiceSummary:
    """单个服务在合集中的汇总信息（用于报告与网站集成）。"""

    id: str
    name: str
    category: str
    author: str
    homepage: str
    description: str
    source: str  # 始终为脱敏展示地址，绝不含敏感参数
    source_type: str
    default_enabled: bool
    has_switch: bool
    switch_name: str | None
    private: bool = False
    control_level: str = "none"  # "full" | "partial" | "none"
    controlled_scripts_count: int = 0
    controlled_rewrites_count: int = 0
    uncontrolled_crons: list[str] = field(default_factory=list)
    static_mitm_hostnames: list[str] = field(default_factory=list)
    arguments_count: int = 0
    rules_count: int = 0
    rewrites_count: int = 0
    scripts_count: int = 0
    cron_count: int = 0
    mitm_count: int = 0
    static_limitations: list[str] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    resolved_scripts: list[str] = field(default_factory=list)  # 脱敏后的脚本展示列表
    scripts_fingerprint: str = ""  # 真实脚本地址列表的 SHA-256 摘要
    has_sensitive_runtime_urls: bool = False  # 含运行时凭据（脚本 URL/脚本参数/复写/参数默认值）
    has_sensitive_source: bool = False
    source_fingerprint: str = ""
    resolved_base_display: str = ""
    sha256: str = ""
    upstream_date: str = ""
    loon_version: str = ""
    commit: str | None = None


@dataclass(slots=True)
class MergedPlugin:
    """所有已启用服务合并后的完整合集模型。"""

    aggregate: AggregateMeta
    min_loon_version: str
    arguments: list[ArgumentDef] = field(default_factory=list)
    rules: list[RuleItem] = field(default_factory=list)
    rewrites: list[RewriteItem] = field(default_factory=list)
    scripts: list[ScriptItem] = field(default_factory=list)
    mitm_hostnames: list[MitmHostname] = field(default_factory=list)
    mitm_other_directives: list[RawSectionItem] = field(default_factory=list)
    hosts: list[RawSectionItem] = field(default_factory=list)
    generals: list[RawSectionItem] = field(default_factory=list)
    ip_rewrites: list[RawSectionItem] = field(default_factory=list)
    services: list[ServiceSummary] = field(default_factory=list)
    disabled_subscriptions: list[SubscriptionItem] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    uncontrollable_services: list[str] = field(default_factory=list)
    deduped_rules_count: int = 0
    deduped_mitm_count: int = 0
    requires_private_output: bool = False
    private_reasons: list[str] = field(default_factory=list)
