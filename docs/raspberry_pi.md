# Raspberry Pi 運用メモ（SSH・無線LAN・Bluetooth・動作確認）

CoreS3 のログを BLE で取り込み、公開グラフ用データを作って GitHub に push する自動更新を、Raspberry Pi Model B（ARMv6）で動かしている。その接続方法・確認・復旧の操作をまとめる。構築の経緯とつまずきは [plan.md](../plan.md) の「構築の記録」。

- 公開リポジトリのため、IP アドレス・SSID・ユーザー名・パスワードは書かない。`<ユーザー名>` `<IP>` `<SSID>` は自分の値に置き換える。
- 画面の見分け: **Mac のターミナル**は `MacBook-...:~ 名前$`、**Pi（SSH）**は `<ユーザー名>@m5pi:~ $`。コマンドをどちらで打つか必ず確認する。

## 1. 構成

| 項目 | 内容 |
|---|---|
| 本体 | Raspberry Pi Model B（初代・ARMv6・RAM 512MB）。電源スイッチなし（Micro USB をつなぐと起動） |
| OS | Raspberry Pi OS Lite 32bit（trixie）。ホスト名 `m5pi` |
| USB（2ポート） | ① BLE ドングル（CSR8510 系・Cambridge Silicon Radio）② 無線LAN アダプタ（Buffalo WLI-UC-GNM・Ralink RT8070・**2.4GHz のみ**） |
| Python | `~/venv`（`bleak`・`pandas`・`matplotlib`） |
| 取得先 | `~/m5_mini_weather`（このリポジトリ。`data/` は git 除外で Pi にも置く） |
| 自動実行 | cron 毎時7分 → `analysis/auto_publish.py` → `web/data/` を commit・push |
| GitHub 認証 | このリポジトリ限定のデプロイキー（書き込み可）。秘密鍵は Pi の `~/.ssh/m5_deploy` |

## 2. SSH で入る（Mac から）

```
ssh <ユーザー名>@m5pi.local
ssh <ユーザー名>@<IP>          # .local で見つからないとき
ssh -4 <ユーザー名>@m5pi.local  # IPv6 でつながらないとき
```

- 初回は「接続を続けますか」→ `yes`。パスワードは入力しても表示されない。
- 切断は `exit`。Pi の IP は、Pi 上で `ip -4 -br addr` またはルーターの画面で確認する。
- `REMOTE HOST IDENTIFICATION HAS CHANGED` と出たら、OS を入れ直したあとなので、Mac で `ssh-keygen -R m5pi.local`（と `-R <IP>`）を実行して古い鍵を消してから、つなぎ直す。
- 接続が起動直後に `Connection reset by peer` で切れるときは、起動処理中（初回は10〜15分）。待ってから再試行する。

## 3. 起動・再起動・停止

- 起動: Micro USB 電源をつなぐ。緑 LED が点滅し、1〜3分で SSH できる。
- 再起動: `sudo reboot`。停止: `sudo shutdown -h now`（**緑 LED の点滅が止まってから**電源を抜く。途中で抜くと SD が壊れる）。
- 初回起動で画面が `(initramfs)` で止まり `Filesystem still has errors` と出たら SD の不良。別の SD に書き直す。

## 4. Bluetooth（BLE ドングル）

```
lsusb | grep -i -E "csr|cambridge"          # ドングルの認識
bluetoothctl list                           # コントローラ一覧
bluetoothctl show | grep -E "Powered|PowerState"
```

- 正常: `Powered: yes` / `PowerState: on`。
- `Powered: no` / `off-blocked` のとき（rfkill でブロック）:

```
sudo rfkill unblock bluetooth
sleep 2                                     # 直後に power on すると失敗する
bluetoothctl power on
```

- 再起動後も ON のままにする設定（設定済み）: `/etc/bluetooth/main.conf` の `AutoEnable=true`。
- `No default controller available` は、ドングルが見えていない。挿し直して `lsusb` で確認する。`dmesg | tail -15` でカーネルのログを見る。
- `Opcode 0x0c03 failed: -32` が出ても、rfkill を解除して2秒待てば動く（ドングル不良とは限らない）。

