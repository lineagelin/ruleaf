"""多插件合并、服务开关控制策略、相对路径解析、语义安全去重及控制能力报告。"""

from __future__ import annotations

import copy
import re
import urllib.parse
from pathlib import Path

from .arguments import resolve_arguments
from .fetcher import (
    compute_sha256,
    detect_sensitive_inline_content,
    extract_sensitive_values_from_legacy_rewrite,
    extract_sensitive_values_from_rewrite_actions,
    is_hardcoded_secret_value,
    is_remote_source,
    is_sensitive_key_name,
    redact_private_url_path,
    sanitize_url,
    script_url_has_sensitive_parts,
    url_has_sensitive_parts,
)
from .lexer import scan_loon_segments
from .models import (
    AggregateMeta,
    ArgumentDef,
    ConflictError,
    Diagnostic,
    MergedPlugin,
    MitmHostname,
    ParsedPlugin,
    RewriteItem,
    RuleItem,
    ScriptItem,
    ServiceSummary,
    SubscriptionItem,
)
from .parser import highest_loon_version, unquote

# 仅对明确大小写不敏感的规则类型进行 matcher 小写规范化；
# 正则（URL-REGEX / DOMAIN-REGEX）、USER-AGENT、PROCESS-NAME 及逻辑组合规则均严格保留原始大小写！
CASE_INSENSITIVE_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "GEOIP",
    "PROTOCOL",
    "DEST-PORT",
    "SRC-IP",
    "IN-PORT",
}


def _has_outer_parens(expr: str) -> bool:
    """判断表达式是否已经由一对匹配的最外层圆括号完整包裹。"""
    s = expr.strip()
    if not (s.startswith("(") and s.endswith(")")):
        return False
    segments, err = scan_loon_segments(s, allow_regex=True)
    if err:
        return False
    depth = 0
    for seg in segments:
        if seg.kind != "code":
            continue
        for idx, ch in enumerate(seg.text):
            abs_pos = seg.start + idx
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and abs_pos < len(s) - 1:
                    return False
    return depth == 0


def wrap_condition_with_switch(condition: str, switch_name: str) -> str:
    """在条件表达式前安全组合服务开关：`${switch} == true && (<cond>)`。"""
    cond = condition.strip()
    if _has_outer_parens(cond):
        return f"${{{switch_name}}} == true && {cond}"
    return f"${{{switch_name}}} == true && ({cond})"


def resolve_script_url(
    script_path: str,
    plugin: ParsedPlugin,
    aggregate: AggregateMeta,
    repo_root: Path,
) -> str:
    """解析脚本相对路径为完整的 HTTPS URL（保留脚本原有运行时参数不破坏脚本功能）。"""
    raw = script_path.strip()
    lower = raw.lower()
    if lower.startswith("https://") or lower.startswith("http://"):
        return raw

    if plugin.source_type == "remote":
        return urllib.parse.urljoin(plugin.resolved_source, raw)

    resolved_root = repo_root.resolve()
    plugin_dir = (resolved_root / plugin.resolved_source).resolve().parent
    target = (plugin_dir / raw).resolve()
    if not target.is_relative_to(resolved_root):
        raise ConflictError(
            f"本地插件 `{plugin.subscription.id}` 引用的相对脚本路径越出仓库目录：{raw!r}"
        )
    rel_posix = target.relative_to(resolved_root).as_posix()
    return f"{aggregate.repo_raw_base.rstrip('/')}/{rel_posix}"


def _format_tag_with_service_prefix(tag_raw: str | None, service_name: str, fallback: str) -> str:
    """为参数 tag 或脚本 tag 添加统一的中文服务名前缀，避免重复前缀。"""
    base = unquote(tag_raw) if tag_raw else fallback
    base = base.strip() or fallback
    if base.startswith(service_name):
        return base
    return f"{service_name} · {base}"


