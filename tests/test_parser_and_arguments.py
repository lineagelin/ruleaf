"""解析器、参数冲突、JS 参数兼容性、正则保护与源限制测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aggregator.fetcher import compute_sha256  # noqa: E402
from aggregator.merger import merge_plugins  # noqa: E402
from aggregator.models import (  # noqa: E402
    AggregateMeta,
    ConflictError,
    FetchedPlugin,
    SubscriptionItem,
)
from aggregator.parser import parse_plugin  # noqa: E402
from aggregator.renderer import render_plugin  # noqa: E402
from aggregator.validator import validate_merged, validate_rendered_text  # noqa: E402


def _make_agg() -> AggregateMeta:
    return AggregateMeta(
        id="ruleaf",
        name="Ruleaf",
        description="测试合集描述",
        author="LineageLin",
        homepage="https://example.com/#rule/ruleaf",
        icon="https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/ruleaf/ruleaf.png",
        output="loon/ruleaf/ruleaf.plugin",
    )


def _parse_inline(
    sub_id: str,
    name: str,
    content: str,
    *,
    source_type: str = "local",
    resolved_source: str = "",
    default_enabled: bool = True,
    allow_sections: list[str] | None = None,
    compatible_prefixed_args: bool = False,
):
    sub = SubscriptionItem(
        id=sub_id,
        name=name,
        source=resolved_source or f"loon/{sub_id}/{sub_id}.plugin",
        default_enabled=default_enabled,
        allow_sections=allow_sections or [],
        compatible_prefixed_args=compatible_prefixed_args,
    )
    fetched = FetchedPlugin(
        subscription=sub,
        source_type=source_type,
        content=content,
        sha256=compute_sha256(content),
        resolved_source=sub.source,
    )
    return parse_plugin(fetched)


def test_argument_collision_and_syntax_aware_reference_update(tmp_path: Path) -> None:
    """测试 5 & 6：非 JS 对象参数重名时加服务前缀并语法感知同步更新引用，不误伤正则/URL/内置变量。"""
    p1 = _parse_inline(
        "svc_a",
        "服务甲",
        """#!name = A
[Argument]
region = input,"CN",type=string,tag=地区
[Rewrite]
request if ${url} ~= /^https:\\/\\/a\\.example\\.com\\/${region}\\/v[1,2]\\/(.*)$/i as cap && ${request.method} == "POST" then request.header.set("X-Region", "${region}") | url.replace("https://a.example.com/${cap.1}")
""",
    )
    p2 = _parse_inline(
        "svc_b",
        "服务乙",
        """#!name = B
[Argument]
region = input,"US",type=string,tag=地区
[Rewrite]
request if ${url} ~= /^https:\\/\\/b\\.example\\.com/i then request.header.set("X-Region", "${region}")
""",
    )

    merged = merge_plugins([p1, p2], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)

    assert "svc_a_region = input,\"CN\",type=string,tag=服务甲 · 地区" in text
    assert "svc_b_region = input,\"US\",type=string,tag=服务乙 · 地区" in text
    # 正则内的 ${region} 绝不可被误改！
    assert "/^https:\\/\\/a\\.example\\.com\\/${region}\\/v[1,2]\\/(.*)$/i" in text
    # 动作字符串中的 ${region} 同步更新为 ${svc_a_region}
    assert 'request.header.set("X-Region", "${svc_a_region}")' in text
    assert 'request.header.set("X-Region", "${svc_b_region}")' in text
    # 内置变量与捕获组变量保持原样
    assert "${url}" in text
    assert "${request.method}" in text
    assert "${cap.1}" in text


def test_js_object_arg_compatibility_and_conflict_handling(tmp_path: Path) -> None:
    """测试 7：未冲突时保留 JS 对象参数原名；第三方冲突报错；声明兼容前缀时允许安全改名。"""
    src_a = """#!name = A
[Argument]
removeAd = switch,true,type=boolean,tag=去广告
[Script]
response if ${url} ~= /a\\.com/ then script("https://example.com/a.js", {${removeAd}}) with tag="A脚本"
"""
    src_b = """#!name = B
