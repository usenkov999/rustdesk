#!/usr/bin/env python3
"""Собирает .github/workflows/usenkov-build.yml из upstream flutter-build.yml.

Оставляет только нужные платформы (Windows x64, macOS x64+arm64, Linux x64) и делает
workflow запускаемым вручную. Запускать после каждого обновления от upstream:
    python3 res/usenkov/gen-workflow.py
"""
import copy, pathlib, yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / ".github/workflows/flutter-build.yml"
DST = ROOT / ".github/workflows/usenkov-build.yml"
KEEP = ["validate-update-metadata-keys", "generate-bridge",
        "build-RustDeskTempTopMostWindow", "build-for-windows-flutter",
        "build-for-macOS", "build-rustdesk-linux"]
WIN_TARGETS = {"x86_64-pc-windows-msvc"}
TOPMOST_PLATFORMS = {"x64"}
LINUX_ARCHS = {"x86_64"}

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

def fix_on_keys(x):
    """PyYAML (YAML 1.1) читает ключ `on:` как True — в матрицах это `runs-on`, без исправления job не стартует."""
    if isinstance(x, dict):
        return {("on" if k is True else k): fix_on_keys(v) for k, v in x.items()}
    if isinstance(x, list):
        return [fix_on_keys(v) for v in x]
    return x
jobs = fix_on_keys(jobs)

# GitHub вывел macos-14 из обращения: job отменяется сразу после постановки в очередь.
for j in jobs["build-for-macOS"]["strategy"]["matrix"]["job"]:
    if j.get("os") == "macos-14":
        j["os"] = "macos-15"

# macos-15-intel: у Homebrew нет бутылок части зависимостей llvm (readline собирается из исходников и не качается,
# 2026-12, часами). На Intel llvm не ставим — сборка идёт на clang из Xcode.
for st in jobs["build-for-macOS"]["steps"]:
    if st.get("name") == "Install build runtime":
        st["run"] = st["run"].replace(
            "brew install llvm create-dmg",
            "brew install create-dmg\n"
            "# usenkov: на Intel у Homebrew нет бутылки llvm — сборка из исходников часами; берём clang из Xcode\n"
            "if [ \"${{ matrix.job.arch }}\" != x86_64 ]; then brew install llvm; fi")

# В образе Windows-раннера нет unzip, а flutter-action распаковывает им Flutter (2026-12).
win = jobs["build-for-windows-flutter"]["steps"]
i = next(n for n, st in enumerate(win) if str(st.get("uses", "")).startswith("subosito/flutter-action"))
win.insert(i, {"name": "usenkov: unzip for flutter-action", "shell": "pwsh",
               "run": "if (-not (Get-Command unzip -ErrorAction SilentlyContinue)) { choco install -y --no-progress unzip }"})
m = jobs["build-for-windows-flutter"]["strategy"]["matrix"]
m["job"] = [j for j in m["job"] if j["target"] in WIN_TARGETS]
m = jobs["build-RustDeskTempTopMostWindow"]["strategy"]["matrix"]
m["job"] = [j for j in m["job"] if j["platform"] in TOPMOST_PLATFORMS]
m = jobs["build-rustdesk-linux"]["strategy"]["matrix"]
m["job"] = [j for j in m["job"] if j["arch"] in LINUX_ARCHS]

# Подписанный список версий для автообновления агентов (res/usenkov/update-metadata.py).
jobs["usenkov-update-metadata"] = {
    "needs": ["build-for-windows-flutter", "build-for-macOS"],
    "if": "${{ always() && inputs.upload-artifact }}",
    "runs-on": "ubuntu-22.04",
    "steps": [
        {"uses": "actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5", "with": {"sparse-checkout": "res/usenkov"}},
        {"name": "Sign and upload rustdesk-update.json",
         "env": {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}", "REPO": "${{ github.repository }}",
                 "TAG": "${{ inputs.upload-tag }}", "SEED": "${{ secrets.USENKOV_UPDATE_SIGN_SEED }}"},
         "run": "pip install -q pynacl\npython3 res/usenkov/update-metadata.py"},
    ],
}
env = dict(src["env"])
# Номер нашей сборки вшивается в агент (USENKOV_RELEASE в src/common.rs): тег релиза вида 1.5.5-u<N>.
env["USENKOV_RELEASE"] = "${{ inputs.upload-tag }}"

out = {"name": "usenkov: build Windows + macOS + Linux clients",
       "on": {"workflow_dispatch": {"inputs": inputs}},
       "permissions": {"contents": "write", "actions": "read"},
       "env": env, "jobs": jobs}
text = yaml.dump(out, Dumper=Dumper, sort_keys=False, width=200, allow_unicode=True)
DST.write_text("# СГЕНЕРИРОВАНО res/usenkov/gen-workflow.py из flutter-build.yml — руками не править\n" + text)
print("written", DST.relative_to(ROOT), len(text.splitlines()), "lines")

android = copy.deepcopy(src["jobs"]["build-rustdesk-android"])
android["strategy"]["matrix"]["job"] = [
    job for job in android["strategy"]["matrix"]["job"]
    if job["arch"] in {"aarch64", "armv7"}
]
steps = android["steps"]
android["steps"] = steps[:next(i for i, step in enumerate(steps) if step.get("name") == "Setup sign tool version variable")]
android["steps"].append({
    "name": "Upload Android APK for signing",
    "uses": next(step["uses"] for step in steps if step.get("name") == "Upload Artifacts"),
    "with": {"name": "android-${{ matrix.job.arch }}", "path": "signed-apk/*.apk", "if-no-files-found": "error"},
})
package_step = next(step for step in android["steps"] if step.get("name") == "Build rustdesk")
package_step["run"] = (
    'install -Dm644 res/usenkov/android-maven.init.gradle "$HOME/.gradle/init.d/central-mirror.gradle"\n'
    + package_step["run"]
)
android_workflow = {
    "name": "usenkov: Android client",
    "on": {"workflow_dispatch": {}},
    "permissions": {"contents": "read", "actions": "read"},
    "env": {key: value for key, value in src["env"].items() if "${{" not in str(value)},
    "jobs": {"generate-bridge": {"uses": "./.github/workflows/bridge.yml"}, "build-rustdesk-android": android},
}
DST.with_name("usenkov-android.yml").write_text(
    "# Generated by res/usenkov/gen-workflow.py\n"
    + yaml.dump(android_workflow, Dumper=Dumper, sort_keys=False, width=200)
)
