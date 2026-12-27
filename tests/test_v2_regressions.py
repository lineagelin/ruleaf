"""第二轮修复专项回归测试：覆盖一致性检查、敏感信息防泄露、内容寻址缓存、事务回滚、Loon 语法校验与服务总开关。"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.fetcher import cache_entry_paths, compute_sha256  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import (  # noqa: E402
    AggregateMeta,
    AggregatorError,
    ConfigError,
    FetchedPlugin,
    FetchError,
    LockMismatchError,
    PublishBlockedError,
    SubscriptionItem,
    ValidationError,
)
from aggregator.parser import parse_plugin  # noqa: E402
from aggregator.renderer import render_plugin  # noqa: E402
from aggregator.validator import validate_merged, validate_rendered_text  # noqa: E402
from build import run_build  # noqa: E402


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        body: bytes = b"",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}

    def iter_content(self, chunk_size: int = 16384):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i : i + chunk_size]

    def close(self) -> None:
        pass


class FakeSession:
    def __init__(self, responses: dict[str, Any]) -> None:
        self.responses = responses
        self.trust_env = True
        self.calls: list[str] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(url)
        item = self.responses[url]
        if isinstance(item, Exception):
            raise item
        if callable(item):
            return item(url)
        return item


class NeverCallSession:
    """断言绝不发起任何网络请求的模拟会话（用于 --offline / --check --offline）。"""

    trust_env = True

    def get(self, url: str, **kwargs: Any) -> Any:
        raise AssertionError(f"离线模式下不应发起任何网络请求：{url}")


def _setup_repo(tmp_path: Path) -> dict[str, Path]:
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "loon" / "video_ad").mkdir(parents=True)
    (tmp_path / "loon" / "news_clean").mkdir(parents=True)
    (tmp_path / "docs").mkdir(parents=True)
    shutil.copyfile(FIXTURES_DIR / "video_ad.plugin", tmp_path / "loon" / "video_ad" / "video_ad.plugin")
    shutil.copyfile(FIXTURES_DIR / "news_clean.plugin", tmp_path / "loon" / "news_clean" / "news_clean.plugin")
    return {
        "root": tmp_path,
        "cfg": tmp_path / "config" / "subscriptions.yaml",
        "lock": tmp_path / "config" / "subscriptions.lock.json",
        "site": tmp_path / "docs" / "aggregate-data.js",
        "out": tmp_path / "loon" / "ruleaf" / "ruleaf.plugin",
        "private_out": tmp_path / "local" / "ruleaf" / "ruleaf.plugin",
        "cache": tmp_path / ".cache" / "subscriptions",
    }


def _write_basic_yaml(
    cfg_path: Path,
    *,
    private: bool = False,
    default_enabled: bool = True,
) -> None:
    cfg_path.write_text(
        f"""version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 测试合集描述
  author: Tester
  homepage: https://example.com/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
  private_output: local/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: {str(default_enabled).lower()}
    category: 广告过滤
    private: {str(private).lower()}
