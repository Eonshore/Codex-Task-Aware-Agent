# Codex Task-Aware Agent

Task-Aware は、Codex の親が作業を担当に渡し、返った結果を元の依頼に照らして採用するためのプラグインです。版は 0.2.0。親・子のルーティングは指示で動き、CLI では役割別のモデル設定も配置できます。

## プラグインを使う

対応ホストにプラグインZIPを読み込ませ、「Task-Awareでこの変更を進めて」と依頼します。スキル `task-aware:route` が役割・再試行・監査の規則を開きます。プラグインはスキル、資料、オフラインのA/B集計スクリプトを含みます。専用サービスの接続は不要です。

ローカルの対応Codex CLIでは、リポジトリのルートから次の手順で登録できます。

```shell
codex plugin marketplace add .
codex plugin add task-aware@task-aware-local
```

新しいタスクでスキルを選択します。自動的に参照したい作業場では、親の作業規則に「独立した成果を委譲する際は task-aware:route を使う」と追記できます。親に適用されるフィロソフィーやプロジェクトの規則を優先します。別の作業場でプラグイン単体を使うこともできます。モデルの選択、子の起動、実効権限はホストごとに確認します。

## 役割と受け入れ

親の推奨は GPT-6.2 Sol medium、Standard。単発の仕事は親が直接完了します。独立した成果を委譲する場合は対象の規則・操作範囲・合格条件を先に渡し、書き手は同じ対象に一人、同時に開く子は監査を含め最大3人とします。

| 仕事 | CLI の役割 | モデルと推論レベル |
|---|---|---|
| 決まった入力を読み取って照合 | `luna_task` | GPT-6 Luna low |
| 局所修正・検証可能な画面操作 | `terra_worker` | GPT-6.1 Terra medium |
| 実装・統合 | `sol_worker` | GPT-6.2 Sol medium |
| 複数の失敗原因の切り分け・連動する修正の再検証 | `sol_worker_high`、`sol_worker_xhigh` | GPT-6.2 Sol high、xhigh |
| 設計判断・重大で難しい判断 | `astra_specialist`、`astra_specialist_max` | GPT-6.2 Astra medium、max |
| 独立した第三者監査 | `evidence_auditor` | GPT-6.2 Sol medium |

検証が通った時点でその仕事は完了します。再現できた失敗は同じ担当に返し、仮説が循環した場合は区別できる観測を加えます。設計判断や独立監査には新しい子を使います。監査担当は元の依頼から先に合格条件を決め、次に実際の割当、テスト、親の採否を照合します。[実行時の規則](task-aware/skills/route/references/routing.md)・[A/B比較の形式](task-aware/skills/route/references/comparison.md)・[設計判断の経緯](ROUTING-DESIGN.ja.md)

## CLI に役割を配置する

プラグインを読むだけのホストではこの操作は不要です。名前で起動するCLIの役割と常用する親の指示を導入する場合は、リポジトリのルートから次を実行します。

```bash
./scripts/install-task-aware-agent.sh
./scripts/test-task-aware-agent.sh
```

```powershell
pwsh -File ./scripts/Install-TaskAwareAgent.ps1
pwsh -File ./scripts/Test-TaskAwareAgent.ps1
```

インストーラーは `CODEX_HOME`（既定は `~/.codex`）の `agents/`、`config.toml` のエージェント設定、`AGENTS.md` のマーカー内を更新します。標準導入では既存の親モデル・推論・権限を維持します。`--set-sol-default`／`-SetSolDefault` を選んだ場合に GPT-6.2 Sol medium を設定します。速度はホストで選択します。

既存の `--enable-full-access`／`-EnableFullAccess` は、そのホーム全体で承認を無効にし、親と子に広い権限を与える明示オプションです。`default_permissions` と競合する場合は停止します。現行CLIでは子が親のsandbox・MCP設定を継承します。読取担当の役割指示と対応機能の無効化は操作を絞るための設定です。厳密な隔離が必要な作業は、実効権限を確認できる実行経路で行います。[Codexサブエージェントの仕様](https://learn.chatgpt.com/docs/agent-configuration/subagents)

### 旧構成からの移行と復元

`luna_task` と `terra_worker` の名前を維持し、モデルを更新します。旧 `luna_task_max`、`terra_worker_max`、`sol_specialist`、`sol_specialist_max` と以前の Luna/Terra High の定義はバックアップ後に整理します。Eonshore の十役構成から移行する場合は、`luna_task_medium`、`astra_architect`、`astra_architect_max`、`sol_admin_max` もバックアップ後に取り除きます。既存の `rules/task-aware-full-admin.rules` は変更しません。旧名を使う外部の指示は、照合・実装・設計などの目的に合わせて上表の役割に更新してください。

既存ファイルのバックアップ先は導入時に表示する `task-aware-backups/<timestamp>/` です。復元するときは戻したい時点を選び、設定の後続変更を確認してマーカー内と関連キーを戻します。新規配置されてバックアップにない役割ファイルは個別に取り除きます。新しいタスクから設定が有効になります。

## 検証と配布

CLI 0.172.0-alpha.2 のループバック試験では、8役すべてについて子へのリクエストのモデル・思考レベル、作業場の AGENTS.md、子から親への返却を確認しました。監査役には先に合格条件を返させ、同じ子へ証拠を追加して結果を受け取る経路も確認しました。モデル応答を固定した試験であり、実モデルの判断精度とプラン消費は別の評価対象です。

使い捨てホームを `--codex-home <path>`／`-CodexHome <path>` で選べます。検証スクリプトの `--config-only-runtime`／`-ConfigOnlyRuntime` は認証のない環境で strict config load を確認します。`--skip-runtime`／`-SkipRuntime` はファイル検証のみです。親に提示された起動引数・ロール名は、対象の作業場で同梱の `inspect-host.py` を実行して確認できます。ロールの配置確認と、子が実際に権限通りに動いたかの確認は別に行います。

```bash
python3 scripts/package-plugin.py dist/task-aware-plugin.zip
```

ZIPは対応ホスト用のプラグイン単体です。CLIの導入・検証スクリプトは同版のソース配布に含まれます。リリースの成果物にはソースのZIP・tar.gz、プラグインZIP、SHA256SUMSがあります。[公開チェックリスト](RELEASE_CHECKLIST.md)・[変更履歴](CHANGELOG.md)・[Apache License 2.0](LICENSE)
