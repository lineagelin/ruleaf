"""面向 Loon 配置语法的结构化解析器。

支持识别头部元数据 #! 以及 [Argument]、[Rule]、[Rewrite]（含 [Url Rewrite]）、
[Script]、[MitM]、[Host]、[General]、[IP Rewrite] 等模块，基于统一词法扫描器
正确处理反引号原始字符串、正则字面量、引号内逗号、JS 参数对象、省略策略的
[Rule]（默认 DIRECT）以及新旧语法混用，不静默丢弃未知模块或无法解析的配置。
"""

from __future__ import annotations

import re
from typing import Iterable

from .lexer import find_top_level_keyword, scan_loon_segments, split_top_level
from .models import (
    ArgumentDef,
    Diagnostic,
    FetchedPlugin,
    MitmHostname,
    ParsedPlugin,
    ParseError,
    RawSectionItem,
    RewriteItem,
    RuleItem,
    ScriptItem,
)

# 已知模块规范化映射（大小写不敏感）
CANONICAL_SECTIONS: dict[str, str] = {
    "argument": "Argument",
    "rule": "Rule",
    "rewrite": "Rewrite",
    "url rewrite": "Rewrite",
    "script": "Script",
    "mitm": "MitM",
    "host": "Host",
    "general": "General",
    "ip rewrite": "IP Rewrite",
}

METADATA_RE = re.compile(r"^#!([A-Za-z0-9_-]+)\s*=\s*(.*)$")
SECTION_RE = re.compile(r"^\[([^\]]+)\]\s*$")
ARG_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
VALID_ARG_CONTROLS = {"input", "select", "switch"}
VALID_ARG_TYPES = {"string", "number", "boolean"}
NUMBER_LITERAL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")

# Loon Rule 已知选项（绝不可误识别为策略名）
KNOWN_RULE_OPTIONS = {
    "no-resolve",
    "force-remote-dns",
    "multi-domain",
    "pre-matching",
    "extended-matching",
}

# v2 Rewrite / Script 起始事件关键字
V2_REWRITE_PHASE_RE = re.compile(r"^(request|response)\s+if\b", re.IGNORECASE)
V2_HTTP_SCRIPT_RE = re.compile(r"^(request|response)\s+if\b", re.IGNORECASE)
V2_CRON_SCRIPT_RE = re.compile(r"^cron\s+", re.IGNORECASE)
V2_EVENT_SCRIPT_RE = re.compile(r"^(network-changed|generic)\s+then\b", re.IGNORECASE)

# Legacy Script 起始关键字
LEGACY_HTTP_SCRIPT_RE = re.compile(r"^(http-request|http-response)\s+", re.IGNORECASE)
LEGACY_CRON_SCRIPT_RE = re.compile(r'^cron\s+("[^"]*"|\'[^\']*\'|\S+)\s+', re.IGNORECASE)
LEGACY_EVENT_SCRIPT_RE = re.compile(r"^(network-changed|generic)\s+script-path\s*=", re.IGNORECASE)


def is_comment_line(stripped: str) -> bool:
    """判断是否为普通注释行（不含 #! 插件元数据）。"""
    if stripped.startswith("#!"):
        return False
    return stripped.startswith("#") or stripped.startswith("//") or stripped.startswith(";")


def unquote(val: str) -> str:
    """移除外层对称双引号、单引号或反引号。"""
    s = val.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'", "`"):
        inner = s[1:-1]
        if s[0] == "`":
            return inner
        if s[0] == '"':
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner.replace("\\'", "'").replace("\\\\", "\\")
    return s


def _check_balanced_syntax(text: str, service_id: str, line_no: int, ctx: str) -> None:
    """检查表达式中是否存在未闭合的字符串、反引号、正则表达式或括号。"""
    _, err = scan_loon_segments(text, allow_regex=True)
    if err:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 {ctx} 语法错误：{err}")


