# -*- coding: utf-8 -*-
"""按《启程-派系之争》文档定义的派系体系，给标签带 mygo 的视频逐条归类。

判据取自派系文档中的各派判据及官方/二创分栏结构。
顺序即优先级：一条视频只落进最先命中的一派，避免跨文件重复计数。
每条命中词都会写入「归类依据」列，方便逐条复核与纠错。
"""

import collections
import csv
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))

# 参数：输入 CSV；OUT=输出目录；LO=/HI=按发布时间过滤（含首含尾）。
_args = sys.argv[1:]
_out = [a for a in _args if a.startswith("OUT=")]
_lo = [a for a in _args if a.startswith("LO=")]
_hi = [a for a in _args if a.startswith("HI=")]
SOURCES = [a for a in _args if not a.startswith(("OUT=", "LO=", "HI="))] or [
    "标签带mygo_2023-07-30至2024-01-01.csv"
]
OUTDIR = os.path.join(BASE, _out[0][4:] if _out else "派系分类")
D_LO = _lo[0][3:] if _lo else ""
D_HI = _hi[0][3:] if _hi else ""

# 视觉小说证据（简介硬证据），文档规定归入「九 二创派」。
VN_CSV = os.path.join(BASE, "标签带mygo-视觉小说类.csv")


def R(*pats):
    """合并多条正则为一个（不区分大小写）。"""
    return re.compile("|".join(pats), re.I)


P = []

# 【十三】mujica —— 文档单列一派，属主题维度，优先于形态判定。
P.append(("十三 mujica", R(
    r"ave\s*mujica", r"\bmujica\b", r"ムージカ",
    r"黒のバースデイ", r"黑色生日", r"悦楽", r"ヨラク")))

# 【八】AI 派 —— 判据：AI 唱。只算「唱」；AI 换头/换脸演一段归剧场派。
P.append(("八 AI派", R(
    r"ai[（(】]?\s*(高松|长崎|椎名|千早|要|丰川|若叶|灯|爱音|立希|祥|睦|乐奈|素世|soyo|anon|tomori|taki|sakiko|mutsumi|rana)",
    r"【?ai\s*(唱|翻唱|演唱|cover|扩图|绘画)", r"sovits", r"so-?vits[-\s]?svc", r"\brvc\b",
    r"diffsinger", r"cevio", r"synthesizer\s*v", r"\bace\s*studio", r"语音合成",
    r"ai\s*歌声", r"ai\s*模型.*(唱|翻)", r"用ai唱", r"nn-?vc")))

# 【十四】鬼畜派。
P.append(("十四 鬼畜派", R(
    r"鬼畜", r"金坷垃", r"电棍", r"音\s*mad", r"空耳", r"♿",
    r"喊麦", r"\brap\b.*(mygo|邦|春日影)", r"抽象.*(mygo|邦)")))

# 【一】游戏派 —— 判据：音游。谱面、实机录屏、跨游移植，都算。
P.append(("一 游戏派", R(
    r"自制谱", r"谱面", r"曲谱录屏", r"音游", r"\bfcc?\b", r"\bap\b\s*(了|成功|达成)?",
    r"\bfc/?(ap|全连)", r"邦邦.*(谱|打|演奏|实况|ex|master)",
    r"gitaria", r"maimai", r"project\s*sekai", r"phigros", r"chunithm", r"チュウマイ",
    r"中二节奏", r"osu!?", r"太鼓", r"节奏大师", r"钢琴块",
    r"ex谱", r"master谱", r"跨游?移植", r"涂装", r"皇牌空战", r"\bacc\b", r"极限竞速",
    r"装甲核心", r"\bac6\b", r"minecraft", r"我的世界", r"roblox", r"节奏天球",
    r"打歌", r"收歌", r"定数", r"物量", r"手元", r"mv模式", r"\d+\s*miss", r"\bmiss\b",
    r"手游.*(登场|实况|抽卡|卡池|剧情)", r"抽卡开箱", r"gta.*(预告|mygo)")))