### CoreS3 のスキャン（接続しない確認）

```
~/venv/bin/python - <<'EOF'
import asyncio
from bleak import BleakScanner
SVC = "b5dcd81f-8818-4a59-8055-4be29e1ab1ab"
async def main():
    found = await BleakScanner.discover(timeout=15, return_adv=True)
    print("見つかった機器:", len(found))
    for addr, (d, a) in found.items():
        hit = SVC in [u.lower() for u in a.service_uuids]
        print(("★CoreS3 " if hit else "        "), d.name, a.rssi)
asyncio.run(main())
EOF
```

- `★CoreS3` が出れば見えている（信号強度 -70 より強ければ実用的）。
- **BLE は同時に1接続のみ**。iPhone の Bluefy を開いたまま・Mac の launchd が動いたままだと取り込めない。

## 5. 無線LAN（USB アダプタ）

```
lsusb | grep -i buffalo                     # アダプタの認識
nmcli device                                # wlan0 の状態（unavailable / disconnected / connected）
```

- `wlan0` が `unavailable` のとき: NetworkManager の無線が既定で OFF。

```
sudo nmcli radio wifi on
sudo rfkill unblock wifi
nmcli device wifi list                      # 見える SSID（rescan は権限エラーでも一覧は出る）
```

- 接続（パスワードは画面で非表示入力。チャットや文書に書かない）:

```
sudo nmcli device wifi connect "<SSID>" --ask
nmcli -f NAME,DEVICE,TYPE connection show --active
ip -4 -br addr                              # wlan0 の IP
nmcli -f connection.autoconnect connection show "<SSID>"   # yes なら再起動後も自動接続
```

- 注意: アダプタは **2.4GHz のみ**（5GHz 専用の SSID は出ない）。**無線LAN と BLE は同じ2.4GHz帯**のため、干渉で取り込みが失敗しやすくなる可能性がある。失敗が増えたら有線に戻す。
- 切り替えの順序: 有線をつないだまま無線の設定 → 無線で SSH できることを確認 → 有線を外す。

## 6. 自動更新（cron）

```
crontab -l | grep auto_publish
```

正しい行（先頭が `7 * * * *`、末尾が `2>&1`）:

```
7 * * * * cd /home/<ユーザー名>/m5_mini_weather && /home/<ユーザー名>/venv/bin/python analysis/auto_publish.py >> /home/<ユーザー名>/m5_mini_weather/data/auto_publish.log 2>&1
```

- **`crontab -e` の貼り付けで、先頭の `7` や末尾の `>&1` が欠ける事故があった**。保存前に行頭・行末を目で確認し、保存後に `crontab -l` で確認する。次のコマンドで登録し直すほうが確実:

```
(crontab -l 2>/dev/null | grep -v auto_publish; echo '<上の1行>') | crontab -
```

- 実行ログ: `tail -8 ~/m5_mini_weather/data/auto_publish.log`
  - 成功: `〇〇行を取り込み` → `commit済み` → `push済み`（変更がなければ `公開データに変更なし`）
  - 失敗: `CoreS3が見つからない`（電源・距離・Bluefy・干渉を確認）／`BLE取り込み失敗`／`push失敗`（デプロイキーを確認）
- 手動実行（本番と同じ。BLE 取り込み → 生成 → commit → push まで行う）:

```
cd ~/m5_mini_weather
~/venv/bin/python analysis/auto_publish.py
```

  `--no-push` を付けても **commit はされる**（Pi のローカルに未 push の commit が残り、履歴がずれる）。push せずに動作だけ確かめたいときは、§9 の `publish_web.py --out`（リポジトリ外へ出力）を使う。

- 公開を止める: `touch ~/m5_mini_weather/data/fixed/PAUSE`（削除で再開）。**取り込んでいる機器（Pi）側に作る**。
- 一時的に止める: `crontab -e` で行頭に `#` を付ける。

### 電池低下の Slack 通知

