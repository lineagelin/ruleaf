"""语法感知的参数命名冲突处理与引用同步更新。

与 parser.py / validator.py 共用 lexer.py 的统一字符串与正则上下文扫描器，确保：
- 反引号原始字符串 `` `...` `` 逐字保留，不参与参数改写与参数引用校验；
- 正则字面量 `/.../flags`、注释与脚本路径不参与参数改写；
- 双引号/单引号模板字符串及顶层表达式中的 `${param}` 正确同步更新；
- Loon 内置变量（`${url}`、`${request.*}`、`${response.*}` 等）与 `as <alias>` 捕获变量不受影响；
- 通过 `{${arg}}` 传递给 JS 的参数未冲突时保留原名以保障 `$argument.<name>` 兼容，
  发生无法安全解决的冲突时明确报错。
"""

from __future__ import annotations

import re

from .lexer import mask_non_code_segments, scan_loon_segments
from .models import (
    ArgumentDef,
    ConflictError,
    Diagnostic,
    ParsedPlugin,
    RewriteItem,
    ScriptItem,
)

# Loon 内置变量根名称（不可当作插件自定义参数改写）
LOON_BUILTIN_ROOTS = {
    "url",
    "request",
    "response",
    "host",
    "path",
    "scheme",
    "query",
    "method",
    "status",
    "header",
    "headers",
    "body",
}

VAR_EXPR_RE = re.compile(r"\$\{([^}]+)\}")
AS_CAPTURE_RE = re.compile(r"\bas\s+([A-Za-z_][A-Za-z0-9_]*)\b")
LEGACY_BRACE_VAR_RE = re.compile(r"(?<!\$)\{([A-Za-z0-9_-]+)\}")


def extract_capture_aliases(condition: str) -> set[str]:
    """提取 Rewrite/Script 条件中通过 `as <alias>` 声明的正则捕获组别名。"""
    aliases: set[str] = set()
    cleaned = mask_non_code_segments(condition)
    for m in AS_CAPTURE_RE.finditer(cleaned):
        aliases.add(m.group(1))
    return aliases


def is_builtin_or_capture_var(expr: str, capture_aliases: set[str]) -> bool:
    """判断 `${expr}` 是否为 Loon 内置变量或正则捕获组引用。"""
    trimmed = expr.strip()
    root = re.split(r"[.\[]", trimmed, maxsplit=1)[0].strip()
    if root in LOON_BUILTIN_ROOTS:
        return True
    if root in capture_aliases:
        return True
    return False


def _replace_vars_in_chunk(
    chunk: str,
    rename_map: dict[str, str],
    aliases: set[str],
) -> str:
    """在允许变量展开的片段（code 或普通双/单引号字符串）内替换 `${old}` -> `${new}`。"""

    def _repl(match: re.Match[str]) -> str:
        expr = match.group(1)
        if not is_builtin_or_capture_var(expr, aliases) and expr in rename_map:
            return "${" + rename_map[expr] + "}"
        return match.group(0)

    return VAR_EXPR_RE.sub(_repl, chunk)


def rewrite_var_references(
    text: str,
    rename_map: dict[str, str],
    *,
    capture_aliases: set[str] | None = None,
    allow_inside_strings: bool = True,
) -> str:
    """基于统一词法扫描器替换 `${old}` -> `${new}`。

    - `backtick`（反引号原始字符串）与 `regex`（正则字面量）始终逐字保留！
    - `double_quote` / `single_quote`（普通模板字符串）在 `allow_inside_strings=True` 时同步更新。
    - `code` 顶层代码中的 `${old}` 同步更新，跳过内置变量和 `as` 捕获别名。
    """
    if not text or not rename_map:
        return text

    aliases = capture_aliases or set()
    segments, _ = scan_loon_segments(text, allow_regex=True)
    out: list[str] = []

    for seg in segments:
        if seg.kind in ("backtick", "regex"):
            out.append(seg.text)
        elif seg.kind in ("double_quote", "single_quote"):
            if allow_inside_strings:
                out.append(_replace_vars_in_chunk(seg.text, rename_map, aliases))
            else:
                out.append(seg.text)
        else:
            out.append(_replace_vars_in_chunk(seg.text, rename_map, aliases))

    return "".join(out)


def find_referenced_vars(
    text: str,
    *,
    capture_aliases: set[str] | None = None,
    scan_strings: bool = True,
    include_builtins: bool = False,
) -> list[str]:
    """基于统一词法扫描器提取所有活跃的 `${var}` 引用。

    严格忽略反引号原始字符串 `` `...` `` 与正则字面量 `/.../` 中的字面文本。
    """
    if not text:
        return []
    aliases = capture_aliases or set()
    segments, _ = scan_loon_segments(text, allow_regex=True)
    found: list[str] = []

    for seg in segments:
        if seg.kind in ("backtick", "regex"):
            continue
        if seg.kind in ("double_quote", "single_quote") and not scan_strings:
            continue
        for m in VAR_EXPR_RE.finditer(seg.text):
            expr = m.group(1).strip()
            if not expr:
                continue
            if include_builtins or not is_builtin_or_capture_var(expr, aliases):
                found.append(expr)

    return found


