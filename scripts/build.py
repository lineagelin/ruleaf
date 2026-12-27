#!/usr/bin/env python3
"""Ruleaf Loon 插件自动聚合构建命令行工具。

用法示例：
  python scripts/build.py                   # 锁定模式构建合集（默认不修改锁定文件）
  python scripts/build.py --check           # 完整校验磁盘上的插件、锁文件与网站数据一致性，不修改任何文件或缓存
  python scripts/build.py --update          # 拉取最新允许更新的来源，经验证后事务提交合集、锁文件与网站数据
  python scripts/build.py --list            # 列出订阅清单、启用状态与隐私标记
  python scripts/build.py --offline         # 离线模式：仅使用本地文件与经 SHA-256 校验的内容寻址缓存
  python scripts/build.py --check --offline # 完全离线的一致性校验（不发起任何网络请求）
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from aggregator.config import (  # noqa: E402
    build_lockfile_data,
    check_publish_eligibility,
    compare_lockfile,
    load_lockfile,
    load_subscriptions_config,
    serialize_lockfile,
)
from aggregator.fetcher import (  # noqa: E402
    commit_plugin_cache,
    extract_sensitive_values_from_legacy_rewrite,
    extract_sensitive_values_from_rewrite_actions,
    extract_sensitive_values_from_text,
    fetch_plugin,
    is_hardcoded_secret_value,
    is_remote_source,
    is_sensitive_key_name,
    prepare_cache_artifact_entries,
    redact_private_url_path,
    sanitize_url,
    url_has_sensitive_parts,
)
from aggregator.parser import parse_plugin, unquote  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import (  # noqa: E402
    AggregatorError,
    ConfigError,
    FetchedPlugin,
    LockMismatchError,
    MergedPlugin,
    ParsedPlugin,
    PublishBlockedError,
    SubscriptionItem,
)
from aggregator.renderer import (  # noqa: E402
    BuildLock,
    atomic_write_text,
    commit_artifacts_transaction,
    render_plugin,
    render_site_data_js,
    verify_artifacts_on_disk,
)
from aggregator.validator import (  # noqa: E402
    validate_merged,
    validate_no_secret_leakage,
    validate_rendered_text,
)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Ruleaf Loon 插件自动聚合构建工具",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=REPO_ROOT / "config" / "subscriptions.yaml",
        help="订阅清单 YAML 路径（默认：config/subscriptions.yaml）",
    )
    parser.add_argument(
        "--lockfile",
        type=Path,
        default=REPO_ROOT / "config" / "subscriptions.lock.json",
        help="来源锁定文件路径（默认：config/subscriptions.lock.json）",
    )
    parser.add_argument(
        "--site-data",
        type=Path,
        default=REPO_ROOT / "docs" / "aggregate-data.js",
        help="网站合集数据文件路径（默认：docs/aggregate-data.js，传入空字符串可禁用）",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=REPO_ROOT / ".cache" / "subscriptions",
        help="远程插件内容寻址缓存目录（供 --offline 使用）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="完整校验解析、兼容性、锁定摘要及磁盘产物一致性，不修改任何文件或缓存",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="主动获取允许更新的来源并在验证通过后更新合集、锁定文件与网站数据（latest 模式）",
    )
    parser.add_argument(
        "--mode",
        choices=("locked", "latest"),
        default=None,
        help="来源校验模式：locked（严格核对锁定摘要）或 latest（允许更新锁定文件）",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出订阅清单及启用状态",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="离线模式：仅使用本地插件与经 SHA-256 校验的本地缓存，不发起网络请求",
    )
    parser.add_argument(
        "--strict-publish",
        action="store_true",
        help="发现私人订阅或敏感内容时返回退出码 4",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="将本次构建统计、控制能力与诊断以脱敏 JSON 写入指定路径",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help=argparse.SUPPRESS,
    )
    return parser


def _collect_secret_tokens(subs: list[SubscriptionItem], parsed_plugins: list[ParsedPlugin] | None = None) -> list[str]:
    """收集订阅来源与已解析插件中的敏感字符串，用于脱敏输出与公开产物防泄露终检。"""
    secrets: list[str] = []
    for sub in subs:
        if not sub.enabled:
            continue
        raw = ""
        if sub.source_env:
            raw = os.environ.get(sub.source_env, "").strip()
            if raw:
                secrets.append(raw)
        elif sub.source and (sub.private or url_has_sensitive_parts(sub.source)):
            raw = sub.source.strip()
        if raw and is_remote_source(raw):
            parsed = urllib.parse.urlsplit(raw)
            if parsed.password and len(parsed.password) >= 4:
                secrets.append(parsed.password)
            if parsed.query:
                secrets.append(parsed.query)
                for _, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
                    if v and len(v) >= 4:
                        secrets.append(v)
            # 对私人订阅，将非通用路径片段（长度>=6）也纳入防泄露监控
            if sub.private or sub.source_env:
                for seg in parsed.path.split("/"):
                    seg_clean = seg.strip()
                    if len(seg_clean) >= 6 and seg_clean.lower() not in (
                        "plugins",
                        "plugin",
                        "scripts",
                        "script",
                        "private",
                    ):
                        secrets.append(seg_clean)

    for plugin in parsed_plugins or []:
        for sc in plugin.scripts:
            secrets.extend(extract_sensitive_values_from_text(sc.resolved_script_path))
            if sc.script_arg_kind == "string":
                secrets.extend(extract_sensitive_values_from_text(sc.script_arg_raw))
            for _, v in sc.with_options:
                secrets.extend(extract_sensitive_values_from_text(v))
        for rw in plugin.rewrites:
            secrets.extend(extract_sensitive_values_from_text(f"{rw.condition} {rw.actions} {rw.raw_line}"))
            if rw.syntax_version == "v2":
                secrets.extend(extract_sensitive_values_from_rewrite_actions(rw.actions))
            else:
                secrets.extend(extract_sensitive_values_from_legacy_rewrite(rw.raw_line))
        for arg in plugin.arguments:
            for v in arg.values:
                secrets.extend(extract_sensitive_values_from_text(v))
                if (
                    arg.control != "switch"
                    and is_sensitive_key_name(arg.orig_name)
                    and is_hardcoded_secret_value(v)
                ):
                    secrets.append(unquote(v).strip())
        for v in plugin.metadata.values():
            secrets.extend(extract_sensitive_values_from_text(v))

    # 去重保持顺序
    deduped: list[str] = []
    for item in secrets:
        if item and len(item) >= 4 and item not in deduped:
            deduped.append(item)
    return deduped


def _print_list(config_path: Path, repo_root: Path) -> int:
    cfg = load_subscriptions_config(config_path, repo_root)
    agg = cfg.aggregate
    print(f"合集：{agg.name} ({agg.id}) -> {agg.output}")
    print(f"订阅总数：{len(cfg.subscriptions)}")
    print("-" * 72)
    for sub in cfg.subscriptions:
        status = "启用" if sub.enabled else "禁用"
        default_sw = "默认开" if sub.default_enabled else "默认关"
        priv_tag = " | 私人" if (sub.private or sub.source_env) else ""
        if sub.source_env:
            src_type = "环境变量"
            display_src = f"env:{sub.source_env}"
        elif is_remote_source(sub.source):
            src_type = "远程"
            display_src = (
                redact_private_url_path(sub.source) if sub.private else sanitize_url(sub.source)
            )
        else:
            src_type = "本地"
            display_src = sub.source
        print(
            f"[{status}] {sub.name} ({sub.id}) | {src_type} | 分类：{sub.category} | "
            f"运行开关：{default_sw}{priv_tag}"
        )
        print(f"       来源：{display_src}")
    return 0


def _build_report_dict(
    *,
    cfg_agg_id: str,
    target_output_label: str,
    merged: MergedPlugin,
    effective_mode: str,
    check_only: bool,
    publishable: bool,
    publish_blockers: list[str],
    plugin_changed: bool,
    lock_changed: bool,
    site_changed: bool,
    lock_diffs: list[str],
    disk_mismatches: list[dict[str, Any]],
    private_output_used: bool,
) -> dict[str, Any]:
    warnings = [d for d in merged.diagnostics if d.level == "warning"]
    cron_total = sum(s.cron_count for s in merged.services)
    return {
        "aggregate_id": cfg_agg_id,
        "output": target_output_label,
        "private_output_used": private_output_used,
        "min_loon_version": merged.min_loon_version,
        "mode": effective_mode,
        "check_only": check_only,
        "publishable": publishable,
        "publish_blockers": publish_blockers,
        "plugin_changed": plugin_changed,
        "lock_changed": lock_changed,
        "site_changed": site_changed,
        "lock_diffs": lock_diffs,
        "disk_mismatches": disk_mismatches,
        "stats": {
            "enabled_services": len(merged.services),
            "disabled_services": len(merged.disabled_subscriptions),
            "arguments": len(merged.arguments),
            "rules": len(merged.rules),
            "deduped_rules": merged.deduped_rules_count,
            "rewrites": len(merged.rewrites),
            "scripts": len(merged.scripts),
            "cron": cron_total,
            "mitm_hostnames": len(merged.mitm_hostnames),
            "deduped_mitm": merged.deduped_mitm_count,
            "warnings": len(warnings),
        },
        "services_control": [
            {
                "id": s.id,
                "name": s.name,
                "has_switch": s.has_switch,
                "switch_name": s.switch_name,
                "control_level": s.control_level,
                "controlled_scripts": s.controlled_scripts_count,
                "controlled_rewrites": s.controlled_rewrites_count,
                "uncontrolled_crons": list(s.uncontrolled_crons),
                "static_limitations": list(s.static_limitations),
                "static_rules": s.rules_count,
                "static_mitm_hostnames": list(s.static_mitm_hostnames),
                "private": s.private,
            }
            for s in merged.services
        ],
        "uncontrollable_services": list(merged.uncontrollable_services),
        "warnings": [
            {
                "service_id": w.service_id,
                "code": w.code,
                "line_no": w.line_no,
                "message": w.message,
            }
            for w in warnings
        ],
    }


def run_build(
    *,
    config_path: Path,
    lock_path: Path,
    site_data_path: Path | None,
    cache_dir: Path,
    repo_root: Path,
    check_only: bool = False,
    update: bool = False,
    mode: str | None = None,
    offline: bool = False,
    strict_publish: bool = False,
    report_json_path: Path | None = None,
    session: Any | None = None,
    resolve_dns: bool = True,
    replace_fn: Callable[[Path, Path], None] | None = None,
    cache_commit_fn: Callable[[Path, FetchedPlugin], None] | None = None,
) -> dict[str, Any]:
    """执行完整的加载 -> 获取 -> 解析 -> 合并 -> 校验 -> 事务提交/一致性验证流程。"""
    if update and offline:
        raise ConfigError("不能同时指定 `--update` 和 `--offline`")
    if check_only and update:
        raise ConfigError("不能同时指定 `--check` 和 `--update`（--check 不得修改任何文件）")

    effective_mode = mode or ("latest" if update else "locked")

    cfg = load_subscriptions_config(config_path, repo_root)
    public_output_path = (repo_root / cfg.aggregate.output).resolve()
    private_output_path = (repo_root / cfg.aggregate.private_output).resolve()

    existing_lock = load_lockfile(lock_path)
    lock_subs = (existing_lock or {}).get("subscriptions") or {}

    enabled_subs = [s for s in cfg.subscriptions if s.enabled]
    disabled_subs = [s for s in cfg.subscriptions if not s.enabled]

    if not enabled_subs:
        raise ConfigError("订阅清单中没有任何已启用（enabled: true）的插件")

    secret_tokens = _collect_secret_tokens(enabled_subs)

    fetched_list: list[FetchedPlugin] = []
    parsed_plugins: list[ParsedPlugin] = []
    proxy_used_any = False

    for sub in enabled_subs:
        lock_entry = lock_subs.get(sub.id) or {}
        if sub.source_env:
            src_hint = f"env:{sub.source_env}"
        elif is_remote_source(sub.source):
            src_hint = (
                redact_private_url_path(sub.source) if sub.private else sanitize_url(sub.source)
            )
        else:
            src_hint = sub.source
        print(f"[读取] {sub.name} ({sub.id}) <- {src_hint}")
        fetched = fetch_plugin(
            sub,
            repo_root=repo_root,
            aggregate_output_path=public_output_path,
            private_output_path=private_output_path,
            session=session,
            cache_dir=cache_dir,
            offline=offline,
            expected_lock_sha256=lock_entry.get("sha256"),
            expected_lock_base=lock_entry.get("resolved_base"),
            expected_lock_source_type=lock_entry.get("source_type"),
            expected_lock_sensitive=bool(lock_entry.get("has_sensitive_source")),
            resolve_dns=resolve_dns,
        )
        if fetched.proxy_used:
            proxy_used_any = True
        parsed = parse_plugin(fetched)
        fetched_list.append(fetched)
        parsed_plugins.append(parsed)
        print(
            f"[解析] {sub.name}：{len(parsed.arguments)} 个参数，"
            f"{len(parsed.rules)} 条规则，{len(parsed.rewrites)} 条复写，"
            f"{len(parsed.scripts)} 条脚本，{len(parsed.mitm_hostnames)} 个 MitM 域名"
        )

    print("[合并] 合并各模块、生成服务开关并执行语义安全去重")
    merged: MergedPlugin = merge_plugins(
        parsed_plugins,
        disabled_subs,
        cfg.aggregate,
        repo_root,
    )

    # 补充收集已解析脚本/复写/元数据中的内联敏感值，纳入全局防泄露校验与脱敏
    secret_tokens = _collect_secret_tokens(enabled_subs, parsed_plugins)

    if proxy_used_any:
        print("[提示] 当前处于系统/环境变量代理模式，远程主机名与字面量 IP 校验已启用；远端域名 DNS 由代理侧解析。")

    print("[校验] 检查 Loon 动作/选项语法、参数引用完整性与输出规范")
    validate_merged(merged)

    rendered_plugin = render_plugin(merged)
    validate_rendered_text(rendered_plugin)

    if render_plugin(merged) != rendered_plugin:
        raise AggregatorError("内部错误：连续渲染输出不一致，违反确定性要求")

    publishable, publish_blockers = check_publish_eligibility(cfg, merged)
    if strict_publish and not publishable:
        raise PublishBlockedError(
            "检测到私人订阅或敏感内容：" + "；".join(publish_blockers)
        )

    new_lock_data = build_lockfile_data(merged)
    new_lock_text = serialize_lockfile(new_lock_data)
    lock_diffs = compare_lockfile(existing_lock, new_lock_data) if existing_lock is not None else []

    site_js_content = render_site_data_js(
        merged,
        publishable=publishable,
    )

    # 决定输出路径：若包含运行时必须保留的脚本凭据 URL，强制输出至被 Git 忽略的私有目录，绝不写入公开插件路径
    use_private_output = merged.requires_private_output
    target_plugin_path = private_output_path if use_private_output else public_output_path
    target_plugin_label = cfg.aggregate.private_output if use_private_output else cfg.aggregate.output

    # 防敏感信息泄露校验（公开产物绝不可包含任何已知敏感 Token 或环境变量值）
    public_check_map: dict[str, str] = {
        "subscriptions.lock.json": new_lock_text,
        "aggregate-data.js": site_js_content,
    }
    if not use_private_output:
        public_check_map[target_plugin_label] = rendered_plugin
    validate_no_secret_leakage(public_check_map, secret_tokens)

    # 构造本次应存在/应提交的产物清单
    artifact_plan: list[tuple[str, Path, str]] = [
        (target_plugin_label, target_plugin_path, rendered_plugin),
    ]
    if effective_mode == "latest" or existing_lock is None or check_only:
        lock_label = (
            lock_path.relative_to(repo_root).as_posix()
            if lock_path.is_relative_to(repo_root)
            else str(lock_path)
        )
        artifact_plan.append((lock_label, lock_path, new_lock_text))
    if site_data_path is not None and str(site_data_path).strip():
        site_label = (
            site_data_path.relative_to(repo_root).as_posix()
            if site_data_path.is_relative_to(repo_root)
            else str(site_data_path)
        )
        artifact_plan.append((site_label, site_data_path, site_js_content))

    # --- 锁定检查与 --check 磁盘一致性检查 ---
    # 私有产物禁止输出原始内容 diff，防止脚本 URL/参数中的运行凭据泄露至日志或报告
    suppress_labels = {target_plugin_label} if use_private_output else set()

    if check_only:
        if existing_lock is None:
            mismatches = verify_artifacts_on_disk(
                artifact_plan, secrets=secret_tokens, suppress_diff_labels=suppress_labels
            )
            report = _build_report_dict(
                cfg_agg_id=cfg.aggregate.id,
                target_output_label=target_plugin_label,
                merged=merged,
                effective_mode=effective_mode,
                check_only=True,
                publishable=publishable,
                publish_blockers=publish_blockers,
                plugin_changed=False,
                lock_changed=False,
                site_changed=False,
                lock_diffs=["缺少锁定文件 config/subscriptions.lock.json"],
                disk_mismatches=mismatches,
                private_output_used=use_private_output,
            )
            if report_json_path is not None:
                report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
                validate_no_secret_leakage({"report.json": report_text}, secret_tokens)
                atomic_write_text(report_json_path, report_text)
            raise LockMismatchError("一致性检查失败：锁定文件不存在，请先运行 `python scripts/build.py --update`。")

        mismatches = verify_artifacts_on_disk(
            artifact_plan, secrets=secret_tokens, suppress_diff_labels=suppress_labels
        )
        report = _build_report_dict(
            cfg_agg_id=cfg.aggregate.id,
            target_output_label=target_plugin_label,
            merged=merged,
            effective_mode=effective_mode,
            check_only=True,
            publishable=publishable,
            publish_blockers=publish_blockers,
            plugin_changed=False,
            lock_changed=False,
            site_changed=False,
            lock_diffs=lock_diffs,
            disk_mismatches=mismatches,
            private_output_used=use_private_output,
        )
        if report_json_path is not None:
            report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            validate_no_secret_leakage({"report.json": report_text}, secret_tokens)
            atomic_write_text(report_json_path, report_text)

        if lock_diffs or mismatches:
            lines: list[str] = ["一致性检查未通过（--check 未修改任何文件或缓存）："]
            if lock_diffs:
                lines.append("锁定摘要与配置差异：")
                lines.extend(f"  - {d}" for d in lock_diffs)
            if mismatches:
                lines.append("磁盘产物与预期不一致：")
                for m in mismatches:
                    lines.append(f"  - [{m['label']}] {m['reason']}")
                    if m["diff"]:
                        lines.append(m["diff"])
            lines.append("请核查变更后运行 `python scripts/build.py --update` 重新生成一致产物。")
            raise LockMismatchError("\n".join(lines))

        print("[检查] 语法、锁定摘要及磁盘全部正式产物一致性检查全部通过（--check 未修改任何文件或缓存）")
        _print_summary(merged, publishable, publish_blockers, use_private_output, target_plugin_label)
        return report

    # 非 --check 的锁定模式：发现锁文件差异立即中止，绝不覆盖旧缓存或旧产物
    if effective_mode == "locked" and existing_lock is not None and lock_diffs:
        diff_msg = "\n".join(f"  - {d}" for d in lock_diffs)
        raise LockMismatchError(
            "锁定模式检测到上游或订阅配置与锁定文件不一致：\n"
            f"{diff_msg}\n"
            "已保留原有产物与离线缓存。请核查变更后运行 `python scripts/build.py --update` 更新。"
        )

    # 纳入构建锁的统一事务提交：
    # - 默认路径将内容寻址缓存（.plugin 与 .meta.json）放在事务计划最前面，与正式产物共处同一事务：
    #   1) 缓存先于正式产物写入，缓存写入失败则绝不触碰任何正式产物；
    #   2) 若后续任一正式产物替换失败，事务逆序回滚正式产物及已更新的 .meta.json / 缓存文件，
    #      确保旧版本仍可完整通过 `--check --offline`；
    #   3) 若已有缓存文件损坏，事务对比内容不一致会自动原子修复。
    build_lock_path = cache_dir.parent / "build.lock"
    with BuildLock(build_lock_path):
        if cache_commit_fn is not None:
            try:
                for fetched in fetched_list:
                    cache_commit_fn(cache_dir, fetched)
            except Exception as cache_exc:
                raise AggregatorError(
                    f"提交内容寻址缓存失败，已中止更新并保留原有正式产物与旧缓存：{cache_exc}"
                ) from cache_exc
            changed_map = commit_artifacts_transaction(artifact_plan, replace_fn=replace_fn)
        else:
            cache_plan: list[tuple[str, Path, str]] = []
            for fetched in fetched_list:
                cache_plan.extend(prepare_cache_artifact_entries(cache_dir, fetched))
            changed_map = commit_artifacts_transaction(
                cache_plan + artifact_plan, replace_fn=replace_fn
            )

    plugin_written = changed_map.get(target_plugin_label, False)
    lock_label_key = (
        lock_path.relative_to(repo_root).as_posix()
        if lock_path.is_relative_to(repo_root)
        else str(lock_path)
    )
    lock_written = changed_map.get(lock_label_key, False)
    site_written = False
    if site_data_path is not None and str(site_data_path).strip():
        site_label_key = (
            site_data_path.relative_to(repo_root).as_posix()
            if site_data_path.is_relative_to(repo_root)
            else str(site_data_path)
        )
        site_written = changed_map.get(site_label_key, False)

    status_label = "已生成" if plugin_written else "内容无变化"
    if use_private_output:
        print(f"[私有产物] 检测到运行时凭据 URL，已输出至私有目录：{target_plugin_label}")
    print(f"[完成] {status_label} {target_plugin_label}")
    if lock_written:
        print(f"[锁定] 已更新 {lock_label_key}")
    if site_written and site_data_path is not None:
        print(f"[网站] 已同步 {site_label_key}")

    _print_summary(merged, publishable, publish_blockers, use_private_output, target_plugin_label)

    report = _build_report_dict(
        cfg_agg_id=cfg.aggregate.id,
        target_output_label=target_plugin_label,
        merged=merged,
        effective_mode=effective_mode,
        check_only=False,
        publishable=publishable,
        publish_blockers=publish_blockers,
        plugin_changed=plugin_written,
        lock_changed=lock_written,
        site_changed=site_written,
        lock_diffs=lock_diffs,
        disk_mismatches=[],
        private_output_used=use_private_output,
    )

    if report_json_path is not None:
        report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        validate_no_secret_leakage({"report.json": report_text}, secret_tokens)
        atomic_write_text(report_json_path, report_text)

    return report


def _print_summary(
    merged: MergedPlugin,
    publishable: bool,
    publish_blockers: list[str],
    use_private_output: bool,
    output_label: str,
) -> None:
    warnings = [d for d in merged.diagnostics if d.level == "warning"]
    cron_total = sum(s.cron_count for s in merged.services)
    print("")
    print("=== 构建统计 ===")
    print(f"输出路径：{output_label}{'（仅限本地私有）' if use_private_output else ''}")
    print(f"已启用服务：{len(merged.services)}")
    print(f"已禁用服务：{len(merged.disabled_subscriptions)}")
    print(f"参数数量：{len(merged.arguments)}")
    print(f"Rule 数量：{len(merged.rules)}（去重 {merged.deduped_rules_count}）")
    print(f"Rewrite 数量：{len(merged.rewrites)}")
    print(f"Script 数量：{len(merged.scripts)}（其中 Cron 定时任务 {cron_total}）")
    print(f"MitM 域名数量：{len(merged.mitm_hostnames)}（去重 {merged.deduped_mitm_count}）")
    print(
        "无运行时总开关的服务："
        + ("、".join(merged.uncontrollable_services) if merged.uncontrollable_services else "无")
    )
    print(f"警告/冲突数量：{len(warnings)}")
    if not publishable:
        print("已跳过公开发布（" + "、".join(publish_blockers) + "）")

    print("")
    print("=== 服务控制能力 ===")
    for svc in merged.services:
        sw_desc = f"开关 {svc.switch_name}" if svc.has_switch else "无总开关"
        mitm_desc = f"，静态 MitM：{', '.join(svc.static_mitm_hostnames)}" if svc.static_mitm_hostnames else ""
        rule_desc = f"，静态 Rule：{svc.rules_count} 条" if svc.rules_count else ""
        cron_desc = f"，不可联动定时任务：{len(svc.uncontrolled_crons)} 条" if svc.uncontrolled_crons else ""
        print(
            f"- {svc.name} ({svc.id})：控制级别={svc.control_level} | {sw_desc} | "
            f"可控 Script={svc.controlled_scripts_count}/{svc.scripts_count}，"
            f"可控 Rewrite={svc.controlled_rewrites_count}/{svc.rewrites_count}"
            f"{cron_desc}{rule_desc}{mitm_desc}"
        )

    if warnings:
        print("")
        print("=== 警告与兼容性提示 ===")
        for w in warnings:
            loc = f" (第 {w.line_no} 行)" if w.line_no else ""
            print(f"- [{w.service_id}]{loc} [{w.code}] {w.message}")


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    repo_root = args.repo_root.resolve()

    try:
        if args.list:
            return _print_list(args.config, repo_root)

        site_data = args.site_data if str(args.site_data).strip() else None
        run_build(
            config_path=args.config,
            lock_path=args.lockfile,
            site_data_path=site_data,
            cache_dir=args.cache_dir,
            repo_root=repo_root,
            check_only=args.check,
            update=args.update,
            mode=args.mode,
            offline=args.offline,
            strict_publish=args.strict_publish,
            report_json_path=args.report_json,
        )
        return 0
    except AggregatorError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # pragma: no cover
        print(f"[未预期错误] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
