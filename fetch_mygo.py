# -*- coding: utf-8 -*-
"""B站 mygo 标签视频抓取器（自动分段、可恢复版）。

筛选口径：视频标签按逗号拆分后，任一标签去空格、转小写并包含 ``mygo`` 即命中。
注意：这不是标题关键词筛选。

可靠性设计：
- 自动二分时间窗，避免单窗超过搜索接口结果上限。
- 只在一个完整时间窗写入 CSV 并记录 WINDOW 完成标记。
- CSV 原子替换；断点日志只记录已完整落盘的时间窗。
- 旧版 PAGE/BV 断点会被忽略，CSV 中已有的 BV 号仍会用于去重。

用法：
  python fetch_mygo.py 2026-07-01 2026-11-28 mygo_20260701_20261128.csv
"""

import csv
import os
import re
import sys
import time
from datetime import datetime, timedelta
from typing import Iterable

from bilibili_api import search, sync, video
import bilibili_api.search as _search_mod

# ==================== 时间粒度补丁 ====================
# bilibili-api-python 的默认转换只接受日期；这里扩展到时分秒。
_TIME_FMTS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d")


def _to_timestamps(time_start, time_end):
    parsed = []
    for value in (time_start, time_end):
        for fmt in _TIME_FMTS:
            try:
                parsed.append(datetime.strptime(value, fmt))
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"时间格式错误: {value}")
    if parsed[0] >= parsed[1]:
        raise ValueError("起始时间必须早于结束时间。")
    return tuple(int(value.timestamp()) for value in parsed)


_search_mod.to_timestamps = _to_timestamps

# ==================== 配置 ====================
KEYWORD = "mygo"
TAG_HIT = "mygo"
PAGE_SIZE = 50
SAFE_TOTAL = 950
MAX_PAGE = 20
REQ_GAP = 0.6
MIN_WINDOW_SEC = 3600
CSV_HEADER = ["视频名字", "bv号", "发布时间", "作者名称", "标签"]
HTML_TAG_RE = re.compile(r"<[^>]+>")
RATE_LIMIT_CODES = {-412, -509, 412, 509}

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[1:]
DATE_START = ARGS[0] if len(ARGS) > 0 else "2023-07-30"
DATE_END = ARGS[1] if len(ARGS) > 1 else "2026-11-28"
OUT_CSV = ARGS[2] if len(ARGS) > 2 else "mygo_20230730_now.csv"
if not os.path.isabs(OUT_CSV):
    OUT_CSV = os.path.join(HERE, OUT_CSV)
DONE_LOG = OUT_CSV + ".done.txt"

seen_bvid = set()
rows = []
done_windows = set()
request_count = 0
limit_hits = 0
count_failures = 0
oversized_min_windows = 0
last_request_at = 0.0


# ==================== 通用工具 ====================
def clean(value):
    return HTML_TAG_RE.sub("", str(value or "")).strip()


def fmt_timestamp(value):
    try:
        return datetime.fromtimestamp(int(value)).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def parse_datetime(value):
    for fmt in _TIME_FMTS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    raise ValueError(f"时间格式错误: {value}")