""",
        encoding="utf-8",
    )


# ============================================================================
# A. 一致性检查（场景 1 - 7）
# ============================================================================


def test_check_detects_tampered_plugin_missing_files_and_config_drift(tmp_path: Path) -> None:
    """场景 1-6：--check 检测手工修改插件、锁文件缺失、网站数据缺失、隐私标记和默认开关变化，且绝不修改文件。"""
    p = _setup_repo(tmp_path)
    _write_basic_yaml(p["cfg"], default_enabled=True)

    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
    )
    orig_plugin = p["out"].read_bytes()
    orig_lock = p["lock"].read_bytes()
    orig_site = p["site"].read_bytes()

    # 正常情况 --check 通过（即使磁盘文件为 CRLF 换行也能兼容通过）
    p["out"].write_bytes(orig_plugin.replace(b"\n", b"\r\n"))
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        check_only=True,
    )
    p["out"].write_bytes(orig_plugin)

    # 1. 手动篡改 ruleaf.plugin -> --check 必须报错且不自动修复
    tampered = orig_plugin + b"\n# manual tamper\n"
    p["out"].write_bytes(tampered)
    report_path = tmp_path / "check-report.json"
    with pytest.raises(LockMismatchError, match="不一致"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
            report_json_path=report_path,
        )
    assert p["out"].read_bytes() == tampered
    assert report_path.is_file()
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    assert len(rep["disk_mismatches"]) == 1
    p["out"].write_bytes(orig_plugin)

    # 2. 锁文件缺失 -> --check 报错且不创建锁文件
    p["lock"].unlink()
    with pytest.raises(LockMismatchError, match="锁定文件不存在"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
        )
    assert not p["lock"].exists()
    p["lock"].write_bytes(orig_lock)

    # 3. 网站数据缺失 -> --check 报错且不创建网站数据
    p["site"].unlink()
    with pytest.raises(LockMismatchError, match="文件缺失"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
        )
    assert not p["site"].exists()
    p["site"].write_bytes(orig_site)

    # 4. 切换为私人订阅 -> --check 报错且网站数据仍未被静默修改
    _write_basic_yaml(p["cfg"], private=True, default_enabled=True)
    with pytest.raises(LockMismatchError, match="私人标记"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
        )
    assert p["site"].read_bytes() == orig_site
    assert p["lock"].read_bytes() == orig_lock

    # 5. 默认开关 true -> false -> --check 报错
    _write_basic_yaml(p["cfg"], default_enabled=False)
    with pytest.raises(LockMismatchError, match="默认运行时开关"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
        )
    assert p["out"].read_bytes() == orig_plugin


def test_check_offline_never_makes_network_request(tmp_path: Path) -> None:
    """场景 7：--check --offline 完全离线执行，不发起任何网络请求，不修改缓存。"""
    p = _setup_repo(tmp_path)
    remote_url = "https://example.com/plugins/demo.plugin"
    plugin_body = b"#!name = RemoteDemo\n[MitM]\nhostname = demo.example.com\n"
    p["cfg"].write_text(
        f"""version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: rdemo
    name: 远程示例
    source: {remote_url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    session = FakeSession({remote_url: FakeResponse(200, plugin_body, {"Content-Type": "text/plain"})})
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=session,
        resolve_dns=False,
    )
    assert len(session.calls) == 1

    # 离线 --check：使用 NeverCallSession 断言 0 次网络请求
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        check_only=True,
        offline=True,
        session=NeverCallSession(),
        resolve_dns=False,
    )


# ============================================================================
# B. 敏感信息与私人订阅（场景 8 - 14）
# ============================================================================


