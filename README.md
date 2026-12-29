# m5_mini_weather

> 詳しくは [docs/manual.md](docs/manual.md) を参照。Raspberry Pi での常時取り込みの操作（SSH・無線LAN・Bluetooth・確認）は [docs/raspberry_pi.md](docs/raspberry_pi.md)。

M5Stack **CoreS3** と **ENV III** センサーで作る、ミニ気象観測所。
気温・湿度・気圧を測り、**スマホへ転送**して**データ解析**に使う。**当面（長い期間）は、自宅の室内に固定して観測する**（2026-11-29〜）。持ち歩き（移動式）と、防水仕様の屋外設置は、必要になったときの将来の使い方として文書に残してある。

> 状態: 2026-11-29 に実機で Phase 1〜2（取得・SD保存・BLE転送）を確認し、公開グラフを1時間ごとに自動更新中。解析スクリプトは実測データでも動作確認済み（品質チェック: 欠測0）。運用は屋内の固定観測（Raspberry Pi が毎時取り込み）。自己加熱の評価は継続中。
> 計画の詳細は [plan.md](plan.md)、機材は [docs/hardware.md](docs/hardware.md) を参照。

![M5Stack CoreS3・ENV III と Raspberry Pi Model B（実機）](docs/images/m5_device.jpg)

## 目的

1. まず **データ取得** を確実に実現する（CoreS3 + ENV III → SD保存 + スマホ転送）
2. 取得データを **解析** する（気圧変化・日変化・気象庁/AMeDAS との比較）
3. 当面は**室内で長期に固定観測**し、データを貯める。必要になれば、持ち歩き（移動式）や**防水・日射遮蔽** を施した屋外設置機へ拡張する（将来）

## 構成

![M5Stack CoreS3 の測定値が Raspberry Pi を通って GitHub Pages に公開され、停止は Slack に通知される流れ](docs/images/system_flow.png)

図は `analysis/make_system_figure.py` で作る。下は基本の流れ。

```text
CoreS3 + ENV III ──(BLE)──▶ スマホ ──▶ CSV ──▶ 解析（Python）
        │
        └─ SDカード（1分ごとにCSV保存・転送が切れても欠測しない）
```

### 観測装置（ENV III）

センサーは M5Stack の **ENV III ユニット**（温湿度気圧センサユニット Ver.3、型番 U001-C）。CoreS3 の Port A に Grove ケーブルでつなぎ、I2C で読む。

| 要素 | センサーIC・仕組み | 精度（標準 / 最大） | 分解能 |
|---|---|---|---|
| 気温 | SHT30（Sensirion）。チップ内蔵の半導体温度センサー | ±0.2℃ / ±0.4℃（0〜65℃） | 0.01℃ |
| 湿度 | SHT30。ポリマー膜の静電容量式 | ±2%RH（25℃）/ 約±4.5%RH（10〜90%RH） | 0.01%RH |
| 気圧 | QMP6988（QST）。MEMS 素子＋24ビットA/D、個体ごとの補正係数で補償 | 絶対 ±1 hPa（相対 ±3.9 Pa は最高精度モード時） | 0.06 Pa |

センサーの精度より、本体の熱・日射・設置場所の影響のほうが大きい（屋内で約 +1〜2℃）。諸元・測定モード・気象観測での注意点の詳細は [docs/sensor_specs.md](docs/sensor_specs.md)、精度と実測の比較は [docs/sensor_accuracy.md](docs/sensor_accuracy.md)。

### 常時取り込み・公開グラフの自動更新（Raspberry Pi Model B）

2026-12-02 から、公開グラフの自動更新は **Raspberry Pi Model B**（ARMv6・Raspberry Pi OS Lite 32bit）が担当する。Mac が手元になくても、1時間ごとに取り込み〜公開まで回る。

```text
CoreS3 ──(BLE)──▶ Raspberry Pi Model B ──(cron 毎時7分)──▶ analysis/auto_publish.py
 (SDにも保存)      USB: Bluetoothドングル(CSR8510系)              │
                        Wi-Fiアダプタ(2.4GHz)                    ├─ publish_web.py で web/data/ を生成
                                                                 └─ git commit・push（専用デプロイキー）
                                                                          │
                                                                          ▼
                                                      GitHub Pages（web/graph.html）
```