取り込んだ電池残量が **90%未満で、30分前より減っている**と Slack へ通知する（`analysis/battery_alert.py`）。USB給電が止まったことに、停止前に気づくため。90%・50%・20%を下回った時に各1回。95%以上に戻るとリセット。取り込みが1時間ごとなので、通知は最大で約1時間遅れる。CoreS3 が見つからない回は判定しない。

2026-12-05 に設定し、テストの受信を確認した。通知先は通知専用の非公開チャンネル（`m5-通知`）、Slack アプリも通知専用に新規作成する（ほかの用途のアプリは変えない）。作り方: Create New App →「From scratch」の下の Pick features → 権限は追加せず Create Anyway → Incoming Webhooks を On → Add New Webhook で投稿先を選ぶ → URL を Copy。

設定（Pi に SSH して実行。**Webhook URL は秘密情報。コミット・共有しない**）:

```bash
cd ~/m5_mini_weather && git pull --rebase
nano .env            # SLACK_WEBHOOK_URL=（Slackの Incoming Webhook のURL） の1行を書く
chmod 600 .env
~/venv/bin/python analysis/battery_alert.py --test   # 「送信しました」とSlackに届けばよい
```

止めるときは `.env` の行を消す。通知の状態は `data/battery_alert.json`（消すと次の条件成立で再通知）。

### Pi の生存確認と、公開の失敗の通知

電池低下の通知は Pi が送るので、**Pi が止まると何も通知されない**（2026-12-12 に両方のケーブルが外れて気づいた）。そこで、外部の見張り（healthchecks.io）を足した（`analysis/heartbeat.py`）。サービスの説明・通知の全体像・通知が来たときの対処は [monitoring.md](monitoring.md)。2026-12-12 に設定し、手動の合図で緑になること・Slack のテスト通知の受信を確認した。

| 見張るもの | 仕組み | 通知が出る条件 |
|---|---|---|
| **Pi が動いているか** | 取り込みの実行が終わるたびに、Pi が `.env` の `HEALTHCHECK_URL` へ「生きている」の合図を送る。合図が来なければ healthchecks.io が Slack へ通知 | 合図が **約2.5時間**（1時間ごとの実行が2回抜け＋余裕）来ないとき。Pi の電源断・ネットワーク断・cron の停止 |
| **公開が続けて失敗していないか** | Pi 自身が `SLACK_WEBHOOK_URL` で通知（状態は `data/heartbeat.json`） | M5 が見つからない・BLE 取り込み失敗・公開失敗・push 失敗が **2回連続**したとき。「Pi は動いています」と直近のログ1行を添える。復旧したら1回通知 |

- 合図は成否にかかわらず送る。`data/fixed/PAUSE` による一時停止中（持ち歩きや長期の留守など）も「動いている」扱いで、通知は出ない。
- 1回だけの失敗（電波の揺れなど）は通知しない。
- 両方とも `.env` に URL が無ければ何もしない（`SLACK_WEBHOOK_URL` が無ければ失敗の通知だけ、`HEALTHCHECK_URL` が無ければ合図だけ無効）。

設定の手順（Pi の作業は SSH で。**合図の URL は秘密情報。コミット・共有しない**）:

1. <https://healthchecks.io> でアカウントを作る（無料枠でよい）。
2. チェックを1つ作る。Name は `m5-pi`、Schedule は **Period = 1 hour、Grace Time = 1 hour 30 minutes**。
3. Integrations → Add Integration → **Slack** →「Add to Slack」で、通知専用のチャンネル（`m5-通知`）を選ぶ。作ったチェックの Integrations で Slack を有効にし、テスト通知が届くことを確認する。
4. チェックの **ping URL**（`https://hc-ping.com/…`）をコピーする。
5. Pi に設定する:

```bash
cd ~/m5_mini_weather && git pull --rebase
nano .env            # HEALTHCHECK_URL=（コピーした ping URL） の1行を足す
chmod 600 .env
~/venv/bin/python analysis/heartbeat.py --test   # 「合図を送りました」と出て、画面のチェックが緑になればよい
```

動作の確認: 取り込みのログ（`data/auto_publish.log`）にエラーが出ていないこと。止めるときは `.env` の `HEALTHCHECK_URL` の行を消す。長期間の旅行などで Pi を止めるときは、healthchecks.io 側でチェックを Pause する（Pi を止めたまま放置すると通知が出る）。

