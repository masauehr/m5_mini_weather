# analysis

取得したCSV（[データ仕様](../docs/data_format.md)）の解析スクリプト。実機が無くてもダミーデータで試せる。

> 状態: ダミーデータと実測データ（2026-11-29〜）で動作確認済み（`quality.py` は実測で欠測0を確認）。他のスクリプトの実測での確認は順次。

## 準備

```bash
python3 -m venv ../.venv && ../.venv/bin/pip install -r requirements.txt
```

## 使い方（リポジトリ直下から）

```bash
.venv/bin/python analysis/make_dummy.py              # ダミー7日分 → data/dummy/（git除外）
.venv/bin/python analysis/quality.py data/dummy      # 品質チェック
.venv/bin/python analysis/report.py data/dummy       # 日別統計・グラフ → data/report/
.venv/bin/python analysis/segments.py data/dummy     # マークごとの区間集計 → data/segments/

# 気象庁AMeDASとの比較
.venv/bin/python analysis/compare_jma.py --find 地点名                      # 地点IDを検索
.venv/bin/python analysis/compare_jma.py data/実測 --station 地点ID --altitude 設置標高m   # 比較 → data/compare/
```

実測CSV（スマホ/SDから取得した `YYYYMMDD.csv`）は `data/` 以下に置き、同じコマンドで指定する。

| スクリプト | 内容 |
|---|---|
| `make_dummy.py` | 合成データ生成。欠測・読み取り失敗・外れ値・気圧の急降下を意図的に混ぜる（乱数・実測ではない） |
| `loader.py` | CSV結合の共通処理 |
| `quality.py` | 欠測区間（`interval_s` 列があれば直前の行の記録間隔で判定。間隔が混在しても正しく数える）・取得率・読み取り失敗・範囲外・スパイク候補・重複の検出 |
| `interval_study.py` | 記録間隔を粗くしたときの影響（ノイズ・10分平均の誤差・日最高の見落とし）を10秒間隔のデータから見積もる。結果は docs/data_format.md「記録周期の選び方」 |
| `heartbeat.py` | Pi の生存確認（healthchecks.io へ合図）と、公開が2回連続で失敗したときの Slack 通知（`auto_publish.py` が実行の終わりに呼ぶ。`.env` の `HEALTHCHECK_URL` / `SLACK_WEBHOOK_URL` が無ければ該当機能は何もしない。`--test` で合図の確認） |
| `battery_alert.py` | 電池が90%未満で減り続けているとき Slack へ通知（`auto_publish.py` が呼ぶ。`.env` の `SLACK_WEBHOOK_URL` が無ければ何もしない。`--test` で接続確認） |
| `segments.py` | マーク（mark列）で記録を区間に分け、区間ごとの統計表と図を出す。移動式（将来・参考）で場所ごとに比べる用 |
| `compare_jma.py` | 最寄りのAMeDAS（10分値）と突き合わせる。気温・湿度・気圧のバイアス/差の標準偏差/RMSE/相関と、時刻別の気温差（日射・自己加熱の確認）をグラフ化 |
| `publish_web.py` | **公開用**グラフデータの生成。固定観測（自宅）の実測値（記録間隔どおり）＋AMeDAS 那覇(91197)・糸数(91241)の10分値を `web/data/` の日別JSONにする。載せる日を `--days`/`--from --to` で必ず明示（持ち歩きの日は原則載せない（載せる場合は注記の帯を付ける））。`web/graph.html` が読む |
| `fetch_normals.py` | 気象庁の平年値（1991〜2020年）を取得して `web/data/normals.json` に保存。気温は那覇・糸数の日ごとの値（平均・最高・最低）、湿度・気圧は那覇の月ごとの値。公開グラフの「平年値との差」の基準。年に1回程度でよい |
| `auto_publish.py` | **自動更新**（launchd `com.masahiro.m5_mini_weather_publish`・1時間ごと・毎時7分）。BLEで当日分を取り込み→`publish_web.py`→`web/data/`だけcommit・push。`data/fixed/PAUSE` があれば何もしない。ログは `data/auto_publish.log` |
| `report.py` | 日別統計（CSV）、時系列・日変化グラフ、気圧3時間変化と急降下の検出 |

## 注意

- 範囲外の値は解析前に欠損扱いにする（`quality.clean`）。
- 気圧の急降下の閾値（3時間で -3hPa）は暫定値。**医療・防災の判断には使わない**。
- 出力は `data/` 以下でgit除外（実測データを公開しない方針）。

## 気象庁との比較の注意

- **AMeDASの過去データは約1週間強しか取れません**（2026-11-21時点で11/15は取得可・11/10は不可）。実測を比較するなら、**期間内に `compare_jma.py` を実行**して `data/jma_cache/` に保存しておく（以後はキャッシュを使う）。
- 地点ID・設置標高は**引数で渡し、リポジトリに書かない**（設置場所が推定できるため）。
- 気圧は観測地点の値で、標高差の影響が大きい。`--altitude` で海面気圧に換算して比較する。標高が不明なら、平均を除いた変動どうしの比較（出力の最終行）を見る。
- 品質フラグが正常（0）の値だけを使う。10分値の時刻に合わせ、自分の値は直前10分の平均にしている。
- 検証: AMeDAS自身から作ったCSVを比較させ、バイアス0・相関1になることを確認済み（時刻合わせ・結合の確認）。ダミーデータとの比較は処理確認のみで意味のある数値ではない。
- 出典: 気象庁ホームページ（アメダス）。グラフに出典を表示している。

## 今後（実測データが取れてから）

- 比較結果に基づく補正（バイアス・日射の影響）
- 自己加熱の評価（本体を離したときとの温度差）
