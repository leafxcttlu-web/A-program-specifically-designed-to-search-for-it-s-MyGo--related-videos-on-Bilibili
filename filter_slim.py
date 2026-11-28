# -*- coding: utf-8 -*-
"""派系表瘦身器。

规则（对全部派系文件生效）：
  R1 重传去重：同作者 + 标题实质相同 → 只留最早一条
  R2 系列压缩：同作者 + 同主干 + 标题带集数/分P标记，且该系列 >=3 条
     → 只留最早一条（第一集）和最晚一条（站内可搜索到的最后一集）
  R3 无实质内容剔除（仅非重点派）
  R4 同账号过量（仅非重点派）

重点派 = 九二创派、三MAD派、七翻唱派、四剧情分析派，只执行 R1 + R2。

输出：
  <原目录>-精简/派系-*.csv
  <原目录>-精简/回收-被删条目.csv
  <原目录>-精简/瘦身报告.txt
"""

import csv
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))

KEY_PAI = ["九二创派", "三MAD派", "七翻唱派", "四剧情分析派"]

# ---------- 文本归一 ----------
PUNCT = "【】〔〕「」『』〈〉《》()（）[]{}｛｝·、，。．．！!？?~～—－\\-_＋+*#&@%￥$^|/\\\\:：;；'\"“”‘’ \t\u3000"


def norm(t):
    t = unicodedata.normalize("NFKC", str(t or ""))
    t = t.lower()
    return "".join(c for c in t if c not in PUNCT)


def core_len(t):
    return len(norm(t))


# ---------- 集数 / 分P 标记 ----------
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
CN_NUM = "零一二三四五六七八九十百两"

EP_PATTERNS = [
    re.compile(r"第\s*([0-9]{1,3}|[%s]{1,4})\s*[集话話辑期章篇]" % CN_NUM),
    re.compile(r"(?:ep|epi?|part|pt|p|#|＃|vol|卷|话|集|期)\s*\.?\s*([0-9]{1,3})", re.I),
    re.compile(r"[\(（\[【]\s*([0-9]{1,3})\s*[\)）\]】]"),
    re.compile(r"[%s]" % CIRCLED),
    re.compile(r"第\s*([一二三四五六七八九十]{1,3})\s*[、，,]?\s*(?=.)"),
    re.compile(r"(?:^|[\s\-—|｜])([0-9]{1,3})\s*$"),
    re.compile(r"(?:上|中|下)\s*[\)）\]】]?\s*$"),
    re.compile(r"其\s*[一二三四五六七八九十]"),
]


def has_ep_mark(t):
    return any(pat.search(str(t or "")) for pat in EP_PATTERNS)


def strip_marks(t):
    """去掉集数标记后的系列主干。"""
    s = unicodedata.normalize("NFKC", str(t or "")).lower()
    s = re.sub(r"第\s*[0-9]{1,3}|[%s]{1,4}\s*[集话話辑期章篇]" % CN_NUM, "", s)
    s = re.sub(r"第\s*[%s]{1,3}" % CN_NUM, "", s)
    s = re.sub(r"(?:ep|epi?|part|pt|p|#|＃|vol)\s*\.?\s*[0-9]{1,3}", "", s, flags=re.I)
    s = re.sub(r"[\(（\[【]\s*[0-9]{1,3}\s*[\)）\]】]", "", s)
    s = re.sub(r"[%s]" % CIRCLED, "", s)
    s = re.sub(r"(?:^|[\s\-—|｜])[0-9]{1,3}\s*$", "", s)
    s = re.sub(r"(?:上|中|下)\s*[\)）\]】]?\s*$", "", s)
    s = re.sub(r"其\s*[一二三四五六七八九十]", "", s)
    return norm(s)


# ---------- 无实质内容 ----------
JUNK_WORDS = [
    "测试", "试验", "占位", "调试", "凑数", "发错", "误传", "误发", "手滑",
    "重新上传", "重新发", "删除重发", "改名重发", "备份", "临时",
    "随手拍", "随手记录", "记录一下", "随便发的", "不知道发什么", "没有内容",
    "仅自己可见", "仅粉丝可见", "被删重发", "找回账号", "账号找回",
    "冒个泡", "水一条", "水一贴", "水个视频", "签到",
    "日报", "碎碎念", "胡言乱语", "发疯记录",
]

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2190-\u21FF\u2B00-\u2BFF]"
)


def junk_reason(title):
    s = str(title or "")
    for word in JUNK_WORDS:
        if word in s:
            return "命中无实质内容词·" + word
    normalized = norm(s)
    hits_work = any(word in normalized for word in _RELATED_NORM)
    if core_len(s) <= 4 and not hits_work:
        return "标题过短无信息"
    chars = re.sub(r"\s", "", s)
    if len(EMOJI_RE.findall(chars)) >= 3 and core_len(chars) <= 8 and not hits_work:
        return "标题以表情符号为主"
    return ""


