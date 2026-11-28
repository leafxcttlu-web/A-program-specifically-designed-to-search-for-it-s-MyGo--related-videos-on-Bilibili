# -*- coding: utf-8 -*-
"""B站 mygo 标签视频抓取器（自动分段版）

按视频标签筛选，而不是按标题筛选。
自动将时间跨度二分切窗，降低单次搜索结果超过接口上限而漏抓的风险。
输出 CSV 使用 UTF-8-SIG 编码；断点状态保存在 <输出文件>.done.txt。

用法：
  python fetch_mygo.py
  python fetch_mygo.py 2023-07-30 2026-11-28 mygo_all.csv
"""

import csv
import os
import re
import sys
import time
from datetime import datetime, timedelta

from bilibili_api import search, sync, video
import bilibili_api.search as _search_mod

# ==================== 时间粒度补丁 ====================
# 库自带的 to_timestamps 只接受 "YYYY-MM-DD"，窗口最小只能到 1 天。
# 这里替换成支持到小时/分钟的实现，以便高峰期继续细分时间窗。
_TIME_FMTS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d")


def _to_timestamps(time_start, time_end):
    out = []
    for s in (time_start, time_end):
        parsed = None
        for f in _TIME_FMTS:
            try:
                parsed = datetime.strptime(s, f)
                break
            except ValueError:
                continue
        if parsed is None:
            raise ValueError("时间格式错误: %s" % s)
        out.append(int(parsed.timestamp()))
    if out[0] >= out[1]:
        raise ValueError("起始时间必须早于结束时间。")
    return out[0], out[1]


_search_mod.to_timestamps = _to_timestamps

# ==================== 配置 ====================
KEYWORD = "mygo"
TAG_HIT = "mygo"            # 标签命中词（子串、忽略大小写与空格）
PAGE_SIZE = 50              # B站单页上限
SAFE_TOTAL = 950            # 超过此值继续二分，给接口上限留余量
MAX_PAGE = 20               # 接口翻页上限
REQ_GAP = 0.6               # 相邻请求最小间隔（秒）
CSV_HEADER = ["视频名字", "bv号", "发布时间", "作者名称", "标签"]
HTML_TAG_RE = re.compile(r"<[^>]+>")

HERE = os.path.dirname(os.path.abspath(__file__))

_args = sys.argv[1:]
DATE_START = _args[0] if len(_args) > 0 else "2023-07-30"
DATE_END = _args[1] if len(_args) > 1 else "2026-11-28"
OUT_CSV = _args[2] if len(_args) > 2 else "mygo_20230730_now.csv"
if not os.path.isabs(OUT_CSV):
    OUT_CSV = os.path.join(HERE, OUT_CSV)
DONE_LOG = OUT_CSV + ".done.txt"

seen_bvid = set()
rows = []
done_keys = set()
req_count = 0
limit_hits = 0


# ==================== 工具 ====================
def clean(text):
    return HTML_TAG_RE.sub("", str(text or "")).strip()


def fmt(ts):
    try:
        return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return ""


def to_dt(s):
    """解析 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS。"""
    for f in _TIME_FMTS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    raise ValueError("时间格式错误: %s" % s)


