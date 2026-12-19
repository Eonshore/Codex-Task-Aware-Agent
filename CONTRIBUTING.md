# コントリビューション

issue や pull request を歓迎します。変更は、既存の task routing contract と Windows/Linux の両方を保つ最小単位にしてください。

## 開発時の確認

Windows では、使い捨ての `CODEX_HOME` を指定して次を実行します。

```powershell
pwsh -File .\scripts\Install-TaskAwareAgent.ps1 -CodexHome <temporary-path>
pwsh -File .\scripts\Test-TaskAwareAgent.ps1 -CodexHome <temporary-path> -ConfigOnlyRuntime
```

Linux では次を実行します。

```bash
./scripts/install-task-aware-agent.sh --codex-home <temporary-path>
./scripts/test-task-aware-agent.sh --codex-home <temporary-path> --config-only-runtime
```

Python 3.11 以上で次の検証を実行できます。

```bash
python3 scripts/test-routing.py
python3 scripts/test-migration.py bash
python3 scripts/test-migration.py powershell
python3 scripts/test-dispatch.py
```

最後の試験はLinuxの隔離ホームでCodex CLIを起動し、ループバックの固定応答を使って、8役の実効リクエスト、独立した子への作業規則と依頼の伝達、子から親への返却、監査担当の再開を検証します。実モデルの判断やプラン消費を評価する場合は別途、同条件の実タスクを比較してください。

pull request の前に、PowerShell/Bash の構文確認と `git diff --check` も通してください。
実際の model、reasoning effort、sandbox の割り当てを変更する場合は、新しい Codex task から custom agent を起動した live probe も記録してください。

## 変更時の注意

- `.codex/`、認証情報、実ユーザーの `config.toml`、backup を commit しないでください。
- installer は既存設定を保ち、変更前に backup を作る contract を維持してください。
- Windows と Linux の挙動を揃え、片方だけの変更を避けてください。
- security issue は公開 issue ではなく、GitHub Security advisory から報告してください。

明示的に別条件を示さない contribution は、プロジェクトと同じ Apache License 2.0 で提供されます。
