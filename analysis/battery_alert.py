"""CoreS3 の電池が減り続けているときに Slack へ通知する（給電が止まったことに早く気づくため）。

auto_publish.py が取り込みのたびに呼ぶ。接続テストは次のとおり:
  python analysis/battery_alert.py --test

- 通知先は リポジトリ直下の .env の SLACK_WEBHOOK_URL（コミット禁止・ログに出さない）。未設定なら何もしない。
- 条件: 最新の残量が90%未満で、30分前より減っている（充電中は通知しない）。
- 90%・50%・20% を下回った時に各1回。95%以上に戻ったらリセット（状態は data/battery_alert.json）。
"""
import csv
import io
import json
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
STATE = ROOT / "data" / "battery_alert.json"
LEVELS = (90, 50, 20)  # この値を下回ったら通知（大きい順）
RESET_AT = 95
COMPARE = timedelta(minutes=30)


def webhook_url():
    if not ENV.exists():
        return None
    for line in ENV.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == "SLACK_WEBHOOK_URL":
            return value.strip().strip("\"'") or None
    return None


def send(url, text):
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20):
        pass


def battery_rows(texts):
    """取り込んだCSV本文の並びから (時刻, 残量) を時刻順で返す。"""
    rows = []
    for text in texts:
        for r in csv.DictReader(io.StringIO(text)):
            try:
                rows.append((datetime.fromisoformat(r["timestamp"]), int(r["battery_pct"])))
            except (KeyError, TypeError, ValueError):
                continue  # 壊れた行は飛ばす
    return sorted(rows)


def judge(rows, notified):
    """通知文と新しい状態を返す。通知しないときの通知文は None。"""
    if not rows:
        return None, notified
    t, pct = rows[-1]
    if pct >= RESET_AT:
        return None, None
    before = [p for u, p in rows if u <= t - COMPARE]
    below = [lv for lv in LEVELS if pct < lv]
    if not below or not before or pct >= before[-1]:
        return None, notified
    level = min(below)
    if notified is not None and level >= notified:
        return None, notified
    text = (f"M5 CoreS3 の電池が減っています: {pct}%（30分以上前は {before[-1]}%、記録 {t:%m/%d %H:%M}）。"
            "USB給電（ケーブル・アダプタ・コンセント）を確認してください。")
    return text, level


def check(texts, log):
    """auto_publish.py から呼ぶ入口。失敗しても例外を外へ出さない。"""
    try:
        url = webhook_url()
        if not url:
            return
        notified = json.loads(STATE.read_text())["notified"] if STATE.exists() else None
        text, new = judge(battery_rows(texts), notified)
        if text:
            send(url, text)  # 送れなければ状態を変えず、次回また試す
            log("電池低下をSlackへ通知")
        if new != notified:
            STATE.write_text(json.dumps({"notified": new}))
    except Exception as e:  # noqa: BLE001  URLがログに残らないよう型名だけ出す
        log(f"電池通知に失敗: {type(e).__name__}")


def main():
    if sys.argv[1:] != ["--test"]:
        print(__doc__)
        return 1
    url = webhook_url()
    if not url:
        print(".env に SLACK_WEBHOOK_URL がありません")
        return 1
    try:
        send(url, "M5 CoreS3 電池通知のテストです。")
    except Exception as e:  # noqa: BLE001
        print(f"送信失敗: {type(e).__name__} {getattr(e, 'code', '')}")
        return 1
    print("送信しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