def dt_str(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def log_done(msg):
    print(msg, flush=True)


def progress(win, page, pages, kept):
    bar = ("#" * int(18 * (page / pages if pages else 1))).ljust(18, "-")
    print(f"\r[{bar}] {win} 第{page}/{pages}页  累计命中{kept}  已抓{req_count}次请求   ",
          end="", flush=True)


def throttle():
    global last_gap
    now = time.time()
    wait = REQ_GAP - (now - last_gap)
    if wait > 0:
        time.sleep(wait)
    last_gap = time.time()


last_gap = 0.0


def api_span(a, b):
    """窗口内部使用 datetime，语义为 [a, b)（右端不含）。"""
    return dt_str(a), dt_str(b)


def search_page(a, b, page):
    """抓一页搜索结果；限流时退避重试。返回 list 或 None。"""
    global req_count, limit_hits
    ts_a, ts_b = api_span(a, b)
    for attempt in range(1, 5):
        throttle()
        req_count += 1
        try:
            resp = sync(search.search_by_type(
                keyword=KEYWORD,
                search_type=search.SearchObjectType.VIDEO,
                order_type=search.OrderVideo.PUBDATE,
                page=page, page_size=PAGE_SIZE,
                time_start=ts_a, time_end=ts_b,
            ))
            limit_hits = 0
            return (resp or {}).get("result") or []
        except Exception as err:
            code = getattr(err, "code", None)
            if code in (-412, -509, 412, 509):
                limit_hits += 1
                back = min(20 * limit_hits, 120)
                print(f"\n  触发限流(code={code})，退避 {back}s 后重试", flush=True)
                time.sleep(back)
                if limit_hits >= 6:
                    print("  连续限流过多，本窗口放弃", flush=True)
                    return None
                continue
            if attempt == 4:
                print(f"\n  请求失败：{type(err).__name__} {str(err)[:60]}", flush=True)
                return None
            time.sleep(3)
    return None


def total_count(a, b):
    """取该窗口结果总数。接口返回 1000 时视为可能被封顶，需要继续细分。"""
    global req_count
    ts_a, ts_b = api_span(a, b)
    for attempt in range(4):
        throttle()
        req_count += 1
        try:
            resp = sync(search.search_by_type(
                keyword=KEYWORD,
                search_type=search.SearchObjectType.VIDEO,
                order_type=search.OrderVideo.PUBDATE,
                page=1, page_size=1, time_start=ts_a, time_end=ts_b,
            ))
            return int((resp or {}).get("numResults") or 0)
        except Exception:
            time.sleep(4)
    return -1


# ==================== 标签判定 ====================
def tags_from_result(item):
    raw = item.get("tag") or item.get("tags") or ""
    if isinstance(raw, list):
        return [str(t.get("tag_name") if isinstance(t, dict) else t) for t in raw]
    return [t.strip() for t in str(raw).replace("，", ",").split(",") if t.strip()]


def tags_from_page(bvid):
    """回退：向视频页获取标签。"""
    try:
        tags = sync(video.Video(bvid=bvid).get_tags())
    except Exception:
        return None
    if not isinstance(tags, list):
        return None
    out = []
    for t in tags:
        name = t.get("tag_name") if isinstance(t, dict) else str(t)
        if name:
            out.append(str(name))
    return out


def hits(tags):
    return any(TAG_HIT in t.lower().replace(" ", "") for t in (tags or []))


# ==================== 写入 ====================
def load_state():
    """续跑：读回已完成窗口/页与已收录 BV 号。"""
    if os.path.exists(DONE_LOG):
        with open(DONE_LOG, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("PAGE|"):
                    done_keys.add(s)
                elif s and not s.startswith("#"):
                    seen_bvid.add(s)
        print(f"续跑：已完成 {len(done_keys)} 个页面，已收录 {len(seen_bvid)} 个视频")
    if os.path.exists(OUT_CSV):
        with open(OUT_CSV, "r", encoding="utf-8-sig", newline="") as f:
            rd = csv.reader(f)
            next(rd, None)
            for r in rd:
                if len(r) >= 4 and r[1] in seen_bvid:
                    rows.append(r)


def mark_done(key):
    done_keys.add(key)
    with open(DONE_LOG, "a", encoding="utf-8") as f:
        f.write(key + "\n")


def save_csv():
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        w.writerows(rows)


def add_row(item, tags):
    bvid = clean(item.get("bvid"))
    if not bvid or bvid in seen_bvid:
        return False
    seen_bvid.add(bvid)
    title = clean(item.get("title"))
    up = clean(item.get("author") or item.get("uname"))
    pub = fmt(item.get("pubdate") or item.get("pubtime"))
    rows.append([title, bvid, pub, up, "、".join(tags)])
    with open(DONE_LOG, "a", encoding="utf-8") as f:
        f.write(bvid + "\n")
    return True


# ==================== 时间窗切分 ====================
MIN_WINDOW_SEC = 3600       # 最小窗口 1 小时；仍超限则接受并记录告警


def split_windows(a, b, depth=0):
    """把 [a,b) 递归切成结果数不超限的子窗口。"""
    span = int((b - a).total_seconds())
    n = total_count(a, b)
    tag = "  " * depth + "[%s ~ %s)" % (dt_str(a), dt_str(b))
    if n < 0:
        log_done(f"{tag} 计数失败，跳过")
        return []
    if n <= SAFE_TOTAL:
        log_done(f"{tag} 结果 {n} 条，作为一个窗口抓取")
        return [(a, b)]
    if span <= MIN_WINDOW_SEC:
        log_done(f"{tag} 结果 {n} 条已超安全线但窗口已到最小粒度，按上限抓取（可能不完整）")
        return [(a, b)]
    mid = a + timedelta(seconds=max(MIN_WINDOW_SEC // 2, span // 2))
    if mid >= b or mid <= a:
        mid = a + timedelta(seconds=span / 2.0)
    log_done(f"{tag} 结果 {n} 条超过安全线，二分")
    return split_windows(a, mid, depth + 1) + split_windows(mid, b, depth + 1)


# ==================== 主流程 ====================
def main():
    print("=" * 68)
    print("B站 mygo 标签视频抓取器（自动分段）")
    print(f"  关键词：{KEYWORD}   标签命中：包含 {TAG_HIT}")
    print(f"  时间：{DATE_START} ~ {DATE_END}")
    print(f"  输出：{OUT_CSV}")
    print("=" * 68)

    load_state()

    print("\n第 1 步：按结果数量自动切分时间窗…")
    windows = split_windows(to_dt(DATE_START + " 00:00:00"),
                            to_dt(DATE_END + " 00:00:00") + timedelta(days=1))
    print(f"\n共 {len(windows)} 个时间窗。开始逐窗抓取。\n")

    hit_total = 0
    for idx, (a, b) in enumerate(windows, 1):
        n = total_count(a, b)
        sa, sb = dt_str(a), dt_str(b)
        if n <= 0:
            log_done(f"({idx}/{len(windows)}) [{sa} ~ {sb}) 无结果，跳过")
            continue
        pages = min(MAX_PAGE, (n + PAGE_SIZE - 1) // PAGE_SIZE)
        for p in range(1, pages + 1):
            key = f"PAGE|{sa}|{sb}|{p}"
            if key in done_keys:
                continue
            items = search_page(a, b, p)
            if items is None:
                break
            for it in items:
                tags = tags_from_result(it)
                if not tags:
                    tags = tags_from_page(clean(it.get("bvid"))) or []
                if hits(tags) and add_row(it, tags):
                    hit_total += 1
            progress(f"{a}~{b}", p, pages, hit_total)
            mark_done(key)
            if len(items) < PAGE_SIZE:
                break
        save_csv()

    save_csv()
    print(f"\n\n{'=' * 68}")
    print(f"完成。请求 {req_count} 次，命中 mygo 标签 {len(rows)} 条。")
    print(f"结果文件：{OUT_CSV}")
    print("=" * 68)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        save_csv()
        print("\n已手动中断，当前结果已保存，重跑会自动续接未完成的窗口/页。")
