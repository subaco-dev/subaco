# hive-mcp — .mcp.json が呼ぶ command。
# stdio MCP サーバー（subaco-hive = subaco_hive.server:main）を起動する。
#
# 重要: stdout は JSON-RPC 専有。本ラッパーの診断出力は stderr のみに出す。
#
# 取得元: PyPI には未公開のため、GitHub のコミット番号で固定する。PyPI の名前では取得しない
# （第三者が同じ名前で登録すると、そのコードが動いてしまうため）。
#
# 依存の完全固定: テンプレート同梱の requirements-hive.txt（リリース時の uv export 産物）が
# あれば --with-requirements で推移依存（zvec・fastembed・mcp SDK 等）をピン留めする。
# dev fallback: SUBACO_HIVE_DEV にローカル subaco-hive のパスがあれば --from で起動する。
#   **extras 必須**: subaco-hive は依存をすべて optional-dependencies に置く設計（本体は
#   stdlib のみで import 可能）。`--from <path>` だけでは mcp SDK も zvec も入らず、
#   「mcp SDK が未導入です」で即終了する（実測）。dev 経路でも [mcp,memory] を明示する。
#
# 注: writeShellApplication が shebang と `set -euo pipefail` を自動付与するため、
#     本ファイルにはそれらを書かない。

# 指定ファイルを PWD から上方探索する（テンプレート同梱ファイルはプロジェクト直下に置かれる）。
find_up() {
  name=$1
  dir=$PWD
  while [ "$dir" != "/" ]; do
    if [ -f "$dir/$name" ]; then
      printf '%s\n' "$dir/$name"
      return 0
    fi
    dir=${dir%/*}
    [ -z "$dir" ] && dir=/
  done
  return 1
}

# 取得元の固定。更新するときは subaco-hive の main のコミット番号に差し替える。
# 依存はすべて extras にあるため [mcp,memory] の明示が必須（上記コメント参照）。
hive_ref="2c8dda70b7f241d31da4efdfe28201bd3ce0c4bb"
hive_src="subaco-hive[mcp,memory] @ git+https://github.com/subaco-dev/subaco-hive@${hive_ref}"

# 1) dev fallback: 公開前でもローカルソースから起動できる（extras 込み——上記コメント参照）。
if [ -n "${SUBACO_HIVE_DEV:-}" ]; then
  exec uvx --from "${SUBACO_HIVE_DEV}[mcp,memory]" subaco-hive
fi

# 2) ピン留め requirements があれば推移依存を完全固定して起動。
if req=$(find_up requirements-hive.txt); then
  exec uvx --with-requirements "$req" --from "$hive_src" subaco-hive
fi

# 3) requirements 不在時は、推移依存のピン留めなしで起動する（subaco-hive 自体は固定のまま）。
echo "hive-mcp: requirements-hive.txt 未検出。推移依存のピン留めなしで起動します。" >&2
exec uvx --from "$hive_src" subaco-hive