# 【二】演奏派 —— 判据：乐器。钢琴、二胡、皮筋都算；人声演奏官方歌曲也算。
P.append(("二 演奏派", R(
    r"电吉他", r"木吉他", r"指弹", r"吉他", r"\bguitar\b",
    r"贝斯", r"\bbass\b", r"bassist", r"架子鼓", r"爵士鼓", r"鼓手", r"打鼓", r"鼓谱",
    r"叩いてみた", r"叩いて", r"弾いてみた", r"弾いて", r"钢琴", r"电子琴",
    r"二胡", r"古筝", r"琵琶", r"小提琴", r"大提琴", r"中提琴", r"萨克斯", r"长笛",
    r"竖笛", r"笛子", r"口琴", r"陶笛", r"手风琴", r"尤克里里", r"三味线", r"尺八",
    r"唢呐", r"扬琴", r"钢片琴", r"八音盒", r"音乐盒", r"口哨", r"阿卡贝拉",
    r"a\s*capella", r"\bb-?box\b", r"人声.*演奏", r"嘴.*(模仿|演奏)",
    r"翻弹", r"弹唱", r"独奏", r"合奏", r"齐奏", r"重奏", r"协奏", r"即兴", r"jams?",
    r"总谱", r"分谱", r"\btab\b", r"扒谱", r"编配", r"乐器", r"皮筋", r"锯琴",
    r"演奏", r"和弦", r"gtp", r"(钢琴|吉他|贝斯|鼓|小提琴).{0,6}(版|ver)")))

# 【十二】二创歌曲 —— 按实例取「官方曲改编成另一种音乐形态」。
P.append(("十二 二创歌曲", R(
    r"8-?bit", r"像素.*(风|版)", r"remix", r"混音", r"\bdj\b", r"电音", r"house版",
    r"交响", r"管弦", r"弦乐四重奏", r"曲风", r"风格.*(版|改)",
    r"爵士版", r"bossa", r"funk版", r"metal版", r"摇滚版", r"disco", r"city\s*pop",
    r"古风版", r"戏腔", r"唢呐版", r"纯音乐版", r"无人声", r"instrumental",
    r"lo-?fi", r"八音盒版", r"音乐盒版", r"歌曲串烧", r"金曲串烧")))

# 【七】翻唱派 —— 填词推动剧情、角色内心活动用歌表达；不是演奏官方歌。
P.append(("七 翻唱派", R(
    r"填词", r"中文翻唱", r"翻唱", r"翻自", r"歌ってみた", r"唱了一遍",
    r"唱一点", r"我唱", r"清唱", r"哼唱", r"唱给", r"唱了(一|半)",
    r"配唱", r"人声.*(版|cover)", r"cv.*(唱|翻)", r"角色歌", r"印象曲.*(唱|翻)",
    r"(灯|爱音|立希|祥子|素世|睦|乐奈).{0,4}(唱|翻唱)", r"cover[:：]?\s*(crychic|mygo)")))

# 【三】MAD 派 —— 判据：画面服从歌。混剪、抒情、误解向都算。
P.append(("三 MAD派", R(
    r"\bmad\b", r"\bamv\b", r"\bmv\b", r"混剪", r"剪辑", r"剪的",
    r"误解向", r"扭曲向", r"扭曲\s*mad", r"扭曲文学", r"剧情向", r"燃向", r"催泪",
    r"最适合.{0,12}的一集", r"最.*的一集", r"但是.*(花之塔|塔)", r"花之塔", r"花の塔",
    r"ktv", r"歌词.*向", r"pv.*(风|版)", r"\bpv】",
    r"回顾.*(混|剪|mv|向)", r"向.*(amv|mad)", r"love is a long road")))

# 【十】剧场派 —— 判据：造一个情境。AI 换头、原作片段＋鬼畜配音、3D 小剧场。
P.append(("十 剧场派", R(
    r"小剧场", r"剧场", r"短剧", r"情景(剧|喜剧)", r"鬼畜配音", r"重新配音",
    r"整活.*(剧|配音|演绎)", r"演绎", r"if线", r"if\s*线", r"假药",
    r"假如", r"如果(我|直播|她|他)", r"be\s*like", r"重生之", r"当.*(的时候|直播)",
    r"\bmmd\b", r"源引擎", r"虚幻", r"ue4", r"ue5", r"blender",
    r"3d.*(短片|小视频|动画|剧)", r"手书", r"fnaf", r"像素动画",
    r"动画化", r"自制动画", r"小动画", r"真人.*(演绎|剧)", r"换头", r"换脸",
    r"三国.*(mygo|君忘)", r"语音包对话", r"有声漫", r"广播剧")))

