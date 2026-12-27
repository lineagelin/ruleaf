"""本地与远程 Loon 插件获取模块。"""

from __future__ import annotations

import hashlib
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any

import requests

from .models import FetchedPlugin, FetchError, SubscriptionItem

MAX_PLUGIN_BYTES = 2 * 1024 * 1024  # 2 MiB
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 20
MAX_RETRIES = 3

_HTML_PREFIX_RE = re.compile(
    r"^\s*(?:<!doctype\s+html|<html\b|<head\b|<body\b|<title\b|<?xml\b)",
    re.IGNORECASE,
)
_SECTION_OR_META_RE = re.compile(
    r"^(?:#![A-Za-z0-9_]+\s*=|\[[A-Za-z0-9_ -]+\]\s*$)", re.MULTILINE
)


def is_remote_source(source: str) -> bool:
    """判断来源字符串是否为远程 URL。"""
    return "://" in source.strip().lower()


def sanitize_url(url: str, *, strip_query_marker: bool = False) -> str:
    """移除 URL 中的凭据、查询参数和片段，便于日志与注释整洁展示。"""
    if not is_remote_source(url):
        return url
    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname or ""
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        netloc = f"{hostname}:{parsed.port}" if parsed.port else hostname
        sanitized = urllib.parse.urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))
        if parsed.query and not strip_query_marker:
            return f"{sanitized}?<redacted>"
        return sanitized
    except Exception:
        return "<invalid-url>"


