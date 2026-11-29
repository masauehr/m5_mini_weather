"""気象庁の平年値（1991〜2020年）を取得して web/data/normals.json に保存する。

使い方（リポジトリ直下から。年に1回程度でよい）:
  python analysis/fetch_normals.py

- 気温: 那覇（気象官署 47936）・糸数（AMeDAS 0909）の「日ごとの値」（平均・日最高・日最低）。
- 湿度・気圧: 那覇の「月ごとの値」（相対湿度の平均・現地気圧の平均）。日ごとの平年値は存在せず、糸数には無い。
- 出典: 気象庁ホームページ（平年値）。公開ページに出典を明記し、利用規約を遵守すること。
- 気象庁のサーバーに負荷をかけないよう、1回の取得ごとに間隔を空ける（全部で約30秒）。
"""
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.data.jma.go.jp/stats/etrn/view/"
# (名前, 日別ページ, block_no, 平均気温の列位置)。降水量が先頭にあるので、気温の平均・最高・最低は 1〜3 列目
DAILY = [("那覇", "nml_sfc_d.php", "47936"), ("糸数", "nml_amd_d.php", "0909")]
PREC = "91"


def get(url):
    time.sleep(1.0)
    req = urllib.request.Request(url, headers={"User-Agent": "m5_mini_weather-research"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def text(html):
    html = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def num(s):
    try:
        return float(s)
    except ValueError:
        return None


def daily(page, block, month):
    """月の各日について [平均, 最高, 最低] を返す。{ 'MM-DD': [..] }"""
    t = text(get(f"{BASE}{page}?prec_no={PREC}&block_no={block}&year=&month={month}&day=&view="))
    out = {}
    for m in re.finditer(r"(?<![\d.])(\d{1,2})日 ((?:[-\d./]+ ){4,})", t):
        d = int(m.group(1))
        cols = m.group(2).split()
        vals = [num(c) for c in cols[1:4]]  # 先頭は降水量
        if None not in vals:
            out[f"{month:02d}-{d:02d}"] = vals
    return out


def monthly_naha():
    """那覇の月別: 現地気圧の平均(hPa)・相対湿度の平均(%)。"""
    t = text(get(f"{BASE}nml_sfc_ym.php?prec_no={PREC}&block_no=47936&year=&month=&day=&view="))
    pres, hum = {}, {}
    for m in re.finditer(r"(?<![\d.])(\d{1,2})月 ((?:[-\d./]+ ){8,})", t):
        mo = int(m.group(1))
        c = m.group(2).split()
        # 列: 現地気圧, 海面気圧, 降水量, 気温平均, 最高, 最低, 蒸気圧, 相対湿度, ...
        p, h = num(c[0]), num(c[7])
        if p is not None and h is not None and 1 <= mo <= 12:
            pres[str(mo)], hum[str(mo)] = p, h
    return pres, hum


def main():
    res = {"source": "気象庁 平年値（1991〜2020年）", "stations": {}}
    for name, page, block in DAILY:
        d = {}
        for mo in range(1, 13):
            d.update(daily(page, block, mo))
        res["stations"][name] = {"daily": d}
        print(f"{name}: 日ごとの平年値 {len(d)}日分")
    pres, hum = monthly_naha()
    res["stations"]["那覇"]["monthly"] = {"pressure": pres, "humidity": hum}
    print(f"那覇: 月ごとの平年値 気圧{len(pres)}か月・湿度{len(hum)}か月")
    out = ROOT / "web" / "data" / "normals.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("保存:", out)


if __name__ == "__main__":
    main()