def _parse_argument_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
) -> ArgumentDef:
    """解析 [Argument] 中的单条参数声明。"""
    if "=" not in line:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Argument] 缺少 `=`：{line}")

    left, right = line.split("=", 1)
    name = left.strip()
    if not name or not ARG_NAME_RE.match(name):
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Argument] 参数名非法：{name!r}")

    _, lex_err = scan_loon_segments(right, allow_regex=False)
    if lex_err:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 语法错误：{lex_err}")

    tokens = [t.strip() for t in split_top_level(right, ",", allow_regex=False)]
    if not tokens or not tokens[0]:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 缺少控件类型")

    control = tokens[0].lower()
    if control not in VALID_ARG_CONTROLS:
        raise ParseError(
            f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 使用了不支持的控件类型：{control!r}"
        )

    values: list[str] = []
    value_type: str | None = None
    tag: str | None = None
    desc: str | None = None
    seen_attr = False

    for tok in tokens[1:]:
        if "=" in tok and not (tok.startswith('"') or tok.startswith("'") or tok.startswith("`")):
            k_raw, v_raw = tok.split("=", 1)
            key = k_raw.strip().lower()
            if key in ("type", "tag", "desc"):
                seen_attr = True
                if key == "type":
                    v_norm = unquote(v_raw).lower()
                    if v_norm not in VALID_ARG_TYPES:
                        raise ParseError(
                            f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 使用了无效的 type={v_raw!r}"
                            "（仅允许 string、number、boolean）"
                        )
                    value_type = v_norm
                elif key == "tag":
                    tag = v_raw.strip()
                elif key == "desc":
                    desc = v_raw.strip()
                continue
        if seen_attr:
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 在属性之后出现无法识别的值：{tok!r}"
            )
        values.append(tok)

    # 严格校验控件与值类型兼容性（遵循 Loon 官方文档）
    if control == "switch":
        if value_type is not None and value_type != "boolean":
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 为 switch 控件，但声明了不兼容的 type={value_type}"
            )
        if not values or unquote(values[0]).lower() not in ("true", "false"):
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 为 switch 控件，默认值必须为 true 或 false"
            )
    else:
        if value_type == "boolean":
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 为 {control} 控件，不能使用 type=boolean"
            )
        if control == "select" and not values:
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 为 select 控件，至少需要 1 个候选项"
            )
        if value_type == "number":
            for v in values:
                if v == "":
                    continue
                if not NUMBER_LITERAL_RE.match(unquote(v)):
                    raise ParseError(
                        f"[{service_id}] 第 {line_no} 行 [Argument] `{name}` 声明了 type=number，但值无效：{v!r}"
                    )

    return ArgumentDef(
        service_id=service_id,
        service_name=service_name,
        orig_name=name,
        final_name=name,
        control=control,
        values=values,
        value_type=value_type,
        tag=tag,
        desc=desc,
        raw_line=line,
        line_no=line_no,
        comments=list(comments),
    )


def _parse_rule_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
) -> RuleItem:
    """解析 [Rule] 单条规则，支持插件规则省略策略（默认 DIRECT）并避免将选项误判为策略。"""
    _, lex_err = scan_loon_segments(line, allow_regex=False)
    if lex_err:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Rule] 语法错误：{lex_err}")

    parts = [p.strip() for p in split_top_level(line, ",", allow_regex=False)]
    if len(parts) < 2 or not parts[0]:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Rule] 语法无效：{line}")

    rule_type = parts[0].upper()

    if rule_type == "FINAL":
        matcher = ""
        policy = parts[1]
        options = parts[2:]
        return RuleItem(
            service_id=service_id,
            service_name=service_name,
            rule_type=rule_type,
            matcher=matcher,
            policy=policy,
            options=options,
            raw_line=line,
            line_no=line_no,
            comments=list(comments),
            policy_omitted=False,
        )

    matcher = parts[1]
    if not matcher:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [Rule] 缺少匹配条件：{line}")

    # 插件 [Rule] 官方允许省略策略，默认使用 DIRECT（例如 `DOMAIN,api.example.com` 或 `IP-CIDR,1.2.3.4/32,no-resolve`）
    if len(parts) == 2:
        return RuleItem(
            service_id=service_id,
            service_name=service_name,
            rule_type=rule_type,
            matcher=matcher,
            policy="DIRECT",
            options=[],
            raw_line=line,
            line_no=line_no,
            comments=list(comments),
            policy_omitted=True,
        )

    third = parts[2]
    if third.lower() in KNOWN_RULE_OPTIONS:
        # 第 3 项是规则选项（如 no-resolve），说明策略被省略，默认 DIRECT
        return RuleItem(
            service_id=service_id,
            service_name=service_name,
            rule_type=rule_type,
            matcher=matcher,
            policy="DIRECT",
            options=parts[2:],
            raw_line=line,
            line_no=line_no,
            comments=list(comments),
            policy_omitted=True,
        )

    return RuleItem(
        service_id=service_id,
        service_name=service_name,
        rule_type=rule_type,
        matcher=matcher,
        policy=third,
        options=parts[3:],
        raw_line=line,
        line_no=line_no,
        comments=list(comments),
        policy_omitted=False,
    )


