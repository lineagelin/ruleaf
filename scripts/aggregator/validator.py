"""聚合结果与 Loon 语法级校验模块。

除内部结构与参数引用完整性校验外，依据 Loon 3.5.1+ 官方规范与实测结果，增加：
- Rewrite v2 动作名称、适用阶段（request/response）与参数数量校验；
- request / response 阶段可用内置变量校验（禁止在 request 阶段引用 ${response.*}）；
- 条件表达式合法性校验（未闭合字符串/反引号/正则/括号、`as` 不可出现在 `||` 分支）；
- Script v2 事件类型、`with` 选项名与选项值类型校验；
- Rule 类型与策略合法性校验；
- 公开产物防敏感信息泄露校验。
"""

from __future__ import annotations

import re

from .arguments import (
    LEGACY_BRACE_VAR_RE,
    extract_capture_aliases,
    find_referenced_plugin_vars,
    find_referenced_vars,
)
from .lexer import mask_non_code_segments, scan_loon_segments, split_top_level
from .models import MergedPlugin, ValidationError
from .parser import (
    ARG_NAME_RE,
    NUMBER_LITERAL_RE,
    SECTION_RE,
    VALID_ARG_CONTROLS,
    VALID_ARG_TYPES,
    unquote,
)

INVALID_ENABLE_EXPR_RE = re.compile(r"(&&|\|\|)")
ACTION_CALL_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*\((.*)\)$", re.DOTALL)
VAR_ONLY_RE = re.compile(r"^\$\{([A-Za-z0-9_-]+)\}$")

# Loon 3.5.1+ Rewrite v2 官方动作目录：action_name -> (allowed_phases, min_args, max_args)
REWRITE_V2_ACTIONS: dict[str, tuple[set[str], int, int]] = {
    "reject": ({"request"}, 1, 3),
    "redirect": ({"request"}, 2, 2),
    "url.replace": ({"request"}, 1, 1),
    "request.header.set": ({"request"}, 2, 2),
    "request.header.add": ({"request"}, 2, 2),
    "request.header.del": ({"request"}, 1, 1),
    "request.header.replace": ({"request"}, 3, 3),
    "request.body.replace": ({"request"}, 2, 2),
    "request.json.replace": ({"request"}, 2, 2),
    "request.json.add": ({"request"}, 2, 2),
    "request.json.delete": ({"request"}, 1, 1),
    "request.json.jq": ({"request"}, 1, 1),
    "request.json.jq_file": ({"request"}, 1, 1),
    "response.header.set": ({"response"}, 2, 2),
    "response.header.add": ({"response"}, 2, 2),
    "response.header.del": ({"response"}, 1, 1),
    "response.header.replace": ({"response"}, 3, 3),
    "response.body.replace": ({"response"}, 2, 2),
    "response.body.mock": ({"response"}, 1, 3),
    "response.json.replace": ({"response"}, 2, 2),
    "response.json.add": ({"response"}, 2, 2),
    "response.json.delete": ({"response"}, 1, 1),
    "response.json.jq": ({"response"}, 1, 1),
    "response.json.jq_file": ({"response"}, 1, 1),
}

VALID_SCRIPT_V2_EVENTS = {"request", "response", "cron", "network-changed", "generic"}
VALID_SCRIPT_V2_WITH_OPTIONS = {
    "enable": "boolean",
    "requires_body": "boolean",
    "binary_body_mode": "boolean",
    "debug": "boolean",
    "timeout": "number",
    "tag": "string",
    "img_url": "string",
}

VALID_LOON_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "DOMAIN-REGEX",
    "DOMAIN-SET",
    "USER-AGENT",
    "URL-REGEX",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "GEOIP",
    "PROTOCOL",
    "DEST-PORT",
    "SRC-IP",
    "IN-PORT",
    "PROCESS-NAME",
    "AND",
    "OR",
    "NOT",
    "FINAL",
    "RULE-SET",
}

