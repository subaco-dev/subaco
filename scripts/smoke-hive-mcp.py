#!/usr/bin/env python3
"""hive-mcp が起動し、MCP の初期化とツール一覧に応答するかを確かめる（CI の smoke 用）。

使い方: nix develop path:<プロジェクト> -c python3 smoke-hive-mcp.py
multi-agent テンプレートを展開したディレクトリで実行する。stdlib のみで動く。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading

# 初回は GitHub と PyPI からの取得を含むため、長めに待つ。
TIMEOUT_SEC = 300
EXPECTED_TOOLS = {"hive_post", "hive_inbox", "hive_remember", "hive_recall"}


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, HIVE_DB_PATH=os.path.join(tmp, "messages.db"), HIVE_TEAM="smoke")
        # ローカルソースの指定が残っていると、固定した取得元を確かめられない。
        env.pop("SUBACO_HIVE_DEV", None)
        proc = subprocess.Popen(
            ["hive-mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env
        )
        timer = threading.Timer(TIMEOUT_SEC, proc.kill)
        timer.start()
        try:

            def send(message: dict) -> None:
                proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
                proc.stdin.flush()

            def receive(request_id: int) -> dict:
                for line in proc.stdout:
                    message = json.loads(line)
                    if message.get("id") == request_id:
                        if "error" in message:
                            raise SystemExit(f"hive-mcp がエラーを返しました: {message['error']}")
                        return message["result"]
                raise SystemExit("hive-mcp が応答する前に終了しました（上の stderr を参照）")

            client = {"name": "smoke", "version": "0"}
            params = {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": client}
            send({"id": 1, "method": "initialize", "params": params})
            receive(1)
            send({"method": "notifications/initialized"})
            send({"id": 2, "method": "tools/list"})
            tools = {tool["name"] for tool in receive(2)["tools"]}
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
    if missing := EXPECTED_TOOLS - tools:
        raise SystemExit(f"ツールが足りません: {sorted(missing)}")
    print(f"hive-mcp: {len(tools)} 個のツールが応答しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