## 7. GitHub への push（デプロイキー）

```
cd ~/m5_mini_weather
git remote -v                               # git@github.com:... であること
git config core.sshCommand                  # ssh -i ~/.ssh/m5_deploy -o IdentitiesOnly=yes
ssh -i ~/.ssh/m5_deploy -o IdentitiesOnly=yes -T git@github.com   # 接続テスト
git fetch origin && git status -sb
```

- 接続テストの成功: `Successfully authenticated, but GitHub does not provide shell access`。
- GitHub のホスト鍵の指紋（初回確認用）: `SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`。
- 鍵の再作成: `ssh-keygen -t ed25519 -f ~/.ssh/m5_deploy -N "" -C "m5pi-deploy"` → `cat ~/.ssh/m5_deploy.pub` を、GitHub の Settings → Deploy keys（書き込み許可）に登録。**秘密鍵（拡張子なし）は貼らない・外に出さない**。
- 無効にする: GitHub の Deploy keys から削除する。
- commit の作者は汎用名（`m5pi`）。個人のメールアドレスは使わない。

## 8. Mac ⇄ Pi のファイル転送・同期

Mac のターミナルで実行する（Pi の画面では動かない）。`data/` は git 除外のため `scp` で送る。

```
scp -r ~/projects/m5_mini_weather/data/fixed <ユーザー名>@m5pi.local:~/m5_mini_weather/data/
scp -r ~/projects/m5_mini_weather/data/jma_cache <ユーザー名>@m5pi.local:~/m5_mini_weather/data/
```

- 逆向き（Pi の CSV を Mac へ）: `scp -r <ユーザー名>@m5pi.local:~/m5_mini_weather/data/fixed ~/projects/m5_mini_weather/data/`
- **Mac で作業を始める前に `git pull --ff-only`**（Pi が毎時 commit しているため）。

## 9. 公開データが正しく作れるかの確認（push しない）

```
cd ~/m5_mini_weather
~/venv/bin/python analysis/publish_web.py data/fixed --days 20261201 20261202 --out ~/pubtest
md5sum ~/pubtest/<日付>.json      # Mac の web/data/<日付>.json と md5 -q で比べる
```

- 出力先をリポジトリの外（`~/pubtest`）にすれば、`web/data` にも git にも触れない。
- `ImportError: libopenblas.so.0` / `libopenjp2.so.7` が出たら、`sudo apt install -y libopenblas0 libopenjp2-7 libtiff6 libwebp7 libjpeg62-turbo libfreetype6 liblcms2-2 libxcb1 libharfbuzz0b libfribidi0`。

## 10. 状態をひと通り確認するコマンド（Pi）

```
date                                         # JST か
ip -4 -br addr                               # wlan0 / eth0 の IP
bluetoothctl show | grep -E "Powered|PowerState"
lsusb                                        # ドングルと無線アダプタが見えるか
df -h / ; free -m                            # ディスクとメモリ
crontab -l | grep auto_publish
tail -8 ~/m5_mini_weather/data/auto_publish.log
```

GitHub 側の確認（Mac）: `git fetch && git log origin/main --format='%h %an %ad %s' --date=format:'%m-%d %H:%M' -5` で、`m5pi` の commit が毎時 07 分台に並んでいれば正常。

## 11. 切り替え（Mac ⇄ Pi）

二重に動かさない（BLE は1接続・二重 push になる）。

- **今の運用**: Pi の cron が動き、Mac の launchd は停止している。
- Mac に戻す: Pi の `crontab -e` で該当行を `#` で無効化 → Mac で plist の名前を戻す（`mv ~/Library/LaunchAgents/com.masahiro.m5_mini_weather_publish.plist.disabled ~/Library/LaunchAgents/com.masahiro.m5_mini_weather_publish.plist`） → `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.masahiro.m5_mini_weather_publish.plist`。
- Mac を止める: `launchctl bootout gui/$(id -u)/com.masahiro.m5_mini_weather_publish`、確認は `launchctl list | grep m5_mini_weather`（何も出なければ停止）。**`bootout` だけでは再ログインや再起動で読み込み直される**ので、plist を `.plist.disabled` に改名する（§13 の 2026-12-17 の事例）。

