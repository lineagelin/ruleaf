"""端到端聚合构建测试：单/多插件、禁用排除、失败不覆盖、确定性、锁定模式与 1点点兼容性。"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.models import FetchError, LockMismatchError  # noqa: E402
from build import run_build  # noqa: E402


def _setup_temp_repo(tmp_path: Path) -> Path:
    """在临时目录中准备测试仓库与样本插件。"""
    (tmp_path / "config").mkdir()
    (tmp_path / "loon" / "video_ad").mkdir(parents=True)
    (tmp_path / "loon" / "news_clean").mkdir(parents=True)
    (tmp_path / "loon" / "static_rules").mkdir(parents=True)
    (tmp_path / "docs").mkdir()

    shutil.copyfile(FIXTURES_DIR / "video_ad.plugin", tmp_path / "loon" / "video_ad" / "video_ad.plugin")
    shutil.copyfile(FIXTURES_DIR / "news_clean.plugin", tmp_path / "loon" / "news_clean" / "news_clean.plugin")
    shutil.copyfile(FIXTURES_DIR / "static_rules.plugin", tmp_path / "loon" / "static_rules" / "static_rules.plugin")
    return tmp_path


def test_single_and_multiple_local_plugins_and_disabled_exclusion(tmp_path: Path) -> None:
    """测试 1、2、4：单个/多个本地插件正常聚合；enabled: false 彻底排除全部配置。"""
    repo = _setup_temp_repo(tmp_path)
    cfg = repo / "config" / "subscriptions.yaml"
    lock = repo / "config" / "subscriptions.lock.json"
    site = repo / "docs" / "aggregate-data.js"
    out = repo / "loon" / "ruleaf" / "ruleaf.plugin"

    # 1. 单个本地插件 + 禁用插件
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 测试合集描述
  author: Tester
  homepage: https://example.com/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: true
    category: 广告过滤
  - id: news_clean
    name: 资讯精简
    source: loon/news_clean/news_clean.plugin
    enabled: false
    default_enabled: true
    category: 界面精简
""",
        encoding="utf-8",
    )

    report1 = run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=site,
        cache_dir=repo / ".cache",
        repo_root=repo,
        update=True,
    )
    text1 = out.read_text(encoding="utf-8")
    assert report1["stats"]["enabled_services"] == 1
    assert report1["stats"]["disabled_services"] == 1
    assert "video_adEnabled" in text1
    assert "news_clean" not in text1
    assert "news.example.com" not in text1

    # 2. 启用全部三个本地插件
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 测试合集描述
  author: Tester
  homepage: https://example.com/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: true
    category: 广告过滤
  - id: news_clean
    name: 资讯精简
    source: loon/news_clean/news_clean.plugin
    enabled: true
    default_enabled: false
    category: 界面精简
  - id: static_rules
    name: 静态规则
    source: loon/static_rules/static_rules.plugin
    enabled: true
    default_enabled: true
    category: 分流