[Argument]
removeAd = switch,true,type=boolean,tag=去广告
[Script]
response if ${url} ~= /b\\.com/ then script("https://example.com/b.js", {${removeAd}}) with tag="B脚本"
"""
    # 1. 单个插件：保留原名 removeAd
    merged_single = merge_plugins([_parse_inline("svca", "服务A", src_a)], [], _make_agg(), tmp_path)
    validate_merged(merged_single)
    rendered_single = render_plugin(merged_single)
    assert "\nremoveAd = switch,true,type=boolean,tag=服务A · 去广告" in rendered_single
    assert "{${removeAd}}" in rendered_single

    # 2. 两个未声明兼容前缀的插件同时传 {${removeAd}}：必须明确报错
    with pytest.raises(ConflictError, match="无法安全解决的 JS 对象参数冲突"):
        merge_plugins(
            [_parse_inline("svca", "服务A", src_a), _parse_inline("svcb", "服务B", src_b)],
            [],
            _make_agg(),
            tmp_path,
        )

    # 3. 自有脚本声明 compatible_prefixed_args=True 后可安全改名解决冲突
    merged_compat = merge_plugins(
        [
            _parse_inline("svca", "服务A", src_a, compatible_prefixed_args=True),
            _parse_inline("svcb", "服务B", src_b, compatible_prefixed_args=False),
        ],
        [],
        _make_agg(),
        tmp_path,
    )
    validate_merged(merged_compat)
    rendered_compat = render_plugin(merged_compat)
    assert "svca_removeAd = switch" in rendered_compat
    assert "{${svca_removeAd}}" in rendered_compat
    assert "\nremoveAd = switch" in rendered_compat
    assert "{${removeAd}}" in rendered_compat


def test_preserve_existing_enable_and_cron_expression(tmp_path: Path) -> None:
    """测试 8 & 9：保留脚本原有 enable 参数，且 Cron 表达式原样保持不变。"""
    p = _parse_inline(
        "news",
        "资讯",
        """#!name = News
[Argument]
feat = switch,true,type=boolean,tag=子功能开关
[Script]
request if ${url} ~= /news\\.com\\/a/ || ${url} ~= /news\\.com\\/b/ then script("https://example.com/req.js") with enable=${feat}, tag="请求脚本"
cron "5 0 * * *" then script("https://example.com/cron.js") with enable=${feat}, tag="定时任务"
cron "30 8 * * 1-5" then script("https://example.com/cron2.js") with tag="无开关定时"
""",
    )
    merged = merge_plugins([p], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)

    # request 脚本：保留 with enable=${news_feat} 并在 if 条件组合总开关
    assert (
        'request if ${newsEnabled} == true && (${url} ~= /news\\.com\\/a/ || ${url} ~= /news\\.com\\/b/) '
        'then script("https://example.com/req.js") with enable=${news_feat}, tag="资讯 · 请求脚本"'
    ) in text
    # 自带 enable 的 cron：绝不生成非法 enable=a && b，而是保留原 enable 并给出警告
    assert 'cron "5 0 * * *" then script("https://example.com/cron.js") with enable=${news_feat}, tag="资讯 · 定时任务"' in text
    assert any(d.code == "script_enable_preserved" for d in merged.diagnostics)
    # 无 enable 的 cron：注入服务总开关且 cron 表达式不变
    assert 'cron "30 8 * * 1-5" then script("https://example.com/cron2.js") with enable=${newsEnabled}, tag="资讯 · 无开关定时"' in text


def test_rewrite_complex_condition_and_regex_commas(tmp_path: Path) -> None:
    """测试 10 & 11：复杂 OR 条件加括号保证逻辑等价，正则中的逗号与特殊字符完整保留。"""
    p = _parse_inline(
        "video",
        "视频",
        """#!name = Video