def _parse_rewrite_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
    diagnostics: list[Diagnostic],
) -> RewriteItem:
    """解析 [Rewrite] 规则（支持新版 v2 语法及旧版语法）。"""
    m = V2_REWRITE_PHASE_RE.match(line)
    if m:
        _check_balanced_syntax(line, service_id, line_no, "[Rewrite]")
        phase = m.group(1).lower()
        cond_start = m.end()
        then_idx = find_top_level_keyword(line, "then", start=cond_start)
        if then_idx < 0:
            raise ParseError(f"[{service_id}] 第 {line_no} 行新版 [Rewrite] 缺少 `then`：{line}")
        condition = line[cond_start:then_idx].strip()
        actions = line[then_idx + 4 :].strip()
        if not condition or not actions:
            raise ParseError(f"[{service_id}] 第 {line_no} 行新版 [Rewrite] 条件或动作为空：{line}")
        return RewriteItem(
            service_id=service_id,
            service_name=service_name,
            syntax_version="v2",
            phase=phase,
            condition=condition,
            actions=actions,
            raw_line=line,
            line_no=line_no,
            comments=list(comments),
        )

    # 旧版 Rewrite 语法：保留原文进行安全合并，并记录兼容性提示
    diagnostics.append(
        Diagnostic(
            level="warning",
            code="legacy_rewrite",
            service_id=service_id,
            line_no=line_no,
            message=f"第 {line_no} 行使用旧版 [Rewrite] 语法，将保留原文合并且无法由服务总开关动态关闭。",
        )
    )
    return RewriteItem(
        service_id=service_id,
        service_name=service_name,
        syntax_version="legacy",
        phase="legacy",
        condition="",
        actions="",
        raw_line=line,
        line_no=line_no,
        comments=list(comments),
    )


