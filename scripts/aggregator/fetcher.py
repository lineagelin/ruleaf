"""本地与远程 Loon 插件安全获取、脱敏与内容寻址缓存模块。"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import socket
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import requests

from .models import ConfigError, FetchedPlugin, FetchError, SubscriptionItem

MAX_PLUGIN_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_REDIRECTS = 5
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 20
MAX_RETRIES = 3

# CGNAT 网段 100.64.0.0/10
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata.goog",
    "instance-data",
    "metadata",
}
_HTML_PREFIX_RE = re.compile(
    r"^\s*(?:<!doctype\s+html|<html\b|<head\b|<body\b|<title\b|<?xml\b)",
    re.IGNORECASE,
)
_SECTION_OR_META_RE = re.compile(
    r"^(?:#![A-Za-z0-9_]+\s*=|\[[A-Za-z0-9_ -]+\]\s*$)", re.MULTILINE
)
# 识别可能含凭据或私密参数的查询键名
_SENSITIVE_QUERY_KEYS = {
    "token",
    "access_token",
    "auth",
    "authorization",
    "key",
    "apikey",
    "api_key",
    "secret",
    "sig",
    "signature",
    "sign",
    "password",
    "passwd",
    "pwd",
    "cookie",
    "session",
    "sid",
    "credential",
    "code",
    "jwt",
    "bearer",
    "private_token",
}

# 识别脚本参数、复写、元数据等内联文本中的硬编码凭据（跳过 ${var} 模板占位符与布尔开关）
_INLINE_CREDENTIAL_KV_RE = re.compile(
    r"(?i)(?:^|[\s&;,\"'({\[])"
    r"(access_?token|refresh_?token|private_?token|auth_?token|api_?key|client_?secret|app_?secret|session_?(?:id|key)|token|secret|password|passwd|pwd|authorization|cookie)"
    r"\s*[:=]\s*"
    r"(?!\$\{)(?!true\b)(?!false\b)(?!null\b)([A-Za-z0-9._~+/=-]{3,})"
)
_INLINE_AUTH_HEADER_RE = re.compile(r"(?i)\b(?:Bearer|Basic)\s+(?!\$\{)([A-Za-z0-9._~+/=-]{6,})")
_INLINE_KNOWN_SECRET_RE = re.compile(
    r"\b(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})"
)
_EMBEDDED_URL_RE = re.compile(r"https?://[^\s\"'`<>)\]}]+", re.IGNORECASE)

# 常见的敏感参数名 / HTTP Header 名 / JSON 字段名（用于结合实际值识别硬编码凭据）
_SENSITIVE_KEY_EXACT = {
    "token",
    "access_token",
    "refresh_token",
    "auth_token",
    "private_token",
    "id_token",
    "csrf_token",
    "xsrf_token",
    "authorization",
    "proxy_authorization",
    "cookie",
    "set_cookie",
    "api_key",
    "apikey",
    "x_api_key",
    "x_auth_token",
    "x_access_token",
    "x_token",
    "x_secret",
    "secret",
    "client_secret",
    "app_secret",
    "password",
    "passwd",
    "pwd",
    "session",
    "session_id",
    "session_key",
    "credential",
    "credentials",
    "bearer",
}
_SENSITIVE_KEY_SUFFIXES = (
    "_token",
    "_apikey",
    "_api_key",
    "_secret",
    "_password",
    "_passwd",
    "_cookie",
    "_authorization",
    "_auth",
    "_credential",
    "_session_id",
    "_session_key",
    "_session",
)
_DYNAMIC_VAR_RE = re.compile(r"\$\{[^}]+\}|\{[A-Za-z0-9_-]+\}")
_ACTION_CALL_SIMPLE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*\((.*)\)$", re.DOTALL)


def is_sensitive_key_name(key: str) -> bool:
    """判断参数名、HTTP Header 名或 JSON 字段名是否属于常见凭据字段（支持驼峰与下划线/短横线命名）。"""
    cleaned = key.strip().strip("\"'`")
    if not cleaned:
        return False
    # 针对 JSON 路径（如 data.auth.accessToken）取末段和整段共同判断
    leaf = cleaned.rsplit(".", 1)[-1]
    for candidate in (cleaned, leaf):
        # 先拆分驼峰命名再转小写（如 accessToken -> access_token，CSRFToken -> csrf_token，sessionId -> session_id）
        snake = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", candidate)
        snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", snake)
        norm = re.sub(r"[^a-z0-9]+", "_", snake.lower()).strip("_")
        if not norm:
            continue
        if norm in _SENSITIVE_KEY_EXACT:
            return True
        if norm.endswith(_SENSITIVE_KEY_SUFFIXES):
            return True
    return False


def is_hardcoded_secret_value(raw_val: str) -> bool:
    """判断值是否为硬编码的非空静态凭据（排除空值、null、布尔值与动态变量占位符）。"""
    s = raw_val.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'", "`"):
        s = s[1:-1]
    s = s.strip()
    if not s:
        return False
    if s.lower() in ("null", "none", "true", "false", "undefined"):
        return False
    if _DYNAMIC_VAR_RE.search(s):
        return False
    return True


def extract_sensitive_values_from_rewrite_actions(actions_str: str) -> list[str]:
    """检查 Rewrite v2 动作中的 Header / JSON 键名与实际值，提取硬编码凭据。"""
    from .lexer import split_top_level
    from .parser import unquote

    secrets: list[str] = []
    if not actions_str or not actions_str.strip():
        return secrets

    for raw_act in split_top_level(actions_str, "|", allow_regex=True):
        act = raw_act.strip()
        m = _ACTION_CALL_SIMPLE_RE.match(act)
        if not m:
            continue
        name = m.group(1).lower()
        body = m.group(2).strip()
        if not body:
            continue
        args = [a.strip() for a in split_top_level(body, ",", allow_regex=True)]

        # request/response.header.set(name, val) / add(name, val) / json.replace(path, val) / json.add(path, val)
        if name in (
            "request.header.set",
            "request.header.add",
            "response.header.set",
            "response.header.add",
            "request.json.replace",
            "request.json.add",
            "response.json.replace",
            "response.json.add",
        ) and len(args) >= 2:
            key_name = unquote(args[0])
            if is_sensitive_key_name(key_name) and is_hardcoded_secret_value(args[1]):
                secrets.append(unquote(args[1]).strip())
        # request/response.header.replace(name, regex, replacement)
        elif name in ("request.header.replace", "response.header.replace") and len(args) >= 3:
            key_name = unquote(args[0])
            if is_sensitive_key_name(key_name) and is_hardcoded_secret_value(args[2]):
                secrets.append(unquote(args[2]).strip())

    return secrets


def extract_sensitive_values_from_legacy_rewrite(raw_line: str) -> list[str]:
    """检查旧版 Rewrite 的 header-add / header-replace 指令中是否含硬编码敏感 Header 值。"""
    m = re.search(
        r"\b(?:header-add|request-header-add|response-header-add|header-replace-or-add)\s+([A-Za-z0-9_-]+)\s+(.+)$",
        raw_line.strip(),
        re.IGNORECASE,
    )
    if not m:
        return []
    header_name = m.group(1).strip()
    header_val = m.group(2).strip()
    if is_sensitive_key_name(header_name) and is_hardcoded_secret_value(header_val):
        return [header_val.strip("\"'")]
    return []


def detect_sensitive_inline_content(text: str) -> bool:
    """检测脚本参数、复写或元数据文本中是否包含硬编码凭据、Token 或带凭据 URL。"""
    if not text or not text.strip():
        return False
    if _INLINE_CREDENTIAL_KV_RE.search(text):
        return True
    if _INLINE_AUTH_HEADER_RE.search(text):
        return True
    if _INLINE_KNOWN_SECRET_RE.search(text):
        return True
    for m in _EMBEDDED_URL_RE.finditer(text):
        if script_url_has_sensitive_parts(m.group(0)):
            return True
    return False


def extract_sensitive_values_from_text(text: str) -> list[str]:
    """提取文本中检测到的敏感凭据值，用于脱敏日志与公开产物防泄露校验。"""
    values: list[str] = []
    if not text:
        return values
    for m in _INLINE_CREDENTIAL_KV_RE.finditer(text):
        val = m.group(2).strip()
        if len(val) >= 4:
            values.append(val)
    for m in _INLINE_AUTH_HEADER_RE.finditer(text):
        val = m.group(1).strip()
        if len(val) >= 4:
            values.append(val)
    for m in _INLINE_KNOWN_SECRET_RE.finditer(text):
        values.append(m.group(1))
    for m in _EMBEDDED_URL_RE.finditer(text):
        u = m.group(0)
        if script_url_has_sensitive_parts(u):
            parsed = urllib.parse.urlsplit(u)
            if parsed.password and len(parsed.password) >= 4:
                values.append(parsed.password)
            for _, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
                if len(v) >= 4:
                    values.append(v)
    return values


def redact_private_url_path(url: str) -> str:
    """对私人订阅 URL 隐藏路径、查询参数和凭据，仅保留 scheme + host + /<private>。"""
    if not is_remote_source(url):
        return "<private>"
    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname or "remote"
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        netloc = f"{hostname}:{parsed.port}" if parsed.port else hostname
        return f"{parsed.scheme}://{netloc}/<private>"
    except Exception:
        return "<private>"


def is_remote_source(source: str) -> bool:
    """判断来源字符串是否为远程 URL。"""
    lower = source.strip().lower()
    return "://" in lower


def url_has_sensitive_parts(url: str) -> bool:
    """检测 URL 是否包含凭据（userinfo）或任意查询参数（尤其是敏感 Token/Key）。"""
    if not is_remote_source(url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
    except Exception:
        return True
    if parsed.username or parsed.password:
        return True
    if parsed.query:
        # 任何查询参数在订阅/脚本 URL 中都可能承载 token/signature/private key
        pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if not pairs:
            return True
        for k, _ in pairs:
            kl = k.strip().lower()
            if kl in _SENSITIVE_QUERY_KEYS or any(
                hint in kl for hint in ("token", "key", "secret", "auth", "pass", "sig", "cookie", "session")
            ):
                return True
        # 即便是普通 query 参数，对 .plugin 订阅地址也按可能含私密参数处理
        return True
    return False


def script_url_has_sensitive_parts(url: str) -> bool:
    """检测脚本 URL 是否包含凭据或敏感认证查询参数（如 token/key/auth/sig 等）。"""
    if not is_remote_source(url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
    except Exception:
        return True
    if parsed.username or parsed.password:
        return True
    if parsed.query:
        pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        for k, _ in pairs:
            kl = k.strip().lower()
            if kl in _SENSITIVE_QUERY_KEYS or any(
                hint in kl for hint in ("token", "key", "secret", "auth", "pass", "sig", "cookie", "session")
            ):
                return True
    return False


def sanitize_url(url: str, *, strip_query_marker: bool = False) -> str:
    """脱敏 URL：移除凭据、查询参数和片段，绝不在日志或公开产物中泄露敏感参数。"""
    if not is_remote_source(url):
        return url
    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname or ""
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        netloc = f"{hostname}:{parsed.port}" if parsed.port else hostname
        sanitized = urllib.parse.urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))
        if (parsed.query or parsed.username or parsed.password) and not strip_query_marker:
            return f"{sanitized}?<redacted>" if parsed.query else sanitized
        return sanitized
    except Exception:
        return "<invalid-url>"


def compute_sha256(text: str) -> str:
    """对规范化后的 UTF-8 文本计算 SHA-256 摘要。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def resolve_subscription_source(sub: SubscriptionItem) -> tuple[str, str, bool]:
    """解析订阅的真实来源与安全展示来源。

    返回 `(actual_source, display_source, is_from_env)`。
    注意：仅应对已启用（enabled=True）的订阅调用；禁用订阅不得要求环境变量存在。
    """
    if sub.source_env:
        env_val = os.environ.get(sub.source_env, "").strip()
        if not env_val:
            raise ConfigError(
                f"已启用订阅 `{sub.id}` 依赖环境变量 `{sub.source_env}`，但该环境变量未设置或为空。"
            )
        # 展示地址绝不暴露环境变量里的实际 URL 或敏感参数
        if is_remote_source(env_val):
            parsed = urllib.parse.urlsplit(env_val)
            host_hint = parsed.hostname or "remote"
            display = f"env:{sub.source_env} ({parsed.scheme}://{host_hint}/<private>)"
        else:
            display = f"env:{sub.source_env}"
        return env_val, display, True

    actual = sub.source.strip()
    if sub.private and is_remote_source(actual):
        parsed = urllib.parse.urlsplit(actual)
        host_hint = parsed.hostname or "remote"
        display = f"{parsed.scheme}://{host_hint}/<private>"
    elif is_remote_source(actual):
        display = sanitize_url(actual)
    else:
        display = actual
    return actual, display, False


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """判断 IP 是否属于本机、内网、链路本地（含云元数据）或保留网段。"""
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return True
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NET:
        return True
    return False


