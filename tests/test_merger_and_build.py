"""端到端聚合构建测试：单/多插件、总开关矩阵、失败保护、确定性、工作流结构与 1点点兼容性。"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.fetcher import compute_sha256  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import AggregateMeta, FetchedPlugin, FetchError, SubscriptionItem  # noqa: E402
from aggregator.parser import parse_plugin  # noqa: E402
from aggregator.renderer import render_plugin  # noqa: E402
from aggregator.validator import validate_merged, validate_rendered_text  # noqa: E402
from build import run_build  # noqa: E402


def _setup_temp_repo(tmp_path: Path) -> Path:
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
    repo = _setup_temp_repo(tmp_path)
    cfg = repo / "config" / "subscriptions.yaml"
    site = repo / "docs" / "aggregate-data.js"
    out = repo / "loon" / "ruleaf" / "ruleaf.plugin"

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

    report1 = run_build(config_path=cfg, site_data_path=site, repo_root=repo)
    text1 = out.read_text(encoding="utf-8")
    assert report1["stats"]["enabled_services"] == 1
    assert report1["stats"]["disabled_services"] == 1
    assert "video_adEnabled" in text1
    assert "news_clean" not in text1 and "news.example.com" not in text1

    # 启用全部三个插件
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

    report2 = run_build(config_path=cfg, site_data_path=site, repo_root=repo)
    text2 = out.read_text(encoding="utf-8")
    assert report2["stats"]["enabled_services"] == 3
    assert report2["min_loon_version"] == "3.5.1(990)"
    assert report2["stats"]["deduped_rules"] == 1
    assert any(w["code"] == "rule_policy_conflict" for w in report2["warnings"])
    assert "news_cleanEnabled = switch,false,type=boolean,tag=资讯精简 · 启用服务" in text2
    assert "static_rulesEnabled" not in text2
    assert "静态规则 (static_rules)" in report2["uncontrollable_services"]
    assert '"published": true' in site.read_text(encoding="utf-8")


def test_master_switch_enable_matrix_and_legacy_scripts(tmp_path: Path) -> None:
    agg = AggregateMeta(
        id="ruleaf",
        name="Ruleaf",
        description="测试",
        author="T",
        homepage="https://example.com",
        icon="https://example.com/icon.png",
        output="loon/ruleaf/ruleaf.plugin",
    )
    src = """#!name = Matrix