# Loon 官方插件 [Rule] 允许使用的内置策略（插件不支持任意自定义策略组名）
VALID_LOON_PLUGIN_POLICIES = {
    "DIRECT",
    "PROXY",
    "REJECT",
    "REJECT-IMG",
    "REJECT-DICT",
    "REJECT-ARRY",
    "REJECT-DROP",
    "REJECT-NO-DROP",
    "REJECT-200",
    "REJECT-TINYGIF",
}

_COND_TOKEN_RE = re.compile(
    r"""
    \s*(?:
        (?P<logic>&&|\|\|)
      | (?P<cmp>==|!=|!~=|~=|>=|<=|>|<)
      | (?P<bad_eq>=(?!=))
      | (?P<lparen>\()
      | (?P<rparen>\))
      | (?P<lbrack>\[)
      | (?P<rbrack>\])
      | (?P<comma>,)
      | (?P<var>\$\{[^}]+\})
      | (?P<num>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)
      | (?P<word>[A-Za-z_][A-Za-z0-9_]*)
      | (?P<other>\S)
    )
    """,
    re.VERBOSE,
)


def _tokenize_condition(condition: str) -> list[tuple[str, str]]:
    """基于统一词法片段将条件表达式切分为 (kind, text) token 序列。

    正确处理内部含单引号下标的内置变量（如 `${request.header['Content-Type']}`），
    以及双引号、单引号、反引号原始字符串和正则字面量。
    """
    segments, lex_err = scan_loon_segments(condition, allow_regex=True)
    if lex_err:
        raise ValidationError(lex_err)

    tokens: list[tuple[str, str]] = []
    seg_idx = 0
    num_segs = len(segments)

    while seg_idx < num_segs:
        seg = segments[seg_idx]
        if seg.kind in ("double_quote", "single_quote", "backtick"):
            tokens.append(("VAL", seg.text))
            seg_idx += 1
            continue
        if seg.kind == "regex":
            tokens.append(("REGEX", seg.text))
            seg_idx += 1
            continue

        pos = 0
        s = seg.text
        while pos < len(s):
            # 跳过空白
            while pos < len(s) and s[pos].isspace():
                pos += 1
            if pos >= len(s):
                break

            # 跨段识别 `${...}`（例如 `${request.header['X']}` 被单引号切分到多个片段）
            if s[pos : pos + 2] == "${":
                close_in_seg = s.find("}", pos + 2)
                if close_in_seg >= 0:
                    tokens.append(("VAL", s[pos : close_in_seg + 1]))
                    pos = close_in_seg + 1
                    continue
                # 向后续片段合并直到遇到闭合 `}`
                parts = [s[pos:]]
                closed = False
                seg_idx += 1
                while seg_idx < num_segs:
                    nxt = segments[seg_idx]
                    if nxt.kind == "code":
                        cpos = nxt.text.find("}")
                        if cpos >= 0:
                            parts.append(nxt.text[: cpos + 1])
                            tokens.append(("VAL", "".join(parts)))
                            s = nxt.text
                            pos = cpos + 1
                            closed = True
                            break
                    parts.append(nxt.text)
                    seg_idx += 1
                if not closed:
                    raise ValidationError("条件表达式存在未闭合的变量引用 `${...}`")
                continue

            m = _COND_TOKEN_RE.match(s, pos)
            if not m:
                break
            pos = m.end()
            kind = m.lastgroup
            val = m.group(kind) if kind else ""
            if not kind:
                continue
            if kind == "logic":
                tokens.append(("LOGIC", val))
            elif kind == "cmp":
                tokens.append(("CMP", val))
            elif kind == "bad_eq":
                raise ValidationError("条件表达式使用了非法单等号 `=`（应使用 `==`）")
            elif kind == "lparen":
                tokens.append(("LPAREN", val))
            elif kind == "rparen":
                tokens.append(("RPAREN", val))
            elif kind == "lbrack":
                tokens.append(("LBRACK", val))
            elif kind == "rbrack":
                tokens.append(("RBRACK", val))
            elif kind == "comma":
                tokens.append(("COMMA", val))
            elif kind in ("var", "num"):
                tokens.append(("VAL", val))
            elif kind == "word":
                wl = val.lower()
                if wl in ("true", "false", "null"):
                    tokens.append(("VAL", val))
                elif wl == "as":
                    tokens.append(("AS", val))
                elif wl in ("in", "contains"):
                    tokens.append(("CMP", val))
                else:
                    tokens.append(("IDENT", val))
            else:
                raise ValidationError(f"条件表达式包含无法识别的字符 `{val}`")

        seg_idx += 1
    return tokens