def has_proxy_configured() -> bool:
    """检测当前环境变量或操作系统是否配置了代理。"""
    for env_key in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        if os.environ.get(env_key):
            return True
    try:
        proxies = urllib.request.getproxies()
        return bool(proxies.get("https") or proxies.get("http") or proxies.get("all"))
    except Exception:
        return False


def validate_remote_url(url: str, *, resolve_dns: bool = True) -> bool:
    """校验远程 URL 仅使用 HTTPS，且不指向本机、内网、IPv6 私有或云元数据地址。

    返回 `proxy_active`（布尔值），指示本次是否处于代理环境。
    无论是否存在代理，都会严格校验协议、受限主机名以及字面量 IPv4/IPv6 地址。
    """
    parsed = urllib.parse.urlsplit(url)
    safe = sanitize_url(url)

    if parsed.scheme.lower() != "https":
        raise FetchError(f"远程插件仅允许使用 HTTPS 协议：{safe}")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise FetchError(f"远程插件 URL 缺少有效主机名：{safe}")

    if (
        hostname in _BLOCKED_HOSTNAMES
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
        or hostname.endswith(".localhost")
        or hostname.endswith(".localdomain")
    ):
        raise FetchError(f"拒绝访问受限主机地址：{safe}")

    # 1. 无论是否配置代理，始终拦截字面量 IPv4 / IPv6 受限地址
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise FetchError(f"拒绝访问本机、内网或保留 IP 地址：{safe}")
        return has_proxy_configured()

    # 2. 拦截十进制/八进制/十六进制变形 IP（如 2130706433 = 127.0.0.1）
    if hostname.isdigit():
        try:
            int_ip = ipaddress.IPv4Address(int(hostname))
            if _is_forbidden_ip(int_ip):
                raise FetchError(f"拒绝访问变形本机/内网 IP 地址：{safe}")
        except ValueError:
            raise FetchError(f"无效的数字主机名：{safe}")

    proxy_active = has_proxy_configured()

    # 3. 无代理时强制解析 IPv4 + IPv6 DNS 并拦截任何受限目标 IP
    #    有代理时远程域名由代理侧解析（本地可能无外网 DNS 或返回 Fake-IP 198.18.0.0/15），
    #    但仍执行严格主机名与字面量 IP 检查，并向调用方报告 proxy_active 边界说明。
    if resolve_dns and not proxy_active:
        try:
            infos = socket.getaddrinfo(
                hostname, parsed.port or 443, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM
            )
        except socket.gaierror as exc:
            raise FetchError(f"域名解析失败（{safe}）：{exc}") from exc

        for info in infos:
            addr_str = info[4][0]
            try:
                resolved_ip = ipaddress.ip_address(addr_str)
            except ValueError:
                continue
            if _is_forbidden_ip(resolved_ip):
                raise FetchError(f"远程域名解析到受限内网/本机/保留地址，已拒绝访问：{safe}")

    return proxy_active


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