# ---------- 跨游无关内容（非重点派使用） ----------
# 所有数据都已通过「标签含 mygo」筛选，不能仅凭标题缺少作品词就判无关。
# 只有标题与归类依据均不含本作品词，且命中明确的其他 IP / 游戏词时才剔除。
RELATED_WORDS = [
    "mygo", "my天", "mygy", "mujica", "ave", "bang dream", "邦邦", "迷子",
    "少女乐队", "乐队番", "迷途之子", "it's mygo", "剧场版",
    "高松灯", "千早爱音", "椎名立希", "要乐奈", "长崎爽世", "丰川祥子",
    "若叶睦", "三角初华", "八幡海铃", "祐天寺", "爱音", "立希", "乐奈",
    "祥子", "初华", "海铃", "爽世", "素世", "soyo", "猫猫", "睦头", "小睦",
    "灯邦", "doloris", "mortis", "timoris", "amoris", "oblivionis", "颂乐人偶",
    "小祥", "小睦", "小灯", "小爱", "小立希", "爱音喵", "哈基喵", "哈基米",
    "小soyo", "soyo酱", "小猫猫", "喵森", "欧内的手", "偷摸零", "sox", "tgc",
    "羊宫", "妃那", "立石", "青木阳菜", "美香", "鼓子", "小日向", "高尾奏音",
    "渡濑结月", "jasmine", "翊陌",
    "春日影", "迷星叫", "壱雫空", "影色舞", "碧天伴走", "端程航路", "星類",
    "蠢蠢", "静暨", "八重溺", "刻", "uno", "emoji", "天地", "切望", "優越",
    "GBC", "刺团", "gsgg", "crychic", "be祥", "八幡", "羽丘", "花咲川",
    "R.E.T", "Ave", "My天", "so世", "my天", "my万", "soyo", "tomori",
    "random", "MyGO", "a影", "a音", "a睦",
]
_RELATED_NORM = tuple(dict.fromkeys(norm(word) for word in RELATED_WORDS if norm(word)))

# 明显的其他 IP / 无关游戏内容。
OFFSITE_WORDS = [
    "我的世界", "minecraft", "mc生存", "mc中的", "gtnh", "生化", "远古遗迹",
    "高炉", "红石", "整合包", "生存实况", "我的世界", "星铁", "崩坏",
    "原神", "王者荣耀", "英雄联盟", "金铲铲", "第五人格", "蛋仔", "迷你世界",
    "植物大战僵尸", "mc里", "在mc", "用mc", "用我的世界", "minecraft",
]
_OFFSITE_NORM = tuple(dict.fromkeys(norm(word) for word in OFFSITE_WORDS if norm(word)))


def unrelated_reason(title, basis):
    text = norm(title) + "|" + norm(basis)
    for word in _RELATED_NORM:
        if word in text:
            return ""
    for word in _OFFSITE_NORM:
        if word in text:
            return "跨游无关内容·" + word
    return ""


UP_KEEP = 15                # 非重点派里单个 UP 最多保留条数


