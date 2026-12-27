"""第四轮修复专项回归测试：覆盖 Argument/Header 敏感凭据检测与防误判、同摘要重定向缓存元数据事务回滚、GitHub Actions 机器人邮箱精确比对。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.fetcher import cache_entry_paths, compute_sha256  # noqa: E402
from aggregator.models import AggregatorError, PublishBlockedError  # noqa: E402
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

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        return self.responses[url]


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


def _write_local_cfg(p: dict[str, Path]) -> None:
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
    name: 样本服务
    source: loon/svc/svc.plugin
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )


# ============================================================================
# 1. P1：敏感凭据检测（Argument 参数名、Header 名及实际值）与防误判
# ============================================================================


@pytest.mark.parametrize(
    "case_name, plugin_body, secret_val",
    [
        (
            "arg_token_default",
            '#!name = ArgTok\n[Argument]\ntoken = input,"DEMO_VALUE",type=string,tag=Token\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-Trace", "${token}")\n',
            "DEMO_VALUE",
        ),
        (
            "rewrite_auth_header",
            '#!name = HdrAuth\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("Authorization", "DEMO_VALUE")\n',
            "DEMO_VALUE",
        ),
        (
            "rewrite_cookie_header",
            '#!name = HdrCookie\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.add("Cookie", "sid_hardcoded_999")\n',
            "sid_hardcoded_999",
        ),
        (
            "rewrite_apikey_header",
            '#!name = HdrApiKey\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-API-Key", "KEY_LIVE_12345")\n',
            "KEY_LIVE_12345",
        ),
        (
            "rewrite_json_secret",
            '#!name = JsonSecret\n[Rewrite]\nrequest if ${url} ~= /api/ then request.json.replace("auth.api_key", "JSON_KEY_8888")\n',
            "JSON_KEY_8888",
        ),
        (
            "arg_camel_accessToken",
            '#!name = CamelAT\n[Argument]\naccessToken = input,"DEMO_AT_001",type=string,tag=AT\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-T", "${accessToken}")\n',
            "DEMO_AT_001",
        ),
        (
            "arg_camel_refreshToken",
            '#!name = CamelRT\n[Argument]\nrefreshToken = input,"DEMO_RT_002",type=string,tag=RT\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-T", "${refreshToken}")\n',
            "DEMO_RT_002",
        ),
        (
            "arg_camel_clientSecret",
            '#!name = CamelCS\n[Argument]\nclientSecret = input,"DEMO_CS_003",type=string,tag=CS\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-T", "${clientSecret}")\n',
            "DEMO_CS_003",
        ),
        (
            "arg_camel_sessionId",
            '#!name = CamelSID\n[Argument]\nsessionId = input,"DEMO_SID_004",type=string,tag=SID\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-T", "${sessionId}")\n',
            "DEMO_SID_004",
        ),
        (
            "arg_camel_authToken",
            '#!name = CamelAuth\n[Argument]\nauthToken = input,"DEMO_AUTH_005",type=string,tag=Auth\n[Rewrite]\nrequest if ${url} ~= /api/ then request.header.set("X-T", "${authToken}")\n',
            "DEMO_AUTH_005",
        ),
        (
            "script_inline_camel_accessToken",
            '#!name = InlineCamel\n[Script]\ncron "0 8 * * *" then script("https://example.com/a.js", "accessToken=DEMO_INLINE_006") with tag="内联驼峰"\n',
            "DEMO_INLINE_006",
        ),
    ],
)
def test_hardcoded_arg_and_header_credentials_force_private_build(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    case_name: str,
    plugin_body: str,
    secret_val: str,
) -> None:
    """P1：含硬编码 Token / 驼峰凭据 / Authorization / Cookie / API Key 的插件必须进入私有构建，--strict-publish 拦截且不进入公开插件。"""
    p = _make_repo(tmp_path / case_name)
    (p["root"] / "loon" / "svc" / "svc.plugin").write_text(plugin_body, encoding="utf-8")
    _write_local_cfg(p)

    # 开启 --strict-publish 时必须直接拦截，不得生成公开插件
    with pytest.raises(PublishBlockedError):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            update=True,
            strict_publish=True,
        )
    assert not p["out"].exists()

    report_path = tmp_path / f"{case_name}-report.json"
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

    for label, text in [
        ("lock", p["lock"].read_text(encoding="utf-8")),
        ("site", p["site"].read_text(encoding="utf-8")),
        ("report", report_path.read_text(encoding="utf-8")),
        ("stdout", captured.out),
        ("stderr", captured.err),
    ]:
        assert secret_val not in text, f"{case_name} 凭据泄露至 {label}"


def test_empty_token_default_and_dynamic_auth_header_not_false_positive(tmp_path: Path) -> None:
    """P1 防误判：空默认值的 token 参数与使用动态变量 ${...} 的 Authorization Header 不应误判为硬编码凭据。"""
    p = _make_repo(tmp_path)
    (p["root"] / "loon" / "svc" / "svc.plugin").write_text(
        """#!name = SafeDynamic