def cache_entry_paths(cache_dir: Path, sub_id: str, sha256: str) -> tuple[Path, Path]:
    """返回内容寻址缓存的内容路径与元数据路径：`<cache_dir>/<sub_id>/<sha256>.plugin`。"""
    sub_dir = cache_dir / sub_id
    return sub_dir / f"{sha256.lower()}.plugin", sub_dir / f"{sha256.lower()}.meta.json"


def prepare_cache_artifact_entries(
    cache_dir: Path, fetched: FetchedPlugin
) -> list[tuple[str, Path, str]]:
    """生成待纳入统一事务提交的内容寻址缓存文件与元数据条目。

    将缓存 `.plugin` 与 `.meta.json` 和正式产物纳入同一个 `commit_artifacts_transaction()`，
    同时实现两项保障：
    1. 若已有缓存 `.plugin` 损坏（内容与预期不一致），事务会自动原子修复；
    2. 若后续正式产物提交失败，已更新的 `.meta.json`（如仅重定向地址变化但 SHA-256 相同）
       会随正式产物一并回滚，确保旧版本仍可通过 `--check --offline`。
    """
    if fetched.source_type != "remote" or not fetched.pending_cache_commit:
        return []

    plugin_path, meta_path = cache_entry_paths(cache_dir, fetched.subscription.id, fetched.sha256)
    meta = {
        "id": fetched.subscription.id,
        "sha256": fetched.sha256,
        "display_source": fetched.display_source,
        "resolved_base_display": fetched.resolved_base_display,
        "cache_base_url": fetched.cache_base_url or fetched.resolved_source,
        "has_sensitive_source": bool(fetched.has_sensitive_source),
        "source_fingerprint": fetched.source_fingerprint,
    }
    meta_text = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return [
        (f"cache:{fetched.subscription.id}:{fetched.sha256[:12]}.plugin", plugin_path, fetched.content),
        (f"cache:{fetched.subscription.id}:{fetched.sha256[:12]}.meta.json", meta_path, meta_text),
    ]