def find_referenced_plugin_vars(
    text: str,
    *,
    capture_aliases: set[str] | None = None,
    scan_strings: bool = True,
) -> list[str]:
    """提取所有非内置、非捕获组的插件自定义 `${var}` 引用（忽略反引号与正则）。"""
    return find_referenced_vars(
        text,
        capture_aliases=capture_aliases,
        scan_strings=scan_strings,
        include_builtins=False,
    )


def rewrite_legacy_brace_refs(value: str, rename_map: dict[str, str]) -> str:
    """同步更新旧版脚本选项中的 `{argName}` 参数占位符（例如 `enable={oldArg}`）。"""
    if not value or not rename_map:
        return value

    def _repl(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in rename_map:
            return "{" + rename_map[name] + "}"
        return match.group(0)

    return LEGACY_BRACE_VAR_RE.sub(_repl, value)


def resolve_arguments(
    plugins: list[ParsedPlugin],
    reserved_switch_names: set[str],
    diagnostics: list[Diagnostic],
) -> dict[str, dict[str, str]]:
    """为所有已启用插件规划最终参数名并处理冲突。"""
    for plugin in plugins:
        seen_local: set[str] = set()
        for arg in plugin.arguments:
            if arg.orig_name in seen_local:
                raise ConflictError(
                    f"插件 `{plugin.subscription.id}` 内部声明了重复参数 `{arg.orig_name}`"
                )
            seen_local.add(arg.orig_name)

    js_claims: dict[str, list[tuple[ParsedPlugin, ArgumentDef]]] = {}
    for plugin in plugins:
        sub = plugin.subscription
        for arg in plugin.arguments:
            if arg.orig_name in sub.argument_map:
                continue
            if arg.used_in_js_object:
                js_claims.setdefault(arg.orig_name, []).append((plugin, arg))

    claimed_global: dict[str, str] = {name: "<generated_switch>" for name in reserved_switch_names}
    rename_maps: dict[str, dict[str, str]] = {p.subscription.id: {} for p in plugins}

    # 第一轮：JS 对象参数冲突检测与分配
    for orig_name, claimants in js_claims.items():
        if len(claimants) == 1:
            plugin, arg = claimants[0]
            if orig_name not in claimed_global:
                arg.final_name = orig_name
                claimed_global[orig_name] = plugin.subscription.id
                rename_maps[plugin.subscription.id][orig_name] = orig_name
                continue
            if plugin.subscription.compatible_prefixed_args:
                prefixed = f"{plugin.subscription.id}_{orig_name}"
                arg.final_name = prefixed
                claimed_global[prefixed] = plugin.subscription.id
                rename_maps[plugin.subscription.id][orig_name] = prefixed
                continue
            raise ConflictError(
                f"参数名 `{orig_name}` 在插件 `{plugin.subscription.id}` 中通过 JS 对象参数 `{{${{{orig_name}}}}}` 传递，"
                f"但与保留开关名冲突。由于 Loon 不支持对象键名映射，无法安全重命名。"
            )

        must_keep = [(p, a) for p, a in claimants if not p.subscription.compatible_prefixed_args]
        can_prefix = [(p, a) for p, a in claimants if p.subscription.compatible_prefixed_args]

        if len(must_keep) > 1:
            ids_str = "、".join(p.subscription.id for p, _ in must_keep)
            raise ConflictError(
                f"无法安全解决的 JS 对象参数冲突：插件 {ids_str} 均通过 `{{${{{orig_name}}}}}` "
                f"向脚本传递 `$argument.{orig_name}`。Loon 不支持 `{{key: ${{var}}}}` 键名映射，"
                f"重命名会导致第三方 JS 失效。请在 subscriptions.yaml 中禁用其一，或在自有脚本兼容"
                f"前缀参数后设置 `compatible_prefixed_args: true`。"
            )

        if len(must_keep) == 1:
            keeper_plugin, keeper_arg = must_keep[0]
            if orig_name in claimed_global:
                raise ConflictError(
                    f"插件 `{keeper_plugin.subscription.id}` 的 JS 对象参数 `{orig_name}` 与已占用名称冲突。"
                )
            keeper_arg.final_name = orig_name
            claimed_global[orig_name] = keeper_plugin.subscription.id
            rename_maps[keeper_plugin.subscription.id][orig_name] = orig_name
            prefix_targets = can_prefix
        else:
            prefix_targets = can_prefix

        for p, a in prefix_targets:
            prefixed = f"{p.subscription.id}_{orig_name}"
            if prefixed in claimed_global:
                raise ConflictError(
                    f"尝试为插件 `{p.subscription.id}` 的参数 `{orig_name}` 分配前缀名 `{prefixed}` 时发生冲突。"
                )
            a.final_name = prefixed
            claimed_global[prefixed] = p.subscription.id
            rename_maps[p.subscription.id][orig_name] = prefixed
            diagnostics.append(
                Diagnostic(
                    level="info",
                    code="arg_prefixed_compatible",
                    service_id=p.subscription.id,
                    message=f"参数 `{orig_name}` 已重命名为 `{prefixed}`（已配置 compatible_prefixed_args）。",
                )
            )

    # 第二轮：显式 argument_map 与非 JS 对象参数命名空间化
    for plugin in plugins:
        sub = plugin.subscription
        sid = sub.id
        for arg in plugin.arguments:
            if arg.orig_name in rename_maps[sid]:
                continue
            if arg.orig_name in sub.argument_map:
                target = sub.argument_map[arg.orig_name]
            else:
                target = (
                    arg.orig_name
                    if arg.orig_name.startswith(f"{sid}_")
                    else f"{sid}_{arg.orig_name}"
                )

            if target in claimed_global:
                owner = claimed_global[target]
                raise ConflictError(
                    f"插件 `{sid}` 的参数 `{arg.orig_name}` 目标名称 `{target}` 已被 `{owner}` 占用。"
                )

            arg.final_name = target
            claimed_global[target] = sid
            rename_maps[sid][arg.orig_name] = target
            if target != arg.orig_name:
                diagnostics.append(
                    Diagnostic(
                        level="info",
                        code="arg_renamed",
                        service_id=sid,
                        message=f"参数 `{arg.orig_name}` 已命名空间化为 `{target}`。",
                    )
                )

    # 第三轮：语法感知同步更新各插件 Rewrite / Script 中的参数引用
    for plugin in plugins:
        sid = plugin.subscription.id
        rmap = {k: v for k, v in rename_maps[sid].items() if k != v}
        if not rmap:
            continue
        _apply_renames_to_plugin(plugin, rmap)

    return rename_maps


def _apply_renames_to_plugin(plugin: ParsedPlugin, rmap: dict[str, str]) -> None:
    for rw in plugin.rewrites:
        _rewrite_rewrite_item(rw, rmap)
    for sc in plugin.scripts:
        _rewrite_script_item(sc, rmap)


def _rewrite_rewrite_item(rw: RewriteItem, rmap: dict[str, str]) -> None:
    if rw.syntax_version == "v2":
        aliases = extract_capture_aliases(rw.condition)
        rw.condition = rewrite_var_references(rw.condition, rmap, capture_aliases=aliases)
        rw.actions = rewrite_var_references(rw.actions, rmap, capture_aliases=aliases)
    else:
        rw.raw_line = rewrite_var_references(rw.raw_line, rmap)
        rw.raw_line = rewrite_legacy_brace_refs(rw.raw_line, rmap)


def _rewrite_script_item(sc: ScriptItem, rmap: dict[str, str]) -> None:
    if sc.syntax_version == "v2":
        aliases = extract_capture_aliases(sc.condition) if sc.condition else set()
        if sc.condition:
            sc.condition = rewrite_var_references(sc.condition, rmap, capture_aliases=aliases)
        if sc.cron_expr:
            sc.cron_expr = rewrite_var_references(sc.cron_expr, rmap, capture_aliases=aliases)
        # 绝不修改 script_path（第一个参数）！仅修改第二个脚本参数
        if sc.script_arg_kind == "object":
            new_obj_names = [rmap.get(name, name) for name in sc.object_arg_names]
            sc.object_arg_names = new_obj_names
            sc.script_arg_raw = "{" + ", ".join(f"${{{name}}}" for name in new_obj_names) + "}"
        elif sc.script_arg_kind == "string":
            sc.script_arg_raw = rewrite_var_references(
                sc.script_arg_raw, rmap, capture_aliases=aliases
            )
        new_opts: list[tuple[str, str]] = []
        for k, v in sc.with_options:
            new_v = rewrite_var_references(v, rmap, capture_aliases=aliases)
            new_opts.append((k, new_v))
        sc.with_options = new_opts
    else:
        if sc.cron_expr:
            sc.cron_expr = rewrite_var_references(sc.cron_expr, rmap)
            sc.cron_expr = rewrite_legacy_brace_refs(sc.cron_expr, rmap)
        new_opts = []
        for k, v in sc.with_options:
            if k.lower() == "script-path":
                new_opts.append((k, v))
            else:
                updated = rewrite_var_references(v, rmap)
                updated = rewrite_legacy_brace_refs(updated, rmap)
                new_opts.append((k, updated))
        sc.with_options = new_opts
