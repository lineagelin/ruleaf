"""第三轮修复专项回归测试：覆盖脚本参数凭据泄露、私有差异脱敏、路径凭据隔离、离线发布门禁一致性、缓存先于产物提交、缓存损坏自愈、策略与条件校验以及 Actions 隔离。"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.fetcher import cache_entry_paths, compute_sha256  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import (  # noqa: E402
    AggregateMeta,
    AggregatorError,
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
        return item


class NeverCallSession:
    trust_env = True

    def get(self, url: str, **kwargs: Any) -> Any:
        raise AssertionError(f"离线模式不应发起网络请求：{url}")


def _make_repo(tmp_path: Path) -> dict[str, Path]:
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "loon" / "svc").mkdir(parents=True)
    return {
        "root": tmp_path,
        "cfg": tmp_path / "config" / "subscriptions.yaml",
        "lock": tmp_path / "config" / "subscriptions.lock.json",
        "site": tmp_path / "docs" / "aggregate-data.js",
        "out": tmp_path / "loon" / "ruleaf" / "ruleaf.plugin",
        "private_out": tmp_path / "local" / "ruleaf" / "ruleaf.plugin",
        "cache": tmp_path / ".cache" / "subscriptions",
    }


# ============================================================================
# P1-1: 敏感信息泄露（脚本参数凭据、私有产物 --check 差异脱敏、路径凭据隔离）
# ============================================================================


def test_script_inline_token_arg_forces_private_build_and_blocks_publish(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """P1-1a：script("a.js", "token=DEMO_VALUE") 不得进入公开插件，且 publishable 必须为 False。"""
    p = _make_repo(tmp_path)
    secret = "DEMO_VALUE_INLINE_991"
    (p["root"] / "loon" / "svc" / "svc.plugin").write_text(
        f'#!name = InlineTok\n[Script]\ncron "0 8 * * *" then script("https://example.com/a.js", "token={secret}") with tag="内联凭据"\n',
        encoding="utf-8",
    )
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
  - id: svc
    name: 内联服务
    source: loon/svc/svc.plugin
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    report_path = tmp_path / "report.json"
    report = run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        report_json_path=report_path,
    )
    captured = capsys.readouterr()

    assert report["publishable"] is False
    assert report["private_output_used"] is True
    assert not p["out"].exists()
    assert p["private_out"].is_file()
    # 私有产物保留运行所需的脚本参数，公开文件/锁文件/网站/日志/报告均不得泄露
    assert f'token={secret}' in p["private_out"].read_text(encoding="utf-8")
    for label, text in [
        ("lock", p["lock"].read_text(encoding="utf-8")),
        ("site", p["site"].read_text(encoding="utf-8")),
        ("report", report_path.read_text(encoding="utf-8")),
        ("stdout", captured.out),
        ("stderr", captured.err),
    ]:
        assert secret not in text, f"凭据泄露至 {label}"


def test_private_script_url_drift_check_never_leaks_credentials_in_error_or_report(
    tmp_path: Path,
) -> None:
    """P1-1b：私有脚本 URL 变化后，--check 报错与 --report-json 均不得包含旧凭据或新凭据。"""
    p = _make_repo(tmp_path)
    old_secret = "OLD_SCRIPT_SECRET_1111"
    new_secret = "NEW_SCRIPT_SECRET_2222"
    src_file = p["root"] / "loon" / "svc" / "svc.plugin"
    src_file.write_text(
        f'#!name = PrivScript\n[Script]\ncron "0 8 * * *" then script("https://example.com/run.js?token={old_secret}") with tag="任务"\n',
        encoding="utf-8",
    )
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
  - id: svc
    name: 私有脚本服务
    source: loon/svc/svc.plugin
    enabled: true
    default_enabled: true
    private: true
""",
        encoding="utf-8",
    )

    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
    )

    # 修改私有脚本 URL 中的凭据后运行 --check
    src_file.write_text(
        f'#!name = PrivScript\n[Script]\ncron "0 8 * * *" then script("https://example.com/run.js?token={new_secret}") with tag="任务"\n',
        encoding="utf-8",
    )
    check_report = tmp_path / "check-report.json"
    with pytest.raises(LockMismatchError) as exc_info:
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            check_only=True,
            report_json_path=check_report,
        )

    err_msg = str(exc_info.value)
    report_text = check_report.read_text(encoding="utf-8")
    for secret in (old_secret, new_secret):
        assert secret not in err_msg, "私有凭据泄露至 --check 异常消息"
        assert secret not in report_text, "私有凭据泄露至 --check JSON 报告"
    assert "省略原始差异内容" in err_msg


