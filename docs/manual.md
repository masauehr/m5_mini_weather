# m5_mini_weather（M5Stack ミニ気象観測所）

M5Stack CoreS3 + ENV III で気温・湿度・気圧を測り、スマホへ転送して解析するプロジェクト。将来は防水仕様に拡張する。
リポジトリ: https://github.com/masauehr/m5_mini_weather（公開） / ローカル: `~/projects/m5_mini_weather`

## 現在の状態

- 2026-11-21 開始。Phase 0完了。**2026-11-29 に CoreS3 が届き、実機でPhase 1〜2の主要機能を確認**（ENV III読取・SD保存・NTP時刻合わせ・MARK・BLE現在値/ログ取得をMacとiPhone(Bluefy)から）。24時間連続稼働試験を開始。電池残量が0%表示だったのは電源スイッチ（電池）が未投入だったため（投入後に充電開始）。充電中は自己加熱で温度が上振れしうる。
- **SDカードはFAT32のみ**。128GBのSDXCは出荷時NTFS/exFATで `SD:NG` になるため、Macで `diskutil eraseDisk FAT32 <名前> MBR <diskN>` で初期化する（中身は消える）。抜き差しは本体の電源を切ってから、Macでは取り出し（⏏）してから。
- スマホ: iPhone 15 Pro。BLE（NimBLE）で現在値通知＋日単位ログ取得。受信は Bluefy で `web/index.html` を開く（Web BluetoothはHTTPS必須。GitHub Pages配信: https://masauehr.github.io/m5_mini_weather/web/）。Wi-Fiは起動時のNTPのみ。
- **公開グラフ**: `web/graph.html`（GitHub Pages: <https://masauehr.github.io/m5_mini_weather/web/graph.html>）。自宅の気温・湿度・気圧を気象庁アメダス 那覇・糸数と比較。データは `python analysis/publish_web.py <CSVディレクトリ> --days YYYYMMDD ...` で `web/data/` に生成してコミットする。**公開リポジトリなので、固定観測（自宅）の日だけを明示して載せる。持ち歩き試験の日は載せない**。公開範囲は沖縄本島南部の地域まで（住所・座標・設置標高は載せない）。気象庁データは加工して表示し、出典を明記。
- **自動更新**: launchd `com.masahiro.m5_mini_weather_publish`（1時間ごと・毎時7分）が `analysis/auto_publish.py` を実行し、BLEで当日分を取り込み→`web/data/`だけcommit・push。取り込み中は測定が十数秒止まる（欠測1件。1日最大24件）。iPhoneのBluefyを開いたままだと繋がらない。**持ち歩き試験の前に `data/fixed/PAUSE` を作って停止**（削除で再開）。CoreS3が見つからない時は何も公開せず次回に回す。ログ `data/auto_publish.log`。停止は `launchctl bootout gui/$(id -u)/com.masahiro.m5_mini_weather_publish`。
- **公開グラフの基準（平年値との差）**: 既定は「平年値との差」。気温は那覇・糸数それぞれのその日の平年値（日平均）、自宅は那覇・糸数の平均を代用。湿度・気圧は日ごとの平年値がないので那覇の月平均（糸数は平年値も観測もなく線なし）。灰色の帯は平年の日最低〜日最高。平年値は `python analysis/fetch_normals.py` で `web/data/normals.json` に取得（出典: 気象庁 平年値 1991〜2020年）。平年値は日平均なので、昼はプラス・夜明けはマイナスと日変化の分だけ上下する。
- **公開グラフの注記**: `web/data/notes.json`（`{date,start,end,label}` の配列）に書くと、その時間帯に帯が表示される（例: 屋外 2026-11-29 17:15〜17:40）。自動更新は `web/data/` ごとcommitするので、編集後は次の更新で一緒にpushされる。
- **ENV IIIの精度**: SHT30は温度 標準±0.2℃・最大±0.4℃（0〜65℃）、湿度 標準±2%RH、QMP6988は気圧 絶対±1hPa。本ファームのライブラリ既定は気圧Standardモードで、相対精度の公称値（±3.9Pa）はUltra High時のみ。詳細・出典は `docs/sensor_accuracy.md`。自己加熱は本体を約10cm離して差が約+2.0℃→+1.0℃（2026-11-29）。
- 気象庁比較: AMeDASの過去データは約1週間強しか取得できないため、実測は期間内に `analysis/compare_jma.py` で取得・キャッシュする。地点IDと標高は引数で渡しリポジトリに書かない。
- **運用形態: 最初は移動式（持ち歩き）**。注意（体温・自己加熱・日向・雨天不可）と課題（記録間隔の切替・マーク機能）は `docs/portable.md`。固定設置は将来。
- 百葉箱（将来の固定設置用）: IIJ「MITSUHA DIY 簡易百葉箱」（記事＋製作ガイドPDF）に準拠。長鉢5・6号と鉢皿5・6号の二重筒＋ステンレスボルト、約1,700円（2021年）。ポール固定を基本（スタンド版は風で倒れるため風のない場所のみ）。ENV IIIは内筒内のポールに固定し、ケーブルは下皿との隙間から屋内へ。
- 屋外化: 公称動作温度が 0〜40℃（ENV IIIは0〜60℃の記載もあり）で、氷点下・炎天下は仕様外。センサーのみ百葉箱で屋外・本体は屋内（案A）から段階的に進める（Stage 0〜3）。
- 記録間隔: 画面下部のボタンをタップして10/30/60秒を切替（設定保持）。CSVの末尾に `interval_s` 列。解析は直前の行の間隔で欠測を判定。
- マーク: 画面下部の左ボタン（MARK）で「ここから測る」の印を付けて即測定。CSVの `mark` 列に連番、`analysis/segments.py` で区間ごとに集計。位置はCSVに含めず、時刻でスマホの位置ログと結びつける想定。
- 開発環境: PlatformIO（Arduino + M5Unified）。手順は `firmware/README.md`。初回ビルドはツールチェーン取得で約12分・約5GB。

