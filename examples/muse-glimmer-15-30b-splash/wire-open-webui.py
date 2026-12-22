#!/usr/bin/env python3
"""Register the muse-glimmer-15-30b Splash profile in Open WebUI (idempotent).

Adds or refreshes the OpenAI-compatible connection (prefix `muse-glimmer`) on
127.0.0.1:8088, its model row, and the wildcard read grant. Run with the Open
WebUI service stopped or expect a restart afterwards.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = Path.home() / "services/open-webui-mac/data/webui.db"
URL = "http://127.0.0.1:8088/v1"
PREFIX = "muse-glimmer"
MODEL_ID = "muse-glimmer-15-30b"
DISPLAY = "Muse Glimmer 1.5 30B oQ4e (Splash)"
DESCRIPTION = (
    "Muse-Glimmer-1.5-30B oQ4e mixed 4/5/6-bit affine, pinned HF revision a1db109, "
    "Splash 1.9.1 with DFlash2 and Neural Engine FFN split, isolated profile on 127.0.0.1:8088."
)


def main() -> int:
    api_key = (ROOT / "state/api-key").read_text().strip()
    admin = sqlite3.connect(DB)
    cur = admin.cursor()

    urls = json.loads(cur.execute("select value from config where key='openai.api_base_urls'").fetchone()[0])
    keys = json.loads(cur.execute("select value from config where key='openai.api_keys'").fetchone()[0])
    configs = json.loads(cur.execute("select value from config where key='openai.api_configs'").fetchone()[0])

    if URL not in urls:
        urls.append(URL)
        index = str(len(configs))
        keys.append(api_key)
        configs[index] = {
            "enable": True,
            "auth_type": "bearer",
            "connection_type": "local",
            "prefix_id": PREFIX,
            "model_ids": [MODEL_ID],
            "provider": "openai",
        }
        print(f"connection added: {URL} prefix={PREFIX} index={index}")
    else:
        index = urls.index(URL)
        if index < len(keys):
            keys[index] = api_key
        elif index >= len(keys):
            while len(keys) < index:
                keys.append("")
            keys.append(api_key)
        print("connection already present; key synchronized")

    now = int(time.time())
    for key, value in (
        ("openai.api_base_urls", urls),
        ("openai.api_keys", keys),
        ("openai.api_configs", configs),
    ):
        cur.execute(
            "update config set value=?, updated_at=? where key=?",
            (json.dumps(value), now, key),
        )

    model_uid = f"{PREFIX}.{MODEL_ID}"
    row = cur.execute("select id from model where id=?", (model_uid,)).fetchone()
    if row is None:
        owner = cur.execute("select id from user where role='admin' limit 1").fetchone()[0]
        cur.execute(
            "insert into model (id, user_id, base_model_id, name, params, meta, updated_at, created_at, is_active)"
            " values (?,?,?,?,?,?,?,?,1)",
            (
                model_uid,
                owner,
                None,
                DISPLAY,
                json.dumps({"compact_token_threshold": 245760}),
                json.dumps({"description": DESCRIPTION, "capabilities": None, "knowledge": None}),
                now,
                now,
            ),
        )
        print(f"model row created: {model_uid}")
    else:
        cur.execute(
            "update model set name=?, meta=?, updated_at=? where id=?",
            (
                DISPLAY,
                json.dumps({"description": DESCRIPTION, "capabilities": None, "knowledge": None}),
                now,
                model_uid,
            ),
        )
        print("model row already present; refreshed")

    grant = cur.execute(
        "select id from access_grant where resource_type='model' and resource_id=? and principal_id='*'",
        (model_uid,),
    ).fetchone()
    if grant is None:
        cur.execute(
            "insert into access_grant (id, resource_type, resource_id, principal_type, principal_id, permission, created_at)"
            " values (?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), "model", model_uid, "user", "*", "read", int(time.time())),
        )
        print("wildcard read grant created")
    else:
        print("grant already present")

    admin.commit()
    admin.close()
    print("restart Open WebUI to pick up the runtime change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