def _parse_script_call(
    call_text: str, service_id: str, line_no: int
) -> tuple[str, str, str, list[str], str]:
    """解析 `script("path"[, arg]) [with ...]` 片段。

    返回 (script_path, arg_kind, arg_raw, object_arg_names, remainder_after_call)。
    """
    s = call_text.strip()
    if not s.lower().startswith("script"):
        raise ParseError(
            f"[{service_id}] 第 {line_no} 行新版 [Script] 缺少 `script(...)` 调用：{call_text}"
        )
    rest = s[6:].lstrip()
    if not rest.startswith("("):
        raise ParseError(f"[{service_id}] 第 {line_no} 行 `script` 后缺少 `(`：{call_text}")

    # 使用统一词法扫描找到与首个 `(` 匹配的闭合 `)`
    segments, lex_err = scan_loon_segments(rest, allow_regex=False)
    if lex_err:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 `script(...)` 语法错误：{lex_err}")

    depth = 0
    close_idx = -1
    for seg in segments:
        if seg.kind != "code":
            continue
        for idx, ch in enumerate(seg.text):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    close_idx = seg.start + idx
                    break
        if close_idx >= 0:
            break

    if close_idx < 0:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 `script(...)` 括号未闭合：{call_text}")

    inner = rest[1:close_idx].strip()
    remainder = rest[close_idx + 1 :].strip()

    args = [a.strip() for a in split_top_level(inner, ",", allow_regex=False)]
    if not args or not args[0]:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 `script(...)` 缺少脚本路径")
    if len(args) > 2:
        raise ParseError(
            f"[{service_id}] 第 {line_no} 行 `script(...)` 参数过多（最多 2 个）：{call_text}"
        )

    script_path = unquote(args[0])
    if not script_path:
        raise ParseError(f"[{service_id}] 第 {line_no} 行脚本路径为空")

    if len(args) == 1:
        return script_path, "none", "", [], remainder

    second = args[1]
    if second.startswith("{") and second.endswith("}"):
        obj_inner = second[1:-1].strip()
        obj_names: list[str] = []
        if obj_inner:
            for item in split_top_level(obj_inner, ",", allow_regex=False):
                tok = item.strip()
                m = re.fullmatch(r"\$\{([A-Za-z0-9_-]+)\}", tok)
                if not m:
                    raise ParseError(
                        f"[{service_id}] 第 {line_no} 行 `script(...)` 对象参数仅支持 `${{参数名}}` 形式：{tok!r}"
                    )
                obj_names.append(m.group(1))
        return script_path, "object", second, obj_names, remainder

    return script_path, "string", second, [], remainder


def _parse_kv_options(text: str, service_id: str, line_no: int) -> list[tuple[str, str]]:
    """解析逗号分隔的 key=value 选项列表（用于 with 子句或旧版脚本参数）。"""
    options: list[tuple[str, str]] = []
    if not text.strip():
        return options
    _, lex_err = scan_loon_segments(text, allow_regex=False)
    if lex_err:
        raise ParseError(f"[{service_id}] 第 {line_no} 行脚本选项语法错误：{lex_err}")
    for part in split_top_level(text, ",", allow_regex=False):
        item = part.strip()
        if not item:
            continue
        if "=" not in item:
            raise ParseError(f"[{service_id}] 第 {line_no} 行脚本选项缺少 `=`：{item!r}")
        k, v = item.split("=", 1)
        options.append((k.strip(), v.strip()))
    return options


def _parse_script_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
    diagnostics: list[Diagnostic],
) -> ScriptItem:
    """解析 [Script] 规则（完整支持新版 v2 语法，安全兼容旧版语法）。"""
    # 1. 新版 request/response if ... then script(...) [with ...]
    m_http = V2_HTTP_SCRIPT_RE.match(line)
    if m_http:
        _check_balanced_syntax(line, service_id, line_no, "[Script]")
        event_type = m_http.group(1).lower()
        then_idx = find_top_level_keyword(line, "then", start=m_http.end())
        if then_idx < 0:
            raise ParseError(f"[{service_id}] 第 {line_no} 行新版 [Script] 缺少 `then`：{line}")
        condition = line[m_http.end() : then_idx].strip()
        after_then = line[then_idx + 4 :].strip()
        return _build_v2_script_item(
            event_type=event_type,
            condition=condition,
            cron_expr="",
            after_then=after_then,
            line=line,
            line_no=line_no,
            comments=comments,
            service_id=service_id,
            service_name=service_name,
        )

    # 2. 新版 network-changed / generic then script(...) [with ...]
    m_evt = V2_EVENT_SCRIPT_RE.match(line)
    if m_evt:
        _check_balanced_syntax(line, service_id, line_no, "[Script]")
        event_type = m_evt.group(1).lower()
        after_then = line[m_evt.end() :].strip()
        return _build_v2_script_item(
            event_type=event_type,
            condition="",
            cron_expr="",
            after_then=after_then,
            line=line,
            line_no=line_no,
            comments=comments,
            service_id=service_id,
            service_name=service_name,
        )

    # 3. 新版 cron <expr> then script(...) [with ...]
    if V2_CRON_SCRIPT_RE.match(line):
        then_idx = find_top_level_keyword(line, "then", start=4)
        if then_idx >= 0:
            _check_balanced_syntax(line, service_id, line_no, "[Script]")
            cron_expr = line[4:then_idx].strip()
            after_then = line[then_idx + 4 :].strip()
            return _build_v2_script_item(
                event_type="cron",
                condition="",
                cron_expr=cron_expr,
                after_then=after_then,
                line=line,
                line_no=line_no,
                comments=comments,
                service_id=service_id,
                service_name=service_name,
            )

    # 4. 旧版脚本语法（http-request / http-response / cron / network-changed / generic）
    return _parse_legacy_script_line(line, line_no, comments, service_id, service_name, diagnostics)


