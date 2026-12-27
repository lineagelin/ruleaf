"""配置加载与本地/远程插件获取测试。"""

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
    compute_sha256,
    fetch_local_plugin,
    fetch_remote_plugin,
    sanitize_url,
)
from aggregator.models import ConfigError, FetchError, SubscriptionItem  # noqa: E402


class FakeResponse:
    """模拟 requests.Response。"""

    def __init__(
        self,
        status_code: int = 200,
        body: bytes = b"",
        headers: dict[str, str] | None = None,
        url: str = "",
    ) -> None:
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.url = url
        self.closed = False

    def iter_content(self, chunk_size: int = 16384):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i : i + chunk_size]

    def close(self) -> None:
        self.closed = True


class FakeSession:
    """模拟 requests.Session。"""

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
            if not nxt.url:
                nxt.url = url
            return nxt
        if not item.url:
            item.url = url
        return item


def test_duplicate_subscription_id_rejected(tmp_path: Path) -> None:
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


def test_default_icon_auto_detects_png_or_jpg(tmp_path: Path) -> None:
    cfg_file = tmp_path / "subscriptions.yaml"
    cfg_file.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: Ruleaf
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: svc
    name: 服务
    source: loon/svc/svc.plugin
""",
        encoding="utf-8",
    )
    # 无 .png 时默认 .jpg
    cfg_jpg = load_subscriptions_config(cfg_file, tmp_path)
    assert cfg_jpg.aggregate.icon.endswith("/loon/ruleaf/ruleaf.jpg")

    # 存在 loon/ruleaf/ruleaf.png 时自动识别 .png
    png_file = tmp_path / "loon" / "ruleaf" / "ruleaf.png"
    png_file.parent.mkdir(parents=True)
    png_file.write_bytes(b"fake-png")
    cfg_png = load_subscriptions_config(cfg_file, tmp_path)
    assert cfg_png.aggregate.icon.endswith("/loon/ruleaf/ruleaf.png")


def test_path_traversal_and_recursive_output_read_rejected(tmp_path: Path) -> None:
    output_path = tmp_path / "loon" / "ruleaf" / "ruleaf.plugin"
    output_path.parent.mkdir(parents=True)
    output_path.write_text("#!name = Self\n[MitM]\nhostname = a.com\n", encoding="utf-8")

    with pytest.raises(FetchError, match="路径穿越"):
        fetch_local_plugin(SubscriptionItem(id="bad", name="越权", source="../outside.plugin"), tmp_path, output_path)

    with pytest.raises(FetchError, match="禁止绝对路径"):
        fetch_local_plugin(SubscriptionItem(id="abs", name="绝对路径", source=str(output_path)), tmp_path, output_path)

    with pytest.raises(FetchError, match="禁止递归读取"):
        fetch_local_plugin(SubscriptionItem(id="selfref", name="自引用", source="loon/ruleaf/ruleaf.plugin"), tmp_path, output_path)


def test_local_utf8_bom_and_crlf_normalization(tmp_path: Path) -> None:
    plugin_file = tmp_path / "sample.plugin"
    raw = "\ufeff#!name = BOM样本\r\n[MitM]\r\nhostname = bom.example.com\r\n"
    plugin_file.write_bytes(raw.encode("utf-8"))

    sub = SubscriptionItem(id="bom", name="BOM样本", source="sample.plugin")
    fetched = fetch_local_plugin(sub, tmp_path, tmp_path / "out.plugin")
    assert fetched.content.startswith("#!name = BOM样本\n")
    assert "\r" not in fetched.content
    assert "\ufeff" not in fetched.content


def test_remote_https_fetch_redirect_and_sha256_pin() -> None:
    url = "https://raw.githubusercontent.com/org/repo/main/demo.plugin"
    final_url = "https://cdn.example.com/v2/demo.plugin?ref=1"
    body = b"#!name = RemoteDemo\n[MitM]\nhostname = remote.example.com\n"
    sha = compute_sha256(body.decode("utf-8"))
    session = FakeSession({url: FakeResponse(200, body, {"Content-Type": "text/plain"}, url=final_url)})

    fetched = fetch_remote_plugin(
        SubscriptionItem(id="remote_demo", name="远程示例", source=url, sha256=sha),
        session=session,
    )
    assert fetched.source_type == "remote"
    assert fetched.resolved_source == "https://cdn.example.com/v2/demo.plugin"
    assert "remote.example.com" in fetched.content

    # SHA-256 不匹配时报错
    with pytest.raises(FetchError, match="SHA-256 校验失败"):
        fetch_remote_plugin(
            SubscriptionItem(id="remote_demo", name="远程示例", source=url, sha256="0" * 64),
            session=session,
        )


def test_remote_http_error_and_query_redacted() -> None:
    url_404 = "https://example.com/private.plugin?token=SUPER_SECRET_TOKEN_123"
    session = FakeSession({url_404: FakeResponse(404, b"Not Found")})

    with pytest.raises(FetchError) as exc_info:
        fetch_remote_plugin(SubscriptionItem(id="fail404", name="失败插件", source=url_404), session=session)
    msg = str(exc_info.value)
    assert "HTTP 404" in msg
    assert "SUPER_SECRET_TOKEN_123" not in msg
    assert "<redacted>" in msg

    url_conn = "https://example.com/flaky.plugin?key=SECRET_KEY_XYZ"
    flaky_session = FakeSession(
        {url_conn: [requests.ConnectionError("boom1"), requests.ConnectionError("boom2")]}
    )
    with pytest.raises(FetchError) as exc_info2:
        fetch_remote_plugin(
            SubscriptionItem(id="flaky", name="波动插件", source=url_conn),
            session=flaky_session,
            max_retries=2,
        )
    assert "SECRET_KEY_XYZ" not in str(exc_info2.value)
    assert len(flaky_session.calls) == 2


def test_reject_html_error_page_invalid_plugin_and_non_https() -> None:
    url_html = "https://example.com/err.plugin"
    html_session = FakeSession(
        {url_html: FakeResponse(200, b"<!DOCTYPE html><html><body>502</body></html>", {"Content-Type": "text/plain"})}
    )
    with pytest.raises(FetchError, match="HTML"):
        fetch_remote_plugin(SubscriptionItem(id="html", name="HTML页", source=url_html), session=html_session)

    url_garbage = "https://example.com/garbage.plugin"
    garbage_session = FakeSession(
        {url_garbage: FakeResponse(200, b"hello world nothing valid here", {"Content-Type": "text/plain"})}
    )
    with pytest.raises(FetchError, match="疑似无效插件"):
        fetch_remote_plugin(SubscriptionItem(id="garbage", name="无效插件", source=url_garbage), session=garbage_session)

    with pytest.raises(FetchError, match="HTTPS"):
        fetch_remote_plugin(SubscriptionItem(id="http", name="非HTTPS", source="http://example.com/a.plugin"))

    assert sanitize_url("https://user:pass@example.com/p.plugin?secret=1#frag") == "https://example.com/p.plugin?<redacted>"
