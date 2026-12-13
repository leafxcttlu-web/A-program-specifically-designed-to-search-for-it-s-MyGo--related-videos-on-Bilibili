# -*- coding: utf-8 -*-
"""B站 mygo 增量抓取器（按天切窗 + 自动二分 + 标签硬过滤 + 断点续跑）

口径（沿用《实施说明》硬性要求）：
  1) 只按【标签】命中企划词，绝不用标题命中代替。
  2) 输出列：视频名字, bv号, 发布时间, 作者名称, 标签, 简介
  3) CSV 用 UTF-8-SIG（Excel 双击不乱码）。

窗口：顶层按天；单日某词仍超安全线则对半切到小时（datetime 粒度，可切秒）。
风控：请求间隔 0.7s；-412/-509 指数退避，连续多次放弃该子窗并记日志。
"""
import csv, json, os, re, sys, time
from datetime import datetime, timedelta
from bilibili_api import search, sync, video
import bilibili_api.search as _search_mod

# ---- 时间粒度补丁：库原生只接受到"天"，这里补到时分秒 ----
_FMTS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d")
def _to_timestamps(time_start, time_end):
    out = []
    for s in (time_start, time_end):
        p = None
        for f in _FMTS:
            try: p = datetime.strptime(s, f); break
            except ValueError: continue
        if p is None: raise ValueError("时间格式错误: %s" % s)
        out.append(int(p.timestamp()))
    if out[0] >= out[1]: raise ValueError("起始必须早于结束")
    return out[0], out[1]
_search_mod.to_timestamps = _to_timestamps

# ==================== 配置 ====================
SEARCH_KWS = ["mygo", "Ave Mujica", "CRYCHIC", "迷途之子", "颂乐人偶", "sumimi"]
# 标签硬过滤：任一项去空格转小写后含下列子串即命中（与既有库 100% 含 mygo 同口径，再加企划词覆盖）
TAG_HITS = ["mygo", "mujica", "ムージカ", "crychic", "sumimi", "迷途之子", "颂乐人偶", "母鸡卡"]
PAGE_SIZE = 50
SAFE_TOTAL = 950
MAX_PAGE = 20
REQ_GAP = 0.7
MIN_WINDOW_SEC = 3600
HEADER = ["视频名字", "bv号", "发布时间", "作者名称", "标签", "简介"]
HTML_RE = re.compile(r"<[^>]+>")
HERE = os.path.dirname(os.path.abspath(__file__))

_args = sys.argv[1:]
DATE_START = _args[0] if len(_args) > 0 else "2026-11-29"
DATE_END = _args[1] if len(_args) > 1 else "2026-12-11"
OUT_CSV = _args[2] if len(_args) > 2 else "mygo_inc_1129_1211.csv"
if not os.path.isabs(OUT_CSV): OUT_CSV = os.path.join(HERE, OUT_CSV)
DONE = OUT_CSV + ".done.txt"

seen, rows, done_keys = set(), [], set()
req_count = limit_hits = last_gap = 0

def clean(t): return HTML_RE.sub("", str(t or "")).strip()
def fmt(ts):
    try: return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception: return ""
def to_dt(s):
    for f in _FMTS:
        try: return datetime.strptime(s, f)
        except ValueError: continue
    raise ValueError("时间格式错误: %s" % s)
def dts(dt): return dt.strftime("%Y-%m-%d %H:%M:%S")

def throttle():
    global last_gap
    w = REQ_GAP - (time.time() - last_gap)
    if w > 0: time.sleep(w)
    last_gap = time.time()

def one_page(kw, a, b, page):
    global req_count, limit_hits
    ta, tb = dts(a), dts(b)
    for attempt in range(1, 5):
        throttle(); req_count += 1
        try:
            r = sync(search.search_by_type(keyword=kw, search_type=search.SearchObjectType.VIDEO,
                    order_type=search.OrderVideo.PUBDATE, page=page, page_size=PAGE_SIZE,
                    time_start=ta, time_end=tb))
            limit_hits = 0; return (r or {}).get("result") or []
        except Exception as err:
            code = getattr(err, "code", None)
            if code in (-412, -509, 412, 509):
                limit_hits += 1; back = min(20 * limit_hits, 120)
                print("\n  限流 code=%s 退避 %ds" % (code, back), flush=True); time.sleep(back)
                if limit_hits >= 6:
                    print("  连续限流过多，放弃本窗 %s %s" % (kw, (ta, tb)), flush=True); return None
                continue
            if attempt == 4:
                print("\n  请求失败 %s %s" % (type(err).__name__, str(err)[:60]), flush=True); return None
            time.sleep(3)
    return None

def total_count(kw, a, b):
    global req_count
    ta, tb = dts(a), dts(b)
    for _ in range(4):
        throttle(); req_count += 1
        try:
            r = sync(search.search_by_type(keyword=kw, search_type=search.SearchObjectType.VIDEO,
                    order_type=search.OrderVideo.PUBDATE, page=1, page_size=1,
                    time_start=ta, time_end=tb))
            return int((r or {}).get("numResults") or 0)
        except Exception: time.sleep(4)
    return -1

