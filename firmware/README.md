# firmware

CoreS3 + ENV III のファームウェア（PlatformIO / Arduino framework / M5Unified）。

> 状態: 2026-11-29 に実機で確認済み（ENV III読取・SD保存・NTP時刻合わせ・MARK・BLE現在値/ログ取得）。電池残量0%表示は本体の電源スイッチ（電池）が未投入だったのが原因（投入後は充電され%が上がる）。

## 機能（Phase 1）

- 1分ごとに温度・湿度・気圧を読み取り、画面とシリアルに表示
- SDカードに `/YYYYMMDD.csv` として追記（[データ仕様](../docs/data_format.md)）。読み取り失敗時は値を空欄で行を残す
- 時刻: 起動時にRTCから復元し、`secrets.h` があれば**毎回**Wi-Fi+NTPで同期してRTCへ保存し、Wi-Fiを切る（RTCが有効でもずれることがあるため。Wi-Fiが無い場所では最大15秒待ってRTCのまま動く）

- 記録間隔: 画面下部の右ボタン（EVERY ◯s）で 10 → 30 → 60秒を切替（既定60秒・設定は保持・CSVに `interval_s` 列を記録）
- マーク: 画面下部の左ボタン（MARK）で印を付けて即測定（CSVの `mark` 列に連番）
- BLE（NimBLE）: 現在値の通知と、日単位のログ取得（`DATE,YYYYMMDD`）。仕様は [data_format.md](../docs/data_format.md)

## 準備（macOS）

```bash
cd firmware
python3 -m venv ../.venv && ../.venv/bin/pip install platformio   # 初回のみ
cp include/secrets.example.h include/secrets.h                     # 任意（NTP用Wi-Fi。コミット禁止）
../.venv/bin/pio run                    # ビルド（初回はツールチェーン取得で10分超・約5GB）
../.venv/bin/pio run -t upload          # 書き込み（実機接続後）
../.venv/bin/pio device monitor         # シリアル確認
```

書き込みで認識されない場合は、リセットボタン長押しでブートモードにする。

**SDカードは FAT32 のみ**（128GB等のSDXCは出荷時 NTFS/exFAT で `SD:NG` になる。Macで `diskutil eraseDisk FAT32 <名前> MBR <diskN>` で初期化。中身は消える）。カードの抜き差しは本体の電源を切ってから、Macからは取り出し（⏏）してから。

## 実機が来たら最初に確認すること

1. I2Cスキャンで 0x44（SHT30）・0x70（QMP6988）が見えるか
2. `M5.Ex_I2C.getSDA()/getSCL()` でENV IIIが読めるか（読めなければ SDA=2, SCL=1 を直指定）
3. SDカード（FAT32）への書き込み・ピン（SCK36/MISO35/MOSI37/CS4）
4. 温度の自己加熱（本体を離したときとの差）
5. 下部ボタン: 左=MARK／右=EVERY（記録間隔）のタップが反応するか。反応領域（y>=196、x<156 が左）が実機のタッチ座標と合っているか。記録間隔が電源を入れ直しても保持されるか。MARK で CSV の `mark` 列に連番が入るか
6. BLE: nRF Connect で `M5MiniWeather` が見え、Current が1分ごとに通知されるか。次に `web/index.html`（Bluefy）でログ取得