def _build_v2_script_item(
    *,
    event_type: str,
    condition: str,
    cron_expr: str,
    after_then: str,
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
) -> ScriptItem:
    script_path, arg_kind, arg_raw, obj_names, remainder = _parse_script_call(
        after_then, service_id, line_no
    )
    with_options: list[tuple[str, str]] = []
    if remainder:
        if not re.match(r"^with\b", remainder, re.IGNORECASE):
            raise ParseError(
                f"[{service_id}] 第 {line_no} 行 `script(...)` 后存在无法识别的内容：{remainder!r}"
            )
        with_body = remainder[4:].strip()
        with_options = _parse_kv_options(with_body, service_id, line_no)

    return ScriptItem(
        service_id=service_id,
        service_name=service_name,
        syntax_version="v2",
        event_type=event_type,
        condition=condition,
        cron_expr=cron_expr,
        pattern="",
        script_path=script_path,
        resolved_script_path=script_path,
        script_arg_kind=arg_kind,
        script_arg_raw=arg_raw,
        object_arg_names=obj_names,
        with_options=with_options,
        raw_line=line,
        line_no=line_no,
        comments=list(comments),
    )


def _parse_legacy_script_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
    diagnostics: list[Diagnostic],
) -> ScriptItem:
    """解析旧版 Loon [Script] 语法，保留原文结构并提取 script-path、tag、enable 等信息。"""
    event_type = ""
    pattern = ""
    cron_expr = ""
    kv_part = ""

    m_http = LEGACY_HTTP_SCRIPT_RE.match(line)
    if m_http:
        event_type = "request" if m_http.group(1).lower() == "http-request" else "response"
        rest = line[m_http.end() :].strip()
        sp_idx = rest.lower().find("script-path")
        if sp_idx < 0:
            raise ParseError(f"[{service_id}] 第 {line_no} 行旧版 [Script] 缺少 `script-path=`：{line}")
        pattern = rest[:sp_idx].strip()
        kv_part = rest[sp_idx:].strip()
    elif LEGACY_CRON_SCRIPT_RE.match(line):
        m_cron = LEGACY_CRON_SCRIPT_RE.match(line)
        assert m_cron is not None
        event_type = "cron"
        cron_expr = m_cron.group(1).strip()
        kv_part = line[m_cron.end() :].strip()
    elif LEGACY_EVENT_SCRIPT_RE.match(line):
        m_evt = LEGACY_EVENT_SCRIPT_RE.match(line)
        assert m_evt is not None
        event_type = m_evt.group(1).lower()
        kv_part = line[len(event_type) :].strip()
    else:
        raise ParseError(f"[{service_id}] 第 {line_no} 行无法识别的 [Script] 语法：{line}")

    options = _parse_kv_options(kv_part, service_id, line_no)
    script_path = ""
    arg_raw = ""
    for k, v in options:
        if k.lower() == "script-path":
            script_path = unquote(v)
        elif k.lower() == "argument":
            arg_raw = v

    if not script_path:
        raise ParseError(f"[{service_id}] 第 {line_no} 行旧版 [Script] 缺少有效的 script-path：{line}")

    diagnostics.append(
        Diagnostic(
            level="info",
            code="legacy_script",
            service_id=service_id,
            line_no=line_no,
            message=f"第 {line_no} 行使用旧版 [Script] 语法，已按兼容模式解析。",
        )
    )

    return ScriptItem(
        service_id=service_id,
        service_name=service_name,
        syntax_version="legacy",
        event_type=event_type,
        condition="",
        cron_expr=cron_expr,
        pattern=pattern,
        script_path=script_path,
        resolved_script_path=script_path,
        script_arg_kind="string" if arg_raw else "none",
        script_arg_raw=arg_raw,
        object_arg_names=[],
        with_options=options,
        raw_line=line,
        line_no=line_no,
        comments=list(comments),
    )


