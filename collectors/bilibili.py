# -*- coding: utf-8 -*-
"""B站采集器：使用 bilibili-api-python 的搜索封装；不绕过验证码或访问控制。"""
import asyncio,csv,hashlib,json,logging,random,time,re,html
from pathlib import Path
from collections import Counter
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

def windows(start_date,end_date,timezone='Asia/Shanghai'):
    tz=ZoneInfo(timezone);cur=datetime.fromisoformat(start_date).replace(tzinfo=tz);end=datetime.fromisoformat(end_date).replace(tzinfo=tz)+timedelta(days=1)
    while cur<end:
        nxt=cur.replace(day=28)+timedelta(days=4);nxt=nxt.replace(day=1)
        stop=min(nxt,end);yield cur,stop;cur=stop

async def _search(keyword,page,start_date,end_date):
    from bilibili_api import search
    from bilibili_api.search import SearchObjectType, OrderVideo
    # time_start/time_end 是库支持的日期筛选；仅本地过滤会漏掉历史月份。
    return await search.search_by_type(
        keyword,
        search_type=SearchObjectType.VIDEO,
        order_type=OrderVideo.PUBDATE,
        page=page,
        time_start=start_date,
        time_end=end_date
    )

def _items(payload):
    if not isinstance(payload,dict):return []
    d=payload.get('data',payload)
    if isinstance(d,dict):
        for k in ('result','items','video'):
            if isinstance(d.get(k),list):return d[k]
    return []

def _pubtime(x,tz):
    v=x.get('pubdate') or x.get('created')
    try:
        n=int(v)
        if n<=0:return None
        return datetime.fromtimestamp(n,tz=tz).isoformat(timespec='seconds')
    except (TypeError,ValueError,OverflowError,OSError):return None

def fetch_bilibili(keywords,start_date,end_date,config,cache_dir='cache/bilibili',failed_path='logs/failed.csv'):
    cache=Path(cache_dir);cache.mkdir(parents=True,exist_ok=True);Path(failed_path).parent.mkdir(parents=True,exist_ok=True)
    tzname=config.get('timezone','Asia/Shanghai');tz=ZoneInfo(tzname);lo=float(config.get('request_interval_min',3));hi=float(config.get('request_interval_max',6));maxpages=int(config.get('bilibili_max_pages_per_window',50));delays=config.get('retry_delays',[5,15,45])
    allrows=[];fails=[];statuses=[];skipped_bad_time=0
    if end_date<start_date:
        logging.error('结束日期早于开始日期：%s > %s，本次不采集',end_date,start_date);return []
    tasks=list(windows(start_date,end_date,tzname))
    for a,b in tasks:
        win=f'{a:%Y%m%d}_{b:%Y%m%d}'  # 右开端点，窗口覆盖完整月份
        for kw in keywords:
            digest=hashlib.sha1(kw.encode()).hexdigest()[:12];cf=cache/f'{win}_{digest}.json'
            state={'complete':False,'next_page':1,'items':[]}
            if cf.exists():
                try:
                    loaded=json.loads(cf.read_text(encoding='utf-8'))
                    # 兼容 2.0 的旧缓存列表。
                    if isinstance(loaded,list):state={'complete':True,'next_page':0,'items':loaded}
                    else:state.update(loaded)
                except Exception:logging.warning('缓存文件损坏，重新采集：%s',cf)
            if state.get('complete'):
                allrows.extend(state.get('items',[]));statuses.append([kw,win,len(state.get('items',[])),'cached']);logging.info('缓存跳过 %s %s：%d条',kw,win,len(state.get('items',[])));continue
            rows=list(state.get('items',[]));seen={str(x.get('item_id','')).upper() for x in rows};start_page=max(1,int(state.get('next_page',1)));finished=False
            for page in range(start_page,maxpages+1):
                payload=None;err=None
                for attempt in range(len(delays)+1):
                    if attempt:time.sleep(float(delays[attempt-1]))
                    try:
                        payload=asyncio.run(_search(kw,page,a.strftime('%Y-%m-%d'),b.strftime('%Y-%m-%d')))
                        err=None;break
                    except Exception as e:
                        err=repr(e);logging.warning('B站请求失败 keyword=%s window=%s page=%d retry=%d: %s',kw,win,page,attempt,err)
                if err:
                    fails.append([kw,win,page,err]);statuses.append([kw,win,len(rows),'failed']);break
                items=_items(payload)
                if not items:
                    finished=True
                    break
                for x in items:
                    bvid=str(x.get('bvid') or '').upper();published=_pubtime(x,tz)
                    if not published:
                        skipped_bad_time+=1;continue
                    if not bvid:continue
                    dt=datetime.fromisoformat(published)
                    if not (a<=dt<b):continue
                    if bvid in seen:continue
                    seen.add(bvid)
                    clean_title=html.unescape(re.sub(r'<[^>]+>','',str(x.get('title',''))))
                    rows.append({'platform':'Bilibili','title':clean_title,'item_id':bvid,'url':f'https://www.bilibili.com/video/{bvid}','published_at':published,'author':x.get('author',''),'tags':'','description':x.get('description',''),'classification_hint':f'搜索来源关键词：{kw}','verification':'搜索结果初筛-需打开作品核验标签与内容'})
                # 原子保存检查点：中断后从下一页继续。
                state={'complete':False,'next_page':page+1,'items':rows}
                tmp=cf.with_suffix('.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False),encoding='utf-8');tmp.replace(cf)
                time.sleep(random.uniform(lo,hi))
            if finished:
                state={'complete':True,'next_page':0,'items':rows}
                statuses.append([kw,win,len(rows),'complete'])
            else:
                state={'complete':False,'next_page':max(start_page, int(state.get('next_page',start_page))),'items':rows}
                statuses.append([kw,win,len(rows),'truncated'])
                logging.warning('该任务未完整结束，将在下次运行续采：%s %s next_page=%s',kw,win,state['next_page'])
            tmp=cf.with_suffix('.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False),encoding='utf-8');tmp.replace(cf)
            allrows.extend(rows)
            logging.info('B站采集 keyword=%s window=%s rows=%d complete=%s',kw,win,len(rows),finished)
    if fails:
        exists=Path(failed_path).exists()
        with open(failed_path,'a',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            if not exists:w.writerow(['关键词','时间窗口','页码','失败原因'])
            w.writerows(fails)
    status_path=Path(failed_path).parent/'window_status.csv'
    with status_path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['关键词','时间窗口','本窗口条数','状态'])
        st=Counter(x[3] for x in statuses)
        for k,v in sorted(st.items()):logging.info('窗口状态 %s：%d 个',k,v)
        w.writerows(statuses)
    logging.info('B站采集结束：%d条，失败任务%d个，缺失/异常发布时间跳过%d条，窗口状态见%s',len(allrows),len(fails),skipped_bad_time,status_path)
    return allrows