def commit_plugin_cache(cache_dir: Path, fetched: FetchedPlugin) -> None:
    """原子提交或自愈内容寻址缓存条目。

    - 若对应 SHA-256 缓存文件已存在，会重新读取并校验其内容摘要；
      如果发现磁盘缓存已损坏或被篡改，将使用本次验证通过的新内容原子修复。
    - 仅在缓存目录（已被 .gitignore 忽略）元数据中记录 `cache_base_url` 与
      `has_sensitive_source`，确保离线构建与在线构建的相对脚本解析及发布资格完全一致。
    """
    if fetched.source_type != "remote" or not fetched.pending_cache_commit:
        return
    plugin_path, meta_path = cache_entry_paths(cache_dir, fetched.subscription.id, fetched.sha256)
    plugin_path.parent.mkdir(parents=True, exist_ok=True)

    need_write_plugin = True
    if plugin_path.is_file():
        try:
            existing_text = normalize_plugin_text(
                plugin_path.read_bytes(), f"cache:{fetched.subscription.id}"
            )
            if compute_sha256(existing_text) == fetched.sha256:
                need_write_plugin = False
        except (OSError, FetchError):
            need_write_plugin = True

    if need_write_plugin:
        tmp_plugin = plugin_path.parent / f".{fetched.sha256}.plugin.tmp"
        tmp_plugin.write_text(fetched.content, encoding="utf-8", newline="\n")
        os.replace(tmp_plugin, plugin_path)

    meta = {
        "id": fetched.subscription.id,
        "sha256": fetched.sha256,
        "display_source": fetched.display_source,
        "resolved_base_display": fetched.resolved_base_display,
        "cache_base_url": fetched.cache_base_url or fetched.resolved_source,
        "has_sensitive_source": bool(fetched.has_sensitive_source),
        "source_fingerprint": fetched.source_fingerprint,
    }
    meta_text = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    need_write_meta = True
    if meta_path.is_file():
        try:
            if meta_path.read_text(encoding="utf-8") == meta_text:
                need_write_meta = False
        except (OSError, UnicodeDecodeError):
            need_write_meta = True
    if need_write_meta:
        tmp_meta = meta_path.parent / f".{fetched.sha256}.meta.tmp"
        tmp_meta.write_text(meta_text, encoding="utf-8", newline="\n")
        os.replace(tmp_meta, meta_path)