[Argument]
dynFlag = switch,true,type=boolean,tag=独立子开关
[Script]
cron "0 1 * * *" then script("https://example.com/a.js") with enable=true, tag="固定开定时"
cron "0 2 * * *" then script("https://example.com/b.js") with enable=false, tag="固定关定时"
request if ${url} ~= /matrix\\.example\\.com/ then script("https://example.com/c.js") with enable=${dynFlag}, tag="动态HTTP"
cron "0 3 * * *" then script("https://example.com/d.js") with enable=${dynFlag}, tag="动态Cron"
http-request ^https://legacy\\.example\\.com/api script-path=https://example.com/leg.js, tag=旧请求, enable=true
[MitM]
hostname = matrix.example.com
"""
    sub = SubscriptionItem(id="mtx", name="矩阵服务", source="loon/mtx/mtx.plugin", default_enabled=False)
    parsed = parse_plugin(
        FetchedPlugin(
            subscription=sub,
            source_type="local",
            content=src,
            sha256=compute_sha256(src),
            resolved_source=sub.source,
            display_source=sub.source,
        )
    )
    merged = merge_plugins([parsed], [], agg, tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)

    assert "mtxEnabled = switch,false,type=boolean,tag=矩阵服务 · 启用服务" in text
    assert 'cron "0 1 * * *" then script("https://example.com/a.js") with enable=${mtxEnabled}, tag="矩阵服务 · 固定开定时"' in text
    assert 'cron "0 2 * * *" then script("https://example.com/b.js") with enable=false, tag="矩阵服务 · 固定关定时"' in text
    assert 'with enable=${mtx_dynFlag}, tag="矩阵服务 · 动态HTTP"' in text
    assert 'cron "0 3 * * *" then script("https://example.com/d.js") with enable=${mtx_dynFlag}, tag="矩阵服务 · 动态Cron"' in text
    assert "enable={mtxEnabled}" in text
    assert merged.services[0].control_level == "partial"
    assert merged.services[0].controlled_scripts_count == 3
    assert len(merged.services[0].uncontrolled_crons) == 1


def test_build_failure_preserves_existing_output_and_consecutive_builds_deterministic(tmp_path: Path) -> None:
    repo = _setup_temp_repo(tmp_path)
    cfg = repo / "config" / "subscriptions.yaml"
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
    r1 = run_build(config_path=cfg, site_data_path=site, repo_root=repo)
    assert r1["plugin_changed"] is True
    first_plugin = out.read_bytes()
    first_site = site.read_bytes()

    # 连续构建逐字节一致且跳过无意义重写
    r2 = run_build(config_path=cfg, site_data_path=site, repo_root=repo)
    assert r2["plugin_changed"] is False
    assert r2["site_changed"] is False
    assert out.read_bytes() == first_plugin
    assert site.read_bytes() == first_site

    # --check 模式仅验证不修改文件
    r_chk = run_build(config_path=cfg, site_data_path=site, repo_root=repo, check_only=True)
    assert r_chk["check_only"] is True
    assert out.read_bytes() == first_plugin

    # 引入缺失插件导致构建失败 -> 已有产物保持不变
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
  - id: missing
    name: 缺失插件
    source: loon/missing/missing.plugin
    enabled: true
""",
        encoding="utf-8",
    )
    with pytest.raises(FetchError):
        run_build(config_path=cfg, site_data_path=site, repo_root=repo)
    assert out.read_bytes() == first_plugin
    assert site.read_bytes() == first_site


@pytest.mark.parametrize("service_id", ["alittletea", "suntory", "smzdm", "heybox"])
def test_manual_menu_icon_is_separate_from_plugin_icon(service_id: str) -> None:
    folder = REPO_ROOT / "loon" / service_id
    source = (folder / f"{service_id}.plugin").read_text(encoding="utf-8")
    base = f"https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/{service_id}/{service_id}"
    assert f"#!icon = {base}.jpg" in source.splitlines()
    assert (folder / f"{service_id}.jpg").read_bytes() == (REPO_ROOT / "docs/assets" / f"{service_id}.jpg").read_bytes()
    menu = next(line for line in source.splitlines() if line.startswith("generic then "))
    assert f'img_url="{base}-menu.png"' in menu
    # PNG 的 IHDR 应声明 512 × 512 像素及 RGBA 色彩类型。
    png = (folder / f"{service_id}-menu.png").read_bytes()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert int.from_bytes(png[16:20], "big") == int.from_bytes(png[20:24], "big") == 512
    assert png[25] == 6


def test_real_alittletea_plugin_compatibility_in_isolated_temp_dir(tmp_path: Path) -> None:
    """在临时目录中验证真实 1点点独立插件的聚合兼容性（与仓库当前 subscriptions.yaml 解耦）。"""
    standalone_plugin = REPO_ROOT / "loon" / "alittletea" / "alittletea.plugin"
    standalone_js = REPO_ROOT / "loon" / "alittletea" / "alittletea.js"
    assert standalone_plugin.is_file() and standalone_js.is_file()

    (tmp_path / "loon" / "alittletea").mkdir(parents=True)
    (tmp_path / "loon" / "ruleaf").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "docs").mkdir()
    shutil.copyfile(standalone_plugin, tmp_path / "loon" / "alittletea" / "alittletea.plugin")
    shutil.copyfile(standalone_js, tmp_path / "loon" / "alittletea" / "alittletea.js")
    shutil.copyfile(REPO_ROOT / "loon" / "ruleaf" / "ruleaf.png", tmp_path / "loon" / "ruleaf" / "ruleaf.png")

    cfg = tmp_path / "config" / "subscriptions.yaml"
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: Ruleaf
  description: 自用广告过滤、界面精简及自动签到合集。
  author: LineageLin
  homepage: https://lineagelin.github.io/ruleaf/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: alittletea
    name: 1点点
    source: loon/alittletea/alittletea.plugin
    enabled: true
    default_enabled: true
    category: 签到
    author: TG@ZenMoFiShi
    homepage: https://github.com/ZenmoFeiShi/Qx/blob/main/alittle_sign.js