# ---------- 读写 ----------
def read_pai(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        rows = list(reader)
    return cols, rows


def write_csv(path, cols, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def process_dir(src_dir):
    dst_dir = src_dir + "-精简"
    os.makedirs(dst_dir, exist_ok=True)

    files = sorted(
        filename for filename in os.listdir(src_dir)
        if filename.startswith("派系-") and filename.endswith(".csv")
    )
    removed_all = []
    report = []
    tot_before = tot_after = 0

    for filename in files:
        pai = filename[len("派系-"):-len(".csv")]
        cols, rows = read_pai(os.path.join(src_dir, filename))
        # 文件名来自 classify_pai.py 的稳定派系名，无需模糊子串匹配。
        is_key = pai in KEY_PAI

        for row in rows:
            row["_title"] = row.get("视频名字", "")
            up_raw = (row.get("作者名称", "") or "").strip()
            # 作者名为空＝账号可能已注销；用 BV 号生成独立 key，避免误合并。
            row["_up"] = up_raw if up_raw else "(已注销账号)" + row.get("bv号", "")
            row["_t"] = row.get("发布时间", "")

        # R1 重传去重：同作者 + 同实质标题，保留最早一条。
        # 空标题没有足够证据证明是重传，按 BV 号隔离，避免误删不同投稿。
        r1_groups = {}
        for row in rows:
            title_norm = norm(row["_title"])
            title_key = ("标题", title_norm) if title_norm else ("空标题BV", row.get("bv号") or "")
            r1_groups.setdefault((row["_up"], title_key), []).append(row)

        r1_drop = []
        keep_after_r1 = []
        for group in r1_groups.values():
            if len(group) == 1:
                keep_after_r1.append(group[0])
                continue
            # 与稳定排序后取首条等价，但无需为整组创建排序副本。
            first_index, first_row = min(
                enumerate(group), key=lambda pair: (pair[1]["_t"], pair[0])
            )
            keep_after_r1.append(first_row)
            for index, item in enumerate(group):
                if index != first_index:
                    item["_why"] = "R1重传去重·同作者同标题"
                    r1_drop.append(item)

        # R2 系列压缩：同作者 + 同主干 + 带集数标记，>=3 条留首尾。
        r2_drop = []
        series_groups = {}
        for row in keep_after_r1:
            if not has_ep_mark(row["_title"]):
                series_groups.setdefault(("单条", row["_title"], row["_up"]), []).append(row)
                continue
            stem = strip_marks(row["_title"])
            if len(stem) < 4:
                series_groups.setdefault(("单条", row["_title"], row["_up"]), []).append(row)
                continue
            series_groups.setdefault((row["_up"], stem), []).append(row)

        keep_after_r2 = []
        for key, group in series_groups.items():
            if key[0] != "单条" and len(group) >= 3:
                # 用 (时间, 原始顺序) 保持稳定排序的首尾语义，避免整组排序。
                first_index, first_row = min(
                    enumerate(group), key=lambda pair: (pair[1]["_t"], pair[0])
                )
                last_index, last_row = max(
                    enumerate(group), key=lambda pair: (pair[1]["_t"], pair[0])
                )
                keep_after_r2.extend((first_row, last_row))
                for index, item in enumerate(group):
                    if index not in (first_index, last_index):
                        item["_why"] = "R2系列中间集·同系列留首尾"
                        r2_drop.append(item)
            else:
                keep_after_r2.extend(group)

        # R3 无实质内容 + 作品无关（仅非重点派）。
        r3_drop = []
        keep_after_r3 = []
        for row in keep_after_r2:
            if is_key:
                keep_after_r3.append(row)
                continue
            reason = junk_reason(row["_title"])
            if not reason:
                reason = unrelated_reason(row["_title"], row.get("归类依据", ""))
            if reason:
                row["_why"] = "R3" + reason
                r3_drop.append(row)
            else:
                keep_after_r3.append(row)

        # R4 单账号灌水限量（非重点派，按时间留最早的 UP_KEEP 条）。
        r4_drop = []
        if is_key:
            final = keep_after_r3
        else:
            by_up = {}
            for row in keep_after_r3:
                by_up.setdefault(row["_up"], []).append(row)
            final = []
            for group in by_up.values():
                group_sorted = sorted(group, key=lambda item: item["_t"])
                if len(group_sorted) > UP_KEEP:
                    final.extend(group_sorted[:UP_KEEP])
                    for item in group_sorted[UP_KEEP:]:
                        item["_why"] = "R4同账号过量·每账号留%d条" % UP_KEEP
                        r4_drop.append(item)
                else:
                    final.extend(group_sorted)

        output_columns = [col for col in cols if not col.startswith("删除原因")]
        write_csv(
            os.path.join(dst_dir, filename),
            output_columns,
            sorted(final, key=lambda item: item["_t"]),
        )

        for item in r1_drop + r2_drop + r3_drop + r4_drop:
            record = {col: item.get(col, "") for col in output_columns}
            record["派系"] = pai
            record["删除原因"] = item.get("_why", "")
            removed_all.append(record)

        tot_before += len(rows)
        tot_after += len(final)
        report.append((
            pai,
            "重点派" if is_key else "普通派",
            len(rows), len(final),
            len(r1_drop), len(r2_drop), len(r3_drop), len(r4_drop),
        ))

    # 回收清单。
    rc_cols = ["派系", "视频名字", "bv号", "发布时间", "作者名称", "归类依据", "删除原因"]
    write_csv(os.path.join(dst_dir, "回收-被删条目.csv"), rc_cols, removed_all)

    lines = [
        "派系瘦身报告  源目录：%s" % src_dir,
        "规则：R1重传去重 R2系列留首尾 R3无实质或作品无关 R4同账号过量(每号留%d条)" % UP_KEEP,
        "      重点派（%s）只做 R1+R2" % "、".join(KEY_PAI),
        "",
    ]
    lines.append("%-18s %-6s %8s %8s %6s %8s %6s %6s" % (
        "派系", "类型", "原条数", "保留", "重传", "系列中间", "无实质", "账号过量"
    ))
    for item in report:
        lines.append("%-18s %-6s %8d %8d %6d %8d %6d %6d" % item)
    lines.append("")
    lines.append("合计：原 %d 条 → 保留 %d 条（删 %d 条，占 %.1f%%）" % (
        tot_before,
        tot_after,
        tot_before - tot_after,
        100.0 * (tot_before - tot_after) / max(1, tot_before),
    ))

    with open(os.path.join(dst_dir, "瘦身报告.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("\n".join(lines))
    return dst_dir, tot_before, tot_after


def main():
    args = sys.argv[1:]
    src = args[0] if args else "派系分类-2024下半年"
    if not os.path.isabs(src):
        src = os.path.join(HERE, src)
    process_dir(src)


if __name__ == "__main__":
    main()