def test_sensitive_token_never_leaks_into_any_public_artifact_or_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """场景 8-12：订阅 URL 中的测试 Token 绝不出现在插件、锁文件、网站数据、日志与报告中，且阻止公开发布。"""
    p = _setup_repo(tmp_path)
    secret = "TEST_ONLY_SECRET_TOKEN_98765"
    remote_url = f"https://example.com/test.plugin?token={secret}"
    plugin_body = """#!name = TokenSub
#!desc = Test token redaction
[Script]
cron "0 8 * * *" then script("https://example.com/public.js") with tag="测试定时"
""".encode("utf-8")
    p["cfg"].write_text(
        f"""version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: toksub
    name: 带参订阅
    source: {remote_url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    report_path = tmp_path / "report.json"
    session = FakeSession({remote_url: FakeResponse(200, plugin_body, {"Content-Type": "text/plain"})})
    report = run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=session,
        resolve_dns=False,
        report_json_path=report_path,
    )
    captured = capsys.readouterr()

    for label, text in [
        ("ruleaf.plugin", p["out"].read_text(encoding="utf-8")),
        ("subscriptions.lock.json", p["lock"].read_text(encoding="utf-8")),
        ("aggregate-data.js", p["site"].read_text(encoding="utf-8")),
        ("report.json", report_path.read_text(encoding="utf-8")),
        ("stdout", captured.out),
        ("stderr", captured.err),
    ]:
        assert secret not in text, f"敏感 Token 泄露至 {label}！"

    # 含敏感参数的来源自动阻止公开发布
    assert report["publishable"] is False
    site_data = p["site"].read_text(encoding="utf-8")
    assert '"published": false' in site_data
    assert '"services": []' in site_data


def test_source_env_private_subscription_and_disabled_env_not_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """场景 12-14：source_env 正常读取、互斥校验、禁用订阅不要求环境变量、私人订阅阻止公开发布；含凭据脚本进入私有目录。"""
    p = _setup_repo(tmp_path)
    secret_sub = "ENV_SUB_SECRET_444"
    secret_script = "SCRIPT_CRED_555"
    env_url = f"https://example.com/private/feed.plugin?token={secret_sub}"
    plugin_body = f"""#!name = PrivateSvc
[Script]
cron "0 9 * * *" then script("https://example.com/run.js?key={secret_script}") with tag="私有脚本"
""".encode("utf-8")

    # 禁用项引用不存在的环境变量 UNSET_DISABLED_ENV，不应报错
    p["cfg"].write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
  private_output: local/ruleaf/ruleaf.plugin
subscriptions:
  - id: privsub
    name: 私人订阅
    source_env: RULEAF_TEST_PRIV_URL
    enabled: true
    default_enabled: true
    private: true
  - id: disabled_priv
    name: 禁用私人订阅
    source_env: UNSET_DISABLED_ENV
    enabled: false
    default_enabled: false
    private: true
""",
        encoding="utf-8",
    )

    # 未设置已启用订阅的环境变量 -> 明确报错且不泄露变量值
    monkeypatch.delenv("RULEAF_TEST_PRIV_URL", raising=False)
    monkeypatch.delenv("UNSET_DISABLED_ENV", raising=False)
    with pytest.raises(ConfigError, match="RULEAF_TEST_PRIV_URL"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            update=True,
            resolve_dns=False,
        )

    # 设置环境变量后构建：因为脚本 URL 含运行时凭据，输出至私有目录 local/ruleaf/ruleaf.plugin，绝不写入公开插件路径
    monkeypatch.setenv("RULEAF_TEST_PRIV_URL", env_url)
    session = FakeSession({env_url: FakeResponse(200, plugin_body, {"Content-Type": "text/plain"})})
    report = run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=session,
        resolve_dns=False,
    )
    assert report["private_output_used"] is True
    assert report["publishable"] is False
    assert p["private_out"].is_file()
    assert not p["out"].exists()
    # 私有产物保留运行所需的脚本参数以保证脚本可用，但不泄露订阅源 Token
    priv_text = p["private_out"].read_text(encoding="utf-8")
    assert f"https://example.com/run.js?key={secret_script}" in priv_text
    assert secret_sub not in priv_text
    # 锁文件与网站数据均不含任何敏感信息
    for public_file in (p["lock"], p["site"]):
        content = public_file.read_text(encoding="utf-8")
        assert secret_sub not in content
        assert secret_script not in content

    # --strict-publish 必须阻止私人订阅公开发布
    with pytest.raises(PublishBlockedError):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
            strict_publish=True,
            session=session,
            resolve_dns=False,
        )

    # source 与 source_env 同时配置必须报错
    bad_cfg = tmp_path / "bad_both.yaml"
    bad_cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 合集
  description: 描述
  author: T
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: both
    name: 冲突
    source: a.plugin
    source_env: RULEAF_TEST_PRIV_URL
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="不能同时指定"):
        run_build(
            config_path=bad_cfg,
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
        )


# ============================================================================
# C. 内容寻址缓存、失败恢复与多文件事务回滚（场景 15 - 23）
# ============================================================================