def test_private_subscription_url_path_secret_never_enters_lockfile_or_public_plugin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """P1-1c：private: true 订阅 URL 路径中的凭据（无 query）统一走私有流程，且绝不进入锁文件、网站或注释。"""
    p = _make_repo(tmp_path)
    path_secret = "MY_SUPER_SECRET_PATH_SEGMENT_888"
    priv_url = f"https://priv.example.com/sub/{path_secret}/feed.plugin"
    plugin_body = """#!name = PrivPath
[Script]
cron "0 7 * * *" then script("./worker.js") with tag="路径私密任务"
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
  private_output: local/ruleaf/ruleaf.plugin
subscriptions:
  - id: privpath
    name: 路径私密订阅
    source: {priv_url}
    enabled: true
    default_enabled: true
    private: true
""",
        encoding="utf-8",
    )

    session = FakeSession({priv_url: FakeResponse(200, plugin_body)})
    report_path = tmp_path / "priv-path-report.json"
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

    assert report["private_output_used"] is True
    assert report["publishable"] is False
    assert not p["out"].exists()
    assert p["private_out"].is_file()
    # 私有产物能正确解析相对脚本 URL
    assert f"https://priv.example.com/sub/{path_secret}/worker.js" in p["private_out"].read_text(encoding="utf-8")

    # 锁文件、网站数据、报告、日志中均不得出现路径凭据
    for label, text in [
        ("lock", p["lock"].read_text(encoding="utf-8")),
        ("site", p["site"].read_text(encoding="utf-8")),
        ("report", report_path.read_text(encoding="utf-8")),
        ("stdout", captured.out),
        ("stderr", captured.err),
    ]:
        assert path_secret not in text, f"路径凭据泄露至 {label}"

    # 离线 --check --offline 依然能通过本地 .cache 元数据正确解析并验证通过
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
# P1-2: 离线构建与在线构建发布资格完全一致（重定向至含 Token 地址场景）
# ============================================================================