## フェーズ

| Phase | 内容 | 状態 |
|---|---|---|
| 0 | 企画・設計・MD整備 | 完了 |
| 1 | データ取得（ENV III読取・画面表示・SD保存・時刻） | 実機で確認済み。24時間試験中 |
| 2 | スマホ転送（BLE優先・Wi-Fi代替） | 確認済み（Mac・iPhoneのBluefyで現在値とログ取得） |
| 3 | データ解析（日変化・気圧変化・気象庁比較・自己加熱評価） | 品質チェック・日別統計・グラフを実装（ダミーデータで確認・実測未検証）。気象庁（AMeDAS）比較スクリプトも実装・自己一致テスト済み。補正・自己加熱評価は実測後 |
| 4 | 防水・日射遮蔽・電源の屋外化（固定設置） | **将来**。設計メモのみ（`docs/waterproof.md`）。着手しない |

## 要点

- ENV III = SHT30（温湿度）+ QMP6988（気圧）。CoreS3 の Port A（I2C）に接続。
- 記録は1分周期・CSV（`YYYYMMDD.csv`、ISO 8601時刻）。実測データは `data/` に置きgit除外。
- リスク: 本体の自己加熱、屋外での日射による上振れ（参考記事で約15℃差）、防水と通気の両立。
- 参考記事: note「第2層ポータブル気象観測所」（Core2+BLE+SD）、IIJ「簡易百葉箱」（日射対策）。

詳細はリポジトリの `plan.md` と `docs/` を参照。

## 更新履歴

- 2026-11-21: プロジェクト作成・MD一式を整備・GitHub公開。
- 2026-11-21: Phase 1ファームウェア実装（実機なしでビルドまで）。
- 2026-11-21: Phase 2のBLE仕様・ファームウェア・web/index.htmlを実装（実機なしでビルドまで）。
- 2026-11-21: GitHub Pages（mainルート・.nojekyll）を有効化し、受信ページを公開。
- 2026-11-21: Phase 3の解析スクリプト（analysis/: make_dummy・loader・quality・report）をダミーデータで実装。
- 2026-11-21: 気象庁（AMeDAS）との比較スクリプト `analysis/compare_jma.py` を追加（自己一致テストで検証）。
- 2026-11-21: Phase 4（防水・屋外化）の設計書 `docs/waterproof.md` を作成（構成案比較・百葉箱・防水配線・電源・試験計画）。
- 2026-11-21: 百葉箱の設計をIIJの製作ガイド（PDF）に沿って具体化（部材・手順・ENV III向け変更点）。
- 2026-11-21: 最初の運用を移動式に変更。`docs/portable.md` を追加し、Phase 4（防水化）を将来扱いに。
- 2026-11-21: 記録間隔の切替（10/30/60秒）を実装。CSVに interval_s 列を追加し、解析（quality.py）も対応。
- 2026-11-21: マーク機能（MARKボタン・mark列・segments.py）を実装。
- 2026-11-29: CoreS3到着。書き込み・センサー・SD・BLEを実機確認。実機で時刻のバグ2件を修正（RTC有効時にUTCのまま+09:00と記録／NTP完了判定の誤り）し、起動のたびにNTP同期へ変更。SDのFAT32必須を記録。24時間試験を開始。
- 2026-11-29: iPhone（Bluefy）で `web/index.html` から現在値表示と日単位ログ取得（11行）を確認。電池0%表示の原因は電源スイッチ未投入。
- 2026-11-29: 公開グラフ `web/graph.html` と `analysis/publish_web.py` を追加（自宅1分値と那覇・糸数アメダスの重ね表示。ダミーで表示確認、実測の公開は24時間試験の後）。
- 2026-11-29: 試験中から公開グラフの運用を開始し、3時間ごとの自動更新（launchd・BLE取り込み→push）を設定し、同日中に1時間ごとへ変更。launchd経由でもBLE・pushが動くことを確認。
- 2026-11-29: ENV IIIの精度をメーカー資料（Sensirion v7・QST Rev C・M5Stack公式）で調査し `docs/sensor_accuracy.md` に記載。自己加熱の切り分け実験（約10cm離す・温度計と並置）を開始。
- 2026-11-29: 屋外への持ち出し（17:15〜17:40）を試験。公開グラフに注記の帯（notes.json）を追加。屋外のENV IIIは18.6℃で気象庁の那覇19.0〜19.1℃・糸数16.7〜16.8℃の間。屋外のデータもそのまま公開グラフに載せる（本人了承）。
- 2026-11-29: 公開グラフの「平均からの差」を廃止し「平年値との差」に変更（気象庁の平年値を取得・`fetch_normals.py`）。