def _validate_condition_structure(condition: str) -> None:
    """校验条件表达式结构完整性（拒绝缺少左/右操作数、空括号、悬空逻辑运算符等）。"""
    tokens = _tokenize_condition(condition)
    if not tokens:
        raise ValidationError("条件表达式为空")

    # 递归/状态检查每个逻辑子句与括号组
    idx = 0
    n = len(tokens)

    def _expect_value() -> str:
        nonlocal idx
        if idx >= n:
            raise ValidationError("条件表达式缺少操作数")
        kind, val = tokens[idx]
        if kind in ("VAL", "REGEX"):
            idx += 1
            return kind
        if kind == "LBRACK":
            # 数组字面量 ["a", "b"]
            idx += 1
            expect_item = True
            while idx < n and tokens[idx][0] != "RBRACK":
                if not expect_item:
                    raise ValidationError("数组字面量中缺少逗号 `,`")
                _expect_value()
                expect_item = False
                if idx < n and tokens[idx][0] == "COMMA":
                    idx += 1
                    expect_item = True
            if idx >= n or tokens[idx][0] != "RBRACK":
                raise ValidationError("数组字面量缺少闭合 `]`")
            idx += 1
            return "ARRAY"
        raise ValidationError(f"条件表达式此处需要值或变量，但遇到 `{val}`")

    def _parse_expr() -> None:
        nonlocal idx
        _parse_atom()
        while idx < n and tokens[idx][0] == "LOGIC":
            idx += 1
            if idx >= n or tokens[idx][0] in ("LOGIC", "RPAREN"):
                raise ValidationError("逻辑运算符 `&&` / `||` 后缺少条件子句")
            _parse_atom()

    def _parse_atom() -> None:
        nonlocal idx
        if idx >= n:
            raise ValidationError("条件表达式不完整，缺少条件子句")
        kind, val = tokens[idx]
        if kind == "LPAREN":
            idx += 1
            if idx < n and tokens[idx][0] == "RPAREN":
                raise ValidationError("条件表达式包含空括号 `()`")
            _parse_expr()
            if idx >= n or tokens[idx][0] != "RPAREN":
                raise ValidationError("条件表达式缺少闭合括号 `)`")
            idx += 1
            return
        if kind in ("LOGIC", "CMP", "AS", "RPAREN", "RBRACK", "COMMA", "IDENT"):
            raise ValidationError(f"条件表达式起始位置非法：`{val}`")

        # 左值（变量或字面量）
        _expect_value()
        # 可选比较运算符 + 必须存在的右值
        if idx < n and tokens[idx][0] == "CMP":
            op = tokens[idx][1]
            idx += 1
            rhs_kind = _expect_value()
            if op in ("~=", "!~=") and rhs_kind not in ("REGEX", "VAL"):
                raise ValidationError(f"正则匹配运算符 `{op}` 右侧需要正则字面量或变量")
            # 可选捕获别名 `as <ident>`（仅紧跟正则匹配之后）
            if idx < n and tokens[idx][0] == "AS":
                if op not in ("~=", "!~="):
                    raise ValidationError("`as` 捕获别名只能紧跟在正则匹配条件之后")
                idx += 1
                if idx >= n or tokens[idx][0] != "IDENT":
                    raise ValidationError("`as` 后缺少有效的捕获别名标识符")
                idx += 1

    _parse_expr()
    if idx < n:
        raise ValidationError(f"条件表达式末尾存在多余或非法内容：`{tokens[idx][1]}`")


