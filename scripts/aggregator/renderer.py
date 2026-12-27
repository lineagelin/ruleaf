"""确定性 Loon 合集插件渲染器、网站数据生成器、产物一致性检查与事务式提交。"""

from __future__ import annotations

import difflib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from .models import (
    AggregatorError,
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
    """渲染单条 [Script] 规则（完整保留参数顺序、运行时脚本路径与选项）。"""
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
    """将 MergedPlugin 确定性地渲染为标准 Loon .plugin 文本（注释来源均已脱敏）。"""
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
            # svc.homepage 与 svc.source 均已脱敏，绝不泄露敏感查询参数或环境变量值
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


def render_site_data_js(
    merged: MergedPlugin,
    *,
    publishable: bool,
) -> str:
    """只向网页提供展示与搜索所需的数据，私有合集不输出服务详情。"""
    agg = merged.aggregate
    payload = {
        "id": agg.id,
        "name": agg.name,
        "summary": agg.description,
        "version": merged.min_loon_version.replace("(", " (").replace("  (", " ("),
        "author": agg.author,
        "published": publishable,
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
        ] if publishable else [],
    }

    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "// 本文件由 scripts/build.py 根据 config/subscriptions.yaml 自动生成，请勿手动编辑。\n"
        f"window.RULEAF_AGGREGATE = {serialized};\n"
    )