# 【九】二创派 —— 判据：文本作品；包括视觉小说。
P.append(("九 二创派", R(
    r"视觉小说", r"视觉小説", r"galgame", r"gal\s*game", r"webgal", r"bestdori",
    r"邻家码农真昼酱", r"动态小说", r"文字游戏",
    r"小说", r"同人(小说|文|作品)?", r"同人文", r"世界观", r"设定集",
    r"广播剧", r"音频剧", r"剧情.*(创作|自制|原创)", r"自制剧情", r"原创剧情",
    r"番外", r"续作", r"第二章", r"第一章", r"前传", r"后日谈", r"日记",
    r"催眠app", r"时间静止", r"灵魂互换", r"不会忘记",
    r"别哭", r"祈愿", r"猫希", r"恋人不行", r"想要辅导", r"tno×mygo")))

# 【十一】建模画图派 —— 判据：建模、画像。
P.append(("十一 建模画图派", R(
    r"建模", r"手办", r"q版", r"粘土人", r"3d模型", r"模型分享", r"模型链接",
    r"插画", r"同人图", r"绘画", r"板绘", r"手绘", r"水彩", r"油画", r"素描",
    r"线稿", r"上色", r"绘制", r"画图", r"速写", r"米画师",
    r"壁纸", r"立绘", r"paint", r"procreate", r"漫画", r"条漫", r"四格",
    r"群转大头图", r"大头图", r"图\s*赏", r"扩图")))

# 【五】中之人派 —— 判据：真人影像与声音。
P.append(("五 中之人派", R(
    r"中之人", r"声优", r"cv[:：]", r"羊宫妃那", r"林鼓子", r"立石凛", r"青木阳菜",
    r"佐々木李子", r"小日向美香", r"ラジラブ", r"twitter", r"推特",
    r"直播录像", r"生放送", r"放送直前", r"radio", r"电台节目", r"迷子集会",
    r"见面会", r"活动.*(采访|环节|祝贺)", r"访谈", r"座谈", r"被拍到",
    r"偶遇", r"街采", r"vlog", r"真人", r"本人", r"演员",
    r"live\s*house", r"\blive\b.*(录像|片段|直拍|视频)", r"after\s*talk", r"encore",
    r"老外看", r"外国人看", r"日本人看", r"反应.*(声优|真人)",
    r"sanzigen", r"デモリール", r"拆.*(cd|唱片)", r"实体.*(cd|专辑)")))

# 【四】剧情分析派 —— 判据：把角色彻底剖开，含元分析及 CP 之争。
P.append(("四 剧情分析派", R(
    r"分析", r"解读", r"解说", r"解析", r"锐评", r"点评", r"评测", r"浅对比",
    r"对比", r"考据", r"彩蛋", r"如何看待", r"如何评价", r"如何像",
    r"是什么", r"意味着", r"看懂", r"理解", r"梳理", r"复盘",
    r"人物(志|解|析)", r"角色.*(剖|析|解)", r"心理", r"mbti",
    r"cp(之争|向|分析|讨论|初印象)", r"元分析", r"reaction", r"吐槽", r"吐个槽",
    r"推荐.*(看|番)", r"是否需要看", r"入坑", r"补番", r"观前", r"无剧透",
    r"泛式", r"瓶子君", r"lex", r"杂谈", r"聊聊", r"浅谈", r"简介",
    r"注意.*(细节|对应)", r"对应.*(细节|关系)", r"双声道对照", r"时间线",
    r"背景.*(设定|介绍)", r"论证", r"给大忙人看", r"\d+分(钟|秒).*(理解|看懂)",
    r"断章取义", r"熟肉", r"中字.*(访谈|对谈)", r"速通.*(剧情|活动)")))

# 【六】meme 派 —— 判据：无心插柳，一音效、一图、无理取闹。
P.append(("六 meme派", R(
    r"meme", r"梗", r"整活", r"纯享版", r"一分钟", r"一小时", r"30分钟", r"循环播放",
    r"抽象", r"笑死", r"绷不住", r"蚌埠住", r"名场面", r"离谱", r"闹麻",
    r"无理取闹", r"会心一笑", r"（乐）", r"破防", r"急了", r"赢麻",
    r"迷惑", r"沙雕", r"黑丝", r"跑的好快", r"穿鞋", r"多喝热水", r"骂你",
    r"傻笑", r"瞅你说那", r"窝囊话", r"阴魂不散", r"菜就多练", r"圈圈眼",
    r"Σ\(", r"那……那我呢", r"猎奇番")))