""",
        encoding="utf-8",
    )
    site = tmp_path / "docs" / "aggregate-data.js"
    report = run_build(config_path=cfg, site_data_path=site, repo_root=tmp_path)
    assert report["stats"]["enabled_services"] == 1
    assert report["stats"]["scripts"] == 5
    assert report["stats"]["cron"] == 2

    agg_text = (tmp_path / "loon" / "ruleaf" / "ruleaf.plugin").read_text(encoding="utf-8")
    assert 'generic then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/alittletea/alittletea.js", {${autoResign}, ${shareTask}}) with enable=${alittleteaEnabled}, tag="1点点手动签到", img_url="https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/alittletea/alittletea-menu.png", timeout=480' in agg_text
    assert "#!icon = https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.png" in agg_text
    assert "alittleteaEnabled = switch,true,type=boolean,tag=1点点 · 启用服务" in agg_text
    assert "autoResign = switch,true,type=boolean,tag=1点点 · 使用已有次数补签" in agg_text
    assert "shareTask = switch,true,type=boolean,tag=1点点 · 分享积分任务" in agg_text
    assert "{${autoResign}, ${shareTask}, ${alittleteaEnabled}}" in agg_text
    assert 'with enable=${alittleteaEnabled}, tag="1点点获取登录凭证", timeout=10, requires_body=true' in agg_text
    assert 'with enable=${alittleteaEnabled}, tag="1点点签到", timeout=480' in agg_text
    assert 'cron "10 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.js", {${alittleteaEnabled}}) with tag="Ruleaf签到汇总", timeout=30' in agg_text
    assert "[MitM]\nhostname = crmapi.alittle-group.cn" in agg_text

    js_text = standalone_js.read_text(encoding="utf-8")
    assert "autoResign" in js_text and "shareTask" in js_text


def test_real_suntory_plugin_compatibility_in_isolated_temp_dir(tmp_path: Path) -> None:
    """在临时目录中验证真实三得利独立插件的聚合兼容性（与仓库当前 subscriptions.yaml 解耦）。"""
    standalone_plugin = REPO_ROOT / "loon" / "suntory" / "suntory.plugin"
    standalone_js = REPO_ROOT / "loon" / "suntory" / "suntory.js"
    standalone_icon = REPO_ROOT / "loon" / "suntory" / "suntory.jpg"
    docs_icon = REPO_ROOT / "docs" / "assets" / "suntory.jpg"
    assert standalone_plugin.is_file() and standalone_js.is_file()
    assert standalone_icon.is_file() and docs_icon.is_file()
    assert standalone_icon.read_bytes() == docs_icon.read_bytes()

    (tmp_path / "loon" / "suntory").mkdir(parents=True)
    (tmp_path / "loon" / "ruleaf").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "docs").mkdir()
    shutil.copyfile(standalone_plugin, tmp_path / "loon" / "suntory" / "suntory.plugin")
    shutil.copyfile(standalone_js, tmp_path / "loon" / "suntory" / "suntory.js")
    shutil.copyfile(REPO_ROOT / "loon" / "ruleaf" / "ruleaf.png", tmp_path / "loon" / "ruleaf" / "ruleaf.png")

    cfg = tmp_path / "config" / "subscriptions.yaml"
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: Ruleaf
  description: 自用广告过滤、界面精简及自动签到合集。
  author: LineageLin
  homepage: https://lineagelin.github.io/ruleaf/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: suntory
    name: 三得利
    source: loon/suntory/suntory.plugin
    enabled: true
    default_enabled: true
    category: 签到
    author: TG@xzxxn777
    homepage: https://github.com/xzxxn777/Surge/blob/main/Script/SDL/SDL.js
""",
        encoding="utf-8",
    )
    site = tmp_path / "docs" / "aggregate-data.js"
    report = run_build(config_path=cfg, site_data_path=site, repo_root=tmp_path)
    assert report["stats"]["enabled_services"] == 1
    assert report["stats"]["scripts"] == 5
    assert report["stats"]["cron"] == 2

    agg_text = (tmp_path / "loon" / "ruleaf" / "ruleaf.plugin").read_text(encoding="utf-8")
    assert 'generic then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/suntory/suntory.js") with enable=${suntoryEnabled}, tag="三得利手动签到", img_url="https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/suntory/suntory-menu.png", timeout=480' in agg_text
    assert "suntoryEnabled = switch,true,type=boolean,tag=三得利 · 启用服务" in agg_text
    assert "collectTask" not in agg_text
    assert 'with enable=${suntoryEnabled}, tag="三得利获取登录凭证", timeout=10, requires_body=true' in agg_text
    assert 'cron "0 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/suntory/suntory.js", {${suntoryEnabled}}) with enable=${suntoryEnabled}, tag="三得利签到", timeout=480' in agg_text
    assert 'cron "10 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.js", {${suntoryEnabled}}) with tag="Ruleaf签到汇总", timeout=30' in agg_text
    assert "[MitM]\nhostname = xiaodian.miyatech.com" in agg_text

    js_text = standalone_js.read_text(encoding="utf-8")
    assert "collectTask" not in js_text

    index_text = (REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for line in standalone_plugin.read_text(encoding="utf-8").splitlines():
        if line.startswith("#!desc = "):
            suntory_desc = line[len("#!desc = "):].strip()
            assert f'summary: "{suntory_desc}"' in index_text
            break


def test_real_smzdm_plugin_compatibility_in_isolated_temp_dir(tmp_path: Path) -> None:
    """在临时目录中验证真实什么值得买独立插件的聚合兼容性（与仓库当前 subscriptions.yaml 解耦）。"""
    standalone_plugin = REPO_ROOT / "loon" / "smzdm" / "smzdm.plugin"
    standalone_js = REPO_ROOT / "loon" / "smzdm" / "smzdm.js"
    standalone_icon = REPO_ROOT / "loon" / "smzdm" / "smzdm.jpg"
    docs_icon = REPO_ROOT / "docs" / "assets" / "smzdm.jpg"
    assert standalone_plugin.is_file() and standalone_js.is_file()
    assert standalone_icon.is_file() and docs_icon.is_file()
    assert standalone_icon.read_bytes() == docs_icon.read_bytes()

    (tmp_path / "loon" / "smzdm").mkdir(parents=True)
    (tmp_path / "loon" / "ruleaf").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "docs").mkdir()
    shutil.copyfile(standalone_plugin, tmp_path / "loon" / "smzdm" / "smzdm.plugin")
    shutil.copyfile(standalone_js, tmp_path / "loon" / "smzdm" / "smzdm.js")
    shutil.copyfile(REPO_ROOT / "loon" / "ruleaf" / "ruleaf.png", tmp_path / "loon" / "ruleaf" / "ruleaf.png")

    cfg = tmp_path / "config" / "subscriptions.yaml"
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: Ruleaf
  description: 自用广告过滤、界面精简及自动签到合集。
  author: LineageLin
  homepage: https://lineagelin.github.io/ruleaf/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: smzdm
    name: 什么值得买
    source: loon/smzdm/smzdm.plugin
    enabled: true
    default_enabled: true
    category: 签到
    author: enwaiax
    homepage: https://github.com/enwaiax/smzdm-bot/blob/main/src/smzdm_bot/tasks/checkin.py