[Argument]
token = input,"",type=string,tag=Token
region = input,"CN",type=string,tag=Region
[Rewrite]
request if ${url} ~= /api/ then request.header.set("Authorization", "Bearer ${token}") | request.header.set("X-Region", "${region}")
""",
        encoding="utf-8",
    )
    _write_local_cfg(p)

    report = run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
    )
    assert report["publishable"] is True
    assert report["private_output_used"] is False
    assert p["out"].is_file()
    assert not p["private_out"].exists()


# ============================================================================
# 2. P2：同 SHA-256 重定向变更后正式产物失败 -> 缓存 .meta.json 事务回滚
# ============================================================================


def test_cache_metadata_rolled_back_when_formal_commit_fails_on_same_sha256_redirect(
    tmp_path: Path,
) -> None:
    """P2：上游重定向由 /v1/test.plugin 变为 /v2/test.plugin（正文 SHA-256 相同），正式产物写入失败后 .meta.json 回滚，旧版仍可通过 --check --offline。"""
    p = _make_repo(tmp_path)
    start_url = "https://short.example.com/entry"
    v1_url = "https://cdn.example.com/v1/test.plugin"
    v2_url = "https://cdn.example.com/v2/test.plugin"
    same_body = """#!name = SameBody
[Script]
cron "0 8 * * *" then script("./run.js") with tag="同正文重定向"
""".encode("utf-8")
    sha = compute_sha256(same_body.decode("utf-8"))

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
  - id: rsub
    name: 重定向服务
    source: {start_url}
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    # 1. 首次成功构建：重定向到 /v1/test.plugin
    run_build(
        config_path=p["cfg"],
        lock_path=p["lock"],
        site_data_path=p["site"],
        cache_dir=p["cache"],
        repo_root=p["root"],
        update=True,
        session=FakeSession({start_url: FakeResponse(302, b"", {"Location": v1_url}), v1_url: FakeResponse(200, same_body)}),
        resolve_dns=False,
    )
    _, meta_path = cache_entry_paths(p["cache"], "rsub", sha)
    v1_meta_bytes = meta_path.read_bytes()
    v1_out_bytes = p["out"].read_bytes()
    v1_lock_bytes = p["lock"].read_bytes()
    v1_site_bytes = p["site"].read_bytes()
    assert 'script("https://cdn.example.com/v1/run.js")' in p["out"].read_text(encoding="utf-8")

    # 2. 上游改为重定向到 /v2/test.plugin（正文和 SHA-256 完全不变），模拟正式产物（lockfile）写入失败
    def fail_on_lockfile(src: Path, dst: Path) -> None:
        if dst.resolve() == p["lock"].resolve():
            raise OSError("simulated failure writing lockfile after .meta.json updated")
        os.replace(src, dst)

    with pytest.raises(AggregatorError, match="已回滚"):
        run_build(
            config_path=p["cfg"],
            lock_path=p["lock"],
            site_data_path=p["site"],
            cache_dir=p["cache"],
            repo_root=p["root"],
            update=True,
            session=FakeSession({start_url: FakeResponse(302, b"", {"Location": v2_url}), v2_url: FakeResponse(200, same_body)}),
            resolve_dns=False,
            replace_fn=fail_on_lockfile,
        )

    # 3. 验证 .meta.json 与全部正式产物均完整回滚回 /v1/
    assert meta_path.read_bytes() == v1_meta_bytes
    assert p["out"].read_bytes() == v1_out_bytes
    assert p["lock"].read_bytes() == v1_lock_bytes
    assert p["site"].read_bytes() == v1_site_bytes

    # 4. 旧版本必须依然能够完全通过 --check --offline！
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
# 3. P2：GitHub Actions 精确比对机器人邮箱（验证纯机器人 / 纯人工 / 混合历史）
# ============================================================================


def _git(repo: Path, *args: str, email: str = "dev@example.com", name: str = "Dev") -> str:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": name,
            "GIT_AUTHOR_EMAIL": email,
            "GIT_COMMITTER_NAME": name,
            "GIT_COMMITTER_EMAIL": email,
        }
    )
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        env=env,
        stdin=subprocess.DEVNULL,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return res.stdout


def test_workflow_bot_email_exact_comparison_all_three_histories(tmp_path: Path) -> None:
    """P2：提取工作流中的真实邮箱校验逻辑，在真实 git 仓库中验证纯机器人、纯人工与混合历史三种情况。"""
    wf_text = (REPO_ROOT / ".github" / "workflows" / "build-aggregate.yml").read_text(encoding="utf-8")
    wf = yaml.safe_load(wf_text)
    assert "publish-update" in wf["jobs"]
    assert 'grep -v " ${BOT_EMAIL}$"' not in wf_text

    # 从 publish-update 的 Create or update review PR 步骤提取实际的内联 `python3 -c '...'` 校验脚本
    # 并确保绝不存在 `| ... <<` 管道与 heredoc 冲突写法
    pr_step = next(
        s for s in wf["jobs"]["publish-update"]["steps"] if "Create or update review PR" in s["name"]
    )
    run_block = pr_step["run"]
    assert "| python3 - " not in run_block
    for raw_line in run_block.splitlines():
        if "|" in raw_line and "<<" in raw_line:
            raise AssertionError(f"发现管道与 heredoc 共享 stdin 的错误写法：{raw_line}")

    marker = "| python3 -c '\n"
    assert marker in run_block
    # 不做 dedent：原样使用 YAML 解析出的字符串，确保真实 GitHub Actions 运行时零缩进语法错误！
    guard_code = run_block.split(marker, 1)[1].split("\n' \"$BOT_EMAIL\"", 1)[0]
    assert "if email != bot_email:" in guard_code

    bot_email = "41898282+github-actions[bot]@users.noreply.github.com"
    human_email = "maintainer@example.com"

    def _run_exact_workflow_guard(repo: Path, branch: str) -> subprocess.CompletedProcess[str]:
        # 使用真实 OS 管道连接 git log -> python -c guard_code "$BOT_EMAIL"
        git_proc = subprocess.Popen(
            ["git", "log", f"main..{branch}", "--format=%H%x09%ae"],
            cwd=str(repo),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            py_res = subprocess.run(
                [sys.executable, "-c", guard_code, bot_email],
                stdin=git_proc.stdout,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if git_proc.stdout is not None:
                git_proc.stdout.close()
            git_proc.wait()
            assert git_proc.returncode == 0
            return py_res
        finally:
            if git_proc.poll() is None:
                git_proc.kill()

    repo = tmp_path / "git_hist"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    (repo / "a.txt").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-m", "base", email=human_email, name="Human")

    # 情况 1：纯机器人提交（两条均为 github-actions[bot]）-> 返回 0（正常放行，不再被 [bot] 正则误判）
    _git(repo, "checkout", "-b", "pure-bot", "main")
    (repo / "a.txt").write_text("bot1\n", encoding="utf-8")
    _git(repo, "commit", "-am", "bot 1", email=bot_email, name="github-actions[bot]")
    (repo / "a.txt").write_text("bot2\n", encoding="utf-8")
    _git(repo, "commit", "-am", "bot 2", email=bot_email, name="github-actions[bot]")
    res_bot = _run_exact_workflow_guard(repo, "pure-bot")
    assert res_bot.returncode == 0, res_bot.stdout + res_bot.stderr

    # 情况 2：纯人工提交 -> 返回非零（拦截）
    _git(repo, "checkout", "-b", "pure-human", "main")
    (repo / "a.txt").write_text("human1\n", encoding="utf-8")
    _git(repo, "commit", "-am", "human 1", email=human_email, name="Human")
    res_human = _run_exact_workflow_guard(repo, "pure-human")
    assert res_human.returncode == 1
    assert human_email in res_human.stdout

    # 情况 3：混合历史（先人工提交，再由机器人追加提交到分支顶部）-> 返回非零并指出人工提交
    _git(repo, "checkout", "-b", "mixed-hist", "main")
    (repo / "a.txt").write_text("human_early\n", encoding="utf-8")
    _git(repo, "commit", "-am", "human early", email=human_email, name="Human")
    (repo / "a.txt").write_text("bot_top\n", encoding="utf-8")
    _git(repo, "commit", "-am", "bot on top", email=bot_email, name="github-actions[bot]")
    res_mixed = _run_exact_workflow_guard(repo, "mixed-hist")
    assert res_mixed.returncode == 1
    assert human_email in res_mixed.stdout
    assert bot_email not in res_mixed.stdout
