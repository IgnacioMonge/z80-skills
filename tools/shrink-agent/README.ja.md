# shrink-agent

**言語:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · **日本語**

[← Z80 Skills README に戻る](../../README.ja.md)

z88dk プロジェクト向けの、根拠ゲート付き自律型バイナリサイズ削減ツールです
（Anthropic または OpenAI 互換 LLM エンドポイントに対応）。読み取り専用スキル
`shrink-z80` の実行側コンパニオンとして機能し、スキルが見つけた削減候補を関数
単位で適用し、全ゲートを通過した変更のみを残します。

## 実行の流れ

1. 新規ブランチ `shrink/auto-<timestamp>` で使い捨て Git worktree を作成します。
   元のチェックアウトは一切変更しません。
2. 設定された全ターゲットをビルドし、それぞれのリンクサイズ（マップから計算する
   `size_symbol - origin`、またはオーバーレイ／バンクのファイルサイズ）を記録します。
3. 最初のターゲットのマップ（`code_compiler` と `code_user`、設定時は
   オーバーレイ `.map` も含む）から編集可能な関数をサイズ順に並べます。
4. 最大 `--iterations` 個の関数について繰り返します（既定 `5`、生成リクエスト
   ごとに費用上限 `--max-usd` 既定 `2` を確認）：
   - 設定済み提案モデル（`proposer_model`、Anthropic または OpenAI 互換）に
     関数ソース、逆アセンブル結果（`binary` 指定時の `z88dk-dis`）、プロジェクト
     規約、`shrink-z80` / `optimize-z80` ガイドラインを渡し、厳密な置換パッチか
     見送りを返させます。
   - パッチを適用し、**すべて**のターゲットを再ビルドします。
   - 順番にゲートを検証します：全ターゲットのビルド成功、合計サイズ減少かつ
     どのターゲットも肥大化しないこと、設定済み `tests` の通過、有効時は
     `z88dk-ticks` での `[[verify.ticks]]` 決定論的ベクタ一致、独立レビュー
     （`reviewer_model`）の `EQUIVALENT` 判定。
   - 合格：各ターゲットのバイト差分と `HW PENDING` を記した関数単位コミットを
     作成。不合格：worktree を戻し、最大 `max_rounds` 回まで失敗理由を返します。
5. 終了時に worktree を削除します。ブランチには採用コミットのみ残ります（0 件なら
   ブランチも削除）。自動プッシュやマージは行いません。

モデルレビューはヒューリスティックなフィルタであり、形式的証明ではありません。
1 関数 1 コミットのため、実機で問題が出ても二分探索や差し戻しが容易です。

編集は書き込み前に実際の書き込み先を解決します。worktree の外を指すリンク、
編集不可ファイルへの別名、複数のハードリンクを持つファイルは拒否され、一括編集
は適用されません。

予算は設定済み価格を使います。提案、レビュー、修正、催促の各リクエスト前に、
入力見積もりに 10% と 1024 トークンの余裕を加えた量を適用可能な最高入力単価で、
さらに最大出力コストを予約します。Anthropic ではプロバイダのトークン数計測を、
OpenAI 互換ではシリアライズしたリクエストの UTF-8 サイズを上限として使います。
残り予算で予約を賄えない場合、実行は停止し保留中の候補を破棄します。生成
リクエストは自動再試行されず、API 応答が不確実な場合は実行を停止します。
トークン数と価格は見積もりであり、プロバイダが強制する課金上限ではありません。
価格を最新に保ち、厳密な上限が必要ならプロバイダの支出管理を使ってください。
[token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting) を参照。

## セットアップ

### Anthropic（既定 `agent.provider = "anthropic"`）