""",
        encoding="utf-8",
    )
    site = tmp_path / "docs" / "aggregate-data.js"
    report = run_build(config_path=cfg, site_data_path=site, repo_root=tmp_path)
    assert report["stats"]["enabled_services"] == 1
    assert report["stats"]["scripts"] == 5
    assert report["stats"]["cron"] == 2

    agg_text = (tmp_path / "loon" / "ruleaf" / "ruleaf.plugin").read_text(encoding="utf-8")
    assert 'generic then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/smzdm/smzdm.js") with enable=${smzdmEnabled}, tag="什么值得买手动签到", img_url="https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/smzdm/smzdm-menu.png", timeout=480' in agg_text
    assert "smzdmEnabled = switch,true,type=boolean,tag=什么值得买 · 启用服务" in agg_text
    assert 'with enable=${smzdmEnabled}, tag="什么值得买获取登录凭证", timeout=10, requires_body=true' in agg_text
    assert 'cron "0 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/smzdm/smzdm.js", {${smzdmEnabled}}) with enable=${smzdmEnabled}, tag="什么值得买签到", timeout=480' in agg_text
    assert 'cron "10 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.js", {${smzdmEnabled}}) with tag="Ruleaf签到汇总", timeout=30' in agg_text
    assert "[MitM]\nhostname = user-api.smzdm.com" in agg_text

    index_text = (REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for line in standalone_plugin.read_text(encoding="utf-8").splitlines():
        if line.startswith("#!desc = "):
            smzdm_desc = line[len("#!desc = "):].strip()
            assert f'summary: "{smzdm_desc}"' in index_text
            break


def test_real_heybox_plugin_compatibility_in_isolated_temp_dir(tmp_path: Path) -> None:
    """在临时目录中验证真实小黑盒独立插件的聚合兼容性（与仓库当前 subscriptions.yaml 解耦）。"""
    standalone_plugin = REPO_ROOT / "loon" / "heybox" / "heybox.plugin"
    standalone_js = REPO_ROOT / "loon" / "heybox" / "heybox.js"
    standalone_icon = REPO_ROOT / "loon" / "heybox" / "heybox.jpg"
    docs_icon = REPO_ROOT / "docs" / "assets" / "heybox.jpg"
    assert standalone_plugin.is_file() and standalone_js.is_file()
    assert standalone_icon.is_file() and docs_icon.is_file()
    assert standalone_icon.read_bytes() == docs_icon.read_bytes()

    (tmp_path / "loon" / "heybox").mkdir(parents=True)
    (tmp_path / "loon" / "ruleaf").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "docs").mkdir()
    shutil.copyfile(standalone_plugin, tmp_path / "loon" / "heybox" / "heybox.plugin")
    shutil.copyfile(standalone_js, tmp_path / "loon" / "heybox" / "heybox.js")
    shutil.copyfile(REPO_ROOT / "loon" / "ruleaf" / "ruleaf.png", tmp_path / "loon" / "ruleaf" / "ruleaf.png")

    cfg = tmp_path / "config" / "subscriptions.yaml"
    cfg.write_text(
        """version: 1