# 〇 官方企划内容 —— 放在十四派之后兜底，避免误吞带有二创形态证据的视频。
P.append(("〇 官方企划内容", R(
    r"official\s*(music\s*)?video", r"【\s*official", r"official\s*mv",
    r"【官方", r"官方\s*(发布|公开|投稿|中字|字幕|live|账号|频道|宣传)",
    r"(op|ed)完整版", r"op/ed", r"oped", r"[／/]ed\b",
    r"插入歌", r"挿入歌", r"主题歌", r"片头曲", r"片尾曲",
    r"活动剧情", r"【cm】", r"特报", r"先行公开", r"先行配信",
    r"(?:official|公式|动画|新番|番剧|pv)[^,，。]{0,6}预告", r"先行预告", r"正式预告",
    r"发售", r"発売", r"单曲.*(发售|发行)", r"フルver",
    r"导向标", r"导向標", r"\btv\s*size\b",
    r"动画.*(放送|开播|播出)(前夕|直前|倒计时)", r"距离.*动画.*(还有|放送)",
    r"covered by\s*[燈灯愛爱立祥若]", r"繁中字幕")))

OTHER = "其他 / 待定名派"


def classify(title, tags):
    hay = title + " " + tags
    for name, pat in P:
        match = pat.search(hay)
        if match:
            return name, match.group(0).strip()
    return OTHER, ""


def main():
    # 可选的视觉小说旁证表：仅建立 BV -> 依据 的索引。
    vn = {}
    if os.path.exists(VN_CSV):
        with open(VN_CSV, encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                bvid = (row.get("bv号") or "").strip()
                if bvid:
                    vn[bvid] = row.get("归类依据", "")

    # 直接逐行分类，不再先保存一份完整原始 rows 再二次遍历。
    # 最终仍按发布时间对每个派系排序，输出顺序与旧版一致。
    seen = set()
    bucket = collections.defaultdict(list)
    total = 0

    for source in SOURCES:
        path = source if os.path.isabs(source) else os.path.join(BASE, source)
        if not os.path.exists(path):
            print("跳过（文件不存在）:", source)
            continue

        with open(path, encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                bvid = (row.get("bv号") or "").strip()
                if not bvid or bvid in seen:
                    continue

                publish_date = (row.get("发布时间") or "")[:10]
                if D_LO and publish_date < D_LO:
                    continue
                if D_HI and publish_date > D_HI:
                    continue

                seen.add(bvid)
                title = row.get("视频名字", "")
                tags = row.get("标签", "")
                if bvid in vn:
                    name = "九 二创派"
                    basis = "视觉小说（简介硬证据）：" + vn[bvid]
                else:
                    name, basis = classify(title, tags)

                bucket[name].append({
                    "视频名字": title,
                    "bv号": bvid,
                    "发布时间": row.get("发布时间", ""),
                    "作者名称": row.get("作者名称", ""),
                    "归类依据": basis,
                })
                total += 1

    if total == 0:
        print("没有符合日期范围的输入记录；为避免误清理，未修改输出目录。")
        return

    # 防止 OUT=. 时误删脚本目录里的 CSV。
    output_dir = os.path.abspath(OUTDIR)
    if output_dir == BASE:
        raise SystemExit("OUT 不能指向脚本所在目录；请指定一个独立的输出目录。")
    os.makedirs(output_dir, exist_ok=True)

    # 只清理本工具生成的派系 CSV，不碰目录中的其他 CSV 文件。
    for filename in os.listdir(output_dir):
        if filename.startswith("派系-") and filename.endswith(".csv"):
            os.remove(os.path.join(output_dir, filename))

    fieldnames = ["视频名字", "bv号", "发布时间", "作者名称", "归类依据"]
    for name, items in bucket.items():
        items.sort(key=lambda item: item.get("发布时间") or "")
        safe_name = name.replace("/", "、").replace(" ", "")
        filepath = os.path.join(output_dir, f"派系-{safe_name}.csv")
        with open(filepath, "w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(items)

    print("总条数:", total)
    for name, items in sorted(bucket.items(), key=lambda pair: -len(pair[1])):
        print(f"{len(items):6d}  {name}")


if __name__ == "__main__":
    main()
