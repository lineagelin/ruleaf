r"""Loon 表达式与配置行的统一词法扫描器。

解析器（parser.py）、参数重写器（arguments.py）和校验器（validator.py）共用此模块，
保证对以下上下文的识别完全一致：
- 双引号字符串 `"..."`（支持转义，允许 `${var}` 模板展开）
- 单引号字符串 `'...'`（支持转义，允许 `${var}` 模板展开）
- 反引号原始字符串 `` `...` ``（逐字保留，不转义且绝不展开 `${var}`）
- 正则字面量 `/pattern/flags`（支持字符类 `[...]` 与 `\/` 转义，绝不展开 `${var}`）
- 圆括号 `()`、花括号 `{}`、方括号 `[]` 嵌套深度与闭合校验
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class LexSegment:
    """扫描出的单个词法片段。"""

    kind: str  # "code" | "double_quote" | "single_quote" | "backtick" | "regex"
    text: str
    start: int
    end: int


def preceded_by_regex_context(text: str, slash_idx: int) -> bool:
    """判断给定 `/` 之前（跳过空白）是否允许出现正则字面量。

    覆盖两类合法场景：
    1. 条件表达式中的 `~=` 或 `!~=` 之后（如 `${url} ~= /api/`）
    2. 动作参数列表中的 `(` 或 `,` 之后（如 `response.body.replace(/a/, "b")`）
    """
    j = slash_idx - 1
    while j >= 0 and text[j].isspace():
        j -= 1
    if j < 0:
        return False
    if j >= 1 and text[j - 1 : j + 1] == "~=":
        return True
    if text[j] in ("(", ","):
        # 排除 URL 中的 `://`（如 `https://...` 中前一个字符是 `:` 或 `/`）
        return True
    return False


def scan_loon_segments(text: str, *, allow_regex: bool = True) -> tuple[list[LexSegment], str | None]:
    """将 Loon 表达式切分为带上下文类型的片段列表，并检测未闭合字面量或括号。

    返回 `(segments, error_message)`；若语法闭合合法，`error_message` 为 `None`。
    """
    segments: list[LexSegment] = []
    n = len(text)
    i = 0
    code_start = 0
    stack: list[tuple[str, int]] = []
    matching = {")": "(", "}": "{", "]": "["}

    def _flush_code(end_idx: int) -> None:
        nonlocal code_start
        if end_idx > code_start:
            segments.append(LexSegment("code", text[code_start:end_idx], code_start, end_idx))

    while i < n:
        ch = text[i]

        # 1. 反引号原始字符串：逐字扫描至下一个反引号，不处理反斜杠转义、不展开 ${var}
        if ch == "`":
            _flush_code(i)
            start = i
            end = text.find("`", i + 1)
            if end < 0:
                return segments, "存在未闭合的反引号原始字符串 `` `...` ``"
            segments.append(LexSegment("backtick", text[start : end + 1], start, end + 1))
            i = end + 1
            code_start = i
            continue

        # 2. 双引号 / 单引号字符串：支持反斜杠转义
        if ch in ('"', "'"):
            _flush_code(i)
            quote = ch
            kind = "double_quote" if quote == '"' else "single_quote"
            start = i
            i += 1
            closed = False
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    closed = True
                    break
                i += 1
            if not closed:
                return segments, f"存在未闭合的字符串字面量（{quote}...{quote}）"
            segments.append(LexSegment(kind, text[start:i], start, i))
            code_start = i
            continue

        # 3. 正则字面量 `/pattern/flags`
        if allow_regex and ch == "/" and preceded_by_regex_context(text, i):
            _flush_code(i)
            start = i
            i += 1
            in_class = False
            closed = False
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == "[" and not in_class:
                    in_class = True
                    i += 1
                    continue
                if c == "]" and in_class:
                    in_class = False
                    i += 1
                    continue
                if c == "/" and not in_class:
                    i += 1
                    # 读取正则修饰符（如 i, g, m, s, u）
                    while i < n and text[i].isalpha():
                        i += 1
                    closed = True
                    break
                i += 1
            if not closed:
                return segments, "存在未闭合的正则表达式字面量 `/.../`"
            segments.append(LexSegment("regex", text[start:i], start, i))
            code_start = i
            continue

        # 4. 括号配对检查（仅在 code 片段中跟踪）
        if ch in ("(", "{", "["):
            stack.append((ch, i))
        elif ch in (")", "}", "]"):
            if not stack or stack[-1][0] != matching[ch]:
                return segments, f"存在多余或不匹配的闭合括号 `{ch}`"
            stack.pop()

        i += 1

    _flush_code(n)
    if stack:
        unclosed = stack[-1][0]
        return segments, f"存在未闭合的括号 `{unclosed}`"
    return segments, None


def split_top_level(text: str, sep: str = ",", *, allow_regex: bool = True) -> list[str]:
    """按顶层分隔符切分文本，统一跳过双引号、单引号、反引号原始字符串、正则及嵌套括号。"""
    segments, _ = scan_loon_segments(text, allow_regex=allow_regex)
    parts: list[str] = []
    buf: list[str] = []
    depth = 0

    for seg in segments:
        if seg.kind != "code":
            buf.append(seg.text)
            continue
        for ch in seg.text:
            if ch in ("(", "{", "["):
                depth += 1
                buf.append(ch)
            elif ch in (")", "}", "]"):
                if depth > 0:
                    depth -= 1
                buf.append(ch)
            elif ch == sep and depth == 0:
                parts.append("".join(buf))
                buf = []
            else:
                buf.append(ch)

    parts.append("".join(buf))
    return parts


def find_top_level_keyword(text: str, keyword: str, start: int = 0) -> int:
    """在顶层 code 片段中（不在任何引号、反引号、正则或括号内）按词边界查找关键字。"""
    segments, _ = scan_loon_segments(text, allow_regex=True)
    kw_lower = keyword.lower()
    kw_len = len(keyword)
    depth = 0
    n = len(text)

    for seg in segments:
        if seg.kind != "code":
            continue
        s = seg.text
        base = seg.start
        for idx, ch in enumerate(s):
            if ch in ("(", "{", "["):
                depth += 1
                continue
            if ch in (")", "}", "]"):
                if depth > 0:
                    depth -= 1
                continue
            abs_pos = base + idx
            if depth == 0 and abs_pos >= start:
                if idx + kw_len <= len(s) and s[idx : idx + kw_len].lower() == kw_lower:
                    before_ok = abs_pos == 0 or not (
                        text[abs_pos - 1].isalnum() or text[abs_pos - 1] in ("_", "-")
                    )
                    after_pos = abs_pos + kw_len
                    after_ok = after_pos >= n or not (
                        text[after_pos].isalnum() or text[after_pos] in ("_", "-")
                    )
                    if before_ok and after_ok:
                        return abs_pos
    return -1


def mask_non_code_segments(text: str) -> str:
    """将所有引号、反引号和正则片段替换为空格，仅保留顶层代码字符（位置一一对应）。"""
    segments, _ = scan_loon_segments(text, allow_regex=True)
    return "".join(seg.text if seg.kind == "code" else (" " * len(seg.text)) for seg in segments)