def compute_sha256(text: str) -> str:
    """对规范化后的 UTF-8 文本计算 SHA-256 摘要。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_plugin_text(raw_bytes: bytes, display_source: str) -> str:
    """解码 UTF-8 / UTF-8 BOM 并统一换行为 LF。"""
    if b"\x00" in raw_bytes:
        raise FetchError(f"插件内容包含二进制 NUL 字节，非有效文本插件：{display_source}")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FetchError(f"插件文件不是有效的 UTF-8 编码（{display_source}）：{exc}") from exc
    return text.replace("\r\n", "\n").replace("\r", "\n")


def validate_plugin_content(content: str, display_source: str) -> None:
    """校验内容是否为合法的 Loon 插件文本，拒绝 HTML 错误页与空文件。"""
    stripped = content.strip()
    if not stripped:
        raise FetchError(f"插件内容为空：{display_source}")
    if _HTML_PREFIX_RE.match(stripped):
        raise FetchError(f"目标返回的是 HTML/XML 页面而非 Loon 插件：{display_source}")
    if not _SECTION_OR_META_RE.search(content):
        raise FetchError(
            f"文件内容不包含有效的 Loon 元数据（#!）或配置模块（[...]），疑似无效插件：{display_source}"
        )


def fetch_local_plugin(
    sub: SubscriptionItem,
    repo_root: Path,
    aggregate_output_path: Path,
) -> FetchedPlugin:
    """读取仓库内的本地 .plugin 文件。"""
    raw_source = sub.source.strip()
    if Path(raw_source).is_absolute():
        raise FetchError(f"本地插件路径必须为相对于仓库根目录的路径，禁止绝对路径：{raw_source}")

    resolved_root = repo_root.resolve()
    candidate = (resolved_root / raw_source).resolve()

    if not candidate.is_relative_to(resolved_root):
        raise FetchError(f"检测到非法路径穿越，拒绝读取仓库外部文件：{raw_source}")
    if candidate == aggregate_output_path.resolve():
        raise FetchError(f"禁止递归读取最终生成的合集插件本身：{raw_source}")
    if not candidate.is_file():
        raise FetchError(f"本地插件文件不存在：{raw_source}")

    size = candidate.stat().st_size
    if size > MAX_PLUGIN_BYTES:
        raise FetchError(f"本地插件文件超出大小限制（{size} > {MAX_PLUGIN_BYTES} 字节）：{raw_source}")

    content = normalize_plugin_text(candidate.read_bytes(), raw_source)
    validate_plugin_content(content, raw_source)
    digest = compute_sha256(content)

    if sub.sha256 and digest != sub.sha256:
        raise FetchError(
            f"本地插件 `{sub.id}` SHA-256 校验失败：期望 {sub.sha256[:12]}，实际 {digest[:12]}"
        )

    rel_posix = candidate.relative_to(resolved_root).as_posix()
    return FetchedPlugin(
        subscription=sub,
        source_type="local",
        content=content,
        sha256=digest,
        resolved_source=rel_posix,
        display_source=rel_posix,
    )


def fetch_remote_plugin(
    sub: SubscriptionItem,
    *,
    session: Any | None = None,
    max_bytes: int = MAX_PLUGIN_BYTES,
    max_retries: int = MAX_RETRIES,
) -> FetchedPlugin:
    """通过 HTTPS 获取远程 Loon 插件，默认继承系统代理与环境变量代理。"""
    url = sub.source.strip()
    safe_display = sanitize_url(url)
    parsed = urllib.parse.urlsplit(url)

    if parsed.scheme.lower() != "https" or not (parsed.hostname or "").strip():
        raise FetchError(f"远程插件仅允许有效的 HTTPS 地址：{safe_display}")

    client = session if session is not None else requests.Session()
    if hasattr(client, "trust_env"):
        client.trust_env = True

    headers = {"User-Agent": "Ruleaf-Aggregator/1.0 (+https://github.com/lineagelin/ruleaf)"}
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            resp = client.get(
                url,
                headers=headers,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                verify=True,
                stream=True,
            )
            try:
                status = int(resp.status_code)
                if status >= 500:
                    raise requests.HTTPError(f"HTTP {status}")
                if status != 200:
                    raise FetchError(f"远程插件请求返回非 200 状态码（HTTP {status}）：{safe_display}")

                content_type = (resp.headers.get("Content-Type") or "").lower()
                if "text/html" in content_type or "application/xhtml" in content_type:
                    raise FetchError(
                        f"远程地址返回了 HTML 页面（Content-Type: {content_type}）：{safe_display}"
                    )

                final_url = getattr(resp, "url", None) or url
                if urllib.parse.urlsplit(final_url).scheme.lower() != "https":
                    raise FetchError(f"远程插件重定向到非 HTTPS 地址：{sanitize_url(final_url)}")

                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_content(chunk_size=16384):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise FetchError(f"远程插件下载体积超过限制（>{max_bytes} 字节）：{safe_display}")
                    chunks.append(chunk)
                raw_bytes = b"".join(chunks)
            finally:
                if hasattr(resp, "close"):
                    resp.close()

            content = normalize_plugin_text(raw_bytes, safe_display)
            validate_plugin_content(content, safe_display)
            digest = compute_sha256(content)

            if sub.sha256 and digest != sub.sha256:
                raise FetchError(
                    f"远程插件 `{sub.id}` SHA-256 校验失败：期望 {sub.sha256[:12]}，实际 {digest[:12]}"
                )

            resolved_base = sanitize_url(final_url, strip_query_marker=True)
            return FetchedPlugin(
                subscription=sub,
                source_type="remote",
                content=content,
                sha256=digest,
                resolved_source=resolved_base,
                display_source=safe_display,
            )
        except FetchError:
            raise
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(min(0.5 * attempt, 2.0))
                continue
            raise FetchError(
                f"下载远程插件 `{sub.id}` 失败（{safe_display}，已重试 {max_retries} 次）：{type(exc).__name__}"
            ) from exc

    raise FetchError(f"下载远程插件 `{sub.id}` 失败（{safe_display}）：{type(last_error).__name__}")


def fetch_plugin(
    sub: SubscriptionItem,
    *,
    repo_root: Path,
    aggregate_output_path: Path,
    session: Any | None = None,
) -> FetchedPlugin:
    """统一插件获取入口：自动分发本地插件与远程插件。"""
    if is_remote_source(sub.source):
        return fetch_remote_plugin(sub, session=session)
    return fetch_local_plugin(sub, repo_root, aggregate_output_path)