## 12. 困ったとき

| 症状 | 確認・対処 |
|---|---|
| SSH できない | 電源・LAN／無線の状態、IP（ルーター画面）。`ssh -4`、`ssh -v`。Mac と Pi が同じネットワークか |
| `ping` が通らない | Pi が応答しない設定のことがある。ping でなく SSH で確認する |
| 取り込みが `CoreS3が見つからない` | CoreS3 の電源、距離、Bluefy を閉じる、Mac の launchd 停止、無線干渉。続く場合は §13 |
| `push失敗` | デプロイキー、`git remote -v` が SSH か、`git fetch` で認証確認 |
| 再起動後に BLE が動かない | `rfkill unblock bluetooth` → 2秒待つ → `bluetoothctl power on`。`AutoEnable=true` を確認 |
| 再起動後に無線がつながらない | `nmcli radio` の WIFI が enabled か、自動接続が yes か |
| ディスクがいっぱい | `df -h /`。ログ `data/auto_publish.log` が増える場合は、末尾だけ残して整理する |
| Mac のターミナルに貼ると `00~` `01~` が付く | SSH が切れた後に起きる。そのタブで `printf '\e[?2004l'` を手で入力して実行（`reset` や新しいタブでも直る） |

## 13. CoreS3 が止まったとき（記録が途切れた）

公開グラフが更新されない、画面が黒い、ログに `CoreS3が見つからない` が続く場合の調べ方と復旧。

### 13.1 事例: 2026-12-05 の電池切れ

| 時刻 | 状態 |
|---|---|
| 11:40ごろ | USB給電が届かなくなる（電池残量が100%から減り始める） |
| 15:06 | 71%（約4〜5分で1%ずつ減少） |
| 17:35〜17:48 | 17% → 0%（終盤は約1分で1%） |
| 17:49:40 | 最後の記録（停止） |
| 18:07〜 | Pi のログが毎時 `CoreS3が見つからない` |
| 20:32:46 | 電源ボタンを押して再開（赤いLEDは点灯していた。残量66%） |
| 21:35ごろ | ケーブル交換後、87%まで充電 |

- **欠測は約163分**（17:49〜20:32）。この間のデータは取り戻せない。公開グラフは線が切れる。
- 原因: **電池切れ**。給電が届かなくなった理由は**未特定**（ケーブルは交換した。アダプタ・コンセント側は未確認）。
- 電池は満充電から約6時間もった（[portable.md](portable.md)）。
- 電池が空で止まると、**給電が戻っても電源ボタンを押すまで記録は再開しなかった**。

### 事例: 2026-12-02 の電池切れ（後日の確認）

| 時刻 | 状態 |
|---|---|
| 11:14ごろ | 電池残量が減り始める（それまで99〜100%） |
| 14:21 | 44%（本体の写真。ケーブルは接続されていた） |
| 15:37:57 | 0% になり停止（最後の記録） |
| 21:04:16 | ケーブルを挿し直して再開。残量92% |

欠測は約5時間26分。

### 事例: 2026-12-06 の電池切れ（3回目・Slack 通知あり）

| 時刻 | 状態 |
|---|---|
| 09:30ごろ | 98%（このときは「99%未満になった最初の行」を探した。実際の減り始めはもう少し前かもしれない）。10:00 に93% |
| 10:00〜12:00 | 残量 93% → 83%。気温は 27.2 → 28.6℃とゆるやかな上昇で、急な変化はなし |
| 15:06 | 45%（約2分で1%） |
| 15:49:53 | 0% になり停止（最後の記録） |
| 18:23:10 | 電源ボタンを押して再開。残量58%（押す前に赤いLEDは点灯） |

- 欠測は約2時間33分。
- 本体は、アダプタの **2.1A 側のポート**につないでいた。同じアダプタの **1A 側のポート**につないだ Pi は、動き続けていた。

### 3回の共通点と、原因の候補（未特定）