def _format_arg_tag_token(text: str) -> str:
    if "," in text or '"' in text:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def _format_script_tag_token(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _classify_enable_value(raw_val: str | None) -> str:
    """区分脚本原有的 enable 值类型：none / true / false / dynamic。"""
    if raw_val is None:
        return "none"
    norm = unquote(raw_val).strip().lower()
    if norm == "true":
        return "true"
    if norm == "false":
        return "false"
    return "dynamic"


def _service_has_controllable_items(plugin: ParsedPlugin) -> bool:
    """判断服务是否包含至少一条可由服务总开关控制的动态条目。

    规则（对应 P2-7 控制表）：
    - 新版 [Rewrite]：可控
    - 新版/旧版 [Script]：
      - 无 enable 或 enable=true：可控
      - enable=false：保留禁用（不可由总开关意外开启）
      - enable=${orig}：新版 request/response 可通过 if 条件联动，非 HTTP / 旧版不可联动
    """
    for rw in plugin.rewrites:
        if rw.syntax_version == "v2":
            return True

    for sc in plugin.scripts:
        enable_raw: str | None = None
        for k, v in sc.with_options:
            if k.lower() == "enable":
                enable_raw = v
                break
        kind = _classify_enable_value(enable_raw)
        if kind in ("none", "true"):
            return True
        if kind == "dynamic" and sc.syntax_version == "v2" and sc.event_type in ("request", "response"):
            return True
    return False


def _enforce_compatibility_guards(plugin: ParsedPlugin) -> None:
    """检查不支持的模块、来源限制与高影响全局模块白名单。"""
    sid = plugin.subscription.id

    if plugin.source_restriction is not None:
        raise ConflictError(
            f"插件 `{sid}` 声明了 `#!source` 来源校验限制，禁止通过删除或伪造来源校验进行聚合。"
        )

    if plugin.unknown_sections:
        names = ", ".join(f"[{name}] (第 {ln} 行)" for name, ln in plugin.unknown_sections)
        raise ConflictError(
            f"插件 `{sid}` 包含聚合工具不支持的未知配置模块：{names}。为避免静默丢失功能，已终止构建。"
        )

    allowed = set(plugin.subscription.allow_sections)
    sensitive_checks = [
        ("General", plugin.generals, "全局网络/DNS/TUN 行为"),
        ("Host", plugin.hosts, "全局域名解析映射"),
        ("IP Rewrite", plugin.ip_rewrites, "底层 TUN IP 流量重写"),
        ("MitM-Other", plugin.mitm_other_directives, "MitM 全局证书或校验证书参数"),
    ]
    for sec_name, items, desc in sensitive_checks:
        if items and sec_name not in allowed:
            raise ConflictError(
                f"插件 `{sid}` 包含可能影响全局网络的 [{sec_name}] 配置（{desc}，共 {len(items)} 条）。"
                f"如需聚合，请在 config/subscriptions.yaml 中为该订阅显式添加 `allow_sections: [{sec_name}]`。"
            )


def _normalize_matcher_for_rule(rule: RuleItem) -> str:
    """按规则类型执行语义安全的 matcher 规范化（绝不对正则或大小写敏感规则小写化）。"""
    matcher = rule.matcher.strip()
    if rule.rule_type.upper() in CASE_INSENSITIVE_RULE_TYPES:
        return matcher.lower()
    return matcher


def _normalize_rule_key(rule: RuleItem) -> tuple[str, str]:
    """生成语义安全的规则匹配键。"""
    return (rule.rule_type.upper(), _normalize_matcher_for_rule(rule))


def _normalize_rule_full(rule: RuleItem) -> tuple[str, str, str, tuple[str, ...]]:
    return (
        rule.rule_type.upper(),
        _normalize_matcher_for_rule(rule),
        rule.policy.strip().upper(),
        tuple(o.strip().lower() for o in rule.options),
    )


def _wildcard_matches(pattern: str, target: str) -> bool:
    regex = "^" + re.escape(pattern.lower()).replace(r"\*", ".*").replace(r"\?", ".") + "$"
    return re.match(regex, target.lower()) is not None


def _sanitize_homepage(raw: str, *, is_private: bool = False) -> str:
    if not raw:
        return ""
    if is_remote_source(raw):
        if is_private:
            return redact_private_url_path(raw)
        if url_has_sensitive_parts(raw):
            return sanitize_url(raw)
    if detect_sensitive_inline_content(raw):
        return "<redacted>"
    return raw


def _sanitize_metadata_text(raw: str) -> str:
    if not raw:
        return ""
    if detect_sensitive_inline_content(raw):
        return "<redacted>"
    return raw


def merge_plugins(
    parsed_plugins: list[ParsedPlugin],
    disabled_subscriptions: list[SubscriptionItem],
    aggregate: AggregateMeta,
    repo_root: Path,
) -> MergedPlugin:
    """将多个已解析的插件合并为统一的 MergedPlugin 模型。"""
    plugins = [copy.deepcopy(p) for p in parsed_plugins]
    diagnostics: list[Diagnostic] = []

    for plugin in plugins:
        diagnostics.extend(plugin.diagnostics)
        _enforce_compatibility_guards(plugin)

    switch_names: dict[str, str | None] = {}
    reserved_switch_names: set[str] = set()
    for plugin in plugins:
        sid = plugin.subscription.id
        if _service_has_controllable_items(plugin):
            sw = f"{sid}Enabled"
            switch_names[sid] = sw
            reserved_switch_names.add(sw)
        else:
            switch_names[sid] = None

    resolve_arguments(plugins, reserved_switch_names, diagnostics)

    merged = MergedPlugin(
        aggregate=aggregate,
        min_loon_version=highest_loon_version(
            [p.metadata.get("loon_version", "") for p in plugins],
            fallback=aggregate.min_loon_version,
        ),
        disabled_subscriptions=list(disabled_subscriptions),
        diagnostics=diagnostics,
    )

    seen_rules_full: dict[tuple[str, str, str, tuple[str, ...]], RuleItem] = {}
    seen_rules_key: dict[tuple[str, str], list[RuleItem]] = {}
    seen_rules_casefold: dict[tuple[str, str], RuleItem] = {}
    seen_script_tags: dict[str, str] = {}
    seen_cron_sigs: dict[tuple[str, str], str] = {}
    seen_rewrite_sigs: dict[tuple[str, str, str], str] = {}
    seen_mitm_raw: dict[str, MitmHostname] = {}
    included_mitm: list[MitmHostname] = []
    excluded_mitm: list[MitmHostname] = []

    for plugin in plugins:
        sub = plugin.subscription
        sid = sub.id
        sname = sub.name
        sw_name = switch_names[sid]
        static_limits: list[str] = []
        features: list[str] = []
        raw_resolved_scripts: list[str] = []
        display_resolved_scripts: list[str] = []
        uncontrolled_crons: list[str] = []
        svc_mitm_list: list[str] = [mh.raw for mh in plugin.mitm_hostnames]
        has_sensitive_runtime_urls = False

        # --- [Argument] ---
        svc_arg_count = 0
        if sw_name is not None:
            sw_default = "true" if sub.default_enabled else "false"
            sw_arg = ArgumentDef(
                service_id=sid,
                service_name=sname,
                orig_name=sw_name,
                final_name=sw_name,
                control="switch",
                values=[sw_default],
                value_type="boolean",
                tag=_format_arg_tag_token(f"{sname} · 启用服务"),
                desc=None,
                raw_line="",
                line_no=0,
                is_generated_switch=True,
            )
            merged.arguments.append(sw_arg)
            svc_arg_count += 1

        for arg in plugin.arguments:
            arg_val_has_inline = any(detect_sensitive_inline_content(v) for v in arg.values)
            arg_key_has_hardcoded = (
                arg.control != "switch"
                and is_sensitive_key_name(arg.orig_name)
                and any(is_hardcoded_secret_value(v) for v in arg.values)
            )
            if arg_val_has_inline or arg_key_has_hardcoded:
                has_sensitive_runtime_urls = True
                merged.requires_private_output = True
                reason = f"订阅 `{sid}` 的参数 `{arg.orig_name}` 默认值包含硬编码敏感凭据，仅可输出至私有目录"
                if reason not in merged.private_reasons:
                    merged.private_reasons.append(reason)
            display_tag = _format_tag_with_service_prefix(arg.tag, sname, arg.orig_name)
            arg.tag = _format_arg_tag_token(display_tag)
            merged.arguments.append(arg)
            svc_arg_count += 1
            clean_feat = unquote(display_tag)
            if clean_feat.startswith(f"{sname} · "):
                clean_feat = clean_feat[len(f"{sname} · ") :]
            features.append(clean_feat)

        # --- [General] / [Host] / [IP Rewrite] ---
        if plugin.generals:
            merged.generals.extend(plugin.generals)
            static_limits.append(f"[General] 通用配置（{len(plugin.generals)} 条）无法通过运行时开关关闭")
        if plugin.hosts:
            merged.hosts.extend(plugin.hosts)
            static_limits.append(f"[Host] 域名映射（{len(plugin.hosts)} 条）无法通过运行时开关关闭")
        if plugin.ip_rewrites:
            merged.ip_rewrites.extend(plugin.ip_rewrites)
            static_limits.append(f"[IP Rewrite] 规则（{len(plugin.ip_rewrites)} 条）无法通过运行时开关关闭")

        # --- [Rule] ---
        svc_rule_count = 0
        for rule in plugin.rules:
            full_key = _normalize_rule_full(rule)
            match_key = _normalize_rule_key(rule)
            casefold_key = (rule.rule_type.upper(), rule.matcher.strip().lower())

            if full_key in seen_rules_full:
                merged.deduped_rules_count += 1
                merged.diagnostics.append(
                    Diagnostic(
                        level="info",
                        code="rule_deduped",
                        service_id=sid,
                        line_no=rule.line_no,
                        message=f"去重完全相同的规则：{rule.raw_line}",
                    )
                )
                continue

            # 大小写敏感规则若仅大小写不同，绝不去重，仅报告潜在相似规则
            if (
                rule.rule_type.upper() not in CASE_INSENSITIVE_RULE_TYPES
                and casefold_key in seen_rules_casefold
                and seen_rules_casefold[casefold_key].matcher != rule.matcher
            ):
                prev_r = seen_rules_casefold[casefold_key]
                merged.diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="rule_case_variant",
                        service_id=sid,
                        line_no=rule.line_no,
                        message=(
                            f"大小写敏感规则 `{rule.rule_type}, {rule.matcher}` 与订阅 `{prev_r.service_id}` 的 "
                            f"`{prev_r.matcher}` 仅大小写不同，已按安全策略保留两条规则。"
                        ),
                    )
                )

            if match_key in seen_rules_key:
                prev_policies = {r.policy.upper() for r in seen_rules_key[match_key]}
                if rule.policy.upper() not in prev_policies:
                    prev_svcs = "、".join(sorted({r.service_id for r in seen_rules_key[match_key]}))
                    merged.diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="rule_policy_conflict",
                            service_id=sid,
                            line_no=rule.line_no,
                            message=(
                                f"规则匹配条件 `{rule.rule_type}, {rule.matcher}` 与前置订阅（{prev_svcs}）策略不同："
                                f"前置策略={sorted(prev_policies)}，当前策略={rule.policy}（按订阅顺序前者优先）。"
                            ),
                        )
                    )

            seen_rules_full[full_key] = rule
            seen_rules_key.setdefault(match_key, []).append(rule)
            seen_rules_casefold.setdefault(casefold_key, rule)
            merged.rules.append(rule)
            svc_rule_count += 1

        if plugin.rules:
            static_limits.append(f"[Rule] 静态分流规则（{len(plugin.rules)} 条）无法通过运行时开关关闭")

        # --- [Rewrite] ---
        svc_rewrite_count = 0
        controlled_rewrites_count = 0
        legacy_rewrite_count = 0
        for rw in plugin.rewrites:
            sig = (
                rw.phase,
                rw.condition.strip(),
                rw.actions.strip() if rw.syntax_version == "v2" else rw.raw_line,
            )
            if sig in seen_rewrite_sigs:
                merged.diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="rewrite_duplicate",
                        service_id=sid,
                        line_no=rw.line_no,
                        message=f"检测到与订阅 `{seen_rewrite_sigs[sig]}` 重复的 Rewrite 规则（已保留双方以免影响执行链）。",
                    )
                )
            else:
                seen_rewrite_sigs[sig] = sid

            if rw.syntax_version == "v2" and sw_name is not None:
                rw.condition = wrap_condition_with_switch(rw.condition, sw_name)
                rw.controlled_by_switch = True
                controlled_rewrites_count += 1
            elif rw.syntax_version == "legacy":
                legacy_rewrite_count += 1

            rw_check_text = f"{rw.condition} {rw.actions}" if rw.syntax_version == "v2" else rw.raw_line
            rw_action_secrets = (
                extract_sensitive_values_from_rewrite_actions(rw.actions)
                if rw.syntax_version == "v2"
                else extract_sensitive_values_from_legacy_rewrite(rw.raw_line)
            )
            if detect_sensitive_inline_content(rw_check_text) or rw_action_secrets:
                has_sensitive_runtime_urls = True
                merged.requires_private_output = True
                reason = f"订阅 `{sid}` 第 {rw.line_no} 行 Rewrite 包含硬编码凭据，仅可输出至私有目录"
                if reason not in merged.private_reasons:
                    merged.private_reasons.append(reason)

            merged.rewrites.append(rw)
            svc_rewrite_count += 1

        if legacy_rewrite_count:
            static_limits.append(
                f"旧版 [Rewrite] 规则（{legacy_rewrite_count} 条）无法通过服务总开关动态关闭"
            )

        # --- [Script] ---
        svc_script_count = 0
        svc_cron_count = 0
        controlled_scripts_count = 0
        active_dynamic_scripts_count = 0
        preserved_enable_count = 0

        for sc in plugin.scripts:
            sc.resolved_script_path = resolve_script_url(
                sc.script_path, plugin, aggregate, repo_root
            )
            script_url_sensitive = script_url_has_sensitive_parts(sc.resolved_script_path)
            script_arg_sensitive = bool(
                sc.script_arg_kind == "string" and detect_sensitive_inline_content(sc.script_arg_raw)
            )
            script_opts_sensitive = any(
                k.lower() != "script-path" and detect_sensitive_inline_content(v)
                for k, v in sc.with_options
            )
            if script_url_sensitive or script_arg_sensitive or script_opts_sensitive:
                has_sensitive_runtime_urls = True
                merged.requires_private_output = True
                reason = f"订阅 `{sid}` 第 {sc.line_no} 行脚本 URL 或参数包含敏感凭据（运行时需保留原参数，仅可输出至私有目录）"
                if reason not in merged.private_reasons:
                    merged.private_reasons.append(reason)

            is_priv_sub = bool(sub.private or sub.source_env)
            if is_priv_sub:
                safe_script_display = redact_private_url_path(sc.resolved_script_path)
            elif script_url_sensitive:
                safe_script_display = sanitize_url(sc.resolved_script_path)
            else:
                safe_script_display = sc.resolved_script_path
            if sc.resolved_script_path not in raw_resolved_scripts:
                raw_resolved_scripts.append(sc.resolved_script_path)
                display_resolved_scripts.append(safe_script_display)

            if sc.event_type == "cron":
                svc_cron_count += 1
                cron_sig = (sc.cron_expr.strip(), sc.resolved_script_path)
                if cron_sig in seen_cron_sigs:
                    merged.diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="duplicate_cron",
                            service_id=sid,
                            line_no=sc.line_no,
                            message=(
                                f"检测到与订阅 `{seen_cron_sigs[cron_sig]}` 相同的定时任务："
                                f"cron {sc.cron_expr} -> {safe_script_display}"
                            ),
                        )
                    )
                else:
                    seen_cron_sigs[cron_sig] = sid

            existing_tag_idx: int | None = None
            existing_enable_idx: int | None = None
            for idx, (k, _) in enumerate(sc.with_options):
                kl = k.lower()
                if kl == "tag":
                    existing_tag_idx = idx
                elif kl == "enable":
                    existing_enable_idx = idx

            display_script_label = f"第 {sc.line_no} 行 {sc.event_type}"
            if existing_tag_idx is not None:
                k, raw_tag = sc.with_options[existing_tag_idx]
                prefixed_tag = _format_tag_with_service_prefix(raw_tag, sname, sname)
                display_script_label = prefixed_tag
                if prefixed_tag in seen_script_tags:
                    merged.diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="duplicate_script_tag",
                            service_id=sid,
                            line_no=sc.line_no,
                            message=f"脚本 tag `{prefixed_tag}` 与订阅 `{seen_script_tags[prefixed_tag]}` 重名。",
                        )
                    )
                else:
                    seen_script_tags[prefixed_tag] = sid

                if sc.syntax_version == "v2":
                    sc.with_options[existing_tag_idx] = (k, _format_script_tag_token(prefixed_tag))
                else:
                    sc.with_options[existing_tag_idx] = (k, _format_arg_tag_token(prefixed_tag))

            # 按 P2-7 控制表统一处理 enable 策略
            enable_val = sc.with_options[existing_enable_idx][1] if existing_enable_idx is not None else None
            enable_kind = _classify_enable_value(enable_val)

            if enable_kind == "false":
                # 明确禁用的上游脚本：保留 enable=false，绝不因服务总开关开启而意外激活
                sc.intentionally_disabled = True
                sc.controlled_by_switch = False
                merged.diagnostics.append(
                    Diagnostic(
                        level="info",
                        code="script_disabled_preserved",
                        service_id=sid,
                        line_no=sc.line_no,
                        message=f"第 {sc.line_no} 行脚本在上游显式设置 `enable=false`，已保留禁用状态。",
                    )
                )
            else:
                active_dynamic_scripts_count += 1
                if sw_name is not None:
                    if sc.syntax_version == "v2":
                        if enable_kind == "none":
                            sc.with_options.insert(0, ("enable", f"${{{sw_name}}}"))
                            sc.controlled_by_switch = True
                            controlled_scripts_count += 1
                        elif enable_kind == "true":
                            assert existing_enable_idx is not None
                            ek = sc.with_options[existing_enable_idx][0]
                            sc.with_options[existing_enable_idx] = (ek, f"${{{sw_name}}}")
                            sc.controlled_by_switch = True
                            controlled_scripts_count += 1
                        else:
                            # dynamic enable=${orig}
                            if sc.event_type in ("request", "response") and sc.condition:
                                sc.condition = wrap_condition_with_switch(sc.condition, sw_name)
                                sc.controlled_by_switch = True
                                sc.preserved_original_enable = True
                                controlled_scripts_count += 1
                            else:
                                sc.preserved_original_enable = True
                                preserved_enable_count += 1
                                if sc.event_type == "cron":
                                    uncontrolled_crons.append(
                                        f"{display_script_label}（原 enable={enable_val}）"
                                    )
                                merged.diagnostics.append(
                                    Diagnostic(
                                        level="warning",
                                        code="script_enable_preserved",
                                        service_id=sid,
                                        line_no=sc.line_no,
                                        message=(
                                            f"第 {sc.line_no} 行 {sc.event_type} 脚本已自带动态 enable 参数（{enable_val}），"
                                            f"因 Loon 不支持在 `with enable=` 中组合多个开关，已保留原开关。"
                                        ),
                                    )
                                )
                    else:
                        # 旧版脚本：经 Loon 解析器实测，enable={sw_name} 合法
                        if enable_kind == "none":
                            sc.with_options.append(("enable", f"{{{sw_name}}}"))
                            sc.controlled_by_switch = True
                            controlled_scripts_count += 1
                        elif enable_kind == "true":
                            assert existing_enable_idx is not None
                            ek = sc.with_options[existing_enable_idx][0]
                            sc.with_options[existing_enable_idx] = (ek, f"{{{sw_name}}}")
                            sc.controlled_by_switch = True
                            controlled_scripts_count += 1
                        else:
                            sc.preserved_original_enable = True
                            preserved_enable_count += 1
                            if sc.event_type == "cron":
                                uncontrolled_crons.append(
                                    f"{display_script_label}（原 enable={enable_val}）"
                                )
                            merged.diagnostics.append(
                                Diagnostic(
                                    level="warning",
                                    code="legacy_script_enable_preserved",
                                    service_id=sid,
                                    line_no=sc.line_no,
                                    message=(
                                        f"第 {sc.line_no} 行旧版脚本已自带动态 enable 参数（{enable_val}），已保留原开关。"
                                    ),
                                )
                            )

            merged.scripts.append(sc)
            svc_script_count += 1

        if preserved_enable_count:
            static_limits.append(
                f"{preserved_enable_count} 条自带独立动态 enable 的非 HTTP/旧版脚本保留原开关控制，不随服务总开关联动"
            )

        # --- [MitM] ---
        for mh in plugin.mitm_hostnames:
            norm_raw = mh.raw.lower()
            if norm_raw in seen_mitm_raw:
                merged.deduped_mitm_count += 1
                continue
            seen_mitm_raw[norm_raw] = mh
            merged.mitm_hostnames.append(mh)
            if mh.is_exclude:
                excluded_mitm.append(mh)
            else:
                included_mitm.append(mh)

        if plugin.mitm_other_directives:
            merged.mitm_other_directives.extend(plugin.mitm_other_directives)
            static_limits.append("[MitM] 额外全局指令无法通过运行时开关关闭")

        if plugin.mitm_hostnames:
            static_limits.append(
                f"[MitM] 解密域名（{len(plugin.mitm_hostnames)} 个：{', '.join(svc_mitm_list)}）为静态配置，运行时关闭服务开关不会移出解密列表"
            )

        # 计算服务运行时控制能力等级：full / partial / none
        total_dynamic = svc_rewrite_count + active_dynamic_scripts_count
        controlled_dynamic = controlled_rewrites_count + controlled_scripts_count
        if sw_name is None or total_dynamic == 0 or controlled_dynamic == 0:
            control_level = "none"
        elif controlled_dynamic == total_dynamic:
            control_level = "full"
        else:
            control_level = "partial"

        if sw_name is None:
            merged.uncontrollable_services.append(f"{sname} ({sid})")
            merged.diagnostics.append(
                Diagnostic(
                    level="warning",
                    code="service_static_only",
                    service_id=sid,
                    message=(
                        f"服务 `{sname}` ({sid}) 不含可由服务总开关控制的动态条目，未生成无效总开关；"
                        f"如需关闭请在 subscriptions.yaml 中设置 `enabled: false`。"
                    ),
                )
            )

        if sub.private or sub.source_env:
            # private: true 或 source_env 订阅统一进入私有构建流程，绝不写入公开插件路径
            merged.requires_private_output = True
            reason = f"订阅 `{sid}` 标记为私人订阅（private/source_env），统一采用私有构建流程"
            if reason not in merged.private_reasons:
                merged.private_reasons.append(reason)

        is_priv_svc = bool(sub.private or sub.source_env)
        author = _sanitize_metadata_text(sub.author or plugin.metadata.get("author", ""))
        homepage = _sanitize_homepage(
            sub.homepage or plugin.metadata.get("homepage", ""), is_private=is_priv_svc
        )
        description = _sanitize_metadata_text(sub.description or plugin.metadata.get("desc", ""))
        # 元数据中含敏感凭据时同样触发私有构建保护并脱敏展示
        if any(
            detect_sensitive_inline_content(plugin.metadata.get(k, ""))
            for k in ("author", "desc", "homepage", "name")
        ):
            has_sensitive_runtime_urls = True
            merged.requires_private_output = True
            reason = f"订阅 `{sid}` 头部元数据包含敏感凭据，仅可输出至私有目录"
            if reason not in merged.private_reasons:
                merged.private_reasons.append(reason)
        if not features:
            if svc_script_count:
                features.append(f"{svc_script_count} 条脚本")
            if svc_rewrite_count:
                features.append(f"{svc_rewrite_count} 条复写")
            if svc_rule_count:
                features.append(f"{svc_rule_count} 条分流规则")

        merged.services.append(
            ServiceSummary(
                id=sid,
                name=sname,
                category=sub.category,
                author=author,
                homepage=homepage,
                description=description,
                source=plugin.display_source,
                source_type=plugin.source_type,
                default_enabled=sub.default_enabled,
                has_switch=sw_name is not None,
                switch_name=sw_name,
                private=sub.private or bool(sub.source_env),
                control_level=control_level,
                controlled_scripts_count=controlled_scripts_count,
                controlled_rewrites_count=controlled_rewrites_count,
                uncontrolled_crons=uncontrolled_crons,
                static_mitm_hostnames=svc_mitm_list,
                arguments_count=svc_arg_count,
                rules_count=svc_rule_count,
                rewrites_count=svc_rewrite_count,
                scripts_count=svc_script_count,
                cron_count=svc_cron_count,
                mitm_count=len(plugin.mitm_hostnames),
                static_limitations=static_limits,
                features=features,
                resolved_scripts=display_resolved_scripts,
                scripts_fingerprint=compute_sha256("\n".join(raw_resolved_scripts)),
                has_sensitive_runtime_urls=has_sensitive_runtime_urls,
                has_sensitive_source=plugin.has_sensitive_source,
                source_fingerprint=plugin.source_fingerprint,
                resolved_base_display=plugin.resolved_base_display,
                sha256=plugin.sha256,
                upstream_date=plugin.metadata.get("date", ""),
                loon_version=plugin.metadata.get("loon_version", ""),
                commit=sub.commit,
            )
        )

    for inc in included_mitm:
        for exc in excluded_mitm:
            if (
                inc.domain.lower() == exc.domain.lower()
                or _wildcard_matches(inc.domain, exc.domain)
                or _wildcard_matches(exc.domain, inc.domain)
            ):
                merged.diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="mitm_include_exclude_conflict",
                        service_id=exc.service_id,
                        line_no=exc.line_no,
                        message=(
                            f"MitM 域名包含与排除存在交集：`{inc.raw}`（来自 {inc.service_id}）"
                            f" 与 `{exc.raw}`（来自 {exc.service_id}），请确认实际解密范围是否符合预期。"
                        ),
                    )
                )

    return merged
