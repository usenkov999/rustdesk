#!/usr/bin/env python3
"""Собирает .github/workflows/usenkov-build.yml из upstream flutter-build.yml.

Оставляет только нужные платформы (Windows x64, macOS x64+arm64) и делает
workflow запускаемым вручную. Запускать после каждого обновления от upstream:
    python3 res/usenkov/gen-workflow.py
"""
import copy, pathlib, yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / ".github/workflows/flutter-build.yml"
DST = ROOT / ".github/workflows/usenkov-build.yml"
KEEP = ["validate-update-metadata-keys", "generate-bridge",
        "build-RustDeskTempTopMostWindow", "build-for-windows-flutter",
        "build-for-macOS"]
WIN_TARGETS = {"x86_64-pc-windows-msvc"}
TOPMOST_PLATFORMS = {"x64"}

class Dumper(yaml.SafeDumper):
    pass
def _str(d, s):
    return d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None)
Dumper.add_representer(str, _str)

src = yaml.safe_load(SRC.read_text())
src_on = src.pop(True, None) or src.pop("on")
call_inputs = src_on["workflow_call"]["inputs"]
inputs = copy.deepcopy(call_inputs)
inputs["upload-tag"]["default"] = "usenkov"
inputs["publish-update-metadata"]["default"] = False

jobs = {k: src["jobs"][k] for k in KEEP}
m = jobs["build-for-windows-flutter"]["strategy"]["matrix"]
m["job"] = [j for j in m["job"] if j["target"] in WIN_TARGETS]
m = jobs["build-RustDeskTempTopMostWindow"]["strategy"]["matrix"]
m["job"] = [j for j in m["job"] if j["platform"] in TOPMOST_PLATFORMS]

out = {"name": "usenkov: build Windows + macOS clients",
       "on": {"workflow_dispatch": {"inputs": inputs}},
       "permissions": {"contents": "write", "actions": "read"},
       "env": src["env"], "jobs": jobs}
text = yaml.dump(out, Dumper=Dumper, sort_keys=False, width=200, allow_unicode=True)
DST.write_text("# СГЕНЕРИРОВАНО res/usenkov/gen-workflow.py из flutter-build.yml — руками не править\n" + text)
print("written", DST.relative_to(ROOT), len(text.splitlines()), "lines")