def fetch_local_plugin(
    sub: SubscriptionItem,
    repo_root: Path,
    aggregate_output_path: Path,
    *,
    actual_source: str | None = None,
    display_source: str | None = None,
    private_output_path: Path | None = None,
) -> FetchedPlugin:
    """安全读取仓库内的本地 .plugin 文件。"""
    raw_source = (actual_source if actual_source is not None else sub.source).strip()
    shown = display_source if display_source is not None else raw_source

    if Path(raw_source).is_absolute():
        raise FetchError(f"本地插件路径必须为相对于仓库根目录的路径，禁止绝对路径：{shown}")

    resolved_root = repo_root.resolve()
    candidate = (resolved_root / raw_source).resolve()

    if not candidate.is_relative_to(resolved_root):
        raise FetchError(f"检测到非法路径穿越，拒绝读取仓库外部文件：{shown}")

    if candidate == aggregate_output_path.resolve():
        raise FetchError(f"禁止递归读取最终生成的合集插件本身：{shown}")
    if private_output_path is not None and candidate == private_output_path.resolve():
        raise FetchError(f"禁止递归读取私有合集产物本身：{shown}")

    if not candidate.is_file():
        raise FetchError(f"本地插件文件不存在：{shown}")

    size = candidate.stat().st_size
    if size > MAX_PLUGIN_BYTES:
        raise FetchError(f"本地插件文件超出大小限制（{size} > {MAX_PLUGIN_BYTES} 字节）：{shown}")

    raw_bytes = candidate.read_bytes()
    content = normalize_plugin_text(raw_bytes, shown)
    validate_plugin_content(content, shown)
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
        display_source=shown if sub.source_env else rel_posix,
        resolved_base_display=rel_posix,
        source_fingerprint=compute_sha256(f"local:{rel_posix}"),
        has_sensitive_source=False,
        from_cache=False,
        pending_cache_commit=False,
    )