def _parse_mitm_line(
    line: str,
    line_no: int,
    comments: list[str],
    service_id: str,
    service_name: str,
    hostnames: list[MitmHostname],
    other_directives: list[RawSectionItem],
) -> None:
    """解析 [MitM] 模块中的 hostname 及其他指令。"""
    if "=" not in line:
        raise ParseError(f"[{service_id}] 第 {line_no} 行 [MitM] 缺少 `=`：{line}")
    key_raw, val_raw = line.split("=", 1)
    key = key_raw.strip().lower()
    val = val_raw.strip()

    if key == "hostname":
        for item in split_top_level(val, ",", allow_regex=False):
            tok = item.strip()
            if not tok:
                continue
            is_exclude = tok.startswith("-")
            domain = tok[1:].strip() if is_exclude else tok
            if not domain:
                raise ParseError(
                    f"[{service_id}] 第 {line_no} 行 [MitM] hostname 包含无效排除项：{tok!r}"
                )
            hostnames.append(
                MitmHostname(
                    service_id=service_id,
                    service_name=service_name,
                    raw=f"-{domain}" if is_exclude else domain,
                    domain=domain,
                    is_exclude=is_exclude,
                    line_no=line_no,
                )
            )
    else:
        other_directives.append(
            RawSectionItem(
                service_id=service_id,
                service_name=service_name,
                section="MitM-Other",
                raw_line=line,
                line_no=line_no,
                comments=list(comments),
            )
        )