- 3回とも、**減り始める前は 99〜100%（満充電）** だった。減り始めの時刻は 12/02 11:14ごろ、12/05 11:40ごろ、12/06 は09:30以前。**時刻は固定ではない**（以前ここに書いた「11時台」は、減り始めの判断が回ごとに違っていたための誤りだった）。
- 3回とも、**再開した時点で残量が大きく回復していた**（92%・66%・58%）。止まっている間に充電されていたので、**再開前にはすでに給電が戻っていた**。
- **日射による発熱は考えにくい**: 12/06 の気温は、減り始めの前後で急に上がっていない。
- **アダプタ全体・コンセントの停電ではない**: 12/06 は、同じアダプタの別ポートの Pi が動いていた。
- 候補は次のとおりで、記録だけでは区別できない。
  - **アダプタの本体側ポートが、満充電後の小さな電流を検知して出力を止める**（多ポート充電器の「小電流オフ」。後で給電が戻る理由は不明）
  - **本体が動作中に USB からの受電をやめる**（本体が止まると充電が再開する）。ケーブルの交換（12/05 に実施）では、再発したので直らなかった
  - ケーブル・ポートの接触不良（断続的に出力が落ちる）
- **試す順番**: ①本体を、**Pi が使っている 1A 側のポートにつなぎ、Pi を 2.1A 側へ**入れ替える ②再発したら、**別のアダプタ**（スマホ用など）で本体だけを給電する。①で直れば出力側のポート、②でも再発すれば本体の受電側が疑わしい。1回の試験は、再発の頻度（12/02・12/05・12/06 と、ほぼ毎日）から1日で判断できる。
- **次に Slack の通知が来たら、触る前に確認する**: ①本体のLEDと`BAT` ②同じアダプタ・コンセントで別の機器が充電できるか ③その後でケーブルを挿し直し、`BAT` が増え始めるか。

### ポート入れ替えの試験結果（2026-12-06 18:39 から）

12/06 18:39 に、本体を **1A 側のポート**、Pi を **2.1A 側のポート**へ入れ替えた（アダプタ・ケーブルは同じ）。

| 項目 | 結果（12/10 09:45 時点） |
|---|---|
| 本体の記録 | 12/07・12/08・12/09 は各1,440点（1日分）で途切れなし。12/10 も 09:07 まで途切れなし |
| Slack の電池低下通知 | 入れ替え後は来ていない |
| Pi（2.1A 側） | 12/07 に確認: 入れ替え後は再起動なし、`vcgencmd get_throttled` は `0x0`（電圧不足なし）。毎時の自動更新も抜けなし |

- **入れ替え前は 12/02・12/05・12/06 に停止**、12/03・12/04 は止まらなかった。入れ替え後の連続4日は、偶然止まらなかった可能性も残る（確率は低め）。
- 12/05 にケーブルを交換しても 12/06 に再発したので、**ケーブル単独の不良は考えにくい**。
- 現時点の判断: **以前つないでいた 2.1A 側のポート（出力）が原因の可能性が高い**。アダプタ全体の故障ではない（Pi は同じアダプタで動き続けた）。理由（小電流オフなのか、接触不良なのか）までは分からない。
- 1週間（12/13 ごろ）止まらなければ、確定として扱う。再発したら、別のアダプタで本体だけを給電する試験に進む。

### 事例: 2026-12-12 の電源ケーブル抜け（ポートの不具合ではない）

Pi と本体の**電源ケーブルが、2本とも外れていた**（ポートの試験とは無関係）。

| 時刻 | 状態 |
|---|---|
| 09:08 | Pi の最後の push（このあとのどこかでケーブルが外れた） |
| 10:07〜12:07 | Pi は停止。ログに**行が1つもない**（cron が動いていない）。本体は電池で動作して記録を続けた |
| 13:07 | ケーブルを戻して Pi が復帰。取り込み787行（途切れなし）。同時に**電池低下の Slack 通知**が出た |
| 14:07・15:07 | 通常どおり取り込み・push |

