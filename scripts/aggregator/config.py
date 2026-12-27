"""订阅清单（YAML）与来源锁定文件（JSON）读写与校验。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from .models import (
    AggregateMeta,
    ConfigError,
    MergedPlugin,
    SubscriptionItem,
    SubscriptionsConfig,
)

VALID_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
VALID_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
VALID_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
SENSITIVE_SECTIONS = {"Host", "General", "IP Rewrite", "MitM-Other"}


def _require_str(mapping: dict[str, Any], key: str, ctx: str) -> str:
    val = mapping.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ConfigError(f"{ctx} 缺少有效的字符串字段 `{key}`")
    return val.strip()


def _optional_str(mapping: dict[str, Any], key: str, default: str = "") -> str:
    val = mapping.get(key)
    if val is None:
        return default
    if not isinstance(val, str):
        raise ConfigError(f"字段 `{key}` 必须为字符串")
    return val.strip()


def _optional_bool(mapping: dict[str, Any], key: str, default: bool, ctx: str) -> bool:
    if key not in mapping or mapping[key] is None:
        return default
    val = mapping[key]
    if not isinstance(val, bool):
        raise ConfigError(f"{ctx} 的 `{key}` 必须为布尔值（true/false）")
    return val


def load_subscriptions_config(config_path: Path, repo_root: Path) -> SubscriptionsConfig:
    """加载并严格校验 config/subscriptions.yaml。"""
    if not config_path.is_file():
        raise ConfigError(f"订阅清单文件不存在：{config_path}")

    try:
        raw_text = config_path.read_text(encoding="utf-8-sig")
        data = yaml.safe_load(raw_text)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"解析订阅清单 YAML 失败：{exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError("订阅清单根节点必须为 YAML 映射对象")

    version = data.get("version")
    if version != 1:
        raise ConfigError(f"不支持的订阅清单版本：{version!r}（当前仅支持 version: 1）")

    agg_raw = data.get("aggregate")
    if not isinstance(agg_raw, dict):
        raise ConfigError("订阅清单缺少 `aggregate` 配置段")

    agg_id = _require_str(agg_raw, "id", "aggregate")
    if not VALID_ID_RE.match(agg_id):
        raise ConfigError(
            f"aggregate.id 非法：{agg_id!r}（仅允许小写字母开头，含小写字母、数字和下划线）"
        )

    repo_raw_base = _optional_str(
        agg_raw,
        "repo_raw_base",
        "https://raw.githubusercontent.com/lineagelin/ruleaf/main",
    ).rstrip("/")
    default_icon = f"{repo_raw_base}/loon/{agg_id}/{agg_id}.jpg"
    output_rel = _require_str(agg_raw, "output", "aggregate")
    private_output_rel = _optional_str(
        agg_raw, "private_output", f"local/{agg_id}/{agg_id}.plugin"
    )

    resolved_root = repo_root.resolve()
    for label, rel in (("aggregate.output", output_rel), ("aggregate.private_output", private_output_rel)):
        resolved_target = (resolved_root / rel).resolve()
        if not resolved_target.is_relative_to(resolved_root):
            raise ConfigError(f"{label} 不能指向仓库目录之外：{rel!r}")

    aggregate = AggregateMeta(
        id=agg_id,
        name=_require_str(agg_raw, "name", "aggregate"),
        description=_require_str(agg_raw, "description", "aggregate"),
        author=_require_str(agg_raw, "author", "aggregate"),
        homepage=_require_str(agg_raw, "homepage", "aggregate"),
        icon=_optional_str(agg_raw, "icon", default_icon),
        output=output_rel.replace("\\", "/"),
        private_output=private_output_rel.replace("\\", "/"),
        min_loon_version=_optional_str(agg_raw, "min_loon_version", "3.5.1(983)"),
        repo_raw_base=repo_raw_base,
    )

    subs_raw = data.get("subscriptions")
    if not isinstance(subs_raw, list):
        raise ConfigError("订阅清单缺少 `subscriptions` 列表")

    seen_ids: set[str] = set()
    subscriptions: list[SubscriptionItem] = []

    for idx, entry in enumerate(subs_raw, start=1):
        ctx = f"subscriptions[{idx}]"
        if not isinstance(entry, dict):
            raise ConfigError(f"{ctx} 必须为映射对象")

        sub_id = _require_str(entry, "id", ctx)
        if not VALID_ID_RE.match(sub_id):
            raise ConfigError(
                f"{ctx} 的 id 非法：{sub_id!r}（仅允许小写字母开头，包含小写字母、数字和下划线）"
            )
        if sub_id in seen_ids:
            raise ConfigError(f"发现重复的订阅 ID：`{sub_id}`")
        if sub_id == agg_id:
            raise ConfigError(f"订阅 ID 不能与合集 ID 相同：`{sub_id}`")
        seen_ids.add(sub_id)

        # source 与 source_env 互斥且必须二选一
        source_val = _optional_str(entry, "source", "")
        source_env_val = _optional_str(entry, "source_env", "")
        if source_val and source_env_val:
            raise ConfigError(f"{ctx} ({sub_id}) 不能同时指定 `source` 和 `source_env`")
        if not source_val and not source_env_val:
            raise ConfigError(f"{ctx} ({sub_id}) 必须指定 `source` 或 `source_env` 之一")
        if source_env_val and not VALID_ENV_NAME_RE.match(source_env_val):
            raise ConfigError(
                f"{ctx} ({sub_id}) 的 source_env 名称无效：{source_env_val!r}（需为大写字母、数字与下划线）"
            )

        sha256_val = entry.get("sha256")
        if sha256_val is not None:
            if not isinstance(sha256_val, str) or not VALID_SHA256_RE.match(sha256_val.strip()):
                raise ConfigError(f"{ctx} ({sub_id}) 的 sha256 格式无效（需为 64 位十六进制字符串）")
            sha256_val = sha256_val.strip().lower()

        commit_val = entry.get("commit")
        if commit_val is not None:
            if not isinstance(commit_val, str) or not commit_val.strip():
                raise ConfigError(f"{ctx} ({sub_id}) 的 commit 必须为非空字符串")
            commit_val = commit_val.strip()

        allow_sections_raw = entry.get("allow_sections") or []
        if not isinstance(allow_sections_raw, list) or not all(
            isinstance(x, str) for x in allow_sections_raw
        ):
            raise ConfigError(f"{ctx} ({sub_id}) 的 allow_sections 必须为字符串列表")
        allow_sections = []
        for sec in allow_sections_raw:
            norm = sec.strip()
            if norm not in SENSITIVE_SECTIONS:
                raise ConfigError(
                    f"{ctx} ({sub_id}) 的 allow_sections 包含未知模块：{norm!r}，"
                    f"允许值：{sorted(SENSITIVE_SECTIONS)}"
                )
            allow_sections.append(norm)

        arg_map_raw = entry.get("argument_map") or {}
        if not isinstance(arg_map_raw, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in arg_map_raw.items()
        ):
            raise ConfigError(f"{ctx} ({sub_id}) 的 argument_map 必须为字符串键值映射")

        is_private = _optional_bool(entry, "private", bool(source_env_val), f"{ctx} ({sub_id})")

        sub = SubscriptionItem(
            id=sub_id,
            name=_require_str(entry, "name", f"{ctx} ({sub_id})"),
            source=source_val,
            source_env=source_env_val,
            enabled=_optional_bool(entry, "enabled", True, f"{ctx} ({sub_id})"),
            default_enabled=_optional_bool(entry, "default_enabled", True, f"{ctx} ({sub_id})"),
            private=is_private,
            category=_optional_str(entry, "category", "其他"),
            author=_optional_str(entry, "author", ""),
            homepage=_optional_str(entry, "homepage", ""),
            description=_optional_str(entry, "description", ""),
            sha256=sha256_val,
            commit=commit_val,
            allow_sections=allow_sections,
            argument_map={k.strip(): v.strip() for k, v in arg_map_raw.items()},
            compatible_prefixed_args=_optional_bool(
                entry, "compatible_prefixed_args", False, f"{ctx} ({sub_id})"
            ),
        )
        subscriptions.append(sub)

    return SubscriptionsConfig(
        version=version,
        aggregate=aggregate,
        subscriptions=subscriptions,
        config_path=config_path,
    )


def check_publish_eligibility(
    config: SubscriptionsConfig,
    merged: MergedPlugin | None = None,
) -> tuple[bool, list[str]]:
    """检查私人订阅、敏感来源与运行凭据。"""
    blockers: list[str] = []
    for sub in config.subscriptions:
        if not sub.enabled:
            continue
        if sub.private or sub.source_env:
            blockers.append(f"{sub.name} ({sub.id}: 私人订阅)")

    if merged is not None:
        for svc in merged.services:
            if svc.has_sensitive_source and not svc.private:
                blockers.append(f"{svc.name} ({svc.id}: 来源或重定向 URL 含敏感参数)")
            if svc.has_sensitive_runtime_urls:
                blockers.append(f"{svc.name} ({svc.id}: 插件配置或脚本含敏感凭据，仅限本地私有构建)")

    # 去重保持顺序
    deduped: list[str] = []
    for item in blockers:
        if item not in deduped:
            deduped.append(item)
    return (len(deduped) == 0, deduped)


def load_lockfile(lock_path: Path) -> dict[str, Any] | None:
    """读取来源锁定文件，不存在则返回 None。"""
    if not lock_path.is_file():
        return None
    try:
        return json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"解析锁定文件失败（{lock_path}）：{exc}") from exc


def build_lockfile_data(merged: MergedPlugin) -> dict[str, Any]:
    """根据合并结果构造确定性锁定文件内容（不含易变时间戳与任何敏感凭据）。"""
    entries: dict[str, dict[str, Any]] = {}
    for svc in merged.services:
        item: dict[str, Any] = {
            "author": svc.author,
            "default_enabled": svc.default_enabled,
            "has_sensitive_runtime_content": svc.has_sensitive_runtime_urls,
            "has_sensitive_source": svc.has_sensitive_source,
            "id": svc.id,
            "loon_version": svc.loon_version,
            "name": svc.name,
            "private": svc.private,
            "resolved_base": svc.resolved_base_display,
            "scripts": list(svc.resolved_scripts),
            "scripts_fingerprint": svc.scripts_fingerprint,
            "sha256": svc.sha256,
            "source": svc.source,
            "source_fingerprint": svc.source_fingerprint,
            "source_type": svc.source_type,
            "upstream_date": svc.upstream_date,
        }
        if svc.commit:
            item["commit"] = svc.commit
        entries[svc.id] = item

    return {
        "version": 1,
        "aggregate_id": merged.aggregate.id,
        "min_loon_version": merged.min_loon_version,
        "note": "仅锁定 .plugin 文件摘要不等于锁定其引用的可变远程 JS；如需严格锁定，请固定到具体 Commit URL。私人或带参数来源均已脱敏，仅保留摘要指纹用于变更检测。",
        "subscriptions": entries,
    }


def serialize_lockfile(data: dict[str, Any]) -> str:
    """确定性 JSON 序列化，确保相同内容输出完全一致。"""
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def compare_lockfile(existing: dict[str, Any], current: dict[str, Any]) -> list[str]:
    """完整比较已有锁定文件与本次构建的差异，覆盖所有影响最终产物的字段。"""
    diffs: list[str] = []

    if existing.get("version") != current.get("version"):
        diffs.append(f"锁定文件版本变化：{existing.get('version')} -> {current.get('version')}")
    if existing.get("aggregate_id") != current.get("aggregate_id"):
        diffs.append(
            f"合集 ID 变化：{existing.get('aggregate_id')} -> {current.get('aggregate_id')}"
        )
    if existing.get("min_loon_version") != current.get("min_loon_version"):
        diffs.append(
            f"最低 Loon 版本要求变化：{existing.get('min_loon_version')} -> {current.get('min_loon_version')}"
        )

    old_subs = existing.get("subscriptions") or {}
    new_subs = current.get("subscriptions") or {}

    compared_fields = [
        ("sha256", "内容 SHA-256"),
        ("source", "展示来源"),
        ("source_fingerprint", "实际来源指纹"),
        ("source_type", "来源类型"),
        ("resolved_base", "重定向基准地址"),
        ("scripts", "脚本列表"),
        ("scripts_fingerprint", "脚本地址指纹"),
        ("private", "私人标记"),
        ("has_sensitive_source", "来源敏感状态"),
        ("has_sensitive_runtime_content", "运行时凭据状态"),
        ("default_enabled", "默认运行时开关"),
        ("loon_version", "插件最低 Loon 版本"),
        ("author", "作者"),
        ("name", "名称"),
        ("upstream_date", "上游日期"),
        ("commit", "固定 Commit"),
    ]

    all_ids = sorted(set(old_subs.keys()) | set(new_subs.keys()))
    for sid in all_ids:
        if sid not in old_subs:
            diffs.append(f"新增已启用订阅 `{sid}`（尚未写入锁定文件）")
            continue
        if sid not in new_subs:
            diffs.append(f"订阅 `{sid}` 已从当前启用列表移除")
            continue
        old_item = old_subs[sid]
        new_item = new_subs[sid]
        for field_key, label in compared_fields:
            old_val = old_item.get(field_key)
            new_val = new_item.get(field_key)
            if old_val != new_val:
                if field_key in ("sha256", "source_fingerprint", "scripts_fingerprint"):
                    old_s = str(old_val or "")[:12]
                    new_s = str(new_val or "")[:12]
                    diffs.append(f"订阅 `{sid}` {label} 发生变化：{old_s} -> {new_s}")
                else:
                    diffs.append(f"订阅 `{sid}` {label} 发生变化：{old_val!r} -> {new_val!r}")
    return diffs
