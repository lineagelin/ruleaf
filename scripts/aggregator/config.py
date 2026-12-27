"""订阅清单（config/subscriptions.yaml）加载与校验。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from .models import (
    AggregateMeta,
    ConfigError,
    SubscriptionItem,
    SubscriptionsConfig,
)

VALID_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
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
    """加载并校验 config/subscriptions.yaml。"""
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

    resolved_root = repo_root.resolve()
    # 自动适配仓库中实际存在的合集图标格式（优先检测 .png，否则回退 .jpg）
    icon_ext = "png" if (resolved_root / "loon" / agg_id / f"{agg_id}.png").is_file() else "jpg"
    default_icon = f"{repo_raw_base}/loon/{agg_id}/{agg_id}.{icon_ext}"

    output_rel = _require_str(agg_raw, "output", "aggregate")
    resolved_output = (resolved_root / output_rel).resolve()
    if not resolved_output.is_relative_to(resolved_root):
        raise ConfigError(f"aggregate.output 不能指向仓库目录之外：{output_rel!r}")

    aggregate = AggregateMeta(
        id=agg_id,
        name=_require_str(agg_raw, "name", "aggregate"),
        description=_require_str(agg_raw, "description", "aggregate"),
        author=_require_str(agg_raw, "author", "aggregate"),
        homepage=_require_str(agg_raw, "homepage", "aggregate"),
        icon=_optional_str(agg_raw, "icon", default_icon),
        output=output_rel.replace("\\", "/"),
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

        source_val = _require_str(entry, "source", f"{ctx} ({sub_id})")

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

        sub = SubscriptionItem(
            id=sub_id,
            name=_require_str(entry, "name", f"{ctx} ({sub_id})"),
            source=source_val,
            enabled=_optional_bool(entry, "enabled", True, f"{ctx} ({sub_id})"),
            default_enabled=_optional_bool(entry, "default_enabled", True, f"{ctx} ({sub_id})"),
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