[Rewrite]
response if ${url} ~= /^https:\\/\\/v\\.example\\.com\\/api\\/[a,b]{1,3}\\?x=1&y=2/i || ${response.header['Content-Type']} ~= /json/i then response.json.delete("data.ads[0,1]")
""",
    )
    merged = merge_plugins([p], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert (
        'response if ${videoEnabled} == true && (${url} ~= /^https:\\/\\/v\\.example\\.com\\/api\\/[a,b]{1,3}\\?x=1&y=2/i '
        "|| ${response.header['Content-Type']} ~= /json/i) then response.json.delete(\"data.ads[0,1]\")"
    ) in text


def test_mitm_dedupe_wildcards_exclusions_and_conflict(tmp_path: Path) -> None:
    """测试 12 & 13：MitM 去重保持首次顺序，保留通配符与排除项，检测包含/排除冲突，拒绝全局 `*`。"""
    p1 = _parse_inline(
        "a",
        "甲",
        "#!name = A\n[MitM]\nhostname = a.example.com, *.shared.com, -skip.shared.com\n",
    )
    p2 = _parse_inline(
        "b",
        "乙",
        "#!name = B\n[MitM]\nhostname = *.shared.com, b.example.com, -skip.shared.com, -a.example.com\n",
    )
    merged = merge_plugins([p1, p2], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert "hostname = a.example.com, *.shared.com, -skip.shared.com, b.example.com, -a.example.com" in text
    assert merged.deduped_mitm_count == 2
    assert any(d.code == "mitm_include_exclude_conflict" for d in merged.diagnostics)

    # 禁止全局通配符 *
    p_wild = _parse_inline("w", "通配", "#!name = W\n[MitM]\nhostname = *\n")
    merged_wild = merge_plugins([p_wild], [], _make_agg(), tmp_path)
    with pytest.raises(Exception, match="全局通配符"):
        validate_merged(merged_wild)


def test_relative_remote_and_local_js_paths(tmp_path: Path) -> None:
    """测试 14：相对路径远程 JS 按上游 URL 解析，本地相对 JS 按仓库 GitHub Raw 规范解析。"""
    p_remote = _parse_inline(
        "rem",
        "远程",
        """#!name = Rem
[Script]
cron "0 8 * * *" then script("../js/task.js") with tag="远程任务"
""",
        source_type="remote",
        resolved_source="https://raw.githubusercontent.com/org/repo/main/plugins/sub/rem.plugin",
    )
    p_local = _parse_inline(
        "loc",
        "本地",
        """#!name = Loc
[Script]
cron "0 9 * * *" then script("./loc.js") with tag="本地任务"
""",
        source_type="local",
        resolved_source="loon/loc/loc.plugin",
    )
    merged = merge_plugins([p_remote, p_local], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert 'script("https://raw.githubusercontent.com/org/repo/main/plugins/js/task.js")' in text
    assert 'script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/loc/loc.js")' in text


def test_unknown_section_and_sensitive_sections(tmp_path: Path) -> None:
    """测试 17：未知模块终止构建；敏感全局模块默认报错，显式 allow_sections 后允许聚合。"""
    p_unknown = _parse_inline("unk", "未知", "#!name = U\n[Proxy Group]\nG = select, DIRECT\n")
    with pytest.raises(ConflictError, match="未知配置模块"):
        merge_plugins([p_unknown], [], _make_agg(), tmp_path)

    p_general = _parse_inline("gen", "全局", "#!name = G\n[General]\nbypass-tun = 10.0.0.0/8\n")
    with pytest.raises(ConflictError, match="allow_sections"):
        merge_plugins([p_general], [], _make_agg(), tmp_path)

    p_general_ok = _parse_inline(
        "gen", "全局", "#!name = G\n[General]\nbypass-tun = 10.0.0.0/8\n", allow_sections=["General"]
    )
    merged = merge_plugins([p_general_ok], [], _make_agg(), tmp_path)
    validate_merged(merged)
    assert "[General]\n# 全局\nbypass-tun = 10.0.0.0/8" in render_plugin(merged)


def test_source_restriction_rejected(tmp_path: Path) -> None:
    """测试 18：包含 `#!source` 来源限制的插件必须报错，不得删除或绕过。"""
    p_src = _parse_inline(
        "locked_src",
        "限制来源",
        "#!name = Src\n#!source = e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\n[MitM]\nhostname = a.com\n",
    )
    with pytest.raises(ConflictError, match="#!source"):
        merge_plugins([p_src], [], _make_agg(), tmp_path)


def test_static_only_service_has_no_fake_switch(tmp_path: Path) -> None:
    """测试 23：仅含静态规则的服务不生成无效开关，并在构建报告中明确提示。"""
    content = (REPO_ROOT / "tests" / "fixtures" / "static_rules.plugin").read_text(encoding="utf-8")
    p_static = _parse_inline("static_svc", "静态样本", content)
    merged = merge_plugins([p_static], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert "static_svcEnabled" not in text
    assert "[Argument]" not in text
    assert "静态样本 (static_svc)" in merged.uncontrollable_services
    assert any(d.code == "service_static_only" for d in merged.diagnostics)
