# Z80 Skills

![バージョン 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![ライセンス MIT](https://img.shields.io/badge/license-MIT-blue)
![スキル 11](https://img.shields.io/badge/skills-11-informational)
![ホスト](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**言語:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · **日本語**

z88dk または SDCC で書かれたアセンブリ・C・混在構成の Z80 プロジェクト（特に
ZX Spectrum / ZX Spectrum Next 向けソフト）に対応するエージェントスキル集です。
対応する 4 つのホスト — Codex、Claude Code、Gemini / Antigravity、Grok Build —
すべてを 1 つの共有チェックアウトから利用できます。

本バンドル（`0.11.1`）には 11 個のスキルを収録しています：移植可能な適応型制御
`workflow`、軽量な Z80 ルーター、8 つの専門エンジニアスキル、そして安全機構付き
BridgeZX 転送。さらに、自律型サイズ削減ツール
[`shrink-agent`](tools/shrink-agent/README.ja.md)（任意）も同梱しています。

## 目次

- [特徴](#特徴)
- [アーキテクチャ](#アーキテクチャ)
- [対応ホスト](#対応ホスト)
- [クイックスタート](#クイックスタート)
- [インストール](#インストール)
- [スキルの選び方](#スキルの選び方)
- [使い方](#使い方)
- [仕組み](#仕組み)
- [オプションツール shrink-agent](#オプションツール-shrink-agent)
- [推奨成果物](#推奨成果物)
- [安全性と制約](#安全性と制約)
- [リポジトリ構成](#リポジトリ構成)
- [開発と検証](#開発と検証)
- [ライセンス](#ライセンス)

## 特徴

- **経験則よりローカル根拠：** すべての指摘やバイト数・サイクル数の順位付けは、
  現在のソースコードと最新のビルド成果物（`.map`、`.sym`、`.lst`、バイナリ）に
  基づき、実測削減量・推定値・仮説を明確に区別します。
- **ASM の専門知識がなくても活用可能：** `shrink-z80` と `optimize-z80` は 3 段階
  自動検出を備えています — preflight トリガー（`[auto_triggers]`）、安全レーン
  で行き詰まった際の上位カタログへの自動読み取り専用エスカレーション、危険な
  手法を実行する前の平易な言葉でのオプトイン確認。
- **ホスト非依存の委譲設計：** 独立制御プレーン `workflow` は `explorer`・
  `executor`・`verifier` の各ロールを抽象モデル階層（`standard`、`strong`、
  `max-standard`）へ割り当て、Codex・Claude Code・Gemini / Antigravity・
  Grok Build に対応します。
- **既定で読み取り専用：** 解析処理はメイン作業ツリーを変更しません。ビルドや
  実験は使い捨ての Git worktree 内で分離実行されます。

## アーキテクチャ

```mermaid
flowchart LR
    U["自然言語での Z80 / ZX 依頼"] --> R["route-z80"]
    R -->|"1 名の専門スキルを選択"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"通常の限定タスク"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["最新の .map / .sym / .lst + 使い捨て worktree"]
```

## 対応ホスト

すべてのホストが同じ正規の `skills/` ツリーを参照します。手動コピーは不要です
（Codex は `codex plugin add` 実行時にバージョン付きローカルキャッシュを作成します）。

| ホスト | インストール方法 | 明示呼び出し | 暗黙エントリーポイント | 状態 |
|---|---|---|---|---|
| Codex | パーソナルマーケットプレイスプラグイン | `$route-z80`、`$debug-z80` など | `route-z80`、`workflow` | 完全対応（振る舞い評価はここで実行） |
| Claude Code | Junction（Windows）またはシンボリックリンク（macOS、Linux） | `/route-z80`、`/debug-z80` など | 11 個すべて | 完全対応 |
| Grok Build | `~/.grok/config.toml` の `[skills].paths` | Grok スキルカタログ経由 | Grok のカタログに従う（Codex 制限項目は非適用の場合あり） | スキル完全読み込み |
| Gemini / Antigravity | `scripts/install-for-gemini.ps1` で `~/.gemini/config/plugins.json` 登録 | 自然言語またはカタログ | `route-z80`、`workflow` | スキル完全読み込み・委譲マッピング対応 |

どのホストでも自然言語で依頼するだけで `route-z80` が専門スキルを選びます。
Heavy 実行のマルチエージェント委譲は各ホストのサブエージェント機構とモデル一覧に
適応します（[適応実行とマルチエージェント](#適応実行とマルチエージェント)を参照）。

## クイックスタート

1. ホームディレクトリ配下にリポジトリを 1 度だけクローンします：

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. ご利用のホストへ登録します（詳細は[インストール](#インストール)）：

   | ホスト | コマンド |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py` の後に `codex plugin add z80-skills@personal` |
   | Claude Code（Windows） | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code（macOS / Linux） | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. **新しい**タスクまたはセッションを開きます。スキルカタログは起動時にのみ
   読み込まれるため、既存のセッション内では更新されません。

4. 登録確認と Z80 依頼のテスト：

   ```text
   route-z80 version
   ```

   ```text
   route-z80 を使ってこの依頼に最適な専門スキルを選んでください：128K ビルドが
   ISR からの復帰後にクラッシュします。
   ```

## インストール

### 動作要件

- 対応ホストのいずれか：Codex、Claude Code、Gemini / Antigravity、Grok Build。
- リポジトリ取得・更新用の Git。
- 付属スクリプト用の Python 3.9 以降（`optimize-z80` の TOML ポリシー解析には
  3.11+、BridgeZX 転送には 3.10+、`shrink-agent` には 3.11+ が必要）。Windows
  では `python3` の代わりに `python` または `py` を使用してください。
- Windows 環境での Claude Code・Grok Build・Gemini / Antigravity インストーラー
  実行用 PowerShell（`pwsh`）。
- z88dk、SDCC、`sjasmplus`、`z88dk-ticks` はプロジェクトやローカル実測が
  必要とする場合のみ用意してください（本リポジトリにコンパイラ等は含みません）。

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` は `~/.agents/plugins/marketplace.json` を
作成・更新し、`z80-skills` エントリをこのチェックアウトへ向けて他エントリを
保持します。その後 Codex が 11 個のスキルを含むプラグインをインストールします。

暗黙起動されるのは `route-z80` と `workflow` のみです。残る 9 つの専門スキルは
`$send-bridgezx`、`$develop-z80`、`$document-z80`、`$port-spectranext`、
`$debug-z80`、`$audit-z80`、`$organize-z80`、`$shrink-z80`、`$optimize-z80`
として明示指定できます。ルーティング後 `route-z80` は選ばれた 1 つだけを
読み込みます。

`~/.agents/skills/<name>` や `~/.codex/skills/<name>` に重複コピーやリンクを
残さないでください。プラグインを覆い隠し、`scripts/run_in_worktree.py` などの
同梱スクリプトが見つからなくなります。`~/.codex/plugins/cache` を手動編集
しないでください。

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

両スクリプトは 11 個のスキルを `~/.claude/skills/<name>` へリンクし、さらに
`~/.claude/scripts` と `~/.claude/tools` もリンクして `../../scripts/...` および
`../../tools/...` の参照を解決可能にします。冪等であり、古いリンクは張り替え、
既存の実ディレクトリは削除せず警告のみ出します。

Claude Code は 11 個のスキルをすべて自動で読み込めます。`/develop-z80`、
`/optimize-z80` のように直接呼び出すこともできます。

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

`~/.grok/config.toml` の `[skills].paths` に `<repo>/skills` を追加し、Grok
Build が直接参照できるようにします。同時に `~/.grok/skills` と
`~/.claude/skills` 内の古いコピーを削除します（他スキルには触れません）。

同じマシンで Claude Code も併用している場合は `-SkipClaudeCleanup` を付けて
実行してください：

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

`~/.gemini/config/plugins.json` にこのチェックアウトを登録し（既存の `entries`
および `inherits` を保持）、ファイルをコピーせずに Antigravity から 11 個の
スキルをライブ読み込みします。Antigravity の Language Server は Windows 上で
`~/.gemini/config/plugins` 配下のディレクトリ junction をスキップするため、
インストーラーは旧 junction を自動解除します（`-ReplaceCopy` 指定で旧静的
コピーも削除）。リポジトリには `gemini-extension.json` が含まれ、`workflow` は
委譲ロールを `invoke_subagent` へマッピングします（詳細は
[roles](skills/workflow/references/roles.md#host-adapters)）。

### 更新方法

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code、Grok Build、Gemini / Antigravity は更新されたリポジトリツリーを
直接読み込みます。Codex はバージョン付きキャッシュを使うため、新リリース取得後に
以下を再実行してください：

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

その後、各ホストで新しいセッションを開いてカタログを再読み込みしてください。

## スキルの選び方

| スキル | 使う場面 | 得られる結果 |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Z80 に限らず、リスクに応じて工数と委譲規模を合わせたい工学タスク全般。 | Light/Medium の直接実行、またはフラットで統制された Heavy 並列実行。 |
| [route-z80](skills/route-z80/SKILL.md) | 自然言語の Z80 依頼全般（明確に見える場合も含む。専門名指し時のみ省略）。 | 1 つの専門スキル、または通常の限定修正向け `workflow`。 |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | BridgeZX 経由で指定ファイル／ディレクトリを ZX または Next へ送信する。 | Wi-Fi MAC 照合または既知 IP による安全な転送。 |
| [develop-z80](skills/develop-z80/SKILL.md) | 明示的な新規プロダクト企画または既存の SDD ドシエ推進（小修正には使わない）。 | コンセプト、仕様、計画、バックログ、実装、受入基準ごとの証拠。 |
| [document-z80](skills/document-z80/SKILL.md) | 公開リポジトリ文書の新規作成・再構成・レビュー・多言語同期。 | 実測に基づく README と言語間で構造一致したドキュメント。 |
| [port-spectranext](skills/port-spectranext/SKILL.md) | 既存 ZX プログラムの Spectranext カートリッジ移植（Spectrum Next ではない）。 | 正規受付ゲート、コンシューマー境界保護、成果物検証と実機引き継ぎ。 |
| [debug-z80](skills/debug-z80/SKILL.md) | 原因不明・根拠矛盾・リグレッションを含む観測済み不具合の切り分けと修正。 | 反証可能な原因説明と、依頼に応じた最小限の検証済み修正。 |
| [audit-z80](skills/audit-z80/SKILL.md) | 予防的正当性監査、差分リスク評価（`diff`）、職人品質レビュー（`craft` / `craft diff`）。 | 重要度・確信度順の読み取り専用所見、または実測削減幅付き Craft 判定。 |
| [organize-z80](skills/organize-z80/SKILL.md) | モジュール所有権・依存関係・メモリ配置・バンク・オーバーレイの整理と移行。 | 過不足ない構成図、設計、可逆な移行ステップ、または変更不要判断。 |
| [shrink-z80](skills/shrink-z80/SKILL.md) | 保存サイズ・リンクサイズ・常駐 RAM・BSS/スタック・バンク・オーバーレイ削減。 | 安全性と証拠強度順の正味削減バイト数（ASM サブルーチン括り出し候補含む）。 |
| [optimize-z80](skills/optimize-z80/SKILL.md) | サイズ・速度・RAM・描画・遅延のトレードオフ調整（ZX Spectrum Next / Z80N 含む）。 | 効果・リスク・ロールバック・検証方法付きの優先実験最大 3 件。 |

### バンドル補助コマンド（`version` / `changelog`）

`route-z80`・`shrink-z80`・`optimize-z80`・`audit-z80` は
`scripts/bundle_info.py` をバックエンドとする `version` / `changelog` モードを
備えています。`route-z80 version` または `route-z80 changelog` で専門スキルを
読み込まずに現在バージョン（`0.11.1`）、git 状態、[`CHANGELOG.md`](CHANGELOG.md)
の最新項目を確認できます。

## 使い方

対象、目的、手元にある成果物を具体的に伝えてください。スキル名は平文、Codex
では `$name`、Claude Code では `/name` で指定できます。

### バージョンと更新履歴

```text
route-z80 version
```

```text
route-z80 changelog
```

リポジトリルートのシェルから直接確認する場合：

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### 適応型ワークフロー

```text
workflow を auto モードで使い、リポジトリ既存契約を保ったまま最小十分レベルで
この変更を実装してください。
```

### Z80 ドメインルーティング

```text
route-z80 を使ってこの Z80 依頼に適した 1 つの専門スキルを選ぶか、専門証拠が
不要なら通常の workflow を使ってください。
```

### BridgeZX 転送

```text
send-bridgezx を使い、最後に確認された BridgeZX IP 経由で build/game.nex を
Spectrum Next の GAMES/DEMO 配下へ送信してください。
```

### リポジトリドキュメント整備

```text
document-z80 を使って README を入口ページとして再構成し、ビルドコマンドと
ハードウェア記述を全件検証して全対応言語を揃えてください。
```

### 仕様駆動開発

```text
develop-z80 を使ってこの ZX Spectrum Next ゲーム構想を企画から検証済み実装まで
進めてください。重要な仕様判断が欠けている場合のみ質問してください。
```

### Spectranext カートリッジ移植

```text
port-spectranext を使い、この ZX プログラムの Spectranext カートリッジ移植を
再開してください。正規ポートゲートから始め、コンシューマー境界を守ってください。
```

### 原因切り分けデバッグ

```text
debug-z80 を使い、128K ビルドが ISR 復帰後にクラッシュする原因を切り分けて
ください。編集前にまず 1 つの判別チェックで原因主体を特定すること。
```

### 監査

```text
audit-z80 を auto モードで実行し、この ASM/C 混在プロジェクトを（ABI・ISR・
メモリ優先で）監査し、最後に craft レビューを行ってください。
```

```text
audit-z80 を main に対する diff モードで実行し、今回の C/ASM 変更が退避
レジスタ・共有状態・メモリマップを壊していないか検査してください。
```

```text
src/overlay と asm/overlay に対して audit-z80 を craft モードで実行し、冗長
コストを計測して熟練 Z80/SDCC 書き換え案と判定を示してください。
```

### 構造整理

```text
organize-z80 を design モードで使い、所有権とバンク配置を可視化して最小限の
妥当な境界変更のみ提案してください。
```

```text
organize-z80 を apply モードでこの承認済みスライスにのみ実行し、シンボル範囲・
マップ・ABI・ロールバック地点を保持してください。
```

### サイズ削減

```text
shrink-z80 を scan モードで実行してください。挙動を変えずに CODE/DATA を
最低 512 バイト削減し、実測値と推定値を分けて報告してください。
```

```text
shrink-z80 を compress モードで実行し、ZX0/Salvador・TramaZX・ZX1・ZX2・
Exomizer 3・UPKR の正味削減量と展開時のピーク RAM 使用量を比較してください。
```

[TramaZX](tools/tramazx/README.md) は PC で圧縮し、Z80 アセンブリで展開します。
ガイドでは、ZX0 を使い続ける場合と、Compact や共有辞書が適する場合を解説します。
共有辞書を小さくするには、バイト数の上限を下げて `--train-best` を試してください。
最終版の素材には、時間をかけて探索する `--train-max` を試し、`--dict` で以前の辞書を再利用できます。

### 多目的最適化

```text
optimize-z80 を Triage モードで実行し、ボトルネック（対象なら Z80N / Next
経路を含む）を特定して上位 3 つの実験案を返してください。
```

```text
optimize-z80 を Measurement モードで実行し、メインツリーを触らず使い捨て
worktree で最新のベースラインを計測してください。
```

## 仕組み

### 経験則よりローカル証拠

- 現在のソースと同一リビジョンの新鮮な成果物だけが指摘や改善を裏付けます。
- `.map`、`.sym`、`.lst`、生成 ASM、バイナリは同一リビジョン・フラグ・ターゲット
  から生成された場合のみ証拠になります。
- スキャナ、外部調査、サブエージェントの出力は候補であり、検証の代替にはなりません。
- 古い成果物は確信度を明示的に引き下げます（`NEEDS BUILD`、`SPECULATIVE`）。
- マルチターゲット構成では全ターゲットが各自の制約（`resident_ceiling`、
  `stack_gap_floor`）を満たした案のみ昇格します。

### 自動検出と平易なオプトイン確認

ASM の細部に不慣れな利用者でも有効な最適化手段を見落とさない設計です：

1. **Preflight トリガー：** `shrink-z80`（`preflight_scan.py` の
   `[auto_triggers]`）と `optimize-z80`（`preflight.py` の
   `recommended_references`）が z88dk CRT/clib プラグマ、SDCC サイズオプション、
   Z80N Next 機能、圧縮対象を自動検出します。
2. **停滞時自動エスカレーション：** 安全な `SAFE` レーンから開始し、目標未達や
   候補不足なら自動的に読み取り専用で深層カタログ（`size-playbook-extended.md`、
   `size-blackbook.md`、`asm-micro.md`、`demoscene-math.md`、
   `generated-rendering.md`）へ拡張します。
3. **平易なオプトイン：** `AGGRESSIVE`・`DANGEROUS`・`EXPERIMENTAL` やリスク付き
   手法（`undocumented`、`smc`、`sp_abuse`、`interrupt_windows`、
   `rom_dependency`）を無断適用せず、利点・リスク・必要な検証を分かりやすく説明
   した上で承認を得ます。

### 段階的読み込み

各 `SKILL.md` は軽量なディスパッチャーです。契約と観測事象に合致する参照資料
だけを読み込み、無関係なマニュアルでコンテキストを圧迫しません。

### 決定論的ツール

同梱の Python 解析ツール群（大半が標準ライブラリのみ）がプロジェクト解析、
z88dk/SDCC マップ集計、高効果パターンおよび ASM 重複コード外出し候補の抽出
（`winner_census.py` `[outline_candidates]`）、ABI 検査、成果物鮮度検証、
バンドル情報確認（`bundle_info.py`）を担います。

### 適応実行とマルチエージェント

独立スキル `workflow` が共通の実行制御プレーンを提供します：

| レベル | 戦略 |
|---|---|
| **Light** | メインスレッドが限定タスクを直接実行します。 |
| **Medium** | メインスレッドが複数ステップの直列フローを直接実行します。 |
| **Heavy** | メインスレッドがフラットなトポロジーで独立ワーカー群を統括します。 |

実行前に `workflow` は各対象領域を `primary-tree read-only`、
`disposable-worktree-only`、`authorized primary-tree mutation` に分類します。
Heavy 委譲では `explorer`・`executor`・`verifier` ロールをホストのライブスキーマ
経由で `standard`・`strong`・`max-standard` へ割り当てます
（[ホスト別アダプタ](skills/workflow/references/roles.md#host-adapters)および
[認可ポリシー](skills/workflow/references/authorization.md)を参照）。

### 標的型外部調査

ローカルコードと成果物だけでは解消できない具体的疑問（コンパイラ不具合、未文書化
ハードウェア、ABI/ファームウェア境界、コーデック仕様）がある場合に限り発動します。
非公開コードを含まない最小限の正規化シグネチャで検索し、候補は必ずローカルで検証
します。

## オプションツール shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.ja.md) は z88dk プロジェクト
向けの自律型サイズ削減実行ツールです。使い捨て Git worktree ブランチ上で、設定した
LLM プロバイダ（`anthropic`、`openai`、または `openai-compatible`）を使い関数
単位の削減案を生成し、全ターゲットを再ビルドして総サイズ減少とテスト通過を確認し、
設定時は `z88dk-ticks` による決定論的ベクタ照合（`[[verify.ticks]]`）と独立
レビューを通過した変更のみ、関数ごとに 1 つの可逆コミットとして記録します。

Python 3.11+、専用セットアップ（Anthropic は `python3 tools/shrink-agent/install.py`、
または `[agent]` 設定）、および費用上限 `--max-usd`（既定 `$2`）が必要です。
`/shrink-z80 agent` を呼ぶと先にセンサスを実行し、確認後に起動します。

## 推奨成果物

| 証拠ファイル | 用途 |
|---|---|
| `.asm`、`.s`、`.c`、`.h` | 現在のセマンティクス、ABI 境界、イディオム、到達性。 |
| `.map`、`.sym` | セクション配置、バンク、ライブラリ引き込み、シンボル、スタック余裕。 |
| `.lst` または生成 ASM | SDCC / sccz80 の実際のコード生成とピープホールコスト。 |
| バイナリ、`.tap`、`.nex`、素材 | 正確なバイト数、圧縮性、差分の実証。 |
| ビルドスクリプト・フラグ | 再現性と有効なコンパイラ／ターゲット設定。 |
| ターゲット予算・ポリシー | ターゲット別上限、禁止技法、順位付け重み。 |

## 安全性と制約

- 解析は既定で読み取り専用です。ビルドと実験は使い捨て Git worktree で行います。
- `workflow` がドメインスキルやプロジェクトポリシーの権限を上回ることはありません。
- `develop-z80`・`organize-z80`・`debug-z80`・`document-z80`・
  `port-spectranext` は各自の明示ゲート内でのみメインツリーを編集します。
- `send-bridgezx` は不確かな転送を自動再試行せず、送信前に Wi-Fi MAC を検証します。
- ローカル解析スクリプトはネットワーク接続を行いません（明示的な外部調査または
  `shrink-agent` API 呼び出しを除く）。
- コンパイラやサイクル精度プロファイラ、実機検証の代替ではありません。SMC、`SP`
  テクニック、`DI`/`EI` 区間、未文書化命令にはリスクタグと実機確認が必要です。

## リポジトリ構成

- `skills/<name>/`：`SKILL.md`、メタデータ、参照資料、解析スクリプト。
- `scripts/`：ホストインストーラー、`bundle_info.py`、`run_in_worktree.py`、
  `validate_skills.py`、`run_behavior_evals.py`、テストスイート。
- `tools/shrink-agent/`：マルチプロバイダ対応自動サイズ削減ループと `verify_ticks.py`。
- `evals/`：ルーティング・根拠・ポリシー評価セットとフィクスチャ（`evals/results/`
  は git 管理外）。
- `agent_docs/`：[AGENTS.md](AGENTS.md) に基づく選択的プロジェクトコンテキスト。
- `.codex-plugin/plugin.json`、`plugin.json`、`gemini-extension.json`：バージョン
  `0.11.1` で統一されたホストマニフェスト。

詳細は[リポジトリマップ](agent_docs/project_structure.md)と
[CHANGELOG.md](CHANGELOG.md) を参照してください。

## 開発と検証

検証・テスト用依存パッケージをセットアップします：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

Windows PowerShell では `.venv\Scripts\Activate.ps1` で有効化し、`python3` を
`python` に読み替えてください。

リポジトリルートから全ローカル検証を実行します：

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` は 11 個すべてのスキルを非破壊で検査します。`pytest` は
`scripts/`、`optimize-z80`、`send-bridgezx`、`shrink-agent`、多言語ドキュメント
整合性（`scripts/test_docs_parity.py`）、`bundle_info.py` のテストを実行します。

### 振る舞い評価（Codex 専用）

ユニットテストとは別に、分離された読み取り専用 Codex CLI セッションを実行します：

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

実機評価では、導入済み Codex プラグインのバージョンとファイルハッシュが
`.codex-plugin/plugin.json` と一致している必要があります。[ポリシー評価](evals/POLICY.md)
も参照してください。`evals/baseline.json` は過去実績の記録専用です。

ランナーは任意のマーケットプレイスで有効な `z80-skills` のインストールを自動検出
します。複数が有効な場合は `--plugin z80-skills@marketplace-name` で 1 つを選んで
ください。

## ライセンス

本プロジェクトは [MIT ライセンス](LICENSE) の下で公開されています。

Copyright © 2026 M. Ignacio Monge García.