aggregate:
  id: ruleaf
  name: Ruleaf
  description: 自用广告过滤、界面精简及自动签到合集。
  author: LineageLin
  homepage: https://lineagelin.github.io/ruleaf/#rule/ruleaf
  output: loon/ruleaf/ruleaf.plugin
subscriptions:
  - id: heybox
    name: 小黑盒
    source: loon/heybox/heybox.plugin
    enabled: true
    default_enabled: true
    category: 签到
    author: Cansiny0320
    homepage: https://github.com/Cansiny0320/heybox-daily/blob/main/src/tasks.ts
""",
        encoding="utf-8",
    )
    site = tmp_path / "docs" / "aggregate-data.js"
    report = run_build(config_path=cfg, site_data_path=site, repo_root=tmp_path)
    assert report["stats"]["enabled_services"] == 1
    assert report["stats"]["scripts"] == 5
    assert report["stats"]["cron"] == 2

    agg_text = (tmp_path / "loon" / "ruleaf" / "ruleaf.plugin").read_text(encoding="utf-8")
    assert 'generic then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/heybox/heybox.js") with enable=${heyboxEnabled}, tag="小黑盒手动签到", img_url="https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/heybox/heybox-menu.png", timeout=540' in agg_text
    assert "heyboxEnabled = switch,true,type=boolean,tag=小黑盒 · 启用服务" in agg_text
    assert 'with enable=${heyboxEnabled}, tag="小黑盒获取登录凭证", timeout=10' in agg_text
    assert 'cron "0 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/heybox/heybox.js", {${heyboxEnabled}}) with enable=${heyboxEnabled}, tag="小黑盒签到", timeout=540' in agg_text
    assert 'cron "10 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.js", {${heyboxEnabled}}) with tag="Ruleaf签到汇总", timeout=30' in agg_text
    assert "[MitM]\nhostname = api.xiaoheihe.cn" in agg_text

    index_text = (REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for line in standalone_plugin.read_text(encoding="utf-8").splitlines():
        if line.startswith("#!desc = "):
            heybox_desc = line[len("#!desc = "):].strip()
            assert f'summary: "{heybox_desc}"' in index_text
            break


def test_builtin_checkin_merged_notification_cron_excludes_remote_and_non_checkin(tmp_path: Path) -> None:
    """仅本地内置签到插件注入合集开关并汇总至 00:10 推送，远程签到与非签到插件不受影响。"""
    agg = AggregateMeta(
        id="ruleaf",
        name="Ruleaf",
        description="测试",
        author="T",
        homepage="https://example.com",
        icon="https://example.com/icon.png",
        output="loon/ruleaf/ruleaf.plugin",
    )

    def _make_parsed(sub_id: str, name: str, category: str, source_type: str, content: str):
        src = (
            f"https://raw.githubusercontent.com/org/repo/main/{sub_id}.plugin"
            if source_type == "remote"
            else f"loon/{sub_id}/{sub_id}.plugin"
        )
        sub = SubscriptionItem(id=sub_id, name=name, source=src, category=category)
        return parse_plugin(
            FetchedPlugin(
                subscription=sub,
                source_type=source_type,
                content=content,
                sha256=compute_sha256(content),
                resolved_source=src,
                display_source=src,
            )
        )

    p_local_a = _make_parsed(
        "ck_a",
        "签到甲",
        "签到",
        "local",
        '#!name = A\n[Script]\ncron "0 0 * * *" then script("https://example.com/a.js") with tag="签到甲"\n',
    )
    p_local_b = _make_parsed(
        "ck_b",
        "签到乙",
        "签到",
        "local",
        '#!name = B\n[Argument]\noptB = switch,true,type=boolean,tag=选项\n[Script]\ncron "0 0 * * *" then script("https://example.com/b.js", {${optB}}) with tag="签到乙"\n',
    )
    p_remote_ck = _make_parsed(
        "rem_ck",
        "远程签到",
        "签到",
        "remote",
        '#!name = R\n[Script]\ncron "0 8 * * *" then script("https://example.com/r.js") with tag="远程签到"\n',
    )
    p_non_ck = _make_parsed(
        "other_job",
        "其他任务",
        "工具",
        "local",
        '#!name = O\n[Script]\ncron "0 9 * * *" then script("https://example.com/o.js") with tag="其他定时"\n',
    )

    merged = merge_plugins([p_local_a, p_local_b, p_remote_ck, p_non_ck], [], agg, tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)

    assert 'cron "0 0 * * *" then script("https://example.com/a.js", {${ck_aEnabled}}) with enable=${ck_aEnabled}, tag="签到甲"' in text
    assert 'cron "0 0 * * *" then script("https://example.com/b.js", {${optB}, ${ck_bEnabled}}) with enable=${ck_bEnabled}, tag="签到乙"' in text
    assert 'cron "0 8 * * *" then script("https://example.com/r.js") with enable=${rem_ckEnabled}, tag="远程签到"' in text
    assert 'cron "0 9 * * *" then script("https://example.com/o.js") with enable=${other_jobEnabled}, tag="其他任务 · 其他定时"' in text
    assert (
        'cron "10 0 * * *" then script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.js", '
        '{${ck_aEnabled}, ${ck_bEnabled}}) with tag="Ruleaf签到汇总", timeout=30'
    ) in text
    assert text.count('cron "10 0 * * *"') == 1
    assert "全部手动签到" not in text
    assert merged.manual_checkin_js is None


def test_manual_bundle_follows_subscription_order_and_parameters(tmp_path: Path) -> None:
    config = {
        "version": 1,
        "aggregate": {"id": "ruleaf", "name": "Ruleaf", "description": "签到测试", "author": "Tester",
                      "homepage": "https://example.com", "output": "loon/ruleaf/ruleaf.plugin"},
        "subscriptions": [
            {"id": key, "name": name, "category": "签到", "enabled": key != "heybox",
             "source": f"loon/{key}/{key}.plugin"}
            for key, name in [("suntory", "三得利"), ("heybox", "小黑盒"), ("alittletea", "1点点")]
        ],
    }
    for key in ("suntory", "alittletea"):
        shutil.copytree(REPO_ROOT / "loon" / key, tmp_path / "loon" / key)
    dest = tmp_path / "loon" / "ruleaf"
    dest.mkdir()
    shutil.copyfile(REPO_ROOT / "loon/ruleaf/ruleaf.png", dest / "ruleaf.png")
    cfg = tmp_path / "subscriptions.yaml"
    cfg.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
    bundle = dest / "checkin-all.js"
    run_build(config_path=cfg, site_data_path=None, repo_root=tmp_path, check_only=True)
    assert not bundle.exists()
    run_build(config_path=cfg, site_data_path=None, repo_root=tmp_path)
    lines = (dest / "ruleaf.plugin").read_text(encoding="utf-8").splitlines()
    entry, = [line for line in lines if 'tag="全部手动签到"' in line]
    assert '/checkin-all.js", {${suntoryEnabled}, ${alittleteaEnabled}, ${autoResign}, ${shareTask}})' in entry
    assert '/ruleaf.png", timeout=495' in entry
    source = bundle.read_text(encoding="utf-8")
    assert source.count("register({") == 2
    assert source.index('"id": "suntory"') < source.index('"id": "alittletea"')
    assert '"id": "heybox"' not in source
    run_build(config_path=cfg, site_data_path=None, repo_root=tmp_path)
    assert bundle.read_text(encoding="utf-8") == source


def test_github_actions_workflow_is_valid_single_job_auto_commit() -> None:
    wf_text = (REPO_ROOT / ".github" / "workflows" / "build-aggregate.yml").read_text(encoding="utf-8")
    wf = yaml.safe_load(wf_text)
    assert set(wf["jobs"].keys()) == {"build"}
    assert "[skip ci]" not in wf_text
    triggers = wf.get("on") or wf[True]
    assert "config/subscriptions.yaml" in triggers["push"]["paths"]
    assert "!loon/ruleaf/ruleaf.plugin" in triggers["push"]["paths"]
    assert "!loon/ruleaf/checkin-all.js" in triggers["push"]["paths"]