def dt_string(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def throttle():
    """使用 monotonic 时钟控制请求间隔，避免系统时间调整影响节流。"""
    global last_request_at
    now = time.monotonic()
    delay = REQ_GAP - (now - last_request_at)
    if delay > 0:
        time.sleep(delay)
    last_request_at = time.monotonic()


def progress(window, page, pages, hit_count):
    ratio = page / pages if pages else 1
    bar = ("#" * int(18 * ratio)).ljust(18, "-")
    print(
        f"\r[{bar}] {window} 第{page}/{pages}页  累计新增命中{hit_count}  "
        f"已请求{request_count}次   ",
        end="",
        flush=True,
    )


# ==================== API 请求 ====================
def api_search(a, b, page, page_size):
    """统一执行搜索请求。异常重试策略由调用方区分。"""
    global request_count, limit_hits
    throttle()
    request_count += 1
    response = sync(search.search_by_type(
        keyword=KEYWORD,
        search_type=search.SearchObjectType.VIDEO,
        order_type=search.OrderVideo.PUBDATE,
        page=page,
        page_size=page_size,
        time_start=dt_string(a),
        time_end=dt_string(b),
    ))
    limit_hits = 0
    return response or {}


def total_count(a, b):
    """查询时间窗总数；失败返回 -1。"""
    global count_failures
    for attempt in range(1, 5):
        try:
            response = api_search(a, b, page=1, page_size=1)
            return int(response.get("numResults") or 0)
        except Exception as error:
            if attempt == 4:
                count_failures += 1
                print(f"\n  计数失败：{type(error).__name__} {str(error)[:100]}", flush=True)
                return -1
            time.sleep(4 * attempt)
    return -1


def search_page(a, b, page):
    """抓取一页；连续限流达到阈值或普通错误重试耗尽时返回 None。"""
    global limit_hits
    attempt = 0
    while attempt < 4:
        attempt += 1
        try:
            response = api_search(a, b, page=page, page_size=PAGE_SIZE)
            return response.get("result") or []
        except Exception as error:
            code = getattr(error, "code", None)
            if code in RATE_LIMIT_CODES:
                limit_hits += 1
                backoff = min(20 * limit_hits, 120)
                print(f"\n  触发限流(code={code})，退避 {backoff}s 后重试", flush=True)
                time.sleep(backoff)
                if limit_hits >= 6:
                    print("  连续限流过多，本窗口稍后重试", flush=True)
                    return None
                continue
            if attempt == 4:
                print(f"\n  请求失败：{type(error).__name__} {str(error)[:100]}", flush=True)
                return None
            time.sleep(3 * attempt)
    return None


# ==================== 标签判定 ====================
def tags_from_result(item):
    raw = item.get("tag") or item.get("tags") or ""
    if isinstance(raw, list):
        values = []
        for tag in raw:
            name = tag.get("tag_name", "") if isinstance(tag, dict) else tag
            if name:
                values.append(str(name).strip())
        return values
    return [part.strip() for part in str(raw).replace("，", ",").split(",") if part.strip()]


def tags_from_page(bvid):
    """仅在搜索结果没有标签字段时回退到视频页请求，并遵守统一节流。"""
    global request_count
    try:
        throttle()
        request_count += 1
        result = sync(video.Video(bvid=bvid).get_tags())
    except Exception:
        return []
    if not isinstance(result, list):
        return []
    tags = []
    for item in result:
        name = item.get("tag_name", "") if isinstance(item, dict) else item
        if name:
            tags.append(str(name).strip())
    return tags


def tag_hit(tags: Iterable[str]):
    return any(TAG_HIT in tag.lower().replace(" ", "") for tag in tags)


def item_to_row(item, known_bvids):
    """命中标签时返回 CSV 行；不命中或 BV 缺失时返回 None。"""
    bvid = clean(item.get("bvid"))
    if not bvid or bvid in known_bvids:
        return None
    tags = tags_from_result(item)
    if not tags:
        tags = tags_from_page(bvid)
    if not tag_hit(tags):
        return None
    return [
        clean(item.get("title")),
        bvid,
        fmt_timestamp(item.get("pubdate") or item.get("pubtime")),
        clean(item.get("author") or item.get("uname")),
        "、".join(tags),
    ]


# ==================== 断点与 CSV 持久化 =================
def load_state():
    """只从 CSV 恢复已收录 BV；只认完整 WINDOW 标记。"""
    expected_range = f"RANGE|{DATE_START}|{DATE_END}"
    legacy_markers = False
    state_lines = []

    if os.path.exists(DONE_LOG):
        with open(DONE_LOG, "r", encoding="utf-8") as file:
            state_lines = [line.strip() for line in file if line.strip()]
        ranges = {line for line in state_lines if line.startswith("RANGE|")}
        if ranges and ranges != {expected_range}:
            raise SystemExit(
                "断点文件记录的日期范围与本次参数不同。请更换输出文件名，或同时删除旧 CSV 和 .done.txt。"
            )
        for line in state_lines:
            if line.startswith("WINDOW|"):
                done_windows.add(line)
            elif line.startswith("PAGE|") or (line and not line.startswith("RANGE|")):
                legacy_markers = True

    if os.path.exists(OUT_CSV):
        with open(OUT_CSV, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file)
            next(reader, None)
            for row in reader:
                if len(row) >= 4 and row[1]:
                    rows.append(row[:len(CSV_HEADER)])
                    seen_bvid.add(row[1])

    if done_windows or seen_bvid:
        print(f"续跑：已完成 {len(done_windows)} 个时间窗，CSV 已收录 {len(seen_bvid)} 个 BV")
    if legacy_markers:
        # 迁移旧版断点：保留 CSV 中可验证的数据和新版 WINDOW 标记，丢弃 PAGE/BV 旧标记。
        temp_state = DONE_LOG + ".tmp"
        with open(temp_state, "w", encoding="utf-8") as file:
            file.write(expected_range + "\n")
            for marker in sorted(done_windows):
                file.write(marker + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_state, DONE_LOG)
        print("检测到旧版断点格式：已迁移为时间窗断点；未完整确认的窗口会重新抓取。")
    elif expected_range not in {line for line in state_lines if line.startswith("RANGE|")}:
        with open(DONE_LOG, "a", encoding="utf-8") as file:
            file.write(expected_range + "\n")


def save_csv_atomic():
    """先写临时文件，再原子替换，避免进程中断时破坏旧 CSV。"""
    temp_path = OUT_CSV + ".tmp"
    with open(temp_path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_HEADER)
        writer.writerows(rows)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp_path, OUT_CSV)


def mark_window_done(key):
    """CSV 落盘之后才能写 WINDOW 标记。"""
    with open(DONE_LOG, "a", encoding="utf-8") as file:
        file.write(key + "\n")
        file.flush()
        os.fsync(file.fileno())
    done_windows.add(key)