def parse_plugin(fetched: FetchedPlugin) -> ParsedPlugin:
    """解析单个 Loon 插件文本为结构化 ParsedPlugin 模型。"""
    sub = fetched.subscription
    plugin = ParsedPlugin(
        subscription=sub,
        source_type=fetched.source_type,
        resolved_source=fetched.resolved_source,
        sha256=fetched.sha256,
        display_source=fetched.display_source or fetched.resolved_source,
        resolved_base_display=fetched.resolved_base_display or fetched.resolved_source,
        source_fingerprint=fetched.source_fingerprint,
        has_sensitive_source=fetched.has_sensitive_source,
    )

    current_section: str | None = None
    pending_comments: list[str] = []

    lines = fetched.content.split("\n")
    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            pending_comments.clear()
            continue

        # 头部元数据 #!key = value
        m_meta = METADATA_RE.match(stripped)
        if m_meta:
            key = m_meta.group(1).strip().lower()
            val = m_meta.group(2).strip()
            plugin.raw_metadata_lines.append(stripped)
            if key == "source":
                plugin.source_restriction = val
            elif key == "select":
                plugin.select_directives.append(val)
            else:
                plugin.metadata[key] = val
            pending_comments.clear()
            continue

        if is_comment_line(stripped):
            pending_comments.append(stripped)
            continue

        m_sec = SECTION_RE.match(stripped)
        if m_sec:
            raw_sec_name = m_sec.group(1).strip()
            norm_key = re.sub(r"\s+", " ", raw_sec_name).lower()
            canonical = CANONICAL_SECTIONS.get(norm_key)
            if canonical is None:
                plugin.unknown_sections.append((raw_sec_name, line_no))
                current_section = f"__UNKNOWN__:{raw_sec_name}"
            else:
                current_section = canonical
            pending_comments.clear()
            continue

        if current_section is None:
            raise ParseError(f"[{sub.id}] 第 {line_no} 行出现在任意模块之外的非注释内容：{stripped}")

        if current_section.startswith("__UNKNOWN__:"):
            pending_comments.clear()
            continue

        if current_section == "Argument":
            plugin.arguments.append(
                _parse_argument_line(stripped, line_no, pending_comments, sub.id, sub.name)
            )
        elif current_section == "Rule":
            plugin.rules.append(
                _parse_rule_line(stripped, line_no, pending_comments, sub.id, sub.name)
            )
        elif current_section == "Rewrite":
            plugin.rewrites.append(
                _parse_rewrite_line(
                    stripped, line_no, pending_comments, sub.id, sub.name, plugin.diagnostics
                )
            )
        elif current_section == "Script":
            plugin.scripts.append(
                _parse_script_line(
                    stripped, line_no, pending_comments, sub.id, sub.name, plugin.diagnostics
                )
            )
        elif current_section == "MitM":
            _parse_mitm_line(
                stripped,
                line_no,
                pending_comments,
                sub.id,
                sub.name,
                plugin.mitm_hostnames,
                plugin.mitm_other_directives,
            )
        elif current_section == "Host":
            plugin.hosts.append(
                RawSectionItem(
                    service_id=sub.id,
                    service_name=sub.name,
                    section="Host",
                    raw_line=stripped,
                    line_no=line_no,
                    comments=list(pending_comments),
                )
            )
        elif current_section == "General":
            plugin.generals.append(
                RawSectionItem(
                    service_id=sub.id,
                    service_name=sub.name,
                    section="General",
                    raw_line=stripped,
                    line_no=line_no,
                    comments=list(pending_comments),
                )
            )
        elif current_section == "IP Rewrite":
            plugin.ip_rewrites.append(
                RawSectionItem(
                    service_id=sub.id,
                    service_name=sub.name,
                    section="IP Rewrite",
                    raw_line=stripped,
                    line_no=line_no,
                    comments=list(pending_comments),
                )
            )

        pending_comments.clear()

    # 标记哪些参数被 JS 对象语法 {${arg}} 引用
    js_obj_params: set[str] = set()
    for sc in plugin.scripts:
        js_obj_params.update(sc.object_arg_names)
    for arg in plugin.arguments:
        if arg.orig_name in js_obj_params:
            arg.used_in_js_object = True

    if plugin.select_directives:
        plugin.diagnostics.append(
            Diagnostic(
                level="warning",
                code="legacy_select_metadata",
                service_id=sub.id,
                message=f"插件包含 {len(plugin.select_directives)} 条旧版 `#!select` 元数据，合集不会拼接多插件的 `#!` 头部指令。",
            )
        )

    return plugin


def parse_loon_version(version_str: str) -> tuple[int, int, int, int]:
    """解析 Loon 版本字符串（如 `3.5.1(983)`）为可比较的 4 元组。"""
    m = re.match(r"^\s*(\d+)\.(\d+)\.(\d+)(?:\s*\(\s*(\d+)\s*\))?\s*$", version_str or "")
    if not m:
        return (0, 0, 0, 0)
    return (
        int(m.group(1)),
        int(m.group(2)),
        int(m.group(3)),
        int(m.group(4)) if m.group(4) else 0,
    )


def format_loon_version(ver: tuple[int, int, int, int]) -> str:
    """将版本元组格式化为标准 Loon 版本字符串。"""
    major, minor, patch, build = ver
    if build > 0:
        return f"{major}.{minor}.{patch}({build})"
    return f"{major}.{minor}.{patch}"


def highest_loon_version(versions: Iterable[str], fallback: str = "3.5.1(983)") -> str:
    """计算所有参与聚合插件所需的最高最低版本要求。"""
    best_tuple = parse_loon_version(fallback)
    best_str = fallback
    for raw in versions:
        if not raw:
            continue
        parsed = parse_loon_version(raw)
        if parsed > best_tuple:
            best_tuple = parsed
            best_str = format_loon_version(parsed)
    return best_str