def _validate_condition_syntax(
    condition: str,
    phase: str,
    service_id: str,
    line_no: int,
    section: str,
) -> None:
    """校验 Rewrite/Script v2 的条件表达式闭合性、操作数完整性、阶段变量合法性与 `as` 位置。"""
    _, lex_err = scan_loon_segments(condition, allow_regex=True)
    if lex_err:
        raise ValidationError(f"[{service_id}] 第 {line_no} 行 [{section}] 条件表达式错误：{lex_err}")

    try:
        _validate_condition_structure(condition)
    except ValidationError as exc:
        raise ValidationError(f"[{service_id}] 第 {line_no} 行 [{section}] 条件表达式非法：{exc}") from exc

    # 1. `request` 阶段不得引用 `${response.*}` 变量
    if phase == "request":
        for var in find_referenced_vars(condition, include_builtins=True):
            if var.startswith("response.") or var == "response":
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [{section}] `request` 阶段不能引用响应变量 `${{{var}}}`"
                )

    # 2. 检测 `as <alias>` 是否出现在顶层 `||` 分支中（与 Loon 真实解析器保持一致）
    masked = mask_non_code_segments(condition)
    if "||" in masked and re.search(r"\bas\s+[A-Za-z_][A-Za-z0-9_]*\b", masked):
        # 检查是否存在任一 `||` 分支（包括括号内）包含 `as`
        if _has_as_inside_or(masked):
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [{section}] 正则捕获别名 `as` 不能出现在 `||` 逻辑分支中"
            )


def _has_as_inside_or(masked_expr: str) -> bool:
    """递归检查被括号包裹或顶层的 `||` 分支中是否包含 `as` 关键字。"""
    s = masked_expr.strip()
    if not s:
        return False

    # 剥离最外层整对括号
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        wraps = True
        for i, ch in enumerate(s):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i < len(s) - 1:
                    wraps = False
                    break
        if wraps and depth == 0:
            s = s[1:-1].strip()
        else:
            break

    # 按当前层 `||` 切分
    or_parts: list[str] = []
    depth = 0
    start = 0
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and s[i : i + 2] == "||":
            or_parts.append(s[start:i])
            i += 2
            start = i
            continue
        i += 1
    or_parts.append(s[start:])

    if len(or_parts) > 1:
        return any(re.search(r"\bas\s+[A-Za-z_][A-Za-z0-9_]*\b", p) for p in or_parts)

    # 否则继续检查括号子表达式
    depth = 0
    sub_start = -1
    for idx, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                sub_start = idx
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0 and sub_start >= 0:
                if _has_as_inside_or(s[sub_start : idx + 1]):
                    return True
                sub_start = -1
    return False