def test_content_addressed_cache_preserved_on_upstream_drift_and_parse_error(tmp_path: Path) -> None:
    """场景 15, 16, 22：版本 A 缓存后上游变 B 或返回语法损坏内容，--check/锁定构建失败，版本 A 缓存完好仍可离线构建；缓存篡改被拒。"""
    p = _setup_repo(tmp_path)
    url = "https://example.com/up.plugin"
    ver_a = b"#!name = UpA\n[MitM]\nhostname = a.example.com\n"
    ver_b = b"#!name = UpB\n[MitM]\nhostname = b.example.com\n"
    ver_broken = b"#!name = Broken\n[Rewrite]\nresponse if ${url} ~= /a/ then unknown.bad(\"x\")\n"

    p["cfg"].write_text(
        f"""version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: upstream
    name: 上游服务
    source: {url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    # 1. 首次获取版本 A
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=FakeSession({url: FakeResponse(200, ver_a)}),
        resolve_dns=False,
    )
    sha_a = compute_sha256(ver_a.decode("utf-8"))
    ca_a, _ = cache_entry_paths(p["cache"], "upstream", sha_a)
    assert ca_a.is_file()

    # 2. 上游更新为版本 B -> 执行 --check 报告锁定不一致，且绝不写入/覆盖版本 A 缓存
    with pytest.raises(LockMismatchError):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
            session=FakeSession({url: FakeResponse(200, ver_b)}),
            resolve_dns=False,
        )
    sha_b = compute_sha256(ver_b.decode("utf-8"))
    ca_b, _ = cache_entry_paths(p["cache"], "upstream", sha_b)
    assert not ca_b.exists()

    # 3. 上游返回非法语法（下载成功但校验失败）-> 版本 A 缓存依然完好
    with pytest.raises(ValidationError):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            update=True,
            session=FakeSession({url: FakeResponse(200, ver_broken)}),
            resolve_dns=False,
        )

    # 4. 离线构建依然精确命中版本 A 成功
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        offline=True,
        session=NeverCallSession(),
        resolve_dns=False,
    )
    assert "a.example.com" in p["out"].read_text(encoding="utf-8")

    # 5. 缓存文件被损坏/篡改 -> 拒绝使用
    ca_a.write_text("#!name = Tampered\n[MitM]\nhostname = evil.com\n", encoding="utf-8")
    with pytest.raises(FetchError, match="校验失败"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            offline=True,
            session=NeverCallSession(),
            resolve_dns=False,
        )


@pytest.mark.parametrize("fail_on_step", [1, 2, 3])
def test_transactional_rollback_on_existing_and_first_build(tmp_path: Path, fail_on_step: int) -> None:
    """场景 18-21：第 1/2/3 个正式产物写入失败时，均完整回滚（恢复旧版本；首次构建则不残留部分产物）。"""
    # --- 子场景 A：首次构建（目标文件此前均不存在） ---
    p_first = _setup_repo(tmp_path / f"first_{fail_on_step}")
    _write_basic_yaml(p_first["cfg"])
    counter = {"n": 0}

    def failing_replace(src: Path, dst: Path) -> None:
        counter["n"] += 1
        if counter["n"] == fail_on_step:
            raise OSError(f"simulated write failure at step {fail_on_step}")
        os.replace(src, dst)

    with pytest.raises(AggregatorError, match="已回滚"):
        run_build(
            config_path=p_first["cfg"],
            lock_path=p_first["lock"],
            site_data_path=p_first["site"],
            cache_dir=p_first["cache"],
            repo_root=p_first["root"],
            update=True,
            replace_fn=failing_replace,
        )
    assert not p_first["out"].exists()
    assert not p_first["lock"].exists()
    assert not p_first["site"].exists()

    # --- 子场景 B：已有成功产物后，再次更新在第 N 步失败 -> 全部恢复至旧版本 ---
    p_upd = _setup_repo(tmp_path / f"upd_{fail_on_step}")
    _write_basic_yaml(p_upd["cfg"], default_enabled=True)
    run_build(
        config_path=p_upd["cfg"],
        lock_path=p_upd["lock"],
        site_data_path=p_upd["site"],
        cache_dir=p_upd["cache"],
        repo_root=p_upd["root"],
        update=True,
    )
    old_out = p_upd["out"].read_bytes()
    old_lock = p_upd["lock"].read_bytes()
    old_site = p_upd["site"].read_bytes()

    # 改动配置使全部三个文件都需重写
    _write_basic_yaml(p_upd["cfg"], default_enabled=False)
    counter2 = {"n": 0}

    def failing_replace_2(src: Path, dst: Path) -> None:
        counter2["n"] += 1
        if counter2["n"] == fail_on_step:
            raise OSError(f"simulated update failure at step {fail_on_step}")
        os.replace(src, dst)

    with pytest.raises(AggregatorError, match="已回滚"):
        run_build(
            config_path=p_upd["cfg"],
            lock_path=p_upd["lock"],
            site_data_path=p_upd["site"],
            cache_dir=p_upd["cache"],
            repo_root=p_upd["root"],
            update=True,
            replace_fn=failing_replace_2,
        )
    assert p_upd["out"].read_bytes() == old_out
    assert p_upd["lock"].read_bytes() == old_lock
    assert p_upd["site"].read_bytes() == old_site


def test_redirected_remote_relative_script_consistent_online_and_offline(tmp_path: Path) -> None:
    """场景 23：上游发生 302 重定向时，在线与离线构建解析出的相对脚本地址完全一致，且不泄露查询参数。"""
    p = _setup_repo(tmp_path)
    start_url = "https://short.example.com/go?token=REDIR_SECRET_111"
    final_url = "https://cdn.example.com/repo/v2/plugins/service.plugin?sig=FINAL_SECRET_222"
    plugin_body = """#!name = RedirSvc
[Script]
cron "0 8 * * *" then script("../js/worker.js") with tag="重定向任务"
""".encode("utf-8")
    p["cfg"].write_text(
        f"""version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: redirsvc
    name: 重定向服务
    source: {start_url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    session = FakeSession(
        {
            start_url: FakeResponse(302, b"", {"Location": final_url}),
            final_url: FakeResponse(200, plugin_body, {"Content-Type": "text/plain"}),
        }
    )
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=session,
        resolve_dns=False,
    )
    online_plugin = p["out"].read_text(encoding="utf-8")
    assert 'script("https://cdn.example.com/repo/v2/js/worker.js")' in online_plugin
    assert "REDIR_SECRET_111" not in online_plugin
    assert "FINAL_SECRET_222" not in online_plugin
    assert "FINAL_SECRET_222" not in p["lock"].read_text(encoding="utf-8")

    # 离线 --check 必须与在线结果逐字节一致
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        check_only=True,
        offline=True,
        session=NeverCallSession(),
        resolve_dns=False,
    )


