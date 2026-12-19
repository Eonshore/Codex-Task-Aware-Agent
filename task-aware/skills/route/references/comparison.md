# 対になった試行の集計

一つの比較で変える要因を一つに決める。実際のモデル・effort・速度、元の版と失敗地点、観測の出典は親の試行記録に残す。その記録から比較用に次のJSONLを作る。下の2行は形式を説明するための架空の値。

```jsonl
{"case":"parser-01/run-1","arm":"A","stratum":"原因特定済み","passed":true,"regressed":false,"seconds":28,"usage":1.2,"unit":"credits"}
{"case":"parser-01/run-1","arm":"B","stratum":"原因特定済み","passed":false,"regressed":true,"seconds":34,"usage":1.4,"unit":"credits"}
```

同じ開始状態からの一対に同じ case を付け、反復には新しい case を付ける。passed は元の受け入れ条件をすべて満たしたか、regressed は以前通った条件を一つでも壊したか。usage は失敗を含む試行全体の重複を除いた消費、seconds は経過秒。欠測した数値は null とする。利用枠、課金トークン、API換算額には別の unit を使う。

スキルのディレクトリから `python3 scripts/compare.py trials.jsonl` を実行する。原因の種類・単位ごとに、各群の合格・回帰件数、合格一件あたり消費、平均所要時間、片方だけが成功した件数を出す。未完の対はエラーとし、欠測と合格ゼロによる未算出は null で示す。
