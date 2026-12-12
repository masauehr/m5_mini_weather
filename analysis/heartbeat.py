"""Pi の生存確認（healthchecks.io）と、公開が続けて失敗したときの Slack 通知。

auto_publish.py が、実行の終わりに finish() を呼ぶ。
  python analysis/heartbeat.py --test    # 生存確認の合図を1回送る

- 生存確認: 実行が終わるたびに、.env の HEALTHCHECK_URL へ合図（GET）を送る。
  合図が一定時間来なければ、healthchecks.io 側が Slack へ通知する（Pi の電源断・ネットワーク断）。
  成功・失敗にかかわらず送る（「Pi が動いているか」だけを見る）。PAUSE 中や取り込み中の重複起動も「動いている」扱い。
- 公開の失敗: M5 が見つからない・取り込み失敗・公開失敗が2回連続したら、.env の SLACK_WEBHOOK_URL で Slack へ通知する。
  1回の失敗は電波の揺れなどで起こるので通知しない。復旧したときも1回通知する。状態は data/heartbeat.json。
- どちらの URL も .env に置き（コミット禁止・ログに出さない）、未設定なら何もしない。
"""
import json
import sys
import urllib.request
from pathlib import Path

import battery_alert

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "heartbeat.json"
FAILS_TO_NOTIFY = 2  # この回数だけ続けて失敗したら通知する


def env_value(key):
    """リポジトリ直下の .env から値を取り出す。無ければ None。"""
    env = ROOT / ".env"
    if not env.exists():
        return None
    for line in env.read_text(encoding="utf-8").splitlines():
        k, sep, value = line.partition("=")
        if sep and k.strip() == key:
            return value.strip().strip("\"'") or None
    return None


def judge(fails, ok, reason):
    """連続失敗の回数と成否から、(新しい回数, 通知文 or None) を返す。"""
    if ok:
        text = "M5 ミニ気象: 公開が復旧しました。" if fails >= FAILS_TO_NOTIFY else None
        return 0, text
    fails += 1
    text = None
    if fails == FAILS_TO_NOTIFY:
        text = (f"M5 ミニ気象: 公開が{fails}回連続で失敗しています（約{fails}時間）。"
                f"Pi は動いています。直近の記録: {reason}")
    return fails, text


def ping(log):
    """生存確認の合図を送る。失敗しても例外を出さない（URL は出さない）。"""
    url = env_value("HEALTHCHECK_URL")
    if not url:
        return
    try:
        with urllib.request.urlopen(url, timeout=15):
            pass
    except Exception as e:  # noqa: BLE001
        log(f"生存確認の合図に失敗: {type(e).__name__}")


def notify(text, log):
    url = battery_alert.webhook_url()
    if not url:
        return False
    try:
        battery_alert.send(url, text)
        return True
    except Exception as e:  # noqa: BLE001
        log(f"失敗通知の送信に失敗: {type(e).__name__}")
        return False


def finish(code, reason, log):
    """auto_publish.py の終わりに呼ぶ入口。何があっても例外を外へ出さない。"""
    try:
        fails = json.loads(STATE.read_text())["fails"] if STATE.exists() else 0
        new, text = judge(fails, code == 0, (reason or "")[:120])
        if text and not notify(text, log):
            new = fails  # 通知が送れなければ回数を進めず、次回また試す
        if new != fails:
            STATE.write_text(json.dumps({"fails": new}))
    except Exception as e:  # noqa: BLE001
        log(f"失敗の集計に失敗: {type(e).__name__}")
    ping(log)


def main():
    if sys.argv[1:] != ["--test"]:
        print(__doc__)
        return 1
    if not env_value("HEALTHCHECK_URL"):
        print(".env に HEALTHCHECK_URL がありません")
        return 1
    errors = []
    ping(errors.append)
    if errors:
        print(errors[0])
        return 1
    print("合図を送りました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