def fetch_remote_plugin(
    sub: SubscriptionItem,
    *,
    actual_url: str | None = None,
    display_source: str | None = None,
    session: Any | None = None,
    cache_dir: Path | None = None,
    offline: bool = False,
    expected_lock_sha256: str | None = None,
    expected_lock_base: str | None = None,
    expected_lock_sensitive: bool = False,
    resolve_dns: bool = True,
    max_bytes: int = MAX_PLUGIN_BYTES,
    max_redirects: int = MAX_REDIRECTS,
    max_retries: int = MAX_RETRIES,
) -> FetchedPlugin:
    """安全获取远程 HTTPS Loon 插件（或离线读取经 SHA-256 校验的内容寻址缓存）。

    重要：本函数绝不在此阶段写入或覆盖本地缓存；调用方必须在校验通过后、
    事务提交正式产物之前调用 `commit_plugin_cache()`。
    """
    target_url = (actual_url if actual_url is not None else sub.source).strip()
    is_private_sub = bool(sub.private or sub.source_env)
    safe_display = display_source if display_source is not None else (
        redact_private_url_path(target_url) if is_private_sub else sanitize_url(target_url)
    )
    initial_sensitive = url_has_sensitive_parts(target_url) or is_private_sub
    src_fingerprint = compute_sha256(target_url) if target_url else ""

    if offline:
        expected_sha = (sub.sha256 or expected_lock_sha256 or "").lower()
        if not expected_sha:
            raise FetchError(
                f"离线模式下订阅 `{sub.id}` 缺少可校验的 SHA-256（请在锁定文件或 YAML 中提供）"
            )
        if cache_dir is None:
            raise FetchError(f"离线模式下未配置缓存目录，无法读取远程订阅 `{sub.id}`")

        ca_plugin, ca_meta = cache_entry_paths(cache_dir, sub.id, expected_sha)
        legacy_flat = cache_dir / f"{sub.id}.plugin"
        chosen_path: Path | None = None
        cached_meta: dict[str, Any] = {}

        if ca_plugin.is_file():
            chosen_path = ca_plugin
            if ca_meta.is_file():
                try:
                    cached_meta = json.loads(ca_meta.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    raise FetchError(f"离线缓存元数据损坏（{sub.id}）：{exc}") from exc
        elif legacy_flat.is_file():
            chosen_path = legacy_flat
        else:
            raise FetchError(
                f"离线模式下未找到订阅 `{sub.id}` 对应版本（{expected_sha[:12]}）的本地缓存：{ca_plugin}"
            )

        raw_bytes = chosen_path.read_bytes()
        content = normalize_plugin_text(raw_bytes, f"cache:{sub.id}@{expected_sha[:12]}")
        validate_plugin_content(content, f"cache:{sub.id}@{expected_sha[:12]}")
        digest = compute_sha256(content)
        if digest != expected_sha:
            raise FetchError(
                f"离线缓存 `{sub.id}` 校验失败（内容已损坏或版本不匹配）：期望 {expected_sha[:12]}，实际 {digest[:12]}"
            )

        # 离线构建同时恢复持久化的敏感状态与重定向基准地址，确保与在线构建发布资格完全一致
        persisted_sensitive = bool(cached_meta.get("has_sensitive_source")) or bool(
            expected_lock_sensitive
        )
        final_sensitive = initial_sensitive or persisted_sensitive

        public_base_display = (
            cached_meta.get("resolved_base_display")
            or expected_lock_base
            or (
                redact_private_url_path(target_url)
                if is_private_sub
                else sanitize_url(target_url, strip_query_marker=True)
            )
        )
        runtime_base = (
            cached_meta.get("cache_base_url")
            or (sanitize_url(target_url, strip_query_marker=True) if target_url else "")
            or public_base_display
        )
        return FetchedPlugin(
            subscription=sub,
            source_type="remote",
            content=content,
            sha256=digest,
            resolved_source=runtime_base,
            display_source=safe_display,
            resolved_base_display=public_base_display,
            cache_base_url=runtime_base,
            source_fingerprint=src_fingerprint or str(cached_meta.get("source_fingerprint", "")),
            has_sensitive_source=final_sensitive,
            from_cache=True,
            pending_cache_commit=False,
        )

    proxy_active = validate_remote_url(target_url, resolve_dns=resolve_dns)

    client = session if session is not None else requests.Session()
    if hasattr(client, "trust_env"):
        client.trust_env = True

    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            final_url, raw_bytes, hop_proxy = _download_with_safe_redirects(
                client,
                target_url,
                resolve_dns=resolve_dns,
                max_bytes=max_bytes,
                max_redirects=max_redirects,
            )
            proxy_active = proxy_active or hop_proxy
            final_sensitive = initial_sensitive or url_has_sensitive_parts(final_url)
            # 运行时相对脚本解析使用去 query/凭据后的真实最终路径；
            # 写入公开锁文件的 resolved_base_display 对私人订阅额外隐藏路径，防止路径内凭据泄露。
            final_base_for_runtime = sanitize_url(final_url, strip_query_marker=True)
            final_base_for_public = (
                redact_private_url_path(final_url) if is_private_sub else final_base_for_runtime
            )

            content = normalize_plugin_text(raw_bytes, safe_display)
            validate_plugin_content(content, safe_display)
            digest = compute_sha256(content)

            if sub.sha256 and digest != sub.sha256:
                raise FetchError(
                    f"远程插件 `{sub.id}` SHA-256 校验失败：期望 {sub.sha256[:12]}，实际 {digest[:12]}"
                )

            return FetchedPlugin(
                subscription=sub,
                source_type="remote",
                content=content,
                sha256=digest,
                resolved_source=final_base_for_runtime,
                display_source=safe_display,
                resolved_base_display=final_base_for_public,
                cache_base_url=final_base_for_runtime,
                source_fingerprint=src_fingerprint,
                has_sensitive_source=final_sensitive,
                from_cache=False,
                pending_cache_commit=True,
                proxy_used=proxy_active,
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


def _download_with_safe_redirects(
    client: Any,
    start_url: str,
    *,
    resolve_dns: bool,
    max_bytes: int,
    max_redirects: int,
) -> tuple[str, bytes, bool]:
    """手动跟踪重定向并逐跳检查协议、目标主机与响应大小。"""
    current_url = start_url
    headers = {"User-Agent": "Ruleaf-Aggregator/1.0 (+https://github.com/lineagelin/ruleaf)"}
    any_proxy = False

    for hop in range(max_redirects + 1):
        any_proxy = validate_remote_url(current_url, resolve_dns=resolve_dns) or any_proxy
        safe_current = sanitize_url(current_url)

        resp = client.get(
            current_url,
            headers=headers,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            verify=True,
            allow_redirects=False,
            stream=True,
        )
        try:
            status = int(resp.status_code)
            if status in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location") or resp.headers.get("location")
                if not location:
                    raise FetchError(f"远程响应返回重定向 {status} 但缺少 Location 头：{safe_current}")
                if hop >= max_redirects:
                    raise FetchError(f"重定向次数超过上限（{max_redirects} 次）：{safe_current}")
                current_url = urllib.parse.urljoin(current_url, location.strip())
                continue

            if status >= 500:
                raise requests.HTTPError(f"HTTP {status}")
            if status != 200:
                raise FetchError(f"远程插件请求返回非 200 状态码（HTTP {status}）：{safe_current}")

            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in content_type or "application/xhtml" in content_type:
                raise FetchError(f"远程地址返回了 HTML 页面（Content-Type: {content_type}）：{safe_current}")

            content_length = resp.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > max_bytes:
                        raise FetchError(
                            f"远程插件超出大小限制（{content_length} > {max_bytes} 字节）：{safe_current}"
                        )
                except ValueError:
                    pass

            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_content(chunk_size=16384):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise FetchError(f"远程插件下载体积超过限制（>{max_bytes} 字节）：{safe_current}")
                chunks.append(chunk)

            return current_url, b"".join(chunks), any_proxy
        finally:
            if hasattr(resp, "close"):
                resp.close()

    raise FetchError(f"重定向次数超过上限：{sanitize_url(start_url)}")


def fetch_plugin(
    sub: SubscriptionItem,
    *,
    repo_root: Path,
    aggregate_output_path: Path,
    private_output_path: Path | None = None,
    session: Any | None = None,
    cache_dir: Path | None = None,
    offline: bool = False,
    expected_lock_sha256: str | None = None,
    expected_lock_base: str | None = None,
    expected_lock_source_type: str | None = None,
    expected_lock_sensitive: bool = False,
    resolve_dns: bool = True,
) -> FetchedPlugin:
    """统一插件获取入口：支持 source 与 source_env，并自动分发本地/远程与离线缓存。"""
    if offline and sub.source_env and not os.environ.get(sub.source_env, "").strip():
        if expected_lock_source_type == "remote" and (sub.sha256 or expected_lock_sha256):
            return fetch_remote_plugin(
                sub,
                actual_url="",
                display_source=f"env:{sub.source_env}",
                session=session,
                cache_dir=cache_dir,
                offline=True,
                expected_lock_sha256=expected_lock_sha256,
                expected_lock_base=expected_lock_base,
                expected_lock_sensitive=expected_lock_sensitive,
                resolve_dns=resolve_dns,
            )

    actual_source, display_source, _ = resolve_subscription_source(sub)
    if is_remote_source(actual_source):
        return fetch_remote_plugin(
            sub,
            actual_url=actual_source,
            display_source=display_source,
            session=session,
            cache_dir=cache_dir,
            offline=offline,
            expected_lock_sha256=expected_lock_sha256,
            expected_lock_base=expected_lock_base,
            expected_lock_sensitive=expected_lock_sensitive,
            resolve_dns=resolve_dns,
        )
    return fetch_local_plugin(
        sub,
        repo_root,
        aggregate_output_path,
        actual_source=actual_source,
        display_source=display_source,
        private_output_path=private_output_path,
    )
