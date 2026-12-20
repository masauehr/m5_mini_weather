"""自動更新: CoreS3 から BLE で当日のログを取り込み、公開グラフ用データを作って push する。

launchd から1時間ごと（毎時7分）に実行する想定（com.masahiro.m5_mini_weather_publish）。手動実行も可:
  .venv/bin/python analysis/auto_publish.py [--no-push]

安全のための決まり（公開リポジトリのため）:
- 基本は固定観測（自宅）用。移動観測の日は、公開を止めるなら `data/fixed/PAUSE` を作る（あれば何もしない）。止めない場合は `web/data/notes.json` に注記の帯を付ける。
- 公開するのは web/data/ だけ。他のファイルは commit しない。
- CoreS3 が見つからない・取り込み失敗のときは何も公開せず、ログに残して次回に回す。
- 取り込み中は本体の測定が十数秒止まる（欠測1件）。iPhoneのBluefyを開いたままだと繋がらない。
"""
import argparse
import asyncio
import fcntl
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import battery_alert
import heartbeat

ROOT = Path(__file__).resolve().parent.parent
FIXED = ROOT / "data" / "fixed"
LOCK = ROOT / "data" / ".auto_publish.lock"
SVC = "b5dcd81f-8818-4a59-8055-4be29e1ab1ab"
CTL = "cfb36b51-d385-497f-ad44-3f4b9bf0e9b6"
LOG = "d6ee814f-18a7-4682-9420-06a34fc0a78a"
ATTEMPTS = 3      # BLE取り込みを試す最大回数
RETRY_WAIT = 10   # 再試行までの待ち時間（秒）


LAST = []  # 最後に出したログ。失敗の理由として Slack 通知に使う


def log(msg):
    LAST[:] = [msg]
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


async def fetch_days(days):
    """BLE接続を1回だけ行い、指定した日のCSVを順に取り込む。見つからなければ None。"""
    from bleak import BleakClient, BleakScanner

    dev = await BleakScanner.find_device_by_filter(
        lambda d, a: SVC in [u.lower() for u in a.service_uuids], timeout=30)
    if not dev:
        return None
    got = {}
    async with BleakClient(dev, timeout=30) as c:
        lines, done = [], asyncio.Event()

        def cb(_, data):
            s = bytes(data).decode()
            if s in ("END", "NOFILE"):
                done.set()
            else:
                lines.append(s)

        await c.start_notify(LOG, cb)
        for day in days:
            lines.clear()
            done.clear()
            await c.write_gatt_char(CTL, f"DATE,{day}".encode(), response=True)
            await asyncio.wait_for(done.wait(), 180)
            if len(lines) > 1:  # ヘッダ以外の行がある
                got[day] = "\n".join(lines) + "\n"
    return got


def fetch_with_retry(days):
    """接続の一時的な失敗（br-connection-canceled など）は、少し待ってやり直す。
    最後の回も例外なら、そのまま送出する。CoreS3 が見つからない（None）ときは再試行しない。"""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return asyncio.run(fetch_days(days))
        except Exception as e:  # noqa: BLE001
            if attempt == ATTEMPTS:
                raise
            log(f"BLE接続を再試行（{attempt}/{ATTEMPTS}回目が失敗）: {type(e).__name__}: {e}")
            time.sleep(RETRY_WAIT)


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, **kw)


def main():
    """実行の終わりに、生存確認の合図と、続けて失敗したときの通知を行う（heartbeat.py）。"""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-push", action="store_true", help="commitまででpushしない")
    args = ap.parse_args()
    try:
        code = publish(args)
    except BaseException:
        heartbeat.finish(1, "予期しないエラー", log)
        raise
    heartbeat.finish(code, LAST[0] if LAST else "", log)
    return code


def publish(args):
    FIXED.mkdir(parents=True, exist_ok=True)
    if (FIXED / "PAUSE").exists():
        log("PAUSE があるため何もしない（持ち歩き試験中など）")
        return 0

    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("別の自動更新が実行中のため終了")
        return 0

    now = datetime.now()
    days = [f"{now:%Y%m%d}"]
    if now.hour < 3:  # 日付が変わった直後は前日分も取り込んで確定させる
        days.insert(0, f"{now - timedelta(days=1):%Y%m%d}")

    try:
        got = fetch_with_retry(days)
    except Exception as e:  # noqa: BLE001  接続失敗は次回に回す
        log(f"BLE取り込み失敗: {type(e).__name__}: {e}")
        return 1
    if got is None:
        log("CoreS3が見つからない（電源・Bluefy接続・圏内を確認）。今回は公開しない")
        return 1
    if not got:
        log("取り込めた日がない。今回は公開しない")
        return 1

    for day, text in got.items():
        (FIXED / f"{day}.csv").write_text(text, encoding="utf-8")
        log(f"{day}: {len(text.splitlines()) - 1}行を取り込み")

    battery_alert.check(got.values(), log)  # 電池が減り続けていればSlackへ通知（失敗しても続行）

    py = sys.executable
    r = run([py, "analysis/publish_web.py", str(FIXED), "--days", *got.keys()])
    log(r.stdout.strip().replace("\n", " / "))
    if r.returncode != 0:
        log(f"公開データの生成に失敗: {r.stderr.strip()[-300:]}")
        return 1

    run(["git", "add", "web/data"])
    if run(["git", "diff", "--cached", "--quiet", "--", "web/data"]).returncode == 0:
        log("公開データに変更なし")
        return 0
    msg = f"data: 公開グラフを自動更新（{now:%Y-%m-%d %H:%M}・固定観測）"
    r = run(["git", "commit", "-q", "-m", msg, "--", "web/data"])
    if r.returncode != 0:
        log(f"commit失敗: {r.stderr.strip()}")
        return 1
    log("commit済み")
    if args.no_push:
        return 0
    r = run(["git", "pull", "--rebase", "--autostash", "-q"])
    if r.returncode != 0:
        log(f"pull失敗: {r.stderr.strip()[-300:]}")
        return 1
    r = run(["git", "push", "-q"])
    if r.returncode != 0:
        log(f"push失敗: {r.stderr.strip()[-300:]}")
        return 1
    log("push済み")
    return 0


if __name__ == "__main__":
    sys.exit(main())