# ============================================================================
# D. Loon 语法兼容性与动作级校验（场景 24 - 31）
# ============================================================================


def _inline_merge(tmp_path: Path, plugins_spec: list[tuple[str, str, str, bool]]):
    agg = AggregateMeta(
        id="ruleaf",
        name="语法测试合集",
        description="描述",
        author="Tester",
        homepage="https://example.com",
        icon="https://example.com/icon.jpg",
        output="loon/ruleaf/ruleaf.plugin",
    )
    parsed = []
    for sid, sname, content, def_en in plugins_spec:
        sub = SubscriptionItem(
            id=sid,
            name=sname,
            source=f"loon/{sid}/{sid}.plugin",
            default_enabled=def_en,
        )
        fetched = FetchedPlugin(
            subscription=sub,
            source_type="local",
            content=content,
            sha256=compute_sha256(content),
            resolved_source=sub.source,
            display_source=sub.source,
            resolved_base_display=sub.source,
        )
        parsed.append(parse_plugin(fetched))
    merged = merge_plugins(parsed, [], agg, tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)
    return merged, text


def test_rule_without_policy_and_case_sensitive_dedup(tmp_path: Path) -> None:
    """场景 24 & 28：支持省略策略的 Rule（默认 DIRECT，不把 no-resolve 误作策略）；大小写敏感规则不被错误去重。"""
    src_a = """#!name = RuleA
[Rule]
DOMAIN,api.example.com
IP-CIDR,1.2.3.4/32,no-resolve
URL-REGEX,^https://example\\.com/Admin/,REJECT
USER-AGENT,MyApp*,DIRECT
"""
    src_b = """#!name = RuleB
[Rule]
DOMAIN,API.EXAMPLE.COM,DIRECT
URL-REGEX,^https://example\\.com/admin/,REJECT
USER-AGENT,myapp*,DIRECT
"""
    merged, text = _inline_merge(tmp_path, [("ra", "规则甲", src_a, True), ("rb", "规则乙", src_b, True)])
    # DOMAIN,API.EXAMPLE.COM,DIRECT 与 DOMAIN,api.example.com（默认 DIRECT）语义相同 -> 去重 1 条
    assert merged.deduped_rules_count == 1
    # URL-REGEX 与 USER-AGENT 大小写不同 -> 必须全部保留！
    assert "URL-REGEX,^https://example\\.com/Admin/,REJECT" in text
    assert "URL-REGEX,^https://example\\.com/admin/,REJECT" in text
    assert "USER-AGENT,MyApp*,DIRECT" in text
    assert "USER-AGENT,myapp*,DIRECT" in text
    # IP-CIDR 省略策略且保留 no-resolve
    ip_rule = next(r for r in merged.rules if r.rule_type == "IP-CIDR")
    assert ip_rule.policy == "DIRECT"
    assert ip_rule.policy_omitted is True
    assert ip_rule.options == ["no-resolve"]