def _validate_rewrite_actions(
    actions_str: str,
    phase: str,
    service_id: str,
    line_no: int,
) -> None:
    """校验 Rewrite v2 动作链中每一项动作的名称、适用阶段、括号闭合与参数数量。"""
    _, lex_err = scan_loon_segments(actions_str, allow_regex=True)
    if lex_err:
        raise ValidationError(f"[{service_id}] 第 {line_no} 行 [Rewrite] 动作语法错误：{lex_err}")

    action_parts = split_top_level(actions_str, "|", allow_regex=True)
    for raw_act in action_parts:
        act = raw_act.strip()
        if not act:
            raise ValidationError(f"[{service_id}] 第 {line_no} 行 [Rewrite] 动作链存在空动作")

        m = ACTION_CALL_RE.match(act)
        if not m:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Rewrite] 无效的动作调用语法（需为 `action(...)`）：{act}"
            )
        name = m.group(1)
        args_body = m.group(2).strip()

        spec = REWRITE_V2_ACTIONS.get(name)
        if spec is None:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Rewrite] 使用了目标版本不支持或不存在的动作 `{name}`"
            )

        allowed_phases, min_args, max_args = spec
        if phase not in allowed_phases:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Rewrite] 动作 `{name}` 不能用于 `{phase}` 阶段"
            )

        arg_list = [a.strip() for a in split_top_level(args_body, ",", allow_regex=True)] if args_body else []
        if len(arg_list) < min_args or len(arg_list) > max_args:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Rewrite] 动作 `{name}` 参数数量不正确："
                f"需要 {min_args}..{max_args} 个，实际 {len(arg_list)} 个"
            )

        # reject 的第一个参数必须为数字状态码或参数变量
        if name == "reject" and arg_list:
            first_arg = arg_list[0]
            if not (first_arg.isdigit() or VAR_ONLY_RE.match(first_arg)):
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [Rewrite] 动作 `reject` 的状态码参数必须为整数：{first_arg!r}"
                )

        if phase == "request":
            for var in find_referenced_vars(args_body, include_builtins=True):
                if var.startswith("response.") or var == "response":
                    raise ValidationError(
                        f"[{service_id}] 第 {line_no} 行 [Rewrite] `request` 阶段动作不能引用 `${{{var}}}`"
                    )


def _validate_script_v2_with_options(
    with_options: list[tuple[str, str]],
    arg_types: dict[str, str],
    service_id: str,
    line_no: int,
) -> None:
    """校验 Script v2 `with` 选项名称与类型合法性。"""
    seen_opts: set[str] = set()
    for k, v in with_options:
        kl = k.lower()
        if kl in seen_opts:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Script] `with` 子句存在重复选项 `{k}`"
            )
        seen_opts.add(kl)

        expected_type = VALID_SCRIPT_V2_WITH_OPTIONS.get(kl)
        if expected_type is None:
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Script] `with` 子句包含 Loon 不支持的选项 `{k}`"
            )

        if kl == "enable" and INVALID_ENABLE_EXPR_RE.search(v):
            raise ValidationError(
                f"[{service_id}] 第 {line_no} 行 [Script] `with enable=` 包含 Loon 不支持的复合表达式：{v}"
            )

        m_var = VAR_ONLY_RE.match(v.strip())
        if m_var:
            ref_name = m_var.group(1)
            ref_type = arg_types.get(ref_name)
            if ref_type is None:
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [Script] 选项 `{k}` 引用了未定义的参数 `${{{ref_name}}}`"
                )
            if expected_type in ("boolean", "number") and ref_type != expected_type:
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [Script] 选项 `{k}` 需要 `{expected_type}` 类型，"
                    f"但参数 `${{{ref_name}}}` 类型为 `{ref_type}`"
                )
            continue

        if expected_type == "boolean":
            if unquote(v).strip().lower() not in ("true", "false"):
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [Script] 布尔选项 `{k}` 的值必须为 true/false 或布尔参数：{v!r}"
                )
        elif expected_type == "number":
            raw_num = unquote(v).strip()
            if not NUMBER_LITERAL_RE.match(raw_num) or float(raw_num) <= 0:
                raise ValidationError(
                    f"[{service_id}] 第 {line_no} 行 [Script] 数值选项 `{k}` 必须为正数：{v!r}"
                )


