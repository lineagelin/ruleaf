#!/usr/bin/env python3
"""Ruleaf Loon 插件自动聚合构建工具。

用法示例：
  python scripts/build.py          # 构建合集插件与网站数据
  python scripts/build.py --check  # 仅验证解析、合并与语法，不写入文件
  python scripts/build.py --list   # 查看订阅清单与开关状态
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from aggregator.checkin import BUNDLE_NAME  # noqa: E402
from aggregator.config import load_subscriptions_config  # noqa: E402
from aggregator.fetcher import fetch_plugin, is_remote_source, sanitize_url  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import AggregatorError, ConfigError, MergedPlugin, ParsedPlugin  # noqa: E402
from aggregator.parser import parse_plugin  # noqa: E402
from aggregator.renderer import atomic_write_text, render_plugin, render_site_data_js  # noqa: E402
from aggregator.validator import validate_merged, validate_rendered_text  # noqa: E402


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="build.py", description="Ruleaf Loon 插件自动聚合工具")
    parser.add_argument(
        "--config",
        type=Path,
        default=REPO_ROOT / "config" / "subscriptions.yaml",
        help="订阅清单 YAML 路径（默认：config/subscriptions.yaml）",
    )
    parser.add_argument(
        "--site-data",
        type=Path,
        default=REPO_ROOT / "docs" / "aggregate-data.js",
        help="网站合集数据文件路径（默认：docs/aggregate-data.js，传空字符串可禁用）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="仅验证解析、合并与语法，不修改任何文件",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="与默认构建行为一致（保留兼容旧命令习惯）",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出订阅清单及开关状态",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="将构建统计与警告输出为 JSON（供 CI 摘要使用）",
    )
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
    return parser


def _print_list(config_path: Path, repo_root: Path) -> int:
    cfg = load_subscriptions_config(config_path, repo_root)
    agg = cfg.aggregate
    print(f"合集：{agg.name} ({agg.id}) -> {agg.output}")
    print(f"订阅总数：{len(cfg.subscriptions)}")
    print("-" * 64)
    for sub in cfg.subscriptions:
        status = "启用" if sub.enabled else "禁用"
        default_sw = "默认开" if sub.default_enabled else "默认关"
        src_type = "远程" if is_remote_source(sub.source) else "本地"
        display_src = sanitize_url(sub.source) if src_type == "远程" else sub.source
        print(f"[{status}] {sub.name} ({sub.id}) | {src_type} | 分类：{sub.category} | 开关：{default_sw}")
        print(f"       来源：{display_src}")
    return 0


def run_build(
    *,
    config_path: Path,
    site_data_path: Path | None,
    repo_root: Path,
    check_only: bool = False,
    report_json_path: Path | None = None,
    session: Any | None = None,
) -> dict[str, Any]:
    """执行读取 -> 解析 -> 合并 -> 校验 -> 原子写入流程。"""
    cfg = load_subscriptions_config(config_path, repo_root)
    output_path = (repo_root / cfg.aggregate.output).resolve()

    enabled_subs = [s for s in cfg.subscriptions if s.enabled]
    disabled_subs = [s for s in cfg.subscriptions if not s.enabled]
    if not enabled_subs:
        raise ConfigError("订阅清单中没有任何已启用（enabled: true）的插件")

    parsed_plugins: list[ParsedPlugin] = []
    for sub in enabled_subs:
        src_hint = sanitize_url(sub.source) if is_remote_source(sub.source) else sub.source
        print(f"[读取] {sub.name} ({sub.id}) <- {src_hint}")
        fetched = fetch_plugin(
            sub,
            repo_root=repo_root,
            aggregate_output_path=output_path,
            session=session,
        )
        parsed = parse_plugin(fetched)
        parsed_plugins.append(parsed)
        print(
            f"[解析] {sub.name}：{len(parsed.arguments)} 个参数，"
            f"{len(parsed.rules)} 条规则，{len(parsed.rewrites)} 条复写，"
            f"{len(parsed.scripts)} 条脚本，{len(parsed.mitm_hostnames)} 个 MitM 域名"
        )

    print("[合并] 合并各模块、注入服务总开关并去重")
    merged: MergedPlugin = merge_plugins(parsed_plugins, disabled_subs, cfg.aggregate, repo_root)

    print("[校验] 检查参数引用、条件语法与输出规范")
    validate_merged(merged)
    rendered_plugin = render_plugin(merged)
    validate_rendered_text(rendered_plugin)
    if render_plugin(merged) != rendered_plugin:
        raise AggregatorError("内部错误：连续渲染输出不一致")

    site_js_content = render_site_data_js(merged)

    plugin_changed = False
    site_changed = False
    if check_only:
        print("[检查] 解析、合并与语法校验全部通过（--check 未修改文件）")
    else:
        if merged.manual_checkin_js is not None:
            if atomic_write_text(output_path.with_name(BUNDLE_NAME), merged.manual_checkin_js):
                print(f"[签到] 已生成 {BUNDLE_NAME}")
        plugin_changed = atomic_write_text(output_path, rendered_plugin)
        if site_data_path is not None and str(site_data_path).strip():
            site_changed = atomic_write_text(site_data_path, site_js_content)
        status_label = "已生成" if plugin_changed else "内容无变化"
        print(f"[完成] {status_label} {cfg.aggregate.output}")
        if site_changed and site_data_path is not None:
            rel_site = (
                site_data_path.relative_to(repo_root).as_posix()
                if site_data_path.is_relative_to(repo_root)
                else str(site_data_path)
            )
            print(f"[网站] 已同步 {rel_site}")

    warnings = [d for d in merged.diagnostics if d.level == "warning"]
    cron_total = sum(1 for sc in merged.scripts if sc.event_type == "cron")

    print("")
    print("=== 构建统计 ===")
    print(f"已启用服务：{len(merged.services)}（已禁用：{len(merged.disabled_subscriptions)}）")
    print(
        f"参数 / Rule / Rewrite / Script(Cron) / MitM："
        f"{len(merged.arguments)} / {len(merged.rules)} / {len(merged.rewrites)} / "
        f"{len(merged.scripts)}({cron_total}) / {len(merged.mitm_hostnames)}"
    )
    print(f"警告数量：{len(warnings)}")
    for svc in merged.services:
        sw_desc = f"开关 {svc.switch_name}" if svc.has_switch else "无总开关"
        print(
            f"- {svc.name} ({svc.id})：{svc.control_level} | {sw_desc} | "
            f"可控 Script {svc.controlled_scripts_count}/{svc.scripts_count}，"
            f"可控 Rewrite {svc.controlled_rewrites_count}/{svc.rewrites_count}"
        )
    if warnings:
        print("")
        print("=== 警告 ===")
        for w in warnings:
            loc = f" (第 {w.line_no} 行)" if w.line_no else ""
            print(f"- [{w.service_id}]{loc} [{w.code}] {w.message}")

    report: dict[str, Any] = {
        "aggregate_id": cfg.aggregate.id,
        "output": cfg.aggregate.output,
        "min_loon_version": merged.min_loon_version,
        "check_only": check_only,
        "plugin_changed": plugin_changed,
        "site_changed": site_changed,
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
        "uncontrollable_services": list(merged.uncontrollable_services),
        "warnings": [
            {"service_id": w.service_id, "code": w.code, "line_no": w.line_no, "message": w.message}
            for w in warnings
        ],
    }

    if report_json_path is not None:
        atomic_write_text(report_json_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    return report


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
            site_data_path=site_data,
            repo_root=repo_root,
            check_only=args.check,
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
