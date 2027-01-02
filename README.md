# Subaco

> **お知らせ（2027年1月）**
>
> - **テンプレートの土台を更新:** 3 つのテンプレートは nixpkgs 26.11 を使うようになりました。
>   前の 26.05 は、[2026年12月31日でセキュリティ更新が終わっています](https://nixos.org/blog/announcements/2026/nixos-2605/)。
>   すでに作ったプロジェクトは自動では変わりません。`flake.nix` の `nixos-26.05` を `nixos-26.11` に変え、
>   対応システムの一覧から `"x86_64-darwin"` を消して、`nix flake update` を実行してください。
>   `nixfmt-rfc-style` と `stdenv.isLinux` は警告が出るので、`nixfmt` と `stdenv.hostPlatform.isLinux` に変えます。
> - **Intel Mac:** nixpkgs が 26.11 から `x86_64-darwin` に対応しなくなったため、テンプレートの対象から外しました。26.05 が最後の版です。
> - **26.11 で変わるツール:** hyperfine 2.0 はオプションと出力形式が変わります。multi-agent の Linux では Podman が 6 になります。
> - **方針の変更:** Subaco は、どのエージェントの作業にも同じ検査を実行し、結果を記録する道具へ絞ります。
>   下で説明している 5 つのプレーンをそろえる構成には、新しい機能を足しません。
> - **実行プレーン:** [subaco-shim](https://github.com/subaco-dev/subaco-shim) の開発は凍結しました。

**AI エージェント・ネイティブ開発環境ボイラープレートエンジン** — Nix flake テンプレート集。

Subaco は、マルチベンダーのコーディングエージェント（Claude Code / Codex / Gemini CLI / Copilot /
人間）が同じリポジトリで協業するための土台を、`nix flake init` 一発で用意します。環境（Nix + direnv）・
文脈（agent-context-maintainer）・メモリ（hive-mcp）・知識（DeepWiki MCP）・実行（cube-shim）の
各プレーンを宣言的に固定します。

- ライセンス: Apache-2.0
- GitHub: `github:subaco-dev/subaco`

## 検査をそろえて記録する: `subaco check`

どのエージェントからも、人からも、CI からも、同じ検査を同じコマンドで実行します。失敗したときは
どのファイルの何行目がなぜ失敗したかを返し、結果は [subaco-hive](https://github.com/subaco-dev/subaco-hive) の
`hive` に残ります。Nix もテンプレートも要らず、今あるリポジトリに `subaco.toml` を 1 つ足せば使えます。

### 入れ方

`python3`（3.11 以上）と [uv](https://docs.astral.sh/uv/) が必要です。macOS に付属の `python3` は古いことがあるので、
先に `python3 --version` で確かめてください。

```sh
# hive（PyPI には未公開のため GitHub から入れる）
uv tool install git+https://github.com/subaco-dev/subaco-hive

# subaco（1 ファイルを PATH の通った場所に置く）
mkdir -p ~/.local/bin
curl -fsSL https://raw.githubusercontent.com/subaco-dev/subaco/main/bin/subaco -o ~/.local/bin/subaco
chmod +x ~/.local/bin/subaco
```

`hive --help` と `subaco --help` が表示されれば使えます。「command not found」になるときは、`~/.local/bin` を `PATH` に足してください。
新しくするときは、`uv tool upgrade subaco-hive` を実行し、`curl` の行をもう一度実行します。

### 使い方

リポジトリの直下に `subaco.toml` を置きます。

```toml
[checks.lint]
run = "ruff check ."

[checks.test]
run = ["python3", "-m", "pytest", "-q"]
timeout = 600   # 任意（秒）
```

```sh
subaco check          # すべて実行（終了コード 0=合格 / 1=失敗あり / 2=設定の誤り）
subaco check test     # 指定した検査だけ
subaco check --json   # 結果を JSON で受け取る
hive why src/app.py   # そのファイルの過去の失敗と、いまも失敗するか
```

- **必須:** Python 3.11 以上と `hive`（`hive run` に対応した版）。`hive` を別の場所に置いたときは `HIVE_BIN` で指定します。
- **注意:** `subaco.toml` に書かれたコマンドをそのまま実行します。信頼できないリポジトリでは中身を確かめてください。

## 前提条件（テンプレートの外側）

次の 2 つだけは事前にホストへインストールしておいてください（それ以外のツールは flake が固定します）:

1. **Determinate Nix**（flakes / nix-command が既定で有効）— <https://determinate.systems/nix>
2. **direnv**（nix-direnv 設定済み）— <https://direnv.net>

## クイックスタート

```sh
# 1) テンプレートを展開（standard 例。安定タグ参照を推奨 — 下記「バージョン」）
nix flake init -t github:subaco-dev/subaco#standard

# 2) devShell を有効化（初回は nixpkgs 取得で数分。以降は即時）
direnv allow

# 3) 初期化（プロジェクト名置換 → uv lock → git init → agent-context scaffold）
bash ./bootstrap.sh
```

`direnv allow` で devShell に入ると、`rg` / `fd` / `jq` / `just` などのツールが PATH に載ります。
`bootstrap.sh` は一度だけ、**bash 経由で**実行します（`nix flake init` はファイルの実行ビットを
保存しないため `./bootstrap.sh` は Permission denied になります。`--ci` で非対話。`-h` でヘルプ）。

> **DoD:** Determinate Nix / direnv 導入済み・キャッシュ無しのマシンで、`nix flake init -t` から
> devShell プロンプト表示と `rg --version` 応答まで 5 分以内（100Mbps 以上・cache.nixos.org 有効）。

## テンプレートの選択指針

| テンプレート | 含むもの | 使いどころ |
|---|---|---|
| `minimal` | devShell（Tier 1 ツール）+ direnv のみ | 単独ツール・単独リポジトリ。`.mcp.json` なし。agent-context-maintainer もスキップしたいケース |
| `standard` | minimal + agent-context-maintainer（`.agents/`・CI）+ DeepWiki MCP | **既定・多くのプロジェクトの出発点**（`templates.default`）。単一〜少数エージェント |
| `multi-agent` | standard + hive-mcp（メモリ）+ cube-shim（実行）+ Stop hook / 権限雛形 | 複数エージェントの協業（メッセージ・長期記憶・未信頼コードの隔離実行） |

> **multi-agent の現状（v0 の範囲）:** テンプレートの配線（`.mcp.json` / `.envrc` / devShell ラッパー
> `hive-mcp` `cube-shim`・Stop hook・オプトイン導線）は用意済みですが、**実行基盤 `subaco-shim` の開発は
> 凍結しました**。メモリ基盤 `subaco-hive` は開発を続けています。どちらも PyPI には未公開のため、
> GitHub からコミット番号を固定して取得します。手元のソースを使う場合は `SUBACO_HIVE_DEV` / `SUBACO_SHIM_DEV` で指定します。
>
> **2027-01-02 までに作った multi-agent プロジェクトは、取得元の変更が必要です。** 以前の `wrappers/hive-mcp.sh` と
> `wrappers/cube-shim.sh` は、未公開の名前 `subaco-hive` / `subaco-shim` を PyPI に取りに行きます。第三者が同じ名前で
> 登録するとそのコードが動くおそれがあるため、この 2 ファイルを
> [新しいもの](https://github.com/subaco-dev/subaco/tree/main/templates/multi-agent/wrappers)に置き換えてください。

`nix flake init -t github:subaco-dev/subaco#standard` の `#standard` を `#minimal` / `#multi-agent` に
変えると各テンプレートを取得できます（`#` 省略時は `default` = `standard`）。

## バージョンと nixpkgs ピン方針

- **nixpkgs は常に現行安定リリースへ追随**します（2027-01 時点で `nixos-26.11`）。NixOS のリリース
  サイクル（5 月 / 11 月）に合わせて更新します。各テンプレートは nixpkgs を直接参照し、
  `flake.lock` で完全固定されます。
- **同じ版を使い続けたいときは、コミット番号で固定**します。`nix flake init -t github:subaco-dev/subaco#standard` は
  既定ブランチ（main）の最新を取得するため、取得する時期によって中身が変わります。リリースのタグはまだありません。

  ```sh
  nix flake init -t github:subaco-dev/subaco/84c52659d4bdc792607e318e6423cefe8217ef01#standard
  ```

  この例は nixpkgs 26.11 に更新した時点のものです。新しいコミット番号は
  [main の履歴](https://github.com/subaco-dev/subaco/commits/main)で確かめられます。
  smoke test（3 テンプレート × ubuntu/macOS）の詳細は
  [`.github/workflows/ci.yml`](.github/workflows/ci.yml)を参照してください。

## サンドボックスイメージ（multi-agent 用）

> **イメージはまだ公開していません。** 使う側の `subaco-shim` の開発を凍結したため、公開の予定も決まっていません。
> 試す場合は、下の手順でローカルビルドしてください。

multi-agent テンプレートの実行プレーン（cube-shim）が使う共通 OCI イメージを、本リポジトリの
flake が提供します（`packages.{x86_64,aarch64}-linux.sandbox-image`。`dockerTools.buildLayeredImage`）。
中身は multi-agent の `agent-tools.nix`（tier1 + tier2）を単一情報源とするため、**どの OS・
どのバックエンドで実行しても devShell（環境プレーン）と同じツールチェーン**が保たれます。

- **配布の仕組み（未使用）**: vX.Y タグを push すると、CI（[`sandbox-image.yml`](.github/workflows/sandbox-image.yml)）が
  x86_64-linux / aarch64-linux の 2 アーキをビルドし、`ghcr.io/subaco-dev/subaco-sandbox` へ公開する作りです。
  タグはまだ 1 つもないため、この公開は一度も動いていません。multi-agent の `.envrc` にある
  `CUBE_TEMPLATE_ID` も、コメントアウトしたままです。
- **Linux でのローカルビルド**:

  ```sh
  nix build .#sandbox-image && podman load -i result
  ```

- **macOS でのローカルビルド（代替手段）**: `buildLayeredImage` が生成する Linux イメージは
  Linux ビルドホストでしかビルドできません。macOS でビルドしたい場合は linux-builder を構成
  します — nix-darwin の [`nix.linux-builder`](https://nix-darwin.github.io/nix-darwin/manual/index.html#opt-nix.linux-builder.enable)、
  または Determinate Nix の native Linux builder（2026-07 時点で developer preview・アクセス
  申請制）。いずれも構成後は上記と同じ `nix build .#sandbox-image` が通ります。
- CubeSandbox（強隔離オプション）へ同じイメージをサンドボックステンプレートとして変換する
  補助スクリプトは必須構成外で、必要になった時点で提供します（設計書 §5.5）。

## リポジトリ構成

```
subaco/
├── flake.nix                 # templates（minimal/standard/multi-agent）+ sandbox-image + subaco 自身の devShell
├── templates/                # 各テンプレート（自己完結・nixpkgs 直接参照）
│   ├── minimal/  standard/  multi-agent/
├── scripts/
│   ├── gen-tool-list.py      # agent-tools.nix →「## 利用可能ツール」断片（.agents/tools.md）生成
│   ├── smoke-hive-mcp.py     # multi-agent の hive-mcp が起動して応答するかの確認（CI 用）
│   └── vendor-acm.sh         # agent-context-maintainer 単一ファイルの vendoring（best-effort）
├── vendor/agent-context-maintainer/   # a-c-m の vendored copy 置き場（README 参照）
├── Justfile                  # fmt / lint / check
└── .github/workflows/
    ├── ci.yml                # smoke test（3 テンプレート × ubuntu/macOS）と subaco check のテスト
    └── sandbox-image.yml     # 共通サンドボックスイメージ（2 アーキ → GHCR マニフェストリスト）
```

## 開発（このリポジトリを編集する）

```sh
nix develop      # または direnv allow（subaco 自身の devShell: nixfmt / statix / shellcheck / just）
just check       # 全 .nix を parse、全 .py を py_compile（オフライン・依存取得なし）
just fmt         # nixfmt + shfmt
just lint        # statix + shellcheck
just gen-tools   # .agents/tools.md を agent-tools.nix から再生成
```

## 関連リポジトリ

| リポジトリ | 役割 |
|---|---|
| `subaco`（本リポジトリ） | flake テンプレート・bootstrap・devShell・知識プレーン設定 |
| `subaco-hive` | メモリ基盤 MCP サーバー（SQLite + Zvec）。別名 hive-mcp |
| `subaco-shim` | E2B API 互換のローカル実行シム（podman / Apple Container）。別名 cube-shim。**開発凍結** |