def tags_from_result(it):
    raw = it.get("tag") or it.get("tags") or ""
    if isinstance(raw, list):
        return [str(t.get("tag_name") if isinstance(t, dict) else t) for t in raw]
    return [t.strip() for t in str(raw).replace("，", ",").split(",") if t.strip()]
def tags_from_page(bvid):
    try: tg = sync(video.Video(bvid=bvid).get_tags())
    except Exception: return None
    if not isinstance(tg, list): return None
    return [str(t.get("tag_name") if isinstance(t, dict) else t) for t in tg if (t.get("tag_name") if isinstance(t, dict) else t)]
def hit(tags):
    for t in tags or []:
        s = t.lower().replace(" ", "")
        if any(h in s for h in TAG_HITS): return True
    return False

def load_state():
    if os.path.exists(DONE):
        for line in open(DONE, encoding="utf-8"):
            s = line.strip()
            if s.startswith("PAGE|"): done_keys.add(s)
            elif s and not s.startswith("#"): seen.add(s)
        print("续跑：已完成页 %d，已收录视频 %d" % (len(done_keys), len(seen)))
    if os.path.exists(OUT_CSV):
        for r in csv.reader(open(OUT_CSV, encoding="utf-8-sig", newline="")):
            if len(r) >= 2 and r[1] in seen: rows.append(r)

def mark_done(k):
    done_keys.add(k)
    with open(DONE, "a", encoding="utf-8") as f: f.write(k + "\n")
def save_csv():
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(HEADER); w.writerows(rows)
def add_row(it, tags):
    bv = clean(it.get("bvid"))
    if not bv or bv in seen: return False
    seen.add(bv)
    rows.append([clean(it.get("title")), bv, fmt(it.get("pubdate") or it.get("pubtime")),
                 clean(it.get("author") or it.get("uname")), "、".join(tags), clean(it.get("description"))])
    with open(DONE, "a", encoding="utf-8") as f: f.write(bv + "\n")
    return True

def split_windows(kw, a, b, depth=0):
    span = int((b - a).total_seconds()); n = total_count(kw, a, b)
    tag = "  " * depth + "[%s ~ %s)" % (dts(a), dts(b))
    if n < 0: print(tag + " 计数失败，跳过", flush=True); return []
    if n <= SAFE_TOTAL: return [(a, b)]
    if span <= MIN_WINDOW_SEC:
        print(tag + " 结果 %d 超安全线且已到最小粒度（可能不完整）" % n, flush=True); return [(a, b)]
    mid = a + timedelta(seconds=max(MIN_WINDOW_SEC // 2, span // 2))
    if mid >= b or mid <= a: mid = a + timedelta(seconds=span / 2.0)
    return split_windows(kw, a, mid, depth + 1) + split_windows(kw, mid, b, depth + 1)

def fetch_day(day_a, day_b, hit_total):
    day_tag = day_a.strftime("%Y-%m-%d")
    for kw in SEARCH_KWS:
        wins = split_windows(kw, day_a, day_b)
        for (a, b) in wins:
            n = total_count(kw, a, b)
            if n <= 0: continue
            pages = min(MAX_PAGE, (n + PAGE_SIZE - 1) // PAGE_SIZE)
            for p in range(1, pages + 1):
                key = "PAGE|%s|%s|%s|%d" % (kw, dts(a), dts(b), p)
                if key in done_keys: continue
                items = one_page(kw, a, b, p)
                if items is None: break
                for it in items:
                    tg = tags_from_result(it)
                    if not tg: tg = tags_from_page(clean(it.get("bvid"))) or []
                    if hit(tg) and add_row(it, tg): hit_total += 1
                print("\r[%s] %s p%d/%d 累计标签命中%d 请求%d   " %
                      (day_tag, kw, p, pages, hit_total, req_count), end="", flush=True)
                mark_done(key)
                if len(items) < PAGE_SIZE: break
        save_csv()
    return hit_total

def main():
    print("=" * 66)
    print("B站 mygo 增量抓取（按天）  %s ~ %s" % (DATE_START, DATE_END))
    print("搜索词:", SEARCH_KWS)
    print("标签命中:", TAG_HITS)
    print("输出:", OUT_CSV)
    print("=" * 66)
    load_state()
    hit_total = 0
    d = to_dt(DATE_START + " 00:00:00")
    end = to_dt(DATE_END + " 00:00:00") + timedelta(days=1)
    while d < end:
        nb = min(d + timedelta(days=1), end)
        print("\n==== 日 %s ====" % d.strftime("%Y-%m-%d"), flush=True)
        hit_total = fetch_day(d, nb, hit_total)
        d = nb
    save_csv()
    print("\n\n完成。请求 %d 次，标签命中 %d 条 → %s" % (req_count, len(rows), OUT_CSV))

if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt:
        save_csv(); print("\n已中断，结果已保存，重跑自动续接。")