- `python3 tools/shrink-agent/install.py` を実行します（仮想環境に Python
  3.11+ が必要、必要なら `--python パス` 指定）。`~/.z80-skills/venv` を作り、
  `ANTHROPIC_API_KEY`（および任意の `ANTHROPIC_WORKSPACE_ID`）を尋ね、
  リポジトリ外の `~/.z80-skills/.env` に保存してキーを疎通確認します。

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # 任意
  ```

### OpenAI 互換プロバイダ（`"openai"` / `"openai-compatible"`）

プロジェクトの TOML に `[agent]` を設定すると、Python 標準ライブラリのみで
OpenAI、Gemini OpenAI 互換、DeepSeek、Grok、ローカル Ollama / LM Studio を
利用できます（`agent.base_url`、`agent.api_key_env`）：

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

指定した変数名（例：`OPENAI_API_KEY=...`）を `~/.z80-skills/.env` に記載します。
`localhost` 宛てのエンドポイントは API キーなしで動作します。

- `z88dk`（`zcc`、`z88dk-z80asm`、`z88dk-dis`）とプロジェクトのビルドツールを
  `PATH` に通してください（`[[verify.ticks]]` 使用時は `sjasmplus` と
  `z88dk-ticks` も必要です）。

## 使い方

対応ホストのいずれかから z88dk プロジェクト内で `shrink-z80 agent` を呼び出します
（先に `winner_census.py` を実行し、構造的候補を報告して確認を求めます）。手動
実行例：

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# 初期サイズと候補一覧のみ確認（API 呼び出しなし、ブランチ作成なし）。
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# 既定値で実行：5 関数、$2 未満で停止。
& $py shrink_agent.py --config examples/bitstream.toml

# より長い実行。
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# 対象関数を限定。
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

実行ログは `~/.z80-skills/shrink-runs/<project>-<timestamp>/` に出力されます：

- `shrink.log`：1 関数 1 行（結果、バイト数、費用、累計）。
- `events.jsonl`：提案・レビュー・各ゲートの全詳細。

判定結果：`ACCEPT`、`DECLINE`、`BADEDIT`、`NOBUILD`、`NOGAIN`、`TESTFAIL`、
`TICKS-DIFF`、`REVIEW-DIFFERENT`、`REVIEW-UNSURE`、`SKIP`、`ERROR`。

終了後にコミットを確認し、マージ前に必ず実機でテストしてください：

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### コーディングエージェントからの監視

エージェントにバックグラウンドで起動させ、全ログではなく `shrink.log` を定期
確認させるのが推奨です。予算到達、`max_consecutive_failures`、候補切れで自動
停止しますが、環境要因の `NOBUILD` が連続する場合は途中で止めてください。

## 設定項目

[`examples/template.toml`](examples/template.toml) と
[`examples/bitstream.toml`](examples/bitstream.toml) を参照してください。主な設定：

| 項目 | 説明 |
|---|---|
| `project.root` | 読み取り専用の元チェックアウト（既定は設定ファイルのあるディレクトリ）。 |
| `project.editable` | 提案モデルが編集できるファイル glob。タイミング厳守のドライバは除外してください。 |
| `project.python` | ビルドに venv 外のパッケージが必要な場合の `{python}` 置換インタプリタ。 |
| `project.rules`、`project.toolchain` | 提案・レビュー両モデルへ渡す制約とツールチェーン情報。 |
| `project.path_map` | 生成コピーのマップパス接頭辞を元ソースへ戻す置換（例：`{ "build/generated/" = "" }`）。 |
| `project.tests` | サイズ削減後・レビュー前に実行する追加テストコマンド（`{python}` 展開可）。 |
| `[[targets]]` | 計測単位（`build`、`map`、`size_symbol`、`origin`、任意で `binary`）。空 `build` は前ターゲット成果物を再利用。`files = "build/*.OVL"` は個別監視、`maps` 指定で中身の関数も対象化。 |
| `agent.provider` | `"anthropic"`（既定）、`"openai"`、`"openai-compatible"`。 |
| `agent.base_url` | OpenAI 互換エンドポイントのベース URL（例：`http://localhost:11434/v1`）。 |
| `agent.api_key_env` | `--env` から読み込む環境変数名（既定 `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`；localhost では任意）。 |
| `agent.*_model` | 提案・レビューのモデル ID。単価は `[prices]` で上書き可能。 |
| `[[verify.ticks]]` | `sjasmplus` + `z88dk-ticks` による純粋 ASM リーフ関数の決定論的照合（`routine`、`vectors`、`check_regs`、`flag_mask`、`max_cycles`、`harness_org`）。 |
| `agent.max_rounds` | 1 関数あたりの「提案＋修復」最大ラウンド数。 |
| `agent.max_attempts_per_routine` | 1 回の実行で同じ関数を再試行できる上限。 |

## 制限事項

- 関数境界はリンカーマップに依存します（次のシンボルまでのインラインデータや
  ローカルラベルを含む）。sccz80 以外ではまず `--dry-run` を確認してください。
- 400 行を超える関数は対象外です。
- `[[verify.ticks]]` は自己完結した純粋 ASM リーフ関数向けです。LLM レビューは
  実機ハードウェア等価性の証明にはなりません。
- 各ターゲットは直列ビルドされるため、総時間はプロジェクトのビルド時間に依存します。

## テスト

```powershell
& $py -m pytest -q tools/shrink-agent
```

テストスイートはダミープロジェクト、モックエージェント、ツール未導入時に自動で
スキップされるアセンブラ／エミュレータ実測確認で構成されています。