# ==================== 时间窗切分 ====================
def split_windows(a, b, depth=0):
    """返回 (起点, 终点, 已查询总数)，所有窗口均为 [a,b)。"""
    global oversized_min_windows
    span = int((b - a).total_seconds())
    count = total_count(a, b)
    label = "  " * depth + f"[{dt_string(a)} ~ {dt_string(b)})"

    if count < 0:
        print(f"{label} 计数失败，跳过该窗口", flush=True)
        return []
    if count <= SAFE_TOTAL:
        print(f"{label} 结果 {count} 条，作为一个窗口", flush=True)
        return [(a, b, count)]
    if span <= MIN_WINDOW_SEC:
        oversized_min_windows += 1
        print(
            f"{label} 结果 {count} 条超过安全线，已到最小粒度；本窗可能不完整",
            flush=True,
        )
        return [(a, b, count)]

    midpoint = a + timedelta(seconds=max(MIN_WINDOW_SEC // 2, span // 2))
    if midpoint >= b or midpoint <= a:
        midpoint = a + (b - a) / 2
    print(f"{label} 结果 {count} 条超过安全线，继续二分", flush=True)
    return (
        split_windows(a, midpoint, depth + 1)
        + split_windows(midpoint, b, depth + 1)
    )


# ==================== 主流程 =================
def fetch_window(a, b, count, window_index, window_total, hit_total):
    """完整抓取一个窗口；成功后返回新增行数，否则返回 None。"""
    start_text, end_text = dt_string(a), dt_string(b)
    window_key = f"WINDOW|{start_text}|{end_text}"
    if window_key in done_windows:
        print(f"({window_index}/{window_total}) 已完成，跳过 [{start_text} ~ {end_text})")
        return 0
    if count <= 0:
        mark_window_done(window_key)
        print(f"({window_index}/{window_total}) [{start_text} ~ {end_text}) 无结果")
        return 0

    page_count = min(MAX_PAGE, (count + PAGE_SIZE - 1) // PAGE_SIZE)
    window_seen = set()
    new_rows = []
    for page in range(1, page_count + 1):
        items = search_page(a, b, page)
        if items is None:
            print(f"\n({window_index}/{window_total}) 窗口抓取未完成；不会写完成标记，下次可重试。")
            return None
        for item in items:
            row = item_to_row(item, seen_bvid)
            if row and row[1] not in window_seen:
                new_rows.append(row)
                window_seen.add(row[1])
        hit_total += len(new_rows)
        progress(f"{start_text}~{end_text}", page, page_count, hit_total)
        if len(items) < PAGE_SIZE:
            break

    # 窗口数据先整体进入 CSV 并原子落盘，然后才写完成标记。
    rows.extend(new_rows)
    seen_bvid.update(row[1] for row in new_rows)
    save_csv_atomic()
    mark_window_done(window_key)
    print(f"\n({window_index}/{window_total}) 窗口完成，新增标签命中 {len(new_rows)} 条。")
    return len(new_rows)


def main():
    # 先校验日期，避免错误参数创建/污染断点文件。
    start = parse_datetime(DATE_START + " 00:00:00")
    end_exclusive = parse_datetime(DATE_END + " 00:00:00") + timedelta(days=1)
    if start >= end_exclusive:
        raise SystemExit("日期范围无效：开始日期必须不晚于结束日期。")

    print("=" * 68)
    print("B站 mygo 标签视频抓取器（自动分段、可恢复版）")
    print(f"  搜索关键词：{KEYWORD}   标签命中：包含 {TAG_HIT}")
    print(f"  目标日期：{DATE_START} ~ {DATE_END}")
    print(f"  输出文件：{OUT_CSV}")
    print("=" * 68)

    os.makedirs(os.path.dirname(OUT_CSV) or ".", exist_ok=True)
    load_state()
    print("\n按结果数量自动切分时间窗……")
    windows = split_windows(start, end_exclusive)
    print(f"\n共 {len(windows)} 个时间窗，开始抓取。\n")

    total_new = 0
    failed_windows = count_failures
    for index, (a, b, count) in enumerate(windows, 1):
        result = fetch_window(a, b, count, index, len(windows), total_new)
        if result is None:
            failed_windows += 1
        else:
            total_new += result

    print("\n" + "=" * 68)
    print(f"本次请求 {request_count} 次；本次新增命中 {total_new} 条；CSV 累计 {len(rows)} 条。")
    print(f"未完成窗口 / 计数失败：{failed_windows} 个。")
    print(f"最小粒度超限窗口：{oversized_min_windows} 个。")
    print(f"结果文件：{OUT_CSV}")
    if failed_windows:
        print("任务未完全完成：请检查日志，修复限流/请求问题后使用同一命令续跑。")
    elif oversized_min_windows:
        print("存在可能被接口上限截断的最小粒度窗口；须补抓或在交付中披露。")
    else:
        print("本次列出的窗口均已处理；仍须按 README 执行完整性核验。")
    print("=" * 68)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已中断。当前 CSV 只包含已完整落盘的时间窗；重跑同一命令可续跑。")