def test_backtick_raw_string_preserved_while_template_renamed(tmp_path: Path) -> None:
    """场景 25-27：反引号原始字符串中的 ${region} 和未定义 ${literal} 逐字保留，正常模板和变量正确改名，正则特殊字符保留。"""
    src = """#!name = RawStr
[Argument]
region = input,"CN",type=string,tag=地区
[Rewrite]
request if ${request.header['X']} == `literal ${region} ${not_a_var}` && ${url} ~= /^https:\\/\\/a\\.example\\.com\\/[a,b]+\\/${region}$/i then request.header.set("Y", "${region}") | request.header.add("Z", `keep ${region}`)
"""
    _, text = _inline_merge(tmp_path, [("rawsvc", "原始串", src, True)])
    assert "`literal ${region} ${not_a_var}`" in text
    assert "`keep ${region}`" in text
    assert "/^https:\\/\\/a\\.example\\.com\\/[a,b]+\\/${region}$/i" in text
    assert 'request.header.set("Y", "${rawsvc_region}")' in text


def test_invalid_rewrite_actions_stage_vars_and_script_options_rejected(tmp_path: Path) -> None:
    """场景 29-30：不存在的 Rewrite 动作、阶段错配变量/动作、非法 Script with 选项均被校验拦截。"""
    # 1. 不存在的 Rewrite 动作
    with pytest.raises(ValidationError, match="不支持或不存在的动作"):
        _inline_merge(
            tmp_path,
            [("bad1", "坏动作", '#!name = B1\n[Rewrite]\nresponse if ${url} ~= /api/ then unknown.unknown("a")\n', True)],
        )

    # 2. request 阶段错误使用 response.header.set
    with pytest.raises(ValidationError, match="不能用于 `request` 阶段"):
        _inline_merge(
            tmp_path,
            [("bad2", "错阶段", '#!name = B2\n[Rewrite]\nrequest if ${url} ~= /api/ then response.header.set("A", "1")\n', True)],
        )

    # 3. request 阶段引用 ${response.status}
    with pytest.raises(ValidationError, match="不能引用响应变量"):
        _inline_merge(
            tmp_path,
            [("bad3", "错变量", '#!name = B3\n[Rewrite]\nrequest if ${response.status} == 200 then request.header.set("A", "1")\n', True)],
        )

    # 4. 非法 Script with 选项
    with pytest.raises(ValidationError, match="不支持的选项"):
        _inline_merge(
            tmp_path,
            [("bad4", "坏选项", '#!name = B4\n[Script]\nrequest if ${url} ~= /a/ then script("https://example.com/a.js") with bogus_opt=true, tag="t"\n', True)],
        )

    # 5. Script 布尔选项传入非布尔值
    with pytest.raises(ValidationError, match="布尔选项"):
        _inline_merge(
            tmp_path,
            [("bad5", "错类型", '#!name = B5\n[Script]\nrequest if ${url} ~= /a/ then script("https://example.com/a.js") with requires_body=123, tag="t"\n', True)],
        )


