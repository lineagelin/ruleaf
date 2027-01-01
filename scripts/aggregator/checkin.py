"""将本地手动签到入口打包，避免在手机上下载并动态执行脚本文本。"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath

from .models import ConfigError, MergedPlugin, ScriptItem
from .parser import unquote

BUNDLE_NAME = "checkin-all.js"


def add_manual_checkin(merged: MergedPlugin, switches: list[str], repo_root: Path) -> None:
    """只复用已加入签到汇总、有对应本地 JS 的受控手动入口。"""
    agg = merged.aggregate
    base = agg.repo_raw_base.rstrip("/")
    services = {s.id: s for s in merged.services if s.source_type == "local" and s.switch_name in switches}
    entries: list[str] = []
    arguments: list[str] = []
    max_timeout = 0
    for sc in merged.scripts:
        svc = services.get(sc.service_id)
        if not svc or not svc.switch_name or sc.event_type != "generic" or not sc.controlled_by_switch:
            continue
        options = {k.lower(): unquote(v) for k, v in sc.with_options}
        tag = options.get("tag", "")
        relative = f"loon/{svc.id}/{svc.id}.js"
        if tag != f"{svc.name}手动签到" or sc.resolved_script_path != f"{base}/{relative}":
            continue
        path = (repo_root / relative).resolve()
        if not path.is_relative_to(repo_root.resolve()) or not path.is_file():
            raise ConfigError(f"找不到本地签到脚本：{relative}")
        if svc.switch_name in arguments or sc.script_arg_kind == "string":
            raise ConfigError(f"{svc.name} 的手动签到入口重复或参数不是对象")
        timeout = options.get("timeout", "300")
        if not timeout.isdigit() or int(timeout) <= 0:
            raise ConfigError(f"{svc.name} 的手动签到需要固定的正整数超时秒数")
        max_timeout = max(max_timeout, int(timeout))
        arguments.extend([svc.switch_name, *sc.object_arg_names])
        params = {a.orig_name: a.final_name for a in merged.arguments
                  if a.service_id == svc.id and a.final_name in sc.object_arg_names}
        metadata = json.dumps({
            "id": svc.id, "name": svc.name, "tag": tag, "switchName": svc.switch_name,
            "params": params, "timeout": int(timeout),
        }, ensure_ascii=False)
        source = path.read_text(encoding="utf-8-sig").rstrip()
        entries.append(
            f"register({metadata}, function ($script, $argument, $done, $persistentStore, "
            f"$notification, $request, $response) {{\n{source}\n}});"
        )

    if not entries:
        return
    template = Path(__file__).with_name("checkin-all.template.js").read_text(encoding="utf-8")
    merged.manual_checkin_js = template.replace("/* SERVICES */", "\n\n".join(entries))
    url = f"{base}/{PurePosixPath(agg.output).with_name(BUNDLE_NAME)}"
    merged.scripts.append(ScriptItem(
        service_id=agg.id, service_name=agg.name, syntax_version="v2", event_type="generic",
        condition="", cron_expr="", pattern="", script_path=url, resolved_script_path=url,
        script_arg_kind="object", script_arg_raw="{" + ", ".join(f"${{{key}}}" for key in arguments) + "}",
        object_arg_names=arguments,
        with_options=[("tag", '"全部手动签到"'), ("img_url", json.dumps(agg.icon, ensure_ascii=False)),
                      ("timeout", str(max_timeout + 15))],
        raw_line="", line_no=0,
    ))
