#!/usr/bin/env python3
"""Подписанный список версий (rustdesk-update.json + .sig) для релиза нашей сборки.

Агент (src/updater) берёт его с https://github.com/<repo>/releases/download/<tag>/rustdesk-update.json,
проверяет подпись ключом из src/update_metadata.rs и sha256 установщика. Формат — как у upstream
(update_metadata.rs): подпись ed25519 над b"RustDesk update metadata v1\\n" + байты JSON.

Окружение: GH_TOKEN, REPO (owner/name), TAG (1.5.5-u<N>), SEED (base64 seed ключа подписи).
Запускается job'ом usenkov-update-metadata после сборок; без тега вида X.Y.Z-uN ничего не делает.
"""
import base64
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

import nacl.signing

KEY_ID = "usenkov-2026-ed25519"
CONTEXT = b"RustDesk update metadata v1\n"
# имя файла в релизе → (platform, arch, format), как их называет агент (updater/artifact.rs)
KINDS = [
    (re.compile(r"-x86_64\.exe$"), ("windows", "x86_64", "exe")),
    (re.compile(r"-x86_64\.msi$"), ("windows", "x86_64", "msi")),
    (re.compile(r"-aarch64\.dmg$"), ("macos", "aarch64", "dmg")),
    (re.compile(r"-x86_64\.dmg$"), ("macos", "x86_64", "dmg")),
]

token, repo, tag, seed = (os.environ[k] for k in ("GH_TOKEN", "REPO", "TAG", "SEED"))
if not re.fullmatch(r"\d+\.\d+\.\d+-u\d+", tag):
    print(f"tag {tag!r} is not X.Y.Z-uN — no update metadata")
    sys.exit(0)


def api(url, data=None, method=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    if data is not None:
        req.add_header("Content-Type", ctype)
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    return json.loads(body) if body else None


release = api(f"https://api.github.com/repos/{repo}/releases/tags/{tag}")
artifacts = []
for asset in release["assets"]:
    name = asset["name"]
    kind = next((k for rx, k in KINDS if rx.search(name)), None)
    if not kind:
        continue
    h = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(asset["browser_download_url"], timeout=600) as r:
        while chunk := r.read(1 << 20):
            h.update(chunk)
            size += len(chunk)
    platform, arch, fmt = kind
    artifacts.append({
        "platform": platform, "arch": arch, "format": fmt,
        "url": f"https://github.com/{repo}/releases/download/{tag}/{name}",
        "file_name": name, "size": size, "sha256": h.hexdigest(),
    })
    print(f"{name}: {size} bytes, {h.hexdigest()}")
if not artifacts:
    sys.exit("no update artifacts in the release")

metadata = json.dumps({
    "schema_version": 1, "app": "rustdesk", "package_id": "rustdesk",
    "version": tag, "release_id": tag,
    "published_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "signature_key_id": KEY_ID, "artifacts": artifacts,
}, indent=2).encode()
key = nacl.signing.SigningKey(base64.b64decode(seed))
signature = json.dumps({
    "schema_version": 1, "algorithm": "ed25519", "key_id": KEY_ID,
    "signature": base64.b64encode(key.sign(CONTEXT + metadata).signature).decode(),
}).encode()
# самопроверка тем же способом, что и агент
key.verify_key.verify(CONTEXT + metadata, base64.b64decode(json.loads(signature)["signature"]))

for asset in release["assets"]:
    if asset["name"] in ("rustdesk-update.json", "rustdesk-update.json.sig"):
        api(asset["url"], method="DELETE")
upload = release["upload_url"].split("{")[0]
for name, data in (("rustdesk-update.json", metadata), ("rustdesk-update.json.sig", signature)):
    try:
        api(f"{upload}?name={name}", data=data, method="POST", ctype="application/json")
    except urllib.error.HTTPError as e:
        # 422 already_exists: GitHub иногда повторяет загрузку сам (так было на 1.5.5-u1) — сверяем, что лежит.
        if e.code != 422:
            raise
        assets = api(f"https://api.github.com/repos/{repo}/releases/{release['id']}/assets")
        if not any(a["name"] == name and a["size"] == len(data) for a in assets):
            raise
    print(f"uploaded {name}")
