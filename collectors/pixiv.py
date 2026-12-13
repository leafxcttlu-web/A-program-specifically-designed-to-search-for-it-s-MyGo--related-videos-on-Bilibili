# -*- coding: utf-8 -*-
"""Pixiv采集器：使用用户自己的 Pixiv refresh token；不内置或索取密码。"""
import os
from datetime import datetime
try:
    from pixivpy3 import AppPixivAPI
except Exception:
    AppPixivAPI = None

def fetch_pixiv(keywords, start_date, end_date):
    token = os.getenv("PIXIV_REFRESH_TOKEN")
    if not token:
        print("[Pixiv] 未设置 PIXIV_REFRESH_TOKEN，跳过 Pixiv 自动采集。")
        return []
    if AppPixivAPI is None:
        print("[Pixiv] 缺少 pixivpy3，请安装 requirements.txt。")
        return []
    api = AppPixivAPI()
    api.auth(refresh_token=token)
    out, seen = [], set()
    # Pixiv API 对搜索结果与历史时间过滤存在限制；先按标签搜索，再本地过滤。
    for kw in keywords:
        try:
            json_result = api.search_illust(kw, search_target="partial_match_for_tags")
            while json_result:
                for illust in json_result.illusts or []:
                    pid = str(illust.id)
                    if pid in seen: continue
                    seen.add(pid)
                    created = getattr(illust, "create_date", "")
                    try:
                        dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
                        if not (start_date <= dt.date().isoformat() <= end_date): continue
                    except Exception:
                        pass
                    tags = [t.name for t in (illust.tags or [])]
                    out.append({
                        "platform": "Pixiv", "title": illust.title, "item_id": pid,
                        "url": f"https://www.pixiv.net/artworks/{pid}",
                        "published_at": str(created), "author": str(illust.user.name),
                        "tags": "、".join(tags), "description": str(illust.caption or ""),
                        "classification_hint": "Pixiv标签搜索：" + kw,
                        "verification": "API初筛-需人工核验"
                    })
                next_qs = api.parse_qs(json_result.next_url)
                if not next_qs: break
                json_result = api.search_illust(**next_qs)
        except Exception as e:
            print(f"[Pixiv警告] {kw}: {e}")
    return out