def validate_merged(merged: MergedPlugin) -> None:
    """对合并后的 MergedPlugin 执行完整的结构级与 Loon 语法级严格校验。"""
    arg_types: dict[str, str] = {}

    # 1. 校验 [Argument] 定义无重复且命名/控件/类型合法
    for arg in merged.arguments:
        if not ARG_NAME_RE.match(arg.final_name):
            raise ValidationError(
                f"合并后的参数名非法：`{arg.final_name}`（来源：{arg.service_id}）"
            )
        if arg.final_name in arg_types:
            raise ValidationError(
                f"合并后的 [Argument] 存在重复参数名：`{arg.final_name}`（来源：{arg.service_id}）"
            )
        if arg.control not in VALID_ARG_CONTROLS:
            raise ValidationError(
                f"参数 `{arg.final_name}` 使用了不支持的控件类型：{arg.control!r}"
            )
        if arg.value_type is not None and arg.value_type not in VALID_ARG_TYPES:
            raise ValidationError(
                f"参数 `{arg.final_name}` 使用了不支持的值类型：{arg.value_type!r}"
            )
        inferred = arg.value_type or ("boolean" if arg.control == "switch" else "string")
        arg_types[arg.final_name] = inferred

    declared_args = set(arg_types.keys())

    # 2. 校验 [Rule] 类型与插件内置策略合法性
    for rule in merged.rules:
        if rule.rule_type.upper() not in VALID_LOON_RULE_TYPES:
            raise ValidationError(
                f"[{rule.service_id}] 第 {rule.line_no} 行 [Rule] 使用了不支持的规则类型：`{rule.rule_type}`"
            )
        policy_upper = rule.policy.strip().upper()
        if not policy_upper:
            raise ValidationError(
                f"[{rule.service_id}] 第 {rule.line_no} 行 [Rule] 缺少有效策略"
            )
        if policy_upper not in VALID_LOON_PLUGIN_POLICIES:
            raise ValidationError(
                f"[{rule.service_id}] 第 {rule.line_no} 行 [Rule] 使用了 Loon 插件不支持的策略：`{rule.policy}`"
                f"（插件仅支持 {sorted(VALID_LOON_PLUGIN_POLICIES)}，或省略策略默认使用 DIRECT）"
            )

    # 3. 校验 [Rewrite] 条件、动作及参数引用（严格忽略反引号与正则内的字面量）
    for rw in merged.rewrites:
        if rw.syntax_version == "v2":
            _validate_condition_syntax(rw.condition, rw.phase, rw.service_id, rw.line_no, "Rewrite")
            _validate_rewrite_actions(rw.actions, rw.phase, rw.service_id, rw.line_no)
            aliases = extract_capture_aliases(rw.condition)
            refs = find_referenced_plugin_vars(rw.condition, capture_aliases=aliases)
            refs += find_referenced_plugin_vars(rw.actions, capture_aliases=aliases)
        else:
            refs = find_referenced_plugin_vars(rw.raw_line)
        for ref in refs:
            if ref not in declared_args:
                raise ValidationError(
                    f"[{rw.service_id}] 第 {rw.line_no} 行 [Rewrite] 引用了未定义的参数 `${{{ref}}}`"
                )

    # 4. 校验 [Script] 事件类型、条件、with 选项、对象参数与引用完整性
    for sc in merged.scripts:
        if not sc.resolved_script_path:
            raise ValidationError(f"[{sc.service_id}] 第 {sc.line_no} 行 [Script] 缺少脚本路径")
        if sc.syntax_version == "v2":
            if sc.event_type not in VALID_SCRIPT_V2_EVENTS:
                raise ValidationError(
                    f"[{sc.service_id}] 第 {sc.line_no} 行 [Script] 使用了不支持的事件类型：`{sc.event_type}`"
                )
            if sc.event_type in ("request", "response"):
                _validate_condition_syntax(
                    sc.condition, sc.event_type, sc.service_id, sc.line_no, "Script"
                )
            _validate_script_v2_with_options(sc.with_options, arg_types, sc.service_id, sc.line_no)

            aliases = extract_capture_aliases(sc.condition) if sc.condition else set()
            refs: list[str] = []
            if sc.condition:
                refs.extend(find_referenced_plugin_vars(sc.condition, capture_aliases=aliases))
            if sc.cron_expr:
                refs.extend(find_referenced_plugin_vars(sc.cron_expr, capture_aliases=aliases))
            if sc.script_arg_kind == "object":
                if ":" in sc.script_arg_raw:
                    raise ValidationError(
                        f"[{sc.service_id}] 第 {sc.line_no} 行 [Script] 对象参数包含 Loon 不支持的键名映射语法：{sc.script_arg_raw}"
                    )
                refs.extend(sc.object_arg_names)
            elif sc.script_arg_kind == "string":
                refs.extend(find_referenced_plugin_vars(sc.script_arg_raw, capture_aliases=aliases))
            for _, v in sc.with_options:
                refs.extend(find_referenced_plugin_vars(v, capture_aliases=aliases))
            for ref in refs:
                if ref not in declared_args:
                    raise ValidationError(
                        f"[{sc.service_id}] 第 {sc.line_no} 行 [Script] 引用了未定义的参数 `${{{ref}}}`"
                    )
        else:
            for k, v in sc.with_options:
                if k.lower() == "script-path":
                    continue
                for ref in find_referenced_plugin_vars(v):
                    if ref not in declared_args:
                        raise ValidationError(
                            f"[{sc.service_id}] 第 {sc.line_no} 行旧版 [Script] 引用了未定义的参数 `${{{ref}}}`"
                        )
                if k.lower() == "enable":
                    for m in LEGACY_BRACE_VAR_RE.finditer(v):
                        ref = m.group(1)
                        if ref not in declared_args:
                            raise ValidationError(
                                f"[{sc.service_id}] 第 {sc.line_no} 行旧版 [Script] `enable=` 引用了未定义的参数 `{{{ref}}}`"
                            )

    # 5. 校验 [MitM] 禁止全局通配符 `*`
    for mh in merged.mitm_hostnames:
        if mh.domain.strip() == "*":
            raise ValidationError(
                f"[{mh.service_id}] 第 {mh.line_no} 行 [MitM] 禁止使用全局通配符 `*` 扩大解密范围"
            )