| 役割 | 機材・仕組み |
|---|---|
| 取り込み | Pi に挿した USB Bluetooth ドングルから BLE で CoreS3 に接続（bleak） |
| 実行 | Pi の cron（毎時7分）。Mac の launchd は停止（戻す手順は [docs/manual.md](docs/manual.md)） |
| 通信 | 無線LAN（2.4GHz）。BLE と帯域が重なるため、取り込み成功率を観察中 |
| 公開 | Pi 専用の GitHub デプロイキーで `web/data/` を push |
| 注意 | BLE は同時に1接続のみ（Bluefy・Mac と同時に使えない）。Mac で作業する前に `git pull` |

操作（SSH・無線LAN・Bluetooth・確認・復旧）は [docs/raspberry_pi.md](docs/raspberry_pi.md)、構築の記録は [plan.md](plan.md) を参照。

| ディレクトリ / ファイル | 内容 |
|---|---|
| [plan.md](plan.md) | フェーズ別ロードマップ・完了条件 |
| [docs/hardware.md](docs/hardware.md) | 機材・配線・I2Cアドレス・ライブラリ |
| [docs/data_format.md](docs/data_format.md) | 測定値・CSV・BLEの仕様 |
| [docs/sensor_specs.md](docs/sensor_specs.md) | 観測装置 ENV III の諸元（型番・寸法・電源・I2C、SHT30・QMP6988 の測定の仕組み・精度・分解能・応答時間・測定モード、気象観測で使うときの注意、資料による値の違い） |
| [docs/sensor_accuracy.md](docs/sensor_accuracy.md) | ENV III（SHT30・QMP6988）の精度。メーカー資料・ネット情報の調査結果、自己加熱、実測との対応 |
| [docs/monitoring.md](docs/monitoring.md) | 見守りと通知の全体像（電池低下・公開の連続失敗・Pi 停止の3種）。healthchecks.io の説明、選んだ理由、通知が来たときの対処 |
| [docs/portable.md](docs/portable.md) | 移動式（持ち歩き）運用の注意と課題（**将来・参考**。2026-11-30 に試した記録） |
| [docs/waterproof.md](docs/waterproof.md) | 防水・日射対策の設計メモ（将来の固定設置用） |
| [docs/references.md](docs/references.md) | 参考記事・公式資料 |
| `firmware/` | CoreS3 のファームウェア（PlatformIO。取得・SD保存・BLE） |
| `web/` | iPhone（Bluefy）用のBLE受信ページ。公開URL: <https://masauehr.github.io/m5_mini_weather/web/> |
| `web/graph.html` | 観測値のグラフ（気温・湿度・気圧）を気象庁アメダス（那覇・糸数）と比較するページ。公開URL: <https://masauehr.github.io/m5_mini_weather/web/graph.html>。データは `analysis/publish_web.py` で `web/data/` に生成（**固定観測が基本。移動観測の時間帯は注記の帯（`web/data/notes.json`）で明示して載せる**） |
| `analysis/` | 解析スクリプト（品質チェック・日別統計・グラフ・気象庁比較。実測・ダミーの両方で動作確認済み） |
| `data/` | 実測データ置き場（**git除外**） |

## 参考

- note「『いま、ここ』の天気を測る——第2層ポータブル気象観測所をつくっています」（M5Stack Core2 + BLE + SD の構成例）
- IIJ Engineers Blog「水田センサーを簡易百葉箱で気温センサーにしてみた」（日射対策・屋外設置の知見）

詳細は [docs/references.md](docs/references.md)。

## 方針

- 実測データ・位置情報は公開しない（`data/` は `.gitignore`）。自宅位置が特定できる記録をコミットしない。
- 外部サービスのキー・Wi-Fiパスワードは `.env` / `secrets.h`（コミット禁止）に分離。
- 気圧変化などの判定基準は暫定値として扱い、**医療・防災の判断には使わない**。

## 履歴

詳しい履歴は [docs/manual.md](docs/manual.md) の「更新履歴」を参照。

- 2026-11-29: CoreS3 到着。実機で取得・SD保存・BLE転送を確認。固定観測を開始し、公開グラフを自動更新（Mac の launchd）
- 2026-11-30: 移動式（持ち歩き）の観測を試した
- 2026-12-13: 運用方針を整理。当面は自宅の室内に固定して長期観測。移動式・屋外化は将来の参考扱いに
- 2026-12-02: 自動更新を Raspberry Pi Model B（cron・無線LAN）へ移行。Mac の launchd は停止

## ライセンス

未設定（決定したら LICENSE を追加する）。
