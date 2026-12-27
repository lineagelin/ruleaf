"""解析器、参数冲突、JS 参数兼容性、反引号/正则保护、Rule 策略与语法校验测试。"""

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
    ValidationError,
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
        display_source=sub.source,
    )
    return parse_plugin(fetched)


def test_argument_collision_and_syntax_aware_reference_update(tmp_path: Path) -> None:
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

    assert 'svc_a_region = input,"CN",type=string,tag=服务甲 · 地区' in text
    assert 'svc_b_region = input,"US",type=string,tag=服务乙 · 地区' in text
    assert "/^https:\\/\\/a\\.example\\.com\\/${region}\\/v[1,2]\\/(.*)$/i" in text
    assert 'request.header.set("X-Region", "${svc_a_region}")' in text
    assert 'request.header.set("X-Region", "${svc_b_region}")' in text
    assert "${url}" in text and "${request.method}" in text and "${cap.1}" in text


def test_backtick_raw_string_preserved_while_template_renamed(tmp_path: Path) -> None:
    p = _parse_inline(
        "rawsvc",
        "原始串",
        """#!name = RawStr
[Argument]
region = input,"CN",type=string,tag=地区
[Rewrite]
request if ${request.header['X']} == `literal ${region} ${not_a_var}` && ${url} ~= /^https:\\/\\/a\\.example\\.com\\/[a,b]+\\/${region}$/i then request.header.set("Y", "${region}") | request.header.add("Z", `keep ${region}`)
""",
    )
    merged = merge_plugins([p], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    validate_rendered_text(text)

    assert "`literal ${region} ${not_a_var}`" in text
    assert "`keep ${region}`" in text
    assert "/^https:\\/\\/a\\.example\\.com\\/[a,b]+\\/${region}$/i" in text
    assert 'request.header.set("Y", "${rawsvc_region}")' in text


def test_js_object_arg_compatibility_and_conflict_handling(tmp_path: Path) -> None:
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
    merged_single = merge_plugins([_parse_inline("svca", "服务A", src_a)], [], _make_agg(), tmp_path)
    validate_merged(merged_single)
    rendered_single = render_plugin(merged_single)
    assert "\nremoveAd = switch,true,type=boolean,tag=服务A · 去广告" in rendered_single
    assert "{${removeAd}}" in rendered_single

    with pytest.raises(ConflictError, match="无法安全解决的 JS 对象参数冲突"):
        merge_plugins(
            [_parse_inline("svca", "服务A", src_a), _parse_inline("svcb", "服务B", src_b)],
            [],
            _make_agg(),
            tmp_path,
        )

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
    assert "svca_removeAd = switch" in rendered_compat and "{${svca_removeAd}}" in rendered_compat
    assert "\nremoveAd = switch" in rendered_compat and "{${removeAd}}" in rendered_compat


def test_preserve_existing_enable_and_cron_expression(tmp_path: Path) -> None:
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

    assert (
        'request if ${newsEnabled} == true && (${url} ~= /news\\.com\\/a/ || ${url} ~= /news\\.com\\/b/) '
        'then script("https://example.com/req.js") with enable=${news_feat}, tag="资讯 · 请求脚本"'
    ) in text
    assert 'cron "5 0 * * *" then script("https://example.com/cron.js") with enable=${news_feat}, tag="资讯 · 定时任务"' in text
    assert any(d.code == "script_enable_preserved" for d in merged.diagnostics)
    assert 'cron "30 8 * * 1-5" then script("https://example.com/cron2.js") with enable=${newsEnabled}, tag="资讯 · 无开关定时"' in text


def test_rewrite_complex_condition_and_regex_commas(tmp_path: Path) -> None:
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


def test_rule_without_policy_and_case_sensitive_dedup(tmp_path: Path) -> None:
    p1 = _parse_inline(
        "ra",
        "规则甲",
        """#!name = RuleA
[Rule]
DOMAIN,api.example.com
IP-CIDR,1.2.3.4/32,no-resolve
URL-REGEX,^https://example\\.com/Admin/,REJECT
USER-AGENT,MyApp*,DIRECT
""",
    )
    p2 = _parse_inline(
        "rb",
        "规则乙",
        """#!name = RuleB
[Rule]
DOMAIN,API.EXAMPLE.COM,DIRECT
URL-REGEX,^https://example\\.com/admin/,REJECT
USER-AGENT,myapp*,DIRECT
""",
    )
    merged = merge_plugins([p1, p2], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert merged.deduped_rules_count == 1
    assert "URL-REGEX,^https://example\\.com/Admin/,REJECT" in text
    assert "URL-REGEX,^https://example\\.com/admin/,REJECT" in text
    assert "USER-AGENT,MyApp*,DIRECT" in text
    assert "USER-AGENT,myapp*,DIRECT" in text
    ip_rule = next(r for r in merged.rules if r.rule_type == "IP-CIDR")
    assert ip_rule.policy == "DIRECT" and ip_rule.policy_omitted is True and ip_rule.options == ["no-resolve"]


def test_mitm_dedupe_wildcards_exclusions_and_conflict(tmp_path: Path) -> None:
    p1 = _parse_inline("a", "甲", "#!name = A\n[MitM]\nhostname = a.example.com, *.shared.com, -skip.shared.com\n")
    p2 = _parse_inline("b", "乙", "#!name = B\n[MitM]\nhostname = *.shared.com, b.example.com, -skip.shared.com, -a.example.com\n")
    merged = merge_plugins([p1, p2], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert "hostname = a.example.com, *.shared.com, -skip.shared.com, b.example.com, -a.example.com" in text
    assert merged.deduped_mitm_count == 2
    assert any(d.code == "mitm_include_exclude_conflict" for d in merged.diagnostics)

    p_wild = _parse_inline("w", "通配", "#!name = W\n[MitM]\nhostname = *\n")
    merged_wild = merge_plugins([p_wild], [], _make_agg(), tmp_path)
    with pytest.raises(ValidationError, match="全局通配符"):
        validate_merged(merged_wild)


def test_relative_remote_and_local_js_paths(tmp_path: Path) -> None:
    p_remote = _parse_inline(
        "rem",
        "远程",
        '#!name = Rem\n[Script]\ncron "0 8 * * *" then script("../js/task.js") with tag="远程任务"\n',
        source_type="remote",
        resolved_source="https://raw.githubusercontent.com/org/repo/main/plugins/sub/rem.plugin",
    )
    p_local = _parse_inline(
        "loc",
        "本地",
        '#!name = Loc\n[Script]\ncron "0 9 * * *" then script("./loc.js") with tag="本地任务"\n',
        source_type="local",
        resolved_source="loon/loc/loc.plugin",
    )
    merged = merge_plugins([p_remote, p_local], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert 'script("https://raw.githubusercontent.com/org/repo/main/plugins/js/task.js")' in text
    assert 'script("https://raw.githubusercontent.com/lineagelin/ruleaf/main/loon/loc/loc.js")' in text


def test_unknown_section_sensitive_sections_and_source_restriction(tmp_path: Path) -> None:
    with pytest.raises(ConflictError, match="未知配置模块"):
        merge_plugins([_parse_inline("unk", "未知", "#!name = U\n[Proxy Group]\nG = select, DIRECT\n")], [], _make_agg(), tmp_path)

    with pytest.raises(ConflictError, match="allow_sections"):
        merge_plugins([_parse_inline("gen", "全局", "#!name = G\n[General]\nbypass-tun = 10.0.0.0/8\n")], [], _make_agg(), tmp_path)

    merged = merge_plugins(
        [_parse_inline("gen", "全局", "#!name = G\n[General]\nbypass-tun = 10.0.0.0/8\n", allow_sections=["General"])],
        [],
        _make_agg(),
        tmp_path,
    )
    validate_merged(merged)
    assert "[General]\n# 全局\nbypass-tun = 10.0.0.0/8" in render_plugin(merged)

    with pytest.raises(ConflictError, match="#!source"):
        merge_plugins(
            [_parse_inline("locked_src", "限制来源", "#!name = Src\n#!source = " + "a" * 64 + "\n[MitM]\nhostname = a.com\n")],
            [],
            _make_agg(),
            tmp_path,
        )


def test_syntax_errors_rejected_and_future_actions_warned(tmp_path: Path) -> None:
    # 1. 不完整条件、跨阶段动作/变量、非法 Script with 选项均直接拦截
    bad_cases = [
        ('#!name = B1\n[Rewrite]\nrequest if ${url} == then request.header.del("X")\n', "条件表达式非法"),
        ('#!name = B2\n[Rewrite]\nrequest if ${url} ~= /api/ then response.header.set("A", "1")\n', "不能用于 `request` 阶段"),
        ('#!name = B3\n[Rewrite]\nrequest if ${response.status} == 200 then request.header.set("A", "1")\n', "不能引用响应变量"),
        ('#!name = B4\n[Script]\nrequest if ${url} ~= /a/ then script("https://example.com/a.js") with bogus_opt=true, tag="t"\n', "不支持的选项"),
    ]
    for content, expected in bad_cases:
        merged = merge_plugins([_parse_inline("bad", "错误", content)], [], _make_agg(), tmp_path)
        with pytest.raises(ValidationError, match=expected):
            validate_merged(merged)

    # 2. 未知新版动作与非内置策略：降级为告警，不中断自动构建
    future = _parse_inline(
        "fut",
        "新版兼容",
        '#!name = Future\n[Rule]\nDOMAIN,api.example.com,CustomGroup\n[Rewrite]\nresponse if ${url} ~= /api/ then response.future.op("a")\n',
    )
    merged_fut = merge_plugins([future], [], _make_agg(), tmp_path)
    validate_merged(merged_fut)
    codes = {d.code for d in merged_fut.diagnostics if d.level == "warning"}
    assert "unknown_rewrite_action" in codes
    assert "custom_rule_policy" in codes


def test_static_only_service_has_no_fake_switch(tmp_path: Path) -> None:
    content = (REPO_ROOT / "tests" / "fixtures" / "static_rules.plugin").read_text(encoding="utf-8")
    merged = merge_plugins([_parse_inline("static_svc", "静态样本", content)], [], _make_agg(), tmp_path)
    validate_merged(merged)
    text = render_plugin(merged)
    assert "static_svcEnabled" not in text
    assert "[Argument]" not in text
    assert "静态样本 (static_svc)" in merged.uncontrollable_services
    assert any(d.code == "service_static_only" for d in merged.diagnostics)