""",
        encoding="utf-8",
    )

    report2 = run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=site,
        cache_dir=repo / ".cache",
        repo_root=repo,
        update=True,
    )
    text2 = out.read_text(encoding="utf-8")
    assert report2["stats"]["enabled_services"] == 3
    assert report2["min_loon_version"] == "3.5.1(990)"
    assert report2["stats"]["deduped_rules"] == 1
    assert any(w["code"] == "rule_policy_conflict" for w in report2["warnings"])
    assert "news_cleanEnabled = switch,false,type=boolean,tag=资讯精简 · 启用服务" in text2
    assert "static_rulesEnabled" not in text2
    assert "静态规则 (static_rules)" in report2["uncontrollable_services"]
    # 网站数据应标记为 published: true
    assert '"published": true' in site.read_text(encoding="utf-8")


def test_build_failure_preserves_existing_output(tmp_path: Path) -> None:
    """测试 19：构建失败时不得覆盖或破坏上一次成功生成的合集文件。"""
    repo = _setup_temp_repo(tmp_path)
    cfg = repo / "config" / "subscriptions.yaml"
    lock = repo / "config" / "subscriptions.lock.json"
    out = repo / "loon" / "ruleaf" / "ruleaf.plugin"

    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )
    run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=None,
        cache_dir=repo / ".cache",
        repo_root=repo,
        update=True,
    )
    previous_bytes = out.read_bytes()

    # 引入一个不存在的本地插件导致构建失败
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: true
  - id: missing
    name: 缺失插件
    source: loon/missing/missing.plugin
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )
    with pytest.raises(FetchError):
        run_build(
            config_path=cfg,
            lock_path=lock,
            site_data_path=None,
            cache_dir=repo / ".cache",
            repo_root=repo,
            update=True,
        )

    assert out.read_bytes() == previous_bytes


def test_consecutive_builds_deterministic_and_locked_mode(tmp_path: Path) -> None:
    """测试 20 & 24：连续构建逐字节完全一致；禁用自动更新时不修改锁定文件且内容变更时报告差异。"""
    repo = _setup_temp_repo(tmp_path)
    cfg = repo / "config" / "subscriptions.yaml"
    lock = repo / "config" / "subscriptions.lock.json"
    site = repo / "docs" / "aggregate-data.js"
    out = repo / "loon" / "ruleaf" / "ruleaf.plugin"

    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: 测试合集
  description: 描述
  author: Tester
  homepage: https://example.com
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: video_ad
    name: 视频去广告
    source: loon/video_ad/video_ad.plugin
    enabled: true
    default_enabled: true
""",
        encoding="utf-8",
    )

    r1 = run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=site,
        cache_dir=repo / ".cache",
        repo_root=repo,
        update=True,
    )
    first_plugin = out.read_bytes()
    first_lock = lock.read_bytes()
    first_site = site.read_bytes()

    # 第二次连续构建（locked 模式）：完全一致且不修改锁定文件
    r2 = run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=site,
        cache_dir=repo / ".cache",
        repo_root=repo,
        update=False,
    )
    assert out.read_bytes() == first_plugin
    assert lock.read_bytes() == first_lock
    assert site.read_bytes() == first_site
    assert r2["plugin_changed"] is False
    assert r2["lock_changed"] is False

    # 普通订阅无需额外声明即可通过严格检查，网站提供导入。
    checked = run_build(
        config_path=cfg,
        lock_path=lock,
        site_data_path=site,
        cache_dir=repo / ".cache",
        repo_root=repo,
        check_only=True,
        strict_publish=True,
    )
    assert checked["publishable"] is True
    assert checked["publish_blockers"] == []
    assert '"published": true' in site.read_text(encoding="utf-8")

    # 上游文件变更后，locked 模式（不开启 --update）应抛出 LockMismatchError 且不修改锁定文件
    src_file = repo / "loon" / "video_ad" / "video_ad.plugin"
    src_file.write_text(src_file.read_text(encoding="utf-8") + "\n# upstream updated\n", encoding="utf-8")
    with pytest.raises(LockMismatchError, match="SHA-256 发生变化"):
        run_build(
            config_path=cfg,
            lock_path=lock,
            site_data_path=site,
            cache_dir=repo / ".cache",
            repo_root=repo,
            update=False,
        )
    assert lock.read_bytes() == first_lock
    assert out.read_bytes() == first_plugin


def test_real_alittletea_plugin_compatibility_and_aggregate() -> None:
    """测试 25：验证真实仓库中 1点点独立插件未被破坏且聚合结果与 JS 参数完全兼容。"""
    standalone_path = REPO_ROOT / "loon" / "alittletea" / "alittletea.plugin"
    standalone_js = REPO_ROOT / "loon" / "alittletea" / "alittletea.js"
    aggregate_path = REPO_ROOT / "loon" / "ruleaf" / "ruleaf.plugin"
    lock_path = REPO_ROOT / "config" / "subscriptions.lock.json"

    assert standalone_path.is_file()
    assert standalone_js.is_file()
    assert aggregate_path.is_file()
    assert lock_path.is_file()

    # 运行 --check 校验真实仓库配置
    report = run_build(
        config_path=REPO_ROOT / "config" / "subscriptions.yaml",
        lock_path=lock_path,
        site_data_path=REPO_ROOT / "docs" / "aggregate-data.js",
        cache_dir=REPO_ROOT / ".cache" / "subscriptions",
        repo_root=REPO_ROOT,
        check_only=True,
    )
    assert report["stats"]["enabled_services"] == 1
    assert report["stats"]["scripts"] == 2
    assert report["stats"]["cron"] == 1

    agg_text = aggregate_path.read_text(encoding="utf-8")
    # 1. 服务总开关正确生成
    assert "alittleteaEnabled = switch,true,type=boolean,tag=1点点 · 启用服务" in agg_text
    # 2. 原 JS 参数名保持完全兼容（alittletea.js 通过 $argument.autoResign / $argument.shareTask 读取）
    assert "autoResign = switch,true,type=boolean,tag=1点点 · 使用已有次数补签" in agg_text
    assert "shareTask = switch,true,type=boolean,tag=1点点 · 分享积分任务" in agg_text
    assert "{${autoResign}, ${shareTask}}" in agg_text
    # 3. 两条脚本均由 alittleteaEnabled 控制，且保留原 tag/timeout/requires_body
    assert 'with enable=${alittleteaEnabled}, tag="1点点获取登录凭证", timeout=10, requires_body=true' in agg_text
    assert 'with enable=${alittleteaEnabled}, tag="1点点签到", timeout=600' in agg_text
    # 4. 确认 alittletea.js 确实读取 autoResign 和 shareTask
    js_text = standalone_js.read_text(encoding="utf-8")
    assert "autoResign" in js_text and "shareTask" in js_text
    # 5. MitM 域名保持精确，未扩大解密范围
    assert "[MitM]\nhostname = crmapi.alittle-group.cn" in agg_text
    # 6. 确认锁定文件记录了 alittletea
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    assert "alittletea" in lock_data["subscriptions"]
