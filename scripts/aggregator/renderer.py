"""确定性 Loon 合集插件渲染器、网站数据生成器与单文件原子写入工具。"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Callable, TypeVar

from .models import (
    ArgumentDef,
    MergedPlugin,
    RewriteItem,
    ScriptItem,
)

T = TypeVar("T")


def render_argument_line(arg: ArgumentDef) -> str:
    """渲染单条 [Argument] 声明。"""
    parts: list[str] = [arg.control]
    parts.extend(arg.values)
    if arg.value_type:
        parts.append(f"type={arg.value_type}")
    if arg.tag:
        parts.append(f"tag={arg.tag}")
    if arg.desc:
        parts.append(f"desc={arg.desc}")
    return f"{arg.final_name} = " + ",".join(parts)


def render_rewrite_line(rw: RewriteItem) -> str:
    """渲染单条 [Rewrite] 规则。"""
    if rw.syntax_version == "v2":
        return f"{rw.phase} if {rw.condition} then {rw.actions}"
    return rw.raw_line


def _escape_double_quoted(val: str) -> str:
    return val.replace("\\", "\\\\").replace('"', '\\"')


def render_script_line(sc: ScriptItem) -> str:
    """渲染单条 [Script] 规则。"""
    if sc.syntax_version == "v2":
        quoted_path = f'"{_escape_double_quoted(sc.resolved_script_path)}"'
        if sc.script_arg_kind == "none":
            call = f"script({quoted_path})"
        elif sc.script_arg_kind == "object":
            obj_expr = "{" + ", ".join(f"${{{name}}}" for name in sc.object_arg_names) + "}"
            call = f"script({quoted_path}, {obj_expr})"
        else:
            call = f"script({quoted_path}, {sc.script_arg_raw})"

        with_part = ""
        if sc.with_options:
            opts_str = ", ".join(f"{k}={v}" for k, v in sc.with_options)
            with_part = f" with {opts_str}"

        if sc.event_type in ("request", "response"):
            return f"{sc.event_type} if {sc.condition} then {call}{with_part}"
        if sc.event_type == "cron":
            return f"cron {sc.cron_expr} then {call}{with_part}"
        return f"{sc.event_type} then {call}{with_part}"

    rendered_opts: list[str] = []
    for k, v in sc.with_options:
        if k.lower() == "script-path":
            rendered_opts.append(f"{k}={sc.resolved_script_path}")
        else:
            rendered_opts.append(f"{k}={v}")
    opts_joined = ", ".join(rendered_opts)
    if sc.event_type == "request":
        return f"http-request {sc.pattern} {opts_joined}"
    if sc.event_type == "response":
        return f"http-response {sc.pattern} {opts_joined}"
    if sc.event_type == "cron":
        return f"cron {sc.cron_expr} {opts_joined}"
    return f"{sc.event_type} {opts_joined}"


def _append_grouped_section(
    lines: list[str],
    section_title: str,
    items: list[T],
    get_service: Callable[[T], tuple[str, str]],
    get_comments: Callable[[T], list[str]],
    format_item: Callable[[T], str],
) -> None:
    if not items:
        return
    lines.append(f"[{section_title}]")
    last_sid: str | None = None
    for item in items:
        sid, sname = get_service(item)
        if sid != last_sid:
            if last_sid is not None:
                lines.append("")
            lines.append(f"# {sname}")
            last_sid = sid
        for c in get_comments(item):
            if c.strip() != f"# {sname}":
                lines.append(c)
        lines.append(format_item(item))
    lines.append("")


def render_plugin(merged: MergedPlugin) -> str:
    """将 MergedPlugin 确定性地渲染为标准 Loon .plugin 文本。"""
    agg = merged.aggregate
    lines: list[str] = [
        f"#!name = {agg.name}",
        f"#!desc = {agg.description}",
        f"#!author = {agg.author}",
        f"#!homepage = {agg.homepage}",
        f"#!icon = {agg.icon}",
        f"#!loon_version = {merged.min_loon_version}",
        "",
        "# 本文件由 Ruleaf 聚合工具自动生成，请勿直接修改。",
        "# 请修改 config/subscriptions.yaml 并运行 `python scripts/build.py` 重新生成。",
    ]

    if merged.services:
        lines.append("#")
        lines.append("# 包含服务与上游署名：")
        for svc in merged.services:
            author_part = f" | 作者：{svc.author}" if svc.author else ""
            source_label = svc.homepage or svc.source
            source_part = f" | 来源：{source_label}" if source_label else ""
            lines.append(f"# - {svc.name} ({svc.id}){author_part}{source_part}")

    lines.append("")

    _append_grouped_section(
        lines,
        "General",
        merged.generals,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        lambda x: x.raw_line,
    )
    _append_grouped_section(
        lines,
        "Argument",
        merged.arguments,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        render_argument_line,
    )
    _append_grouped_section(
        lines,
        "IP Rewrite",
        merged.ip_rewrites,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        lambda x: x.raw_line,
    )
    _append_grouped_section(
        lines,
        "Rule",
        merged.rules,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        lambda x: x.raw_line,
    )
    _append_grouped_section(
        lines,
        "Rewrite",
        merged.rewrites,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        render_rewrite_line,
    )
    _append_grouped_section(
        lines,
        "Host",
        merged.hosts,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        lambda x: x.raw_line,
    )
    _append_grouped_section(
        lines,
        "Script",
        merged.scripts,
        lambda x: (x.service_id, x.service_name),
        lambda x: x.comments,
        render_script_line,
    )

    if merged.mitm_hostnames or merged.mitm_other_directives:
        lines.append("[MitM]")
        if merged.mitm_hostnames:
            host_str = ", ".join(mh.raw for mh in merged.mitm_hostnames)
            lines.append(f"hostname = {host_str}")
        for item in merged.mitm_other_directives:
            for c in item.comments:
                lines.append(c)
            lines.append(item.raw_line)
        lines.append("")

    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def render_site_data_js(merged: MergedPlugin) -> str:
    """生成供 docs/index.html 加载的合集服务列表数据（支持本地直接预览）。"""
    agg = merged.aggregate
    payload = {
        "id": agg.id,
        "name": agg.name,
        "summary": agg.description,
        "version": merged.min_loon_version.replace("(", " (").replace("  (", " ("),
        "author": agg.author,
        "published": True,
        "services": [
            {
                "id": svc.id,
                "name": svc.name,
                "category": svc.category,
                "author": svc.author,
                "homepage": svc.homepage,
                "description": svc.description,
                "defaultEnabled": svc.default_enabled,
                "hasSwitch": svc.has_switch,
                "controlLevel": svc.control_level,
                "features": svc.features,
            }
            for svc in merged.services
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "// 本文件由 scripts/build.py 根据 config/subscriptions.yaml 自动生成，请勿手动编辑。\n"
        f"window.RULEAF_AGGREGATE = {serialized};\n"
    )


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def atomic_write_text(path: Path, content: str) -> bool:
    """单文件原子写入 UTF-8 (LF)；内容未变化时跳过写入并返回 False。"""
    if path.is_file():
        try:
            if normalize_newlines(path.read_text(encoding="utf-8")) == normalize_newlines(content):
                return False
        except (OSError, UnicodeDecodeError):
            pass

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        os.replace(tmp_path, path)
        return True
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
