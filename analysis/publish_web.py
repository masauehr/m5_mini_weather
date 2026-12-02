"""公開用グラフデータの生成: 固定観測（自宅）の実測値（記録間隔どおり。既定60秒・日により10〜30秒）と、気象庁AMeDASの10分値を日別JSONにする。

使い方（リポジトリ直下から）:
  python analysis/publish_web.py <CSVディレクトリ> --days 20261129 20261130 [--out web/data]
  python analysis/publish_web.py <CSVディレクトリ> --from 20261129 --to 20261201

- **公開リポジトリに載せるデータを作る**ため、載せる日を --days / --from/--to で必ず明示する（省略不可）。
  持ち歩き（移動式）の日は、位置の手がかりになるため原則指定しない。載せる場合は web/data/notes.json に注記の帯を付ける。
- CSVは data/ の固定観測用ディレクトリに置く（git除外）。出力 web/data/ はコミット対象。
- 載せる内容: 自宅の実測値（気温・湿度・気圧。間引かず記録間隔のまま）と、AMeDAS 那覇・糸数の10分値。電池・マーク・間隔は載せない。
- AMeDASは過去約1週間強しか取得できない。取得できた日だけ載せ、できなかった日は自宅のみ。
- 出典: 気象庁ホームページ（アメダス）。利用規約を遵守し、公開ページに出典を明記する。
"""
import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_jma import fetch_point  # noqa: E402
from loader import load_dir  # noqa: E402
from quality import clean  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATIONS = {"91197": "那覇", "91241": "糸数"}  # 気圧は那覇のみ観測がある


def secs(index, day):
    """その日の0時（JST）からの経過秒。"""
    return [int((t - day).total_seconds()) for t in index]


def arr(series, nd):
    """NaNを null にした数値リスト。"""
    return [None if pd.isna(v) else round(float(v), nd) for v in series]


def build_day(df, day_str, amedas):
    day = pd.Timestamp(day_str, tz="Asia/Tokyo")
    nxt = day + pd.Timedelta(days=1)
    d = df[(df.index >= day) & (df.index < nxt)]
    out = {
        "date": f"{day_str[:4]}-{day_str[4:6]}-{day_str[6:]}",
        "home": {"t": secs(d.index, day), "temp": arr(d["temp_c"], 2),
                 "humidity": arr(d["humidity_pct"], 1), "pressure": arr(d["pressure_hpa"], 2)},
        "amedas": {},
    }
    for name, a in amedas.items():
        w = a[(a.index >= day) & (a.index < nxt)]
        if w.empty:
            continue
        out["amedas"][name] = {"t": secs(w.index, day), "temp": arr(w["temp"], 1),
                               "humidity": arr(w["humidity"], 0), "pressure": arr(w["pressure"], 1)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_dir")
    ap.add_argument("--days", nargs="+", help="載せる日（YYYYMMDD）を列挙")
    ap.add_argument("--from", dest="d_from", help="開始日 YYYYMMDD")
    ap.add_argument("--to", dest="d_to", help="終了日 YYYYMMDD")
    ap.add_argument("--out", default=str(ROOT / "web" / "data"))
    ap.add_argument("--cache", default=str(ROOT / "data" / "jma_cache"))
    args = ap.parse_args()

    if args.days:
        days = sorted(set(args.days))
    elif args.d_from and args.d_to:
        a, b = datetime.strptime(args.d_from, "%Y%m%d"), datetime.strptime(args.d_to, "%Y%m%d")
        days = [(a + timedelta(days=i)).strftime("%Y%m%d") for i in range((b - a).days + 1)]
    else:
        raise SystemExit("載せる日を --days または --from/--to で明示してください（公開データのため省略不可）")

    df = clean(load_dir(args.csv_dir))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    start = pd.Timestamp(days[0], tz="Asia/Tokyo")
    end = pd.Timestamp(days[-1], tz="Asia/Tokyo") + pd.Timedelta(days=1)
    amedas = {}
    for sid, name in STATIONS.items():
        try:
            amedas[name] = fetch_point(sid, start, end, Path(args.cache) / sid)
        except SystemExit as e:  # 期間が古すぎる等。自宅のみで続行する
            print(f"[注意] {name}: AMeDAS取得不可（{e}）")

    done = []
    for d in days:
        obj = build_day(df, d, amedas)
        if not obj["home"]["t"]:
            print(f"[注意] {d}: 自宅のデータなし。スキップ")
            continue
        (out / f"{d}.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        done.append(d)
        print(f"{d}: 自宅{len(obj['home']['t'])}点 / AMeDAS {','.join(obj['amedas']) or 'なし'}")

    # 既存のindexと合流（過去に出した日を消さない）
    idx_path = out / "index.json"
    prev = json.loads(idx_path.read_text(encoding="utf-8"))["days"] if idx_path.exists() else []
    allday = sorted(set(prev) | set(done))
    idx = {"days": allday, "stations": {v: k for k, v in STATIONS.items()}}
    idx_path.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    print(f"index.json: {len(allday)}日分 → {out}")


if __name__ == "__main__":
    main()
