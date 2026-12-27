"""配置加载、安全获取（本地/远程/离线/SSRF/路径穿越/HTML拒绝）测试。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.config import load_subscriptions_config  # noqa: E402
from aggregator.fetcher import (  # noqa: E402
    cache_entry_paths,
    commit_plugin_cache,
    compute_sha256,
    fetch_local_plugin,
    fetch_remote_plugin,
    sanitize_url,
    validate_remote_url,
)
from aggregator.models import ConfigError, FetchError, SubscriptionItem  # noqa: E402


class FakeResponse:
    """模拟 requests.Response，支持流式读取与状态码/重定向控制。"""

    def __init__(
        self,
        status_code: int = 200,
        body: bytes = b"",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.closed = False

    def iter_content(self, chunk_size: int = 16384):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i : i + chunk_size]

    def close(self) -> None:
        self.closed = True


class FakeSession:
    """模拟 requests.Session，按 URL 返回预设响应或抛出网络异常。"""

    def __init__(self, responses: dict[str, Any]) -> None:
        self.responses = responses
        self.trust_env = True
        self.calls: list[str] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(url)
        item = self.responses[url]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, list):
            nxt = item.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        return item


def test_duplicate_subscription_id_rejected(tmp_path: Path) -> None:
    """测试 21：重复订阅 ID 必须报错。"""
    cfg_file = tmp_path / "subscriptions.yaml"
    cfg_file.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: dup
    name: 服务A
    source: a.plugin
  - id: dup
    name: 服务B
    source: b.plugin
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="重复的订阅 ID"):
        load_subscriptions_config(cfg_file, tmp_path)


def test_path_traversal_and_recursive_output_read_rejected(tmp_path: Path) -> None:
    """测试 22：路径穿越、绝对路径以及递归读取合集自身均被拒绝。"""
    output_path = tmp_path / "loon" / "ruleaf" / "ruleaf.plugin"
    output_path.parent.mkdir(parents=True)
    output_path.write_text("#!name = Self\n[MitM]\nhostname = a.com\n", encoding="utf-8")

    # 路径穿越
    sub_traversal = SubscriptionItem(id="bad", name="越权", source="../outside.plugin")
    with pytest.raises(FetchError, match="路径穿越"):
        fetch_local_plugin(sub_traversal, tmp_path, output_path)

    # 绝对路径
    sub_abs = SubscriptionItem(id="abs", name="绝对路径", source=str(output_path))
    with pytest.raises(FetchError, match="禁止绝对路径"):
        fetch_local_plugin(sub_abs, tmp_path, output_path)

    # 递归读取最终合集输出本身
    sub_self = SubscriptionItem(id="selfref", name="自引用", source="loon/ruleaf/ruleaf.plugin")
    with pytest.raises(FetchError, match="禁止递归读取"):
        fetch_local_plugin(sub_self, tmp_path, output_path)


def test_local_utf8_bom_and_crlf_normalization(tmp_path: Path) -> None:
    """本地读取正确处理 UTF-8 BOM 与 Windows CRLF 换行。"""
    plugin_file = tmp_path / "sample.plugin"
    raw = "\ufeff#!name = BOM样本\r\n[MitM]\r\nhostname = bom.example.com\r\n"
    plugin_file.write_bytes(raw.encode("utf-8"))

    sub = SubscriptionItem(id="bom", name="BOM样本", source="sample.plugin")
    fetched = fetch_local_plugin(sub, tmp_path, tmp_path / "out.plugin")
    assert fetched.content.startswith("#!name = BOM样本\n")
    assert "\r" not in fetched.content
    assert "\ufeff" not in fetched.content


def test_mock_remote_plugin_fetch(tmp_path: Path) -> None:
    """测试 3：模拟远程插件正常获取并写入缓存。"""
    url = "https://raw.githubusercontent.com/org/repo/main/demo.plugin"
    body = b"#!name = RemoteDemo\n[MitM]\nhostname = remote.example.com\n"
    session = FakeSession({url: FakeResponse(200, body, {"Content-Type": "text/plain"})})
    sub = SubscriptionItem(id="remote_demo", name="远程示例", source=url)

    cache_dir = tmp_path / "cache"
    fetched = fetch_remote_plugin(
        sub,
        session=session,
        cache_dir=cache_dir,
        resolve_dns=False,
    )
    assert fetched.source_type == "remote"
    assert "remote.example.com" in fetched.content
    # 获取阶段不直接写入缓存，验证后由 commit_plugin_cache 提交内容寻址缓存
    ca_plugin, ca_meta = cache_entry_paths(cache_dir, "remote_demo", fetched.sha256)
    assert not ca_plugin.exists()
    commit_plugin_cache(cache_dir, fetched)
    assert ca_plugin.is_file()
    assert ca_meta.is_file()

    # 离线模式可通过校验后的缓存读取
    offline_fetched = fetch_remote_plugin(
        sub,
        cache_dir=cache_dir,
        offline=True,
        expected_lock_sha256=fetched.sha256,
    )
    assert offline_fetched.from_cache is True
    assert offline_fetched.sha256 == fetched.sha256


def test_remote_http_error_and_secret_query_redacted() -> None:
    """测试 15：HTTP 下载失败、网络重试失败，且错误日志不泄露 URL 敏感参数。"""
    url_404 = "https://example.com/private.plugin?token=SUPER_SECRET_TOKEN_123"
    session = FakeSession({url_404: FakeResponse(404, b"Not Found")})
    sub = SubscriptionItem(id="fail404", name="失败插件", source=url_404)

    with pytest.raises(FetchError) as exc_info:
        fetch_remote_plugin(sub, session=session, resolve_dns=False)
    msg = str(exc_info.value)
    assert "HTTP 404" in msg
    assert "SUPER_SECRET_TOKEN_123" not in msg
    assert "<redacted>" in msg

    # 连接异常重试耗尽
    url_conn = "https://example.com/flaky.plugin?key=SECRET_KEY_XYZ"
    flaky_session = FakeSession(
        {
            url_conn: [
                requests.ConnectionError("boom1"),
                requests.ConnectionError("boom2"),
            ]
        }
    )
    sub_conn = SubscriptionItem(id="flaky", name="波动插件", source=url_conn)
    with pytest.raises(FetchError) as exc_info2:
        fetch_remote_plugin(sub_conn, session=flaky_session, resolve_dns=False, max_retries=2)
    assert "SECRET_KEY_XYZ" not in str(exc_info2.value)
    assert len(flaky_session.calls) == 2


def test_reject_html_error_page_and_invalid_plugin() -> None:
    """测试 16：拒绝 HTML 错误页面、无效文本和重定向到内网/云元数据地址。"""
    url_html = "https://example.com/err.plugin"
    html_session = FakeSession(
        {url_html: FakeResponse(200, b"<!DOCTYPE html><html><body>502</body></html>", {"Content-Type": "text/plain"})}
    )
    with pytest.raises(FetchError, match="HTML"):
        fetch_remote_plugin(
            SubscriptionItem(id="html", name="HTML页", source=url_html),
            session=html_session,
            resolve_dns=False,
        )

    url_garbage = "https://example.com/garbage.plugin"
    garbage_session = FakeSession(
        {url_garbage: FakeResponse(200, b"hello world nothing valid here", {"Content-Type": "text/plain"})}
    )
    with pytest.raises(FetchError, match="疑似无效插件"):
        fetch_remote_plugin(
            SubscriptionItem(id="garbage", name="无效插件", source=url_garbage),
            session=garbage_session,
            resolve_dns=False,
        )

    # 重定向至云元数据地址必须被拦截
    url_redir = "https://example.com/start.plugin"
    redir_session = FakeSession(
        {
            url_redir: FakeResponse(
                302, b"", {"Location": "https://169.254.169.254/latest/meta-data/"}
            )
        }
    )
    with pytest.raises(FetchError, match="拒绝访问"):
        fetch_remote_plugin(
            SubscriptionItem(id="ssrf", name="SSRF", source=url_redir),
            session=redir_session,
            resolve_dns=False,
        )

    # 直接检查 HTTP / localhost / 私网 IP
    with pytest.raises(FetchError, match="HTTPS"):
        validate_remote_url("http://example.com/a.plugin", resolve_dns=False)
    with pytest.raises(FetchError, match="受限主机"):
        validate_remote_url("https://localhost/a.plugin", resolve_dns=False)
    with pytest.raises(FetchError, match="保留 IP"):
        validate_remote_url("https://127.0.0.1/a.plugin", resolve_dns=False)
    with pytest.raises(FetchError, match="保留 IP"):
        validate_remote_url("https://10.0.0.1/a.plugin", resolve_dns=False)
    assert sanitize_url("https://user:pass@example.com/p.plugin?secret=1#frag") == "https://example.com/p.plugin?<redacted>"