def normalize_newlines(text: str) -> str:
    """将 Windows CRLF / CR 规范化为 LF，确保跨平台 Git 换行符兼容比较。"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _redact_text(text: str, secrets: list[str]) -> str:
    out = text
    for s in secrets:
        if s and len(s) >= 4:
            out = out.replace(s, "<redacted>")
    return out


def verify_artifacts_on_disk(
    expected_artifacts: list[tuple[str, Path, str]],
    *,
    secrets: list[str] | None = None,
    suppress_diff_labels: set[str] | None = None,
    max_diff_lines: int = 40,
) -> list[dict[str, Any]]:
    """逐一对比内存中重新生成的预期产物与磁盘上的实际文件（用于 --check）。

    绝不修改磁盘文件；兼容 Windows/Linux 换行符差异；
    对私有产物（`suppress_diff_labels`）禁止输出任何原始内容差异，防止凭据泄露至日志或报告。
    """
    mismatches: list[dict[str, Any]] = []
    secret_list = secrets or []
    suppressed = suppress_diff_labels or set()

    for label, path, expected_content in expected_artifacts:
        if not path.is_file():
            mismatches.append(
                {
                    "label": label,
                    "path": str(path),
                    "reason": "文件缺失（磁盘上不存在）",
                    "diff": "",
                }
            )
            continue

        try:
            actual_raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            mismatches.append(
                {
                    "label": label,
                    "path": str(path),
                    "reason": f"文件损坏或无法以 UTF-8 读取（{type(exc).__name__}）",
                    "diff": "",
                }
            )
            continue

        actual_norm = normalize_newlines(actual_raw)
        expected_norm = normalize_newlines(expected_content)
        if actual_norm != expected_norm:
            if label in suppressed:
                mismatches.append(
                    {
                        "label": label,
                        "path": str(path),
                        "reason": "私有产物内容与当前配置不一致（为防止凭据泄露已省略原始差异内容）",
                        "diff": "",
                    }
                )
                continue

            diff_lines = list(
                difflib.unified_diff(
                    actual_norm.splitlines(),
                    expected_norm.splitlines(),
                    fromfile=f"disk:{label}",
                    tofile=f"expected:{label}",
                    lineterm="",
                    n=2,
                )
            )
            if len(diff_lines) > max_diff_lines:
                diff_lines = diff_lines[:max_diff_lines] + [
                    f"...（diff 已截断，共 {len(diff_lines)} 行差异）"
                ]
            safe_diff = _redact_text("\n".join(diff_lines), secret_list)
            mismatches.append(
                {
                    "label": label,
                    "path": str(path),
                    "reason": "文件内容与当前订阅清单及构建结果不一致",
                    "diff": safe_diff,
                }
            )

    return mismatches


def _safe_replace(src: Path, dst: Path, retries: int = 5) -> None:
    """在 Windows 下对偶发文件占用执行短暂重试的 os.replace。"""
    for attempt in range(retries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt + 1 >= retries:
                raise
            time.sleep(0.05 * (attempt + 1))


class BuildLock:
    """基于排他创建文件锁的并发构建保护，防止并发构建交错写坏产物。"""

    def __init__(self, lock_file: Path, stale_seconds: int = 600) -> None:
        self.lock_file = lock_file
        self.stale_seconds = stale_seconds
        self._acquired = False

    def __enter__(self) -> "BuildLock":
        self.lock_file.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(str(self.lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                try:
                    os.write(fd, f"pid={os.getpid()}\n".encode("utf-8"))
                finally:
                    os.close(fd)
                self._acquired = True
                return self
            except FileExistsError:
                # 若锁文件已明显过期（例如上次进程异常中断遗留），安全清理一次
                try:
                    age = time.time() - self.lock_file.stat().st_mtime
                    if age > self.stale_seconds:
                        self.lock_file.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                raise AggregatorError(
                    f"检测到另一构建进程正在运行（构建锁：{self.lock_file}），请稍后重试或确认无并发任务后移除锁文件。"
                )
        raise AggregatorError(f"无法获取构建锁：{self.lock_file}")

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._acquired:
            try:
                self.lock_file.unlink(missing_ok=True)
            except OSError:
                pass
            self._acquired = False


def commit_artifacts_transaction(
    plan: list[tuple[str, Path, str]],
    *,
    replace_fn: Callable[[Path, Path], None] | None = None,
) -> dict[str, bool]:
    """多文件事务式提交：全部准备妥当后再逐一替换，任意一步失败即回滚所有已变更文件。

    说明：操作系统文件系统本身不提供跨多文件的内核级原子事务，此处采用
    「全量预写临时文件 -> 保留权限备份旧文件 -> 逐一替换 -> 失败按原存在性完整回滚」
    的工程级恢复机制；若回滚自身也失败，将保留备份文件并明确报错。
    """
    replacer = replace_fn or _safe_replace
    changed_map: dict[str, bool] = {}

    # 1. 过滤内容未变化的产物（避免无意义重复写入）
    pending: list[tuple[str, Path, str, bool]] = []
    for label, target, content in plan:
        existed = target.is_file()
        if existed:
            try:
                if normalize_newlines(target.read_text(encoding="utf-8")) == normalize_newlines(content):
                    changed_map[label] = False
                    continue
            except (OSError, UnicodeDecodeError):
                pass
        pending.append((label, target, content, existed))

    if not pending:
        return changed_map

    staged: list[tuple[str, Path, Path, Path | None, bool]] = []
    applied: list[tuple[str, Path, Path | None, bool]] = []

    try:
        # 2. 检查目标目录、预写全部临时文件，并为已存在目标创建保留权限的备份
        for label, target, content, existed in pending:
            target.parent.mkdir(parents=True, exist_ok=True)

            fd, tmp_name = tempfile.mkstemp(
                prefix=f".{target.name}.", suffix=".stage.tmp", dir=str(target.parent)
            )
            tmp_path = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)

            backup_path: Path | None = None
            if existed:
                shutil.copymode(target, tmp_path)
                bfd, bak_name = tempfile.mkstemp(
                    prefix=f".{target.name}.", suffix=".bak.tmp", dir=str(target.parent)
                )
                os.close(bfd)
                backup_path = Path(bak_name)
                shutil.copy2(target, backup_path)

            staged.append((label, target, tmp_path, backup_path, existed))

        # 3. 逐个替换目标文件
        for label, target, tmp_path, backup_path, existed in staged:
            replacer(tmp_path, target)
            applied.append((label, target, backup_path, existed))
            changed_map[label] = True

    except Exception as commit_exc:
        # 4. 任意一步失败：按逆序回滚所有已替换目标（恢复旧版本或删除首次新建的文件）
        rollback_errors: list[str] = []
        preserved_backups: set[Path] = set()

        for label, target, backup_path, existed in reversed(applied):
            try:
                if existed and backup_path is not None and backup_path.is_file():
                    _safe_replace(backup_path, target)
                elif not existed:
                    target.unlink(missing_ok=True)
            except Exception as rb_exc:
                if backup_path is not None:
                    preserved_backups.add(backup_path)
                rollback_errors.append(
                    f"`{label}` ({target}) 回滚失败：{rb_exc}（备份保留在 {backup_path}）"
                )

        # 仅清理本次事务自己创建的临时文件与未被保留的备份文件（绝不触碰其他用户文件）
        for _, _, tmp_path, backup_path, _ in staged:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            if backup_path is not None and backup_path not in preserved_backups:
                try:
                    backup_path.unlink(missing_ok=True)
                except OSError:
                    pass

        if rollback_errors:
            raise AggregatorError(
                f"提交产物失败（{commit_exc}），且部分文件回滚失败：" + "；".join(rollback_errors)
            ) from commit_exc
        raise AggregatorError(f"提交构建产物失败，已回滚所有变更：{commit_exc}") from commit_exc

    # 5. 全部替换成功：清理本次事务创建的备份文件
    for _, _, tmp_path, backup_path, _ in staged:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        if backup_path is not None:
            try:
                backup_path.unlink(missing_ok=True)
            except OSError:
                pass

    return changed_map


def atomic_write_text(path: Path, content: str) -> bool:
    """单文件原子写入（用于显式指定的 --report-json 等辅助文件）。"""
    result = commit_artifacts_transaction([(path.name, path, content)])
    return result.get(path.name, False)