- 欠測なし（本体は SD に記録していた）。公開グラフの更新だけが、10:07〜12:07 の3回分止まった。
- Pi は突然電源が切れたが、復帰後の取り込みと push は正常だった。
- **盲点**: 電池低下の通知は Pi が送るので、**Pi も止まっていると、本体が電池で動いている間は通知が来ない**（今回は復帰後に出た）。気づく手がかりは、公開グラフの更新が止まること。Pi の停止を外から知らせる仕組み（生存確認）は 2026-12-12 に実装した（§6「Pi の生存確認と、公開の失敗の通知」）。
- ログに更新の行が空いていて失敗の行もないときは、Pi の電源断（§10）を疑う。

### 事例: 2026-12-17 の公開失敗（停止したはずの Mac の自動更新が再び動いていた）

03:07 に Slack へ「公開が2回連続で失敗しています」の通知が来た（直近の記録は `CoreS3が見つからない`）。Pi は動いていた。

| 時刻 | 状態 |
|---|---|
| 01:07 | Pi の公開が成功 |
| 01:18 | Mac の `auto_publish.py` が起動し、終わらずに残った |
| 02:07〜06:07 | Pi の公開がない（02:07・03:07 の失敗は通知で確認。04:07〜06:07 の理由は未確認） |
| 07:07 | Mac が CoreS3 の圏外に出た後、Pi が復旧 |

- **原因（推定）**: Mac のプロセスが BLE 接続を占有し、Pi から CoreS3 が見つからなくなった。Mac のログにはこの回の行がないため、接続していたことは直接は確認できていない。
- **Mac が動いていた理由**: `launchctl bootout` で止めただけで、plist が `~/Library/LaunchAgents` に残っていた。再ログインや再起動で読み込み直される。
- **Mac のリポジトリ**: 12/14 22:07 の `git pull --rebase` が競合して止まり、以後の commit は push されていなかった。
- **欠測**: 公開データは後の取り込みで埋まった（本体は SD に記録している）。
- **対処**: Mac のジョブを止め、plist を `.plist.disabled` に改名。固まったプロセスを終了し、rebase を中止して `main` を `origin/main` に合わせた。

### 13.2 調べる順番

**① ケーブルを抜く前に本体を見る**: LED、画面、電源ボタンを短く押したときの反応、`BAT` の値。

**② Pi のログを見る**（Mac から）。Pi 側の停止か CoreS3 側かを分ける。

```bash
ssh <ユーザー名>@m5pi.local 'tail -n 6 ~/m5_mini_weather/data/auto_publish.log'
```

毎時の行があって `CoreS3が見つからない` なら Pi は正常。行が増えていなければ Pi（電源・cron・無線LAN）を調べる（§10）。

**③ CoreS3 を復帰させる**（電源ボタン。反応がなければケーブルを挿し直す）。次の毎時7分を待つか、手動で取り込む。

```bash
ssh <ユーザー名>@m5pi.local 'cd ~/m5_mini_weather && ~/venv/bin/python analysis/auto_publish.py && tail -n 4 data/auto_publish.log'
```

**④ 電池残量の推移を見る**（日付は対象日に変える）。残量が変わった時刻だけを表示する。

```bash
ssh <ユーザー名>@m5pi.local 'cd ~/m5_mini_weather/data/fixed && awk -F, "NR>1 && \$5!=p {print substr(\$1,12,8), \$5\"%\"; p=\$5}" 20261205.csv'
```

### 13.3 判定

| 残量の推移・記録 | 判定 | 対処 |
|---|---|---|
| 減り続けて0%で停止 | 給電が届いていない（電池切れ） | 減り始めの時刻の出来事を確認。ケーブル → アダプタ → コンセントの順に交換・確認 |
| 残量が高いまま急に停止 | 本体の瞬断かファームの停止が疑われる | 再起動の原因を記録する機能をファームに追加して再発を待つ（未実装） |
| 記録は続いているのに Pi から見つからない | BLE の問題 | Bluefy など他の接続を閉じる、距離、無線干渉（§12） |

- 99%と100%の行き来は、給電中の正常な揺れ。
- 給電停止の早期発見には、電池低下の Slack 通知（§6）を使う。止まった後に知らせる通知ではない。
