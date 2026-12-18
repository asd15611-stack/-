#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
台股選股程式 — GitHub Actions 自動更新
資料來源（免費公開）：
  - 日線 OHLCV / 還原收盤：Yahoo Finance chart API（上市 .TW、上櫃 .TWO）
  - 上市櫃公司清單與發行股數：TWSE / TPEx OpenAPI
  - 融資融券餘額、三大法人（投信）、外資持股、成交筆數/成交值：
    TWSE / TPEx 每日公開報表（逐日抓最近一段期間）
抓不到的資料照實標記「資料不足」，不造假。
只用 Python 標準函式庫。
"""
import argparse, concurrent.futures, datetime, json, math, os, re, sys, time
import urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
CONDITIONS = [{'id': 1, 'name': '長多新高未過熱', 'orig': '20250324畫面條件0', 'formula': '3日最大〔收盤價〕＝20日最大〔收盤價〕而且連續10日上升〔200日收盤價平均〕而且200日乖離率＜20'}, {'id': 2, 'name': '長多糾結蓄勢（版本A）', 'orig': '條件2（版本A）', 'formula': '收盤價＞200日最大〔收盤價〕×0.9而且10日糾結%〔20日收盤價平均與60日收盤價平均〕＜10而且10日糾結%〔60日收盤價平均與120日收盤價平均〕＜10而且連續10日上升〔200日收盤價平均〕'}, {'id': 3, 'name': '逐漸向上突破（版本B）', 'orig': '條件2：逐漸向上突破（版本B）', 'formula': '10日糾結%〔5日收盤價平均與20日收盤價平均〕＜15而且收盤價＞20日最大〔收盤價〕×0.9而且收盤價≤20日最小〔收盤價〕×1.1而且成交張數＞5日成交量平均而且連續3日上升〔20日收盤價平均〕而且收盤價＝3日最大〔收盤價〕'}, {'id': 4, 'name': '空頭反彈放空點', 'orig': '條件3：空頭反彈放空點', 'formula': '下降〔20日收盤價平均〕而且下降〔60日收盤價平均〕而且收盤價＜20日收盤價平均×1.03而且收盤價＞20日收盤價平均×0.97而且成交張數＜昨日成交張數而且昨日融資餘額＞60日最大〔融資餘額〕×0.9'}, {'id': 5, 'name': '創新低，融資不減', 'orig': '條件4：創新低，融資不減', 'formula': '5日最小〔收盤價〕＝60日最小〔收盤價〕而且昨日融資餘額＞60日最大〔融資餘額〕×0.85'}, {'id': 6, 'name': '資減\u3000且乖離過大', 'orig': '條件5：資減\u3000且乖離過大', 'formula': '收盤價＜20日收盤價平均而且20日乖離率＜（0－20）而且昨日融資餘額＜60日最大〔融資餘額〕×0.8'}, {'id': 7, 'name': '投信吃太多，回吐', 'orig': '條件6：投信吃太多，回吐', 'formula': '（60日最大〔投信進出統計〕÷（股本(億)×10000））＞0.1而且收盤價＜60日最大〔收盤價〕×0.9'}, {'id': 8, 'name': '量縮測底完成（版本A）', 'orig': '條件7：量縮測底完成（版本A）', 'formula': '收盤價＞5日收盤價平均而且收盤價＞20日收盤價平均而且收盤價＞60日收盤價平均而且20日最小〔收盤價〕＜20日最小〔20日收盤價平均〕而且成交張數＞500而且收盤價＜200日收盤價平均×1.4而且連續10日上升〔200日收盤價平均〕'}, {'id': 9, 'name': '帶量突破新高（版本B）', 'orig': '條件7：帶量突破新高（版本B）', 'formula': '收盤價＝60日最大〔最高價〕而且成交張數＞20日成交量平均×2'}, {'id': 10, 'name': '創新高，融資不多', 'orig': '條件8：創新高，融資不多', 'formula': '收盤價＝60日最大〔收盤價〕而且（昨日融資餘額÷融資限額）＜0.5'}, {'id': 11, 'name': '漲倍股（版本A）', 'orig': '條件9：漲倍股（版本A）', 'formula': '10日糾結%〔20日收盤價平均與60日收盤價平均〕＜20而且10日糾結%〔60日收盤價平均與200日收盤價平均〕＜20而且連續10日上升〔60日收盤價平均〕而且連續10日上升〔200日收盤價平均〕而且收盤價＞200日最大〔收盤價〕×0.9而且成交張數÷股本(億)÷100＞5'}, {'id': 12, 'name': '糾結整理中（版本B）', 'orig': '條件9：糾結整理中（版本B）', 'formula': '10日糾結%〔5日收盤價平均與10日收盤價平均〕＜10而且10日糾結%〔10日收盤價平均與20日收盤價平均〕＜10而且10日糾結%〔20日收盤價平均與60日收盤價平均〕＜10而且10日糾結%〔60日收盤價平均與120日收盤價平均〕＜10而且10日糾結%〔5日收盤價平均與200日收盤價平均〕＜15而且20日成交量平均＜（股本(億)×1000）'}, {'id': 13, 'name': '走勢偏多', 'orig': '條件10：走勢偏多', 'formula': '收盤價＝20日最大〔收盤價〕而且上升〔20日成交量平均〕而且上升〔20日收盤價平均〕'}, {'id': 14, 'name': '帶量殺破平台', 'orig': '條件12：帶量殺破平台', 'formula': '2日最小〔收盤價〕＝60日最小〔收盤價〕而且3日前之收盤價＞20日最大〔收盤價〕×0.9而且成交張數＞20日成交量平均×2'}, {'id': 15, 'name': '不破底，創新高', 'orig': '條件13：不破底，創新高', 'formula': '3日最大〔收盤價〕＝20日最大〔收盤價〕而且10日最小〔收盤價〕＞30日最小〔收盤價〕而且收盤價＜20日最小〔收盤價〕×1.2'}, {'id': 16, 'name': '近日創新高', 'orig': '條件14：近日創新高', 'formula': '3日最大〔收盤價〕＝60日最大〔收盤價〕'}, {'id': 17, 'name': '近日創新低', 'orig': '條件15：近日創新低', 'formula': '3日最小〔收盤價〕＝60日最小〔收盤價〕'}, {'id': 18, 'name': '小型股向上突破', 'orig': '條件16：小型股向上突破', 'formula': '收盤價＝最高價而且成交張數＞（股本(億)×10000×0.03）而且3日最小〔收盤價〕＞20日收盤價平均×0.95而且3日最小〔收盤價〕＜（20日收盤價平均×1.1）而且股本(億)＜20'}, {'id': 19, 'name': '旱地拔蔥股', 'orig': '條件17：旱地拔蔥股', 'formula': '10日糾結%〔5日收盤價平均與20日收盤價平均〕＜10而且10日糾結%〔20日收盤價平均與60日收盤價平均〕＜10而且收盤價＝20日最大〔收盤價〕而且成交張數＞20日成交量平均×3而且收盤價＝最高價'}, {'id': 20, 'name': '創20日新高', 'orig': '條件18：創20日新高', 'formula': '3日最大〔收盤價〕＝20日最大〔收盤價〕'}, {'id': 21, 'name': '創20日新低', 'orig': '條件19：創20日新低', 'formula': '3日最小〔收盤價〕＝20日最小〔收盤價〕'}, {'id': 22, 'name': '有大戶翻滾跡象', 'orig': '條件20：有大戶翻滾跡象', 'formula': '連續3日大於〔每筆平均張數與20日平均〔每筆平均張數〕〕而且連續3日小於〔成交張數與20日成交量平均〕'}, {'id': 23, 'name': '高檔爆量後破底', 'orig': '條件21：高檔爆量後破底', 'formula': '3日最小〔收盤價〕＝20日最小〔收盤價〕而且20日最大〔成交張數〕÷（股本(億)×100）＞7'}, {'id': 24, 'name': '受到空頭狙擊的股', 'orig': '條件22：受到空頭狙擊的股', 'formula': '5日最小〔收盤價〕＝60日最小〔收盤價〕而且昨日融券餘額＞60日最大〔融券餘額〕×0.85而且昨日融券餘額＞500'}, {'id': 25, 'name': '均張放大價糾結', 'orig': '條件23：均張放大價糾結', 'formula': '10日內大於天數〔每筆平均張數與20日平均〔每筆平均張數〕〕＞5而且連續5日上升〔20日平均〔每筆平均張數〕〕而且3日糾結%〔5日收盤價平均與20日收盤價平均〕＜5'}, {'id': 26, 'name': '主力股', 'orig': '條件24：主力股', 'formula': '收盤價＝20日最大〔收盤價〕而且連續3日上升〔20日成交量平均〕而且3日最大〔融資餘額〕＝20日最大〔融資餘額〕而且5日內大於天數〔每筆平均張數與20日平均〔每筆平均張數〕〕＞3而且昨日融資餘額＞0'}, {'id': 27, 'name': '均張放大價量增', 'orig': '條件27：均張放大價量增', 'formula': '10日內大於天數〔每筆平均張數與20日平均〔每筆平均張數〕〕＞6而且連續3日上升〔20日收盤價平均〕而且連續3日上升〔20日成交量平均〕'}, {'id': 28, 'name': '被異常放空', 'orig': '條件28：被異常放空', 'formula': '5日最小〔收盤價〕＝20日最小〔收盤價〕而且昨日融券餘額＞20日最大〔融券餘額〕×0.85而且昨日融券餘額＞20日成交量平均×0.2'}, {'id': 29, 'name': '糾結後向下', 'orig': '條件29：糾結後向下', 'formula': '5日糾結%〔5日收盤價平均與10日收盤價平均〕＜5而且5日糾結%〔10日收盤價平均與20日收盤價平均〕＜5而且3日最小〔收盤價〕＝20日最小〔收盤價〕而且成交張數＞20日成交量平均×2'}, {'id': 30, 'name': '特定籌碼操作股（版本A）', 'orig': '條件30：特定籌碼操作股（版本A）', 'formula': '連續10日上升〔200日收盤價平均〕而且20日收盤價平均＞60日收盤價平均而且60日收盤價平均＞120日收盤價平均而且連續3日上升〔20日成交量平均〕而且融資餘額＞60日最大〔融資餘額〕×0.9'}, {'id': 31, 'name': '特定籌碼操作股（版本B）', 'orig': '條件30：特定籌碼操作股（版本B）', 'formula': '收盤價＞120日最大〔收盤價〕×0.9而且昨日融資餘額≥120日最大〔融資餘額〕×0.9而且上升〔120日收盤價平均〕而且20日最大〔收盤價〕≥120日最大〔收盤價〕×0.9而且連續5日上升〔20日成交量平均〕'}, {'id': 32, 'name': '多頭高檔整理', 'orig': '條件32：多頭高檔整理', 'formula': '200日最大周轉率＞7而且連續20日上升〔200日成交量平均〕而且收盤價＞200日最大〔收盤價〕×0.9'}, {'id': 33, 'name': '短多回檔買點', 'orig': '條件33：短多回檔買點', 'formula': '收盤價≥5日收盤價平均而且收盤價＜5日收盤價平均×1.03而且連續5日上升〔20日收盤價平均〕而且連續3日上升〔60日收盤價平均〕而且上升〔5日收盤價平均〕而且連續3日上升〔20日成交量平均〕而且成交張數＞1000'}, {'id': 34, 'name': '高檔爆量空頭走勢', 'orig': '條件34：高檔爆量空頭走勢', 'formula': '下降〔120日收盤價平均〕而且連續10日下降〔60日收盤價平均〕而且5日收盤價平均＜20日收盤價平均而且120日最大〔成交張數〕÷（股本(億)×100）＞5'}, {'id': 35, 'name': '反彈.跌深融資減', 'orig': '條件35：反彈.跌深融資減', 'formula': '3日最小〔60日乖離率〕＜-25而且融資餘額＜60日最大〔融資餘額〕×0.6而且外人張數＞10日前之外人張數而且成交張數≥1000'}, {'id': 36, 'name': '我只要最強', 'orig': '條件37：我只要最強', 'formula': '收盤價＞200日最大〔收盤價〕×0.9而且收盤價＞200日收盤價平均而且收盤價＞5日收盤價平均而且5日成交量平均÷（股本(億)×100）＞5而且連續3日上升〔20日成交量平均〕'}, {'id': 37, 'name': '量縮創20日新低', 'orig': '條件38', 'formula': '3日最小〔收盤價〕＝20日最小〔收盤價〕而且成交張數＜5日成交量平均'}, {'id': 38, 'name': '量縮跌破5日線', 'orig': '條件39', 'formula': '交叉向下〔收盤價與5日收盤價平均〕而且成交張數＜20日成交量平均'}, {'id': 39, 'name': '神秘右上角', 'orig': '條件40：神秘右上角', 'formula': '10日最大〔收盤價〕＞200日最大〔收盤價〕×0.95而且連續3日上升〔20日收盤價平均〕而且5日成交量平均＞1000而且連續5日上升〔200日收盤價平均〕而且收盤價＞5日收盤價平均'}, {'id': 40, 'name': '多頭量縮整理', 'orig': '條件41', 'formula': '連續3日上升〔20日收盤價平均〕而且連續10日上升〔200日收盤價平均〕而且連續3日上升〔20日成交量平均〕而且收盤價＞20日收盤價平均而且成交張數＜5日成交量平均'}, {'id': 41, 'name': '多頭環境沒有賣壓', 'orig': '條件42：多頭環境沒有賣壓', 'formula': '收盤價＞5日收盤價平均而且收盤價＞20日收盤價平均而且收盤價＞60日收盤價平均而且連續3日上升〔120日收盤價平均〕而且週轉率＜1而且成交張數＞500而且5日最高價＞60日最高價×0.9'}, {'id': 42, 'name': '冷門股轉熱', 'orig': '條件50：冷門股轉熱', 'formula': '收盤價＞200日最大〔收盤價〕×0.9而且200日最小〔成交張數〕＜100而且5日成交量平均＞500'}, {'id': 43, 'name': '夢想起飛', 'orig': '條件7：夢想起飛', 'formula': '收盤價＞5日收盤價平均而且收盤價＞20日收盤價平均而且收盤價＞60日收盤價平均而且收盤價＞120日收盤價平均而且(5,200)乖離率＜30而且連續10日上升〔200日收盤價平均〕而且連續10日上升〔20日成交量平均〕'}, {'id': 44, 'name': '引擎全開', 'orig': '條件8：引擎全開', 'formula': '收盤價＞200日最大〔收盤價〕×0.9而且20日收盤價平均＞60日收盤價平均而且60日收盤價平均＞200日收盤價平均而且連續20日上升〔200日收盤價平均〕而且（20日成交量平均÷股本(億)÷100）＞10'}, {'id': 45, 'name': '捕夢網', 'orig': '條件10：捕夢網', 'formula': '連續10日上升〔200日收盤價平均〕而且60日收盤價平均＞200日收盤價平均而且收盤價＜60日收盤價平均而且收盤價＞5日收盤價平均而且上升〔5日收盤價平均〕'}, {'id': 46, 'name': '強勢段', 'orig': '條件11：強勢段', 'formula': '10日最大〔20日成交量平均〕＞200日最大〔20日成交量平均〕×0.9而且連續10日上升〔200日收盤價平均〕而且5日成交量平均＞20日成交量平均而且20日最大〔20日收盤價平均〕＞200日最大〔20日收盤價平均〕×0.9'}, {'id': 47, 'name': '築夢', 'orig': '條件12：築夢', 'formula': '上升〔120日收盤價平均〕而且下降〔200日收盤價平均〕而且120日收盤價平均＞200日收盤價平均而且收盤價＞60日收盤價平均'}, {'id': 48, 'name': '夢想加溫', 'orig': '條件13：夢想加溫', 'formula': '5日最大〔20日成交值平均〕＝200日最大〔20日成交值平均〕而且連續10日上升〔200日收盤價平均〕而且60日收盤價平均≥120日收盤價平均而且收盤價≥20日收盤價平均'}, {'id': 49, 'name': '成交金額創120日新高', 'orig': '條件18', 'formula': '成交金額(萬)＝120日最大〔成交金額(萬)〕'}]
SCREEN_IDS = list(range(1, 50))

# ---------- 基本工具 ----------
def fetch(url, tries=3, timeout=30):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (i + 1))
    raise last

def fetch_json(url, tries=3, timeout=30):
    return json.loads(fetch(url, tries=tries, timeout=timeout).decode("utf-8", "replace"))

def num(x):
    if x is None: return None
    if isinstance(x, (int, float)): return float(x)
    s = str(x).replace(",", "").replace("+", "").strip()
    if s in ("", "--", "---", "X", "除權息"): return None
    try: return float(s)
    except ValueError: return None

def sma(s, n):
    out = [None] * len(s); acc = 0.0; cnt = 0
    for i, v in enumerate(s):
        if v is not None: acc += v; cnt += 1
        if i >= n and s[i - n] is not None: acc -= s[i - n]; cnt -= 1
        if i >= n - 1 and cnt == n: out[i] = acc / n
    return out

def roll(s, n, fn):
    out = [None] * len(s)
    for i in range(len(s)):
        if i >= n - 1:
            w = s[i - n + 1:i + 1]
            if all(v is not None for v in w): out[i] = fn(w)
    return out

def last(s): return s[-1] if s else None
def at(s, back): return s[-1 - back] if len(s) > back else None

def rising_consec(s, n):
    """連續 n 日上升：最近 n 個交易日每一天都比前一天高。資料不足回 None。"""
    if len(s) < n + 1: return None
    w = s[-n - 1:]
    if any(v is None for v in w): return None
    return all(w[i] > w[i - 1] for i in range(1, len(w)))

def falling_consec(s, n):
    if len(s) < n + 1: return None
    w = s[-n - 1:]
    if any(v is None for v in w): return None
    return all(w[i] < w[i - 1] for i in range(1, len(w)))

def rising(s):
    if len(s) < 2 or s[-1] is None or s[-2] is None: return None
    return s[-1] > s[-2]

def falling(s):
    if len(s) < 2 or s[-1] is None or s[-2] is None: return None
    return s[-1] < s[-2]

def tangle(days, a, b):
    """N日糾結%：最近 days 日，每日 |A-B|/B*100 的最大值。"""
    if len(a) < days or len(b) < days: return None
    vals = []
    for x, y in zip(a[-days:], b[-days:]):
        if x is None or y is None or y == 0: return None
        vals.append(abs(x - y) / abs(y) * 100)
    return max(vals)

def count_gt(days, a, b):
    if len(a) < days or len(b) < days: return None
    c = 0
    for x, y in zip(a[-days:], b[-days:]):
        if x is None or y is None: return None
        if x > y: c += 1
    return c

def all_of(*vals):
    if any(v is None for v in vals): return None
    return all(vals)

def cmp_ok(v, cond):
    return None if v is None else cond(v)

# ---------- 股票清單 ----------
def pick(row, keys):
    for t in keys:
        for k in row:
            if t in k: return row[k]
    return None

def universe():
    stocks = {}
    # 上市
    try:
        rows = fetch_json("https://openapi.twse.com.tw/v1/opendata/t187ap03_L")
        for r in rows:
            code = str(pick(r, ["公司代號"]) or "").strip()
            if re.fullmatch(r"[1-9]\d{3}", code):
                stocks[code] = {"code": code, "name": str(pick(r, ["公司簡稱", "公司名稱"]) or code).strip(),
                                "market": "上市", "shares": num(pick(r, ["已發行普通股數", "發行股數"]))}
    except Exception as e:
        print("TWSE 清單失敗:", e, file=sys.stderr)
    # 上櫃
    for url in ("https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O",):
        try:
            rows = fetch_json(url)
            for r in rows:
                code = str(pick(r, ["公司代號", "SecuritiesCompanyCode", "Code"]) or "").strip()
                if re.fullmatch(r"[1-9]\d{3}", code) and code not in stocks:
                    stocks[code] = {"code": code,
                                    "name": str(pick(r, ["公司簡稱", "公司名稱", "CompanyName", "Name"]) or code).strip(),
                                    "market": "上櫃", "shares": num(pick(r, ["已發行普通股數", "發行股數", "Shares"]))}
            break
        except Exception as e:
            print("TPEx 清單失敗:", e, file=sys.stderr)
    # 上櫃簡稱（公司資料只有全名時用行情檔簡稱覆蓋，失敗就用全名）
    try:
        for r in fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes", tries=1, timeout=15):
            code = str(r.get("SecuritiesCompanyCode") or "").strip()
            if code in stocks and r.get("CompanyName"):
                stocks[code]["name"] = str(r["CompanyName"]).strip()
    except Exception:
        pass
    return stocks

# ---------- Yahoo 日線 ----------
def fetch_chart(st):
    suf = ".TW" if st["market"] == "上市" else ".TWO"
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{st['code']}{suf}"
           "?range=2y&interval=1d&events=div,splits")
    d = fetch_json(url)
    res = d["chart"]["result"][0]
    ts = res["timestamp"]; q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    rows = []
    for i, t in enumerate(ts):
        c = q["close"][i]
        if c is None: continue
        date = (datetime.datetime.utcfromtimestamp(t) + datetime.timedelta(hours=8)).strftime("%Y-%m-%d")
        rows.append({"date": date, "o": q["open"][i], "h": q["high"][i], "l": q["low"][i],
                     "c": c, "adj": (adj[i] if adj and adj[i] is not None else c),
                     "v": q["volume"][i] or 0})
    rows.sort(key=lambda r: r["date"])
    # 去重（同日取最後）
    ded = {}
    for r in rows: ded[r["date"]] = r
    return [ded[k] for k in sorted(ded)]

# ---------- 每日公開報表（融資/法人/外資/成交筆數） ----------
def weekdays_back(cal_days):
    out = []; d = datetime.date.today()
    while len(out) < cal_days:
        if d.weekday() < 5: out.append(d)
        d -= datetime.timedelta(days=1)
    return out

def roc(d): return f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"

def twse_table(url):
    """回傳 (fields, data rows)；找不到回 (None, [])。"""
    try: d = fetch_json(url, tries=2)
    except Exception: return None, []
    if isinstance(d, dict) and d.get("stat") not in (None, "OK"): return None, []
    tables = d.get("tables") if isinstance(d, dict) else None
    if tables:
        best = None
        for t in tables:
            if t.get("data") and t.get("fields"):
                if best is None or len(t["data"]) > len(best[1]): best = (t["fields"], t["data"])
        return best or (None, [])
    if isinstance(d, dict) and d.get("data"):
        return d.get("fields"), d["data"]
    return None, []

def col(fields, *names):
    if not fields: return None
    for i, f in enumerate(fields):
        if any(n in str(f) for n in names): return i
    return None

def fetch_extra(cal_margin=175, cal_inst=90, cal_txn=55, cal_foreign=25, delay=0.15):
    """extra[code][date] = {margin, short, margin_limit, trust, foreign, txn, value}（張/股）"""
    extra = {}
    def put(code, date, **kw):
        if not re.fullmatch(r"[1-9]\d{3}", code or ""): return
        extra.setdefault(code, {}).setdefault(date, {}).update(
            {k: v for k, v in kw.items() if v is not None})
    # TWSE 融資融券
    for d in weekdays_back(cal_margin):
        ds = d.strftime("%Y%m%d"); iso = d.isoformat()
        f, rows = twse_table(f"https://www.twse.com.tw/exchangeReport/MI_MARGN?response=json&date={ds}&selectType=ALL")
        if rows:
            # 欄位：代號 名稱 融資買進 融資賣出 現金償還 融資前日餘額 融資今日餘額 融資限額 融券買進 融券賣出 現券償還 融券前日餘額 融券今日餘額 融券限額 資券相抵 備註
            for r in rows:
                if len(r) >= 14:
                    put(str(r[0]).strip(), iso, margin=num(r[6]), margin_limit=num(r[7]), short=num(r[12]))
        # TPEx 融資融券
        try:
            j = fetch_json(f"https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php?l=zh-tw&d={roc(d)}&s=0,asc,0", tries=1, timeout=12)
            for r in (j.get("aaData") or j.get("data") or []):
                if len(r) >= 14:
                    put(str(r[0]).strip(), iso, margin=num(r[6]), margin_limit=num(r[7]), short=num(r[12]))
        except Exception: pass
        time.sleep(delay)
    # TWSE 三大法人（投信買賣超股數）+ TPEx
    for d in weekdays_back(cal_inst):
        ds = d.strftime("%Y%m%d"); iso = d.isoformat()
        f, rows = twse_table(f"https://www.twse.com.tw/fund/T86?response=json&date={ds}&selectType=ALLBUT0999")
        if rows and f:
            ci = col(f, "證券代號"); ti = col(f, "投信買賣超股數")
            if ci is not None and ti is not None:
                for r in rows: put(str(r[ci]).strip(), iso, trust=(num(r[ti]) or 0) / 1000)
        time.sleep(delay)
    # TWSE 外資持股股數
    for d in weekdays_back(cal_foreign):
        ds = d.strftime("%Y%m%d"); iso = d.isoformat()
        f, rows = twse_table(f"https://www.twse.com.tw/fund/MI_QFIIS?response=json&date={ds}&selectType=ALLBUT0999")
        if rows and f:
            ci = col(f, "證券代號")
            fi = col(f, "全體外資及陸資持有股數", "持有股數", "持股股數")
            if ci is not None and fi is not None:
                for r in rows: put(str(r[ci]).strip(), iso, foreign=(num(r[fi]) or 0) / 1000)
        time.sleep(delay)
    # 成交筆數/成交值 TWSE MI_INDEX + TPEx 每日收盤行情
    for d in weekdays_back(cal_txn):
        ds = d.strftime("%Y%m%d"); iso = d.isoformat()
        try:
            j = fetch_json(f"https://www.twse.com.tw/exchangeReport/MI_INDEX?response=json&date={ds}&type=ALLBUT0999", tries=2)
            for t in (j.get("tables") or []):
                f = t.get("fields") or []
                ci, ti, vi = col(f, "證券代號"), col(f, "成交筆數"), col(f, "成交金額")
                if ci is not None and ti is not None:
                    for r in t.get("data") or []:
                        put(str(r[ci]).strip(), iso, txn=num(r[ti]), value=num(r[vi]) if vi is not None else None)
        except Exception: pass
        try:
            j = fetch_json(f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={roc(d)}&s=0,asc,0", tries=1, timeout=12)
            for r in (j.get("aaData") or j.get("data") or []):
                # 代號 名稱 收盤 漲跌 開盤 最高 最低 成交股數 成交金額 成交筆數 ...
                if len(r) >= 10:
                    put(str(r[0]).strip(), iso, txn=num(r[9]), value=num(r[8]))
        except Exception: pass
        time.sleep(delay)
    return extra

# ---------- 指標與49條條件 ----------
class Ind:
    def __init__(self, st, bars, extra):
        self.st = st; self.bars = bars
        self.dates = [b["date"] for b in bars]
        self.c = [b["adj"] for b in bars]          # 還原收盤（均線/新高低用）
        self.raw_c = [b["c"] for b in bars]
        self.h = [b["h"] for b in bars]; self.l = [b["l"] for b in bars]
        self.vol = [b["v"] / 1000 for b in bars]   # 張
        shares = st.get("shares")
        self.capital = shares * 10 / 1e8 if shares else None  # 股本(億)
        self.turn = [(v * 1000 / shares * 100) if shares else None for v in self.vol]  # 週轉率%
        self.ma = {n: sma(self.c, n) for n in (5, 10, 20, 60, 120, 200)}
        self.vma = {n: sma(self.vol, n) for n in (5, 20, 200)}
        ex = extra.get(st["code"], {})
        def series(key):
            return [ex.get(d, {}).get(key) for d in self.dates]
        self.margin = series("margin"); self.short = series("short")
        self.margin_limit = series("margin_limit")
        self.trust = series("trust"); self.foreign = series("foreign")
        txn = series("txn")
        self.avg_txn = [(v / t) if (t and v is not None) else None for v, t in zip(self.vol, txn)]
        self.avg_txn_ma20 = sma(self.avg_txn, 20)
        val = series("value")
        self.value = [(val[i] if val[i] is not None else self.raw_c[i] * self.vol[i] * 1000)
                      for i in range(len(bars))]  # 成交值（元），缺值以收盤×量估算
        self.value_ma20 = sma(self.value, 20)
    def bias(self, n):
        m = last(self.ma[n])
        return None if m in (None, 0) else (self.c[-1] - m) / m * 100
    def bias_series(self, n):
        return [None if (m in (None, 0)) else (c - m) / m * 100 for c, m in zip(self.c, self.ma[n])]

def evaluate(x: Ind):
    """回傳 {條件id: True/False/None(資料不足)}，公式照照片原文。"""
    c, h, vol, ma, vma = x.c, x.h, x.vol, x.ma, x.vma
    cap = x.capital
    R = {}
    def mx(s, n): return last(roll(s, n, max))
    def mn(s, n): return last(roll(s, n, min))
    def eq(a, b): return None if (a is None or b is None) else abs(a - b) < 1e-9
    R[1] = all_of(eq(mx(c,3), mx(c,20)), rising_consec(ma[200],10), cmp_ok(x.bias(200), lambda v: v < 20))
    R[2] = all_of(cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9), cmp_ok(tangle(10,ma[20],ma[60]), lambda v: v<10),
                  cmp_ok(tangle(10,ma[60],ma[120]), lambda v: v<10), rising_consec(ma[200],10))
    R[3] = all_of(cmp_ok(tangle(10,ma[5],ma[20]), lambda v: v<15), cmp_ok(mx(c,20), lambda v: c[-1]>v*0.9),
                  cmp_ok(mn(c,20), lambda v: c[-1]<=v*1.1), cmp_ok(last(vma[5]), lambda v: vol[-1]>v),
                  rising_consec(ma[20],3), eq(c[-1], mx(c,3)))
    mg, sh = x.margin, x.short
    R[4] = all_of(falling(ma[20]), falling(ma[60]),
                  cmp_ok(last(ma[20]), lambda v: v*0.97 < c[-1] < v*1.03),
                  vol[-1] < vol[-2] if len(vol)>1 else None,
                  cmp_ok(mx(mg,60), lambda v: (at(mg,1) is not None and at(mg,1) > v*0.9)) if at(mg,1) is not None else None)
    R[5] = all_of(eq(mn(c,5), mn(c,60)),
                  cmp_ok(mx(mg,60), lambda v: at(mg,1) > v*0.85) if at(mg,1) is not None else None)
    R[6] = all_of(cmp_ok(last(ma[20]), lambda v: c[-1] < v), cmp_ok(x.bias(20), lambda v: v < -20),
                  cmp_ok(mx(mg,60), lambda v: at(mg,1) < v*0.8) if at(mg,1) is not None else None)
    R[7] = all_of(cmp_ok(mx(x.trust,60), lambda v: cap is not None and v/(cap*10000) > 0.1) if cap else None,
                  cmp_ok(mx(c,60), lambda v: c[-1] < v*0.9))
    R[8] = all_of(cmp_ok(last(ma[5]), lambda v: c[-1]>v), cmp_ok(last(ma[20]), lambda v: c[-1]>v),
                  cmp_ok(last(ma[60]), lambda v: c[-1]>v),
                  (None if mn(c,20) is None or mn(ma[20],20) is None else mn(c,20) < mn(ma[20],20)),
                  vol[-1] > 500, cmp_ok(last(ma[200]), lambda v: c[-1] < v*1.4), rising_consec(ma[200],10))
    R[9] = all_of(eq(c[-1], mx(h,60)), cmp_ok(last(vma[20]), lambda v: vol[-1] > v*2))
    R[10] = all_of(eq(c[-1], mx(c,60)),
                   (at(mg,1)/at(x.margin_limit,1) < 0.5) if (at(mg,1) is not None and at(x.margin_limit,1)) else None)
    R[11] = all_of(cmp_ok(tangle(10,ma[20],ma[60]), lambda v: v<20), cmp_ok(tangle(10,ma[60],ma[200]), lambda v: v<20),
                   rising_consec(ma[60],10), rising_consec(ma[200],10),
                   cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9),
                   cmp_ok(last(x.turn), lambda v: v > 5))  # 成交張數÷股本(億)÷100＝週轉率%
    R[12] = all_of(cmp_ok(tangle(10,ma[5],ma[10]), lambda v: v<10), cmp_ok(tangle(10,ma[10],ma[20]), lambda v: v<10),
                   cmp_ok(tangle(10,ma[20],ma[60]), lambda v: v<10), cmp_ok(tangle(10,ma[60],ma[120]), lambda v: v<10),
                   cmp_ok(tangle(10,ma[5],ma[200]), lambda v: v<15),
                   cmp_ok(last(sma(x.turn,20)), lambda v: v < 10))  # 20日均量＜股本(億)×1000張 ⇔ 均週轉率＜10%
    R[13] = all_of(eq(c[-1], mx(c,20)), rising(vma[20]), rising(ma[20]))
    R[14] = all_of(eq(mn(c,2), mn(c,60)),
                   cmp_ok(mx(c,20), lambda v: at(c,3) > v*0.9) if at(c,3) is not None else None,
                   cmp_ok(last(vma[20]), lambda v: vol[-1] > v*2))
    R[15] = all_of(eq(mx(c,3), mx(c,20)),
                   (None if mn(c,10) is None or mn(c,30) is None else mn(c,10) > mn(c,30)),
                   cmp_ok(mn(c,20), lambda v: c[-1] < v*1.2))
    R[16] = eq(mx(c,3), mx(c,60))
    R[17] = eq(mn(c,3), mn(c,60))
    R[18] = all_of(eq(c[-1], h[-1]),
                   cmp_ok(last(x.turn), lambda v: v > 3),
                   cmp_ok(last(ma[20]), lambda v: mn(c,3) > v*0.95 and mn(c,3) < v*1.1) if mn(c,3) is not None else None,
                   (cap < 20) if cap else None)
    R[19] = all_of(cmp_ok(tangle(10,ma[5],ma[20]), lambda v: v<10), cmp_ok(tangle(10,ma[20],ma[60]), lambda v: v<10),
                   eq(c[-1], mx(c,20)), cmp_ok(last(vma[20]), lambda v: vol[-1] > v*3), eq(c[-1], h[-1]))
    R[20] = eq(mx(c,3), mx(c,20))
    R[21] = eq(mn(c,3), mn(c,60))
    atx, atxma = x.avg_txn, x.avg_txn_ma20
    def consec_gt(a, b, n):
        if len(a) < n: return None
        pairs = list(zip(a[-n:], b[-n:]))
        if any(p is None or q is None for p, q in pairs): return None
        return all(p > q for p, q in pairs)
    def consec_lt(a, b, n):
        if len(a) < n: return None
        pairs = list(zip(a[-n:], b[-n:]))
        if any(p is None or q is None for p, q in pairs): return None
        return all(p < q for p, q in pairs)
    R[22] = all_of(consec_gt(atx, atxma, 3), consec_lt(vol, vma[20], 3))
    R[23] = all_of(eq(mn(c,3), mn(c,20)), cmp_ok(mx(x.turn,20), lambda v: v > 7))
    R[24] = all_of(eq(mn(c,5), mn(c,60)),
                   cmp_ok(mx(sh,60), lambda v: at(sh,1) > v*0.85) if at(sh,1) is not None else None,
                   (at(sh,1) > 500) if at(sh,1) is not None else None)
    R[25] = all_of(cmp_ok(count_gt(10, atx, atxma), lambda v: v > 5), rising_consec(atxma,5),
                   cmp_ok(tangle(3,ma[5],ma[20]), lambda v: v<5))
    R[26] = all_of(eq(c[-1], mx(c,20)), rising_consec(vma[20],3), eq(mx(mg,3), mx(mg,20)),
                   cmp_ok(count_gt(5, atx, atxma), lambda v: v > 3),
                   (at(mg,1) > 0) if at(mg,1) is not None else None)
    R[27] = all_of(cmp_ok(count_gt(10, atx, atxma), lambda v: v > 6),
                   rising_consec(ma[20],3), rising_consec(vma[20],3))
    R[28] = all_of(eq(mn(c,5), mn(c,20)),
                   cmp_ok(mx(sh,20), lambda v: at(sh,1) > v*0.85) if at(sh,1) is not None else None,
                   cmp_ok(last(vma[20]), lambda v: at(sh,1) > v*0.2) if at(sh,1) is not None else None)
    R[29] = all_of(cmp_ok(tangle(5,ma[5],ma[10]), lambda v: v<5), cmp_ok(tangle(5,ma[10],ma[20]), lambda v: v<5),
                   eq(mn(c,3), mn(c,20)), cmp_ok(last(vma[20]), lambda v: vol[-1] > v*2))
    R[30] = all_of(rising_consec(ma[200],10),
                   (None if None in (last(ma[20]),last(ma[60]),last(ma[120])) else last(ma[20])>last(ma[60])>last(ma[120])),
                   rising_consec(vma[20],3),
                   cmp_ok(mx(mg,60), lambda v: last(mg) > v*0.9) if last(mg) is not None else None)
    R[31] = all_of(cmp_ok(mx(c,120), lambda v: c[-1] > v*0.9),
                   cmp_ok(mx(mg,120), lambda v: at(mg,1) >= v*0.9) if at(mg,1) is not None else None,
                   rising(ma[120]),
                   (None if mx(c,20) is None or mx(c,120) is None else mx(c,20) >= mx(c,120)*0.9),
                   rising_consec(vma[20],5))
    R[32] = all_of(cmp_ok(mx(x.turn,200), lambda v: v > 7), rising_consec(vma[200],20),
                   cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9))
    R[33] = all_of(cmp_ok(last(ma[5]), lambda v: v <= c[-1] < v*1.03), rising_consec(ma[20],5),
                   rising_consec(ma[60],3), rising(ma[5]), rising_consec(vma[20],3), vol[-1] > 1000)
    R[34] = all_of(falling(ma[120]), falling_consec(ma[60],10),
                   (None if None in (last(ma[5]),last(ma[20])) else last(ma[5]) < last(ma[20])),
                   cmp_ok(mx(x.turn,120), lambda v: v > 5))
    R[35] = all_of(cmp_ok(mn(x.bias_series(60),3), lambda v: v < -25),
                   cmp_ok(mx(mg,60), lambda v: last(mg) < v*0.6) if last(mg) is not None else None,
                   (last(x.foreign) > at(x.foreign,10)) if (last(x.foreign) is not None and at(x.foreign,10) is not None) else None,
                   vol[-1] >= 1000)
    R[36] = all_of(cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9), cmp_ok(last(ma[200]), lambda v: c[-1]>v),
                   cmp_ok(last(ma[5]), lambda v: c[-1]>v), cmp_ok(last(sma(x.turn,5)), lambda v: v > 5),
                   rising_consec(vma[20],3))
    R[37] = all_of(eq(mn(c,3), mn(c,20)), cmp_ok(last(vma[5]), lambda v: vol[-1] < v))
    R[38] = all_of((c[-2] >= ma[5][-2] and c[-1] < ma[5][-1]) if (len(c)>1 and ma[5][-1] is not None and ma[5][-2] is not None) else None,
                   cmp_ok(last(vma[20]), lambda v: vol[-1] < v))
    R[39] = all_of((None if mx(c,10) is None or mx(c,200) is None else mx(c,10) > mx(c,200)*0.95),
                   rising_consec(ma[20],3), cmp_ok(last(vma[5]), lambda v: vol[-1] if False else v > 1000),
                   rising_consec(ma[200],5), cmp_ok(last(ma[5]), lambda v: c[-1]>v))
    R[40] = all_of(rising_consec(ma[20],3), rising_consec(ma[200],10), rising_consec(vma[20],3),
                   cmp_ok(last(ma[20]), lambda v: c[-1]>v), cmp_ok(last(vma[5]), lambda v: vol[-1] < v))
    R[41] = all_of(cmp_ok(last(ma[5]), lambda v: c[-1]>v), cmp_ok(last(ma[20]), lambda v: c[-1]>v),
                   cmp_ok(last(ma[60]), lambda v: c[-1]>v), rising_consec(ma[120],3),
                   cmp_ok(last(x.turn), lambda v: v < 1), vol[-1] > 500,
                   (None if mx(h,5) is None or mx(h,60) is None else mx(h,5) > mx(h,60)*0.9))
    R[42] = all_of(cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9), cmp_ok(mn(vol,200), lambda v: v < 100),
                   cmp_ok(last(vma[5]), lambda v: v > 500))
    R[43] = all_of(*[cmp_ok(last(ma[n]), lambda v: c[-1]>v) for n in (5,20,60,120)],
                   (None if None in (last(ma[5]),last(ma[200])) or last(ma[200])==0
                    else (last(ma[5])-last(ma[200]))/last(ma[200])*100 < 30),
                   rising_consec(ma[200],10), rising_consec(vma[20],10))
    R[44] = all_of(cmp_ok(mx(c,200), lambda v: c[-1] > v*0.9),
                   (None if None in (last(ma[20]),last(ma[60]),last(ma[200])) else last(ma[20])>last(ma[60])>last(ma[200])),
                   rising_consec(ma[200],20), cmp_ok(last(sma(x.turn,20)), lambda v: v > 10))
    R[45] = all_of(rising_consec(ma[200],10),
                   (None if None in (last(ma[60]),last(ma[200])) else last(ma[60]) > last(ma[200])),
                   cmp_ok(last(ma[60]), lambda v: c[-1] < v), cmp_ok(last(ma[5]), lambda v: c[-1] > v),
                   rising(ma[5]))
    R[46] = all_of((None if mx(vma[20],10) is None or mx(vma[20],200) is None else mx(vma[20],10) > mx(vma[20],200)*0.9),
                   rising_consec(ma[200],10),
                   (None if None in (last(vma[5]),last(vma[20])) else last(vma[5]) > last(vma[20])),
                   (None if mx(ma[20],20) is None or mx(ma[20],200) is None else mx(ma[20],20) > mx(ma[20],200)*0.9))
    R[47] = all_of(rising(ma[120]), falling(ma[200]),
                   (None if None in (last(ma[120]),last(ma[200])) else last(ma[120]) > last(ma[200])),
                   cmp_ok(last(ma[60]), lambda v: c[-1] > v))
    R[48] = all_of((None if mx(x.value_ma20,5) is None or mx(x.value_ma20,200) is None
                    else mx(x.value_ma20,5) >= mx(x.value_ma20,200)*0.999999),
                   rising_consec(ma[200],10),
                   (None if None in (last(ma[60]),last(ma[120])) else last(ma[60]) >= last(ma[120])),
                   cmp_ok(last(ma[20]), lambda v: c[-1] >= v))
    R[49] = (None if mx(x.value,120) is None else x.value[-1] >= mx(x.value,120)*0.999999)
    return R

# ---------- 主流程 ----------
def r2(v): return None if v is None else round(v, 2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", help="只跑這些代號（逗號分隔，測試用）")
    ap.add_argument("--limit", type=int, help="只跑前 N 檔（測試用）")
    ap.add_argument("--extra-scale", type=float, default=1.0, help="公開報表抓取期間縮放（測試用）")
    ap.add_argument("--output", default="data.json")
    ap.add_argument("--stocks-dir", default="stocks")
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()

    stocks = universe()
    if not stocks:
        print("股票清單抓取失敗，中止（保留舊 data.json）", file=sys.stderr); sys.exit(1)
    if a.codes:
        want = [c.strip() for c in a.codes.split(",")]
        stocks = {c: stocks[c] for c in want if c in stocks}
    items = list(stocks.values())
    if a.limit: items = items[:a.limit]
    print(f"股票 {len(items)} 檔，抓日線中…")

    bars_map, failed = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(fetch_chart, st): st for st in items}
        for fut in concurrent.futures.as_completed(futs):
            st = futs[fut]
            try: bars_map[st["code"]] = fut.result()
            except Exception as e:
                failed.append(st["code"]); print("日線失敗", st["code"], e, file=sys.stderr)
    if not bars_map:
        print("日線全數失敗，中止", file=sys.stderr); sys.exit(1)
    # 資料日期取「最常見的最後一根K線日期」，不能取最大值：
    # Yahoo 各檔更新時間不一，少數檔先更新到當天時，取最大值會把
    # 其餘還停在前一交易日的股票全部誤判資料不足（2026-12-17 實測只剩7檔）。
    from collections import Counter
    last_dates = Counter(b[-1]["date"] for b in bars_map.values() if b)
    asof = last_dates.most_common(1)[0][0]
    print("資料日期", asof, "成功", len(bars_map), "失敗", len(failed),
          "最後K線日期分布", dict(sorted(last_dates.items())[-5:]))

    s = a.extra_scale
    extra = fetch_extra(int(175*s) or 1, int(90*s) or 1, int(55*s) or 1, int(25*s) or 1)
    print("公開報表股票數", len(extra))

    os.makedirs(a.stocks_dir, exist_ok=True)
    lists = {i: [] for i in SCREEN_IDS}
    insufficient = {i: 0 for i in SCREEN_IDS}
    evaluated = {i: 0 for i in SCREEN_IDS}
    multi_map = {}
    asof_date = datetime.date.fromisoformat(asof)
    for st in items:
        bars = bars_map.get(st["code"])
        if bars:
            # 截到資料日期為止（少數檔已有更新的盤中/次日K線不採用，維持全市場同一基準日）
            bars = [b for b in bars if b["date"] <= asof]
        # 容許最後K線落後資料日期數天（Yahoo更新延遲、停牌、假日差異），
        # 用該股最新一根K線評估；落後超過10天才視為資料不足。
        if (not bars or len(bars) < 60
                or (asof_date - datetime.date.fromisoformat(bars[-1]["date"])).days > 10):
            for i in SCREEN_IDS: insufficient[i] += 1
            continue
        x = Ind(st, bars, extra)
        res = evaluate(x)
        chg = (x.raw_c[-1]/x.raw_c[-2]-1)*100 if len(x.raw_c) > 1 and x.raw_c[-2] else 0
        entry = {"code": st["code"], "name": st["name"], "market": st["market"],
                 "close": r2(x.raw_c[-1]), "changePct": r2(chg), "turnoverPct": r2(last(x.turn))}
        hit = []
        for i in SCREEN_IDS:
            if res.get(i) is None: insufficient[i] += 1
            else:
                evaluated[i] += 1
                if res[i]: lists[i].append(entry); hit.append(i)
        if len(hit) >= 2:
            multi_map[st["code"]] = dict(entry, conditions="、".join(f"第{i}條" for i in hit),
                                          _n=len(hit))
        # 個股檔（近2年）
        def arr(s, nd=2): return [None if v is None else round(v, nd) for v in s]
        foreign_pct = [None if (f is None or not st.get("shares")) else round(f*1000/st["shares"]*100, 2)
                       for f in x.foreign]
        sd = {"code": st["code"], "name": st["name"], "market": st["market"], "asOf": asof,
              "dates": x.dates, "o": arr([b["o"] for b in bars]), "h": arr(x.h), "l": arr(x.l),
              "c": arr(x.raw_c), "adj": arr(x.c, 3), "vol": arr(x.vol, 0), "turn": arr(x.turn),
              "margin": arr(x.margin, 0), "short": arr(x.short, 0),
              "foreignPct": foreign_pct, "avgTxn": arr(x.avg_txn)}
        with open(os.path.join(a.stocks_dir, st["code"] + ".json"), "w", encoding="utf-8") as fh:
            json.dump(sd, fh, ensure_ascii=False, separators=(",", ":"))

    multi = sorted(multi_map.values(), key=lambda e: (-e["_n"], -(e["turnoverPct"] or 0)))
    for e in multi: e.pop("_n", None)
    cond_by_id = {c["id"]: c for c in CONDITIONS}
    out_lists = []
    for i in SCREEN_IDS:
        note = f"評估 {evaluated[i]} 檔、資料不足 {insufficient[i]} 檔" if insufficient[i] else ""
        out_lists.append({"id": i, "name": cond_by_id[i]["name"], "stocks": lists[i], "note": note})
    note = (f"自動更新版：GitHub Actions 每週一至週五台灣時間22:00自動更新49條條件名單與個股資料。"
            f"日線成功 {len(bars_map)} 檔、失敗 {len(failed)} 檔。"
            "融資融券/投信/外資持股/成交筆數為 TWSE、TPEx 免費公開報表，抓不到的股票該條件標資料不足（見各條件註記）；"
            "借券賣出與大股東持股無免費逐日公開資料，個股頁該區塊標示資料不足。"
            "成交值缺值時以收盤價×成交量估算。本頁僅呈現篩選結果，不構成買賣建議。")
    data = {"title": "台股選股程式", "dataAsOf": asof, "note": note,
            "conditions": CONDITIONS, "multi": multi, "lists": out_lists}
    with open(a.output, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print("完成", a.output, "多條符合", len(multi),
          {i: len(lists[i]) for i in (11, 12, 45, 46, 48)})

if __name__ == "__main__":
    main()