def test_offline_preserves_publish_block_after_redirect_to_sensitive_url(tmp_path: Path) -> None:
    """P1-2：普通 URL 重定向至含 Token 地址后，在线与 --offline --strict-publish 均必须禁止发布。"""
    p = _make_repo(tmp_path)
    start_url = "https://short.example.com/go"
    final_url = "https://cdn.example.com/sub/item.plugin?token=REDIR_SENSITIVE_555"
    body = b"#!name = RedirBlock\n[MitM]\nhostname = redir.example.com\n"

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
  - id: redirblock
    name: 重定向受限
    source: {start_url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    session = FakeSession(
        {
            start_url: FakeResponse(302, b"", {"Location": final_url}),
            final_url: FakeResponse(200, body),
        }
    )
    online_report = run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=session,
        resolve_dns=False,
    )
    assert online_report["publishable"] is False

    # 离线严格发布门禁同样必须阻止发布！
    with pytest.raises(PublishBlockedError):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            offline=True,
            strict_publish=True,
            session=NeverCallSession(),
            resolve_dns=False,
        )

    # 离线非严格检查也必须保持 publishable=False 与在线完全一致
    offline_report = run_build(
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
    assert offline_report["publishable"] is False


# ============================================================================
# P1-3 & P2-1: 缓存提交失败不更新正式产物 + 缓存损坏后 --update 自动原子修复
# ============================================================================


def test_cache_commit_failure_leaves_formal_artifacts_and_old_offline_intact(tmp_path: Path) -> None:
    """P1-3：缓存写入失败时，先于正式产物中止，旧版产物与旧版缓存完好且离线构建仍可用。"""
    p = _make_repo(tmp_path)
    url = "https://example.com/feed.plugin"
    ver_a = b"#!name = VerA\n[MitM]\nhostname = a.example.com\n"
    ver_b = b"#!name = VerB\n[MitM]\nhostname = b.example.com\n"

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
  - id: feed
    name: 远程源
    source: {url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    # 1. 成功构建版本 A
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
    old_plugin = p["out"].read_bytes()
    old_lock = p["lock"].read_bytes()
    old_site = p["site"].read_bytes()

    # 2. 更新至版本 B 时模拟缓存提交失败
    def failing_cache_commit(cache_dir: Path, fetched: FetchedPlugin) -> None:
        raise OSError("simulated disk full during cache commit")

    with pytest.raises(AggregatorError, match="提交内容寻址缓存失败"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            update=True,
            session=FakeSession({url: FakeResponse(200, ver_b)}),
            resolve_dns=False,
            cache_commit_fn=failing_cache_commit,
        )

    # 3. 正式产物全部保持版本 A，且离线校验与构建完全可用
    assert p["out"].read_bytes() == old_plugin
    assert p["lock"].read_bytes() == old_lock
    assert p["site"].read_bytes() == old_site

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


def test_corrupted_cache_auto_repaired_by_update(tmp_path: Path) -> None:
    """P2-1：已有缓存文件被损坏后，--offline 拒绝使用，执行 --update 自动检测摘要并原子修复。"""
    p = _make_repo(tmp_path)
    url = "https://example.com/repair.plugin"
    body = b"#!name = Repair\n[MitM]\nhostname = repair.example.com\n"
    sha = compute_sha256(body.decode("utf-8"))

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
  - id: rep
    name: 修复样本
    source: {url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    session = FakeSession({url: FakeResponse(200, body)})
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

    # 破坏已有缓存文件（文件名不变但内容损坏）
    ca_plugin, _ = cache_entry_paths(p["cache"], "rep", sha)
    ca_plugin.write_text("#!name = Corrupted\n[MitM]\nhostname = broken.com\n", encoding="utf-8")

    # 离线读取应拒绝损坏缓存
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

    # 执行 --update 自动检测缓存损坏并原子修复
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=FakeSession({url: FakeResponse(200, body)}),
        resolve_dns=False,
    )

    # 修复后 --check --offline 通过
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
# P2-2: 非法 Rule 策略与不完整条件表达式拦截
# ============================================================================


def _validate_inline(tmp_path: Path, content: str) -> None:
    agg = AggregateMeta(
        id="ruleaf",
        name="校验合集",
        description="描述",
        author="T",
        homepage="https://example.com",
        icon="https://example.com/i.jpg",
        output="loon/ruleaf/ruleaf.plugin",
    )
    sub = SubscriptionItem(id="chk", name="校验", source="loon/chk/chk.plugin")
    fetched = FetchedPlugin(
        subscription=sub,
        source_type="local",
        content=content,
        sha256=compute_sha256(content),
        resolved_source=sub.source,
        display_source=sub.source,
        resolved_base_display=sub.source,
    )
    parsed = parse_plugin(fetched)
    merged = merge_plugins([parsed], [], agg, tmp_path)
    validate_merged(merged)
    validate_rendered_text(render_plugin(merged))


@pytest.mark.parametrize(
    "bad_plugin, match_text",
    [
        ("#!name = BadPol\n[Rule]\nDOMAIN,api.example.com,NOT_A_POLICY\n", "不支持的策略"),
        ('#!name = BadCond1\n[Rewrite]\nrequest if ${url} == then request.header.del("X")\n', "条件表达式非法"),
        ('#!name = BadCond2\n[Rewrite]\nrequest if == "a" then request.header.del("X")\n', "条件表达式非法"),
        ('#!name = BadCond3\n[Rewrite]\nrequest if () then request.header.del("X")\n', "空括号"),
        ('#!name = BadCond4\n[Rewrite]\nrequest if ${url} ~= /a/ && then request.header.del("X")\n', "缺少条件子句"),
        ('#!name = BadCond5\n[Rewrite]\nrequest if ${url} = "a" then request.header.del("X")\n', "非法单等号"),
    ],
)
def test_invalid_rule_policy_and_malformed_conditions_rejected(
    tmp_path: Path, bad_plugin: str, match_text: str
) -> None:
    """P2-2：非法 Rule 策略与不完整/畸形条件表达式必须被拦截。"""
    with pytest.raises(ValidationError, match=match_text):
        _validate_inline(tmp_path, bad_plugin)


# ============================================================================
# P2-3: GitHub Actions 三阶段隔离与全历史人工提交保护校验
# ============================================================================


def test_github_actions_workflow_isolation_and_full_history_branch_guard() -> None:
    """P2-3：验证工作流将第三方拉取构建（只读）与发布（写权限）隔离，且检查分支全部非自动化提交。"""
    wf_path = REPO_ROOT / ".github" / "workflows" / "build-aggregate.yml"
    wf_text = wf_path.read_text(encoding="utf-8")
    wf = yaml.safe_load(wf_text)

    jobs = wf["jobs"]
    assert set(jobs.keys()) == {"test-and-verify", "build-update", "publish-update"}

    # 只读测试与第三方构建均不得持有写权限
    assert jobs["test-and-verify"]["permissions"] == {"contents": "read"}
    assert jobs["build-update"]["permissions"] == {"contents": "read"}

    # 发布 Job 仅在 build-update 通过门禁后运行，且检查 origin/main..origin/$BRANCH 全部提交
    assert jobs["publish-update"]["needs"] == "build-update"
    assert jobs["publish-update"]["permissions"] == {"contents": "write", "pull-requests": "write"}
    assert 'git log "origin/main..origin/$BRANCH"' in wf_text
    assert "git log -1" not in wf_text