def validate_rendered_text(rendered: str) -> None:
    """对最终渲染出的 .plugin 文本进行输出级检查（无重复模块、无空模块、无 #!source）。"""
    seen_sections: set[str] = set()
    current_section: str | None = None
    current_count = 0

    for line_no, raw_line in enumerate(rendered.split("\n"), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith("#!source"):
            raise ValidationError(f"生成的合集不应包含 `#!source` 头（第 {line_no} 行）")
        if stripped.startswith("#!") or stripped.startswith("#") or stripped.startswith("//"):
            continue
        m_sec = SECTION_RE.match(stripped)
        if m_sec:
            if current_section is not None and current_count == 0:
                raise ValidationError(f"生成的合集包含空模块：[{current_section}]")
            sec_name = m_sec.group(1).strip()
            sec_key = sec_name.lower()
            if sec_key in seen_sections:
                raise ValidationError(f"生成的合集出现重复模块：[{sec_name}]（第 {line_no} 行）")
            seen_sections.add(sec_key)
            current_section = sec_name
            current_count = 0
            continue
        if current_section is not None:
            current_count += 1

    if current_section is not None and current_count == 0:
        raise ValidationError(f"生成的合集包含空模块：[{current_section}]")


def validate_no_secret_leakage(artifacts: dict[str, str], secret_values: list[str]) -> None:
    """防泄露门禁：确保任何敏感凭据或查询参数值都不会出现在公开生成产物中。"""
    active_secrets = [s for s in secret_values if s and len(s) >= 4]
    if not active_secrets:
        return
    for name, content in artifacts.items():
        for secret in active_secrets:
            if secret in content:
                raise ValidationError(
                    f"安全拦截：检测到公开产物 `{name}` 中包含敏感凭据片段，已中止写入（具体内容已脱敏）。"
                )