def test_legacy_script_compatibility(tmp_path: Path) -> None:
    """场景 31：旧版 Script（http-request/http-response/cron/generic/network-changed）安全兼容。"""
    src = """#!name = Legacy
[Script]
http-request ^https://example\\.com/req script-path=https://example.com/req.js, tag=旧请求, enable=true
http-response ^https://example\\.com/resp script-path=https://example.com/resp.js, tag=旧响应, enable=false
cron "0 2 * * *" script-path=https://example.com/cron.js, tag=旧定时
generic script-path=https://example.com/gen.js, tag=旧通用, argument="hello"
network-changed script-path=https://example.com/nc.js, tag=旧网络
"""
    merged, text = _inline_merge(tmp_path, [("leg", "旧版样本", src, True)])
    assert "enable={legEnabled}" in text
    assert "enable=false" in text
    assert merged.services[0].control_level == "full"
    assert merged.services[0].controlled_scripts_count == 4


# ============================================================================
# E. 服务总开关与控制能力报告（场景 32 - 38）
# ============================================================================


def test_master_switch_enable_matrix_and_partial_control_report(tmp_path: Path) -> None:
    """场景 32-37：enable=true 绑定总开关、enable=false 保持禁用、HTTP 动态 enable 联动、Cron 动态 enable 提示与 partial 报告。"""
    src = """#!name = Matrix
[Argument]
dynFlag = switch,true,type=boolean,tag=独立子开关
[Script]
cron "0 1 * * *" then script("https://example.com/a.js") with enable=true, tag="固定开定时"
cron "0 2 * * *" then script("https://example.com/b.js") with enable=false, tag="固定关定时"
request if ${url} ~= /matrix\\.example\\.com/ then script("https://example.com/c.js") with enable=${dynFlag}, tag="动态HTTP"
cron "0 3 * * *" then script("https://example.com/d.js") with enable=${dynFlag}, tag="动态Cron"
[MitM]
hostname = matrix.example.com
"""
    merged, text = _inline_merge(tmp_path, [("mtx", "矩阵服务", src, False)])

    # 1. 默认关闭的总开关
    assert "mtxEnabled = switch,false,type=boolean,tag=矩阵服务 · 启用服务" in text
    # 2. 原 enable=true 的定时任务已绑定到总开关 ${mtxEnabled}
    assert 'cron "0 1 * * *" then script("https://example.com/a.js") with enable=${mtxEnabled}, tag="矩阵服务 · 固定开定时"' in text
    # 3. 原 enable=false 的定时任务保持禁用
    assert 'cron "0 2 * * *" then script("https://example.com/b.js") with enable=false, tag="矩阵服务 · 固定关定时"' in text
    # 4. 动态 HTTP 脚本组合总开关并保留原 with enable=${mtx_dynFlag}
    assert (
        'request if ${mtxEnabled} == true && (${url} ~= /matrix\\.example\\.com/) '
        'then script("https://example.com/c.js") with enable=${mtx_dynFlag}, tag="矩阵服务 · 动态HTTP"'
    ) in text
    # 5. 动态 Cron 保留原 enable 并计入 uncontrolled_crons，服务控制级别为 partial
    assert 'cron "0 3 * * *" then script("https://example.com/d.js") with enable=${mtx_dynFlag}, tag="矩阵服务 · 动态Cron"' in text
    svc = merged.services[0]
    assert svc.control_level == "partial"
    assert svc.controlled_scripts_count == 2
    assert len(svc.uncontrolled_crons) == 1
    assert svc.static_mitm_hostnames == ["matrix.example.com"]
