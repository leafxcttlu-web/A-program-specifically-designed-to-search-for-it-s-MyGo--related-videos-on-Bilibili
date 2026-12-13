# -*- coding: utf-8 -*-
from __future__ import annotations
import csv,json,logging,re,hashlib,html
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
try:
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
except Exception:
    ILLEGAL_CHARACTERS_RE=re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
ROOT=Path(__file__).resolve().parent
TZ='Asia/Shanghai'
def configure_timezone(tz):
    global TZ
    try:
        ZoneInfo(tz); TZ=tz
    except Exception: logging.warning('时区 %s 无效，仍用 %s',tz,TZ) if False else None
TAXONOMY=json.loads((ROOT/'taxonomy.json').read_text(encoding='utf-8'))
FIELDS=['标题','BV号/作品ID','原始链接','精确时间','作者','标签（派系+CP范围）','大体内容','年份','平台','主分类编号','主分类','派系范围','CP标签','角色标签','系列名称','相关性','分类依据','候选派系','原始标签','来源线索','核验状态','原始时间字符串','软重复组']
ALIASES={
'title':['title','标题','作品标题','illust_title','视频名字','稿件标题','名称'],'description':['description','大体内容','内容摘要','正文摘要','内容','简介','描述'],'tags':['tags','标签','原始标签','tag','视频标签'],'content':['content','正文','文本'],'classification_hint':['classification_hint','来源线索','搜索线索'],'published_at':['published_at','发布时间','精确时间','时间','创建时间','发布日期','create_date'],'platform':['platform','平台','来源平台'],'item_id':['item_id','BV号/作品ID','BV号','作品ID','illust_id','post_id','bv号','稿件ID'],'url':['url','原始链接','链接','作品链接'],'author':['author','作者','发布者','用户名','作者名称','UP主','up主'],'series':['series','系列名称','系列','合集名称'],'characters':['characters','角色标签','角色'],'cps':['cps','CP标签','CP'],'scope':['scope','派系范围','作品范围'],'manual_category':['manual_category','人工分类编号','人工指定分类'],'category_id':['category_id','主分类编号','分类编号'],'category_name':['category_name','主分类','派别'],'verification':['verification','核验状态'],'classification_reason':['classification_reason','分类依据'],'candidate_categories':['candidate_categories','候选派系'],'soft_duplicate_group':['soft_duplicate_group','软重复组']}
CHARACTER_ALIASES={'高松燈':['高松燈','高松灯','Tomori Takamatsu'],'千早愛音':['千早愛音','千早爱音','Anon Chihaya'],'長崎そよ':['長崎そよ','长崎素世','Soyo Nagasaki'],'椎名立希':['椎名立希','Taki Shiina'],'要楽奈':['要楽奈','要乐奈','Rana Kaname'],'豊川祥子':['豊川祥子','丰川祥子','Sakiko Togawa'],'若葉睦':['若葉睦','若叶睦','Mutsumi Wakaba'],'三角初華':['三角初華','三角初华','Uika Misumi'],'八幡海鈴':['八幡海鈴','八幡海铃','Umiri Yahata'],'祐天寺にゃむ':['祐天寺にゃむ','祐天寺若麦','Nyamu Yutenji'],'sumimi':['sumimi','すみみ']}
CP_ALIASES={'爱素':['爱素','愛素','あのそよ','ansy','anon×soyo','soyo×anon','愛音×素世','素世×愛音'],'爱灯':['爱灯','愛燈','ともあの','愛音×燈','燈×愛音'],'爱祥':['爱祥','愛祥','anon×sakiko','sakiko×anon','愛音×祥子','祥子×愛音'],'素睦':['素睦','そよむつ','soyo×mutsumi','そよ×むつみ','むつみ×そよ'],'睦祥':['睦祥','むつさき','mutsumi×sakiko','睦×祥子','祥子×睦'],'初祥':['初祥','uika×sakiko','sakiko×uika','初華×祥子','祥子×初華'],'海希':['海希','umiri×taki','taki×umiri','海鈴×立希','立希×海鈴'],'灯祥':['灯祥','tomori×sakiko','sakiko×tomori','燈×祥子','祥子×燈'],'爱all':['爱all','愛音all'],'素all':['素all','そよall'],'祥all':['祥all','祥子all']}
def pick(r,k,default=''):
    for a in ALIASES.get(k,[k]):
        if a in r and r[a] not in (None,''): return r[a]
    return default
def txt(v):
    if v is None:return ''
    if isinstance(v,(list,tuple,set)):v='、'.join(map(str,v))
    return ILLEGAL_CHARACTERS_RE.sub('',html.unescape(str(v))).strip()
def parse_dt(v):
    s=txt(v).replace('Z','+00:00')
    try:return datetime.fromisoformat(s) if s else None
    except:return None
def norm_time(v):
    d=parse_dt(v)
    if d is None: return ''
    try:
        if d.tzinfo is None: d=d.replace(tzinfo=ZoneInfo(TZ))
        return d.astimezone(ZoneInfo(TZ)).isoformat(timespec='seconds')
    except Exception: return txt(v)
def infer_year(v):
    d=parse_dt(v)
    if d:return d.year if 2015<=d.year<=2100 else ''
    m=re.search(r'\b(20\d{2})\b',txt(v)); y=int(m.group(1)) if m else 0
    return y if 2015<=y<=2100 else ''
def classify(r,reprocess=False):
    m=pick(r,'manual_category')
    if m:
        try:
            n=int(m)
            if 1<=n<=17:return n,TAXONOMY[n-1]['name'],[],'人工指定分类'
        except:pass
    if not reprocess:
        old=pick(r,'category_id')
        try:
            n=int(old)
            if 1<=n<=17:return n,TAXONOMY[n-1]['name'],[], '沿用导入文件已有分类'
        except:pass
        oldname=pick(r,'category_name')
        for t in TAXONOMY:
            if oldname==t['name']:return t['id'],t['name'],[],'沿用导入文件已有分类'
    hay=' '.join(txt(pick(r,k)) for k in ['title','description','tags','content','classification_hint']).lower()
    scores=[]
    for t in TAXONOMY[:-1]:
        if any(x.lower() in hay for x in t.get('exclude_keywords',[])):continue
        hits=[x for x in t['keywords'] if x.lower() in hay]
        if not hits:continue
        if t['id']==14 and not any(x in hay for x in ['音游','phigros','arcaea','ournotes','maimai','谱面','打歌','自制谱','音击','bangdream音游']):continue
        if t['id']==16 and not any(x in hay for x in ['咕嘎','gmod咕嘎','gmod无厘头']):continue
        score=sum(3 if len(x)>=4 else 2 if len(x)>=3 else 1 for x in hits)+t.get('priority',0)/100
        scores.append((score,t['id'],hits))
    if not scores:return 17,'其他',[],'未命中前16类，待人工复核'
    scores.sort(reverse=True); best=scores[0]
    candidates=[TAXONOMY[x[1]-1]['name'] for x in scores[1:]]
    return best[1],TAXONOMY[best[1]-1]['name'],candidates,'命中：'+'、'.join(best[2][:8])+('；多派候选：'+'、'.join(candidates) if candidates else '')
def infer_tags(r):
    hay=' '.join(txt(pick(r,k)) for k in ['title','description','tags','content']).lower()
    chars=[n for n,als in CHARACTER_ALIASES.items() if any(a.lower() in hay for a in als)]
    cps=[n for n,als in CP_ALIASES.items() if any(a.lower() in hay for a in als)]
    cps=[c for c in cps if not re.search(r'(不是|并非|无关|拒绝).{0,8}'+re.escape(c),hay)]
    return '、'.join(chars),'、'.join(cps)
def infer_scope(r):
    h=' '.join(txt(pick(r,k)) for k in ['title','description','content','tags']).lower()
    out=[]
    if _any(h,_L1C,[k for k in L1_KW if k in ('高松燈','高松灯','千早愛音','千早爱音','長崎そよ','长崎素世','椎名立希','要楽奈','要乐奈','迷途之子')]) or re.search(r'(?<![a-z0-9])mygo(?![a-z0-9])|(?<![a-z0-9])crychic(?![a-z0-9])',h): out.append('MyGO')
    if _any(h,[re.compile(r'(?<![a-z0-9])ave\s*mujica|(?<![a-z0-9])mujica(?![a-z0-9])',re.I)],[k for k in L1_KW if k in ('豐川祥子','丰川祥子','若葉睦','若叶睦','三角初華','三角初华','八幡海鈴','八幡海铃','祐天寺にゃむ','祐天寺若麦','母鸡卡','颂乐人偶')]): out.append('Ave Mujica')
    if re.search(r'(?<![a-z0-9])sumimi(?![a-z0-9])',h): out.append('sumimi')
    return ' / '.join(dict.fromkeys(out)) if out else '未识别'
def infer_series(title):
    s=txt(title)
    patterns=[r'^\s*(【[^】]{2,40}】)',r'^\s*(\[[^\]]{2,40}\])',r'^\s*(《[^》]{2,40}》)',r'^\s*(.{2,28}?)(?:\s*[-—_]\s*)?(?:第?\s*[0-9一二三四五六七八九十百]+[章节话回集篇])',r'^\s*(.{2,24}?)[#＃]\s*\d+']
    for p in patterns:
        m=re.search(p,s)
        if m:
            x=m.group(1).strip(' []【】《》')
            if len(x)>=2:return x
    return ''
# ===== 关联识别：两级证据制（短词必须与企划硬证据共现，避免撞名）=====
# L1 独立成立：作品名 / 乐队名 / 角色全名，唯一指向本企划
# \b 在 CJK 文本下会把汉字当单词字符导致漏判，改为仅排斥相邻英文数字
def _aw(core,allow_prefix_attach=False):
    left='' if allow_prefix_attach else r'(?<![a-z0-9])'
    return left+core+r'(?![a-z0-9])'
L1_RE=[_aw('mygo'),_aw(r'my\s*go\s*!{1,5}'),_aw(r'ave\s*mujica',True),_aw('mujica'),_aw('crychic'),_aw('rangomy'),_aw(r'taki\s*shiina'),_aw('takamatsu'),_aw('sumimi'),_aw('it has to be'),_aw('迷子ですわよ',True)]
L1_KW=['高松燈','高松灯','千早愛音','千早爱音','長崎そよ','长崎素世','椎名立希','要楽奈','要乐奈',
 '豐川祥子','丰川祥子','豊川祥子','八幡海鈴','三角初華','若葉睦','若叶睦','三角初華','三角初华','八幡海鈴','八幡海铃','祐天寺にゃむ','祐天寺若麦',
 '迷途之子','颂乐人偶','母鸡卡']
# L2 需与 L1 共现才可信：CP 简称、罗马音、乐队别名，日常语境大量撞名
L2_RE=[_aw('ansy'),_aw('soyo'),_aw('tomori'),_aw(r'anon\s*[×x]\s*soyo')]
L2_KW=['あのそよ','そよむつ','むつさき','ともあの','うみき','うみそよ','爱素','爱灯','爱祥','素睦','睦祥','初祥','海希','灯祥','素灯','祥爱','mygo迷','立希','爱音','素世','乐奈','祥子']
GENERIC=['迷子','まいご','my heart will go','my goal','go on','邦多利','バンドリ','bandg','bandori','迷子園','迷子の子猫','羽生迷子']
_L1C=[re.compile(x,re.I) for x in L1_RE];_L2C=[re.compile(x,re.I) for x in L2_RE]
def _any(text,regs,kws):
    if any(r.search(text) for r in regs): return True
    return any(k.lower() in text for k in kws)
def relation_evidence(r):
    """返回（证据等级, 命中的L1词, 命中的L2词）。搜索词本身不算证据。"""
    h=' '.join(txt(pick(r,k)) for k in ['title','description','content']).lower()
    g=' '.join(txt(pick(r,k)) for k in ['tags']).lower()
    l1=[k for k in L1_KW if k.lower() in h or k.lower() in g]
    if any(x in ('立希','爱音','素世','乐奈','祥子') for x in l1): l1=[k for k in l1 if k not in ('立希','爱音','素世','乐奈','祥子')]
    l1_hit=bool(l1) or any(r.search(h) or r.search(g) for r in _L1C)
    l2=[k for k in L2_KW if k.lower() in h or k.lower() in g]
    l2_hit=bool(l2) or any(r.search(h) or r.search(g) for r in _L2C)
    if l1_hit: return 'L1',l1,l2
    if l2_hit: return 'L2',[],l2
    if any(x in h or x in g for x in GENERIC): return '泛用词',[],[]
    return '无',[],[]
def infer_relevance(r):
    lv,_,_=relation_evidence(r)
    if lv=='L1': return '强'
    if lv=='L2': return '中'
    if lv=='泛用词': return '无关'
    return '弱' if txt(pick(r,'classification_hint')) else '存疑'
def normalize(raw,reprocess=False):
    r={k:pick(raw,k) for k in ALIASES};title=txt(r['title']);published=txt(r['published_at']);tags=txt(r['tags']);desc=txt(r['description'])
    unified=dict(raw);unified.update({'title':title,'description':desc,'tags':tags,'content':r['content'],'classification_hint':r['classification_hint']})
    cid,cname,candidates,reason=classify(unified,reprocess)
    oldreason=pick(raw,'classification_reason')
    if oldreason and not reprocess:reason=txt(oldreason)
    chars,cps=infer_tags(unified)
    scope=txt(r['scope'])
    relevance=infer_relevance(unified)
    sc=scope or infer_scope(unified)
    cpv=txt(r['cps']) or cps; chv=txt(r['characters']) or chars
    tag_parts=[x for x in [cname,sc if sc!='未识别' else ''] if x]
    if cpv: tag_parts.append('CP:'+cpv)
    if chv: tag_parts.append('角色:'+chv)
    tag_summary=' | '.join(dict.fromkeys(tag_parts))
    series=txt(r['series']) or (infer_series(title) if cid in (1,3,5,6,9) else '')
    fp=(txt(r['author']).lower()+'|'+re.sub(r'\W+','',title.lower()))
    return {'年份':infer_year(published),'平台':txt(r['platform']),'标题':title,'BV号/作品ID':txt(r['item_id']),'原始链接':txt(r['url']),'精确时间':norm_time(published),'作者':txt(r['author']),'原始标签':tags,'主分类编号':cid,'主分类':cname,'候选派系':txt(r['candidate_categories']) or '、'.join(candidates),'角色标签':txt(r['characters']) or chars,'CP标签':txt(r['cps']) or cps,'派系范围':sc,'系列名称':series,'大体内容':desc or (('标签：'+tags) if tags else ''),'分类依据':reason,'来源线索':txt(r['classification_hint']),'核验状态':txt(r['verification']) or '机器初筛-待人工核验','相关性':relevance,'标签（派系+CP范围）':tag_summary,'原始时间字符串':txt(r['published_at']),'软重复组':txt(r['soft_duplicate_group']) or (hashlib.sha1(fp.encode()).hexdigest()[:12] if title else '')}
def load_records(path):
    p=Path(path)
    if not p.exists():return []
    if p.suffix.lower()=='.json':
        d=json.loads(p.read_text(encoding='utf-8'));return d if isinstance(d,list) else d.get('items',[])
    if p.suffix.lower() in ('.csv','.tsv'):
        with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f,delimiter='\t' if p.suffix.lower()=='.tsv' else ','))
    if p.suffix.lower() in ('.xlsx','.xlsm'):
        ws=load_workbook(p,read_only=True,data_only=True).active;rows=list(ws.values)
        return [dict(zip(map(str,rows[0]),row)) for row in rows[1:]] if rows else []
    return []
def identity(r):
    p=txt(r.get('平台')).lower();i=txt(r.get('BV号/作品ID')).upper()
    if i:return ('id',p,i)
    u=txt(r.get('原始链接')).rstrip('/').lower()
    if u:return ('url',p,u)
    return ('fallback',p,txt(r.get('标题')).lower(),txt(r.get('作者')).lower(),txt(r.get('精确时间')))
REL_RANK={'强':4,'中':3,'存疑':2,'弱':1,'无关':0}
MERGE_SKIP=('主分类编号','主分类','候选派系','分类依据','相关性')
def _rank(r):
    return REL_RANK.get(txt(r.get('相关性')),0)
def deduplicate(records,reprocess=False):
    groups={};order=[]
    for raw in records:
        n=normalize(raw,reprocess)
        k=identity(n)
        if k not in groups:
            groups[k]=[];order.append(k)
        groups[k].append(n)
    out=[]
    for k in order:
        g=groups[k]
        if len(g)==1:
            out.append(g[0]);continue
        g.sort(key=lambda r:(-_rank(r),0 if int(txt(r.get('主分类编号')) or 17)!=17 else 1))
        best=g[0];keep=dict(best)
        if _rank(g[-1])<_rank(best):
            keep['分类依据']=txt(keep.get('分类依据'))+'（同ID多源合并，取证据最强记录）'
        for n in g[1:]:
            for f in FIELDS:
                if f in MERGE_SKIP: continue
                if not txt(keep.get(f)) and txt(n.get(f)): keep[f]=n[f]
        out.append(keep)
    return out
def sort_records(rs):
    return sorted(rs,key=lambda r:((r['系列名称'] or 'ZZ_未识别系列'),r['精确时间'],r['标题']) if r['主分类编号']==3 else (r['精确时间'],r['标题']))
EXPORT_FIELDS=['标题','BV号/作品ID','精确时间','作者','标签（派系+CP范围）','大体内容']
EXPORT_WIDTHS=[46,14,18,16,28,44]
def brief(v,limit=90):
    t=re.sub(r'\s+',' ',txt(v)).strip()
    return t if len(t)<=limit else t[:limit].rstrip()+'…'
FOCUS=[1,2,3,4,5,6]  # MAD/填词/二创/分析/剧场/手书：二创文学艺术重点六派
RELATED=('强','中')
def write_xlsx(path,records,sheet='作品档案'):
    wb=Workbook();ws=wb.active;ws.title=sheet;ws.append(EXPORT_FIELDS)
    for r in records:
        ws.append([brief(r.get(k,'')) if k=='大体内容' else txt(r.get(k,'')) for k in EXPORT_FIELDS])
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='394867');c.alignment=Alignment(horizontal='center')
    for i,w in enumerate(EXPORT_WIDTHS,1):ws.column_dimensions[get_column_letter(i)].width=w
    for row in ws.iter_rows(min_row=2):
        for c in row:c.alignment=Alignment(vertical='top',wrap_text=True)
    Path(path).parent.mkdir(parents=True,exist_ok=True);wb.save(path)

def write_summary(path,year,rs):
    wb=Workbook(); ws=wb.active; ws.title='年度总结'
    rel=[r for r in rs if r['相关性'] in RELATED]; drop=len(rs)-len(rel)
    def row(v): ws.append(v)
    plats=Counter(txt(r.get('平台')) or '未标注' for r in rs)
    tagged=sum(1 for r in rs if txt(r.get('原始标签')))
    src='、'.join(f'{k} {v} 条' for k,v in plats.most_common())
    row([f'{year} 年归档总结（数据来源：{src}）']); ws['A1'].font=Font(bold=True,size=14)
    row([])
    row(['一、总量与关联过滤'])
    for k,v in [('原始采集条数',len(rs)),('判定有关联（强+中）',len(rel)),('判定无关联/仅撞名，已排除',drop)]: row([k,v])
    row([])
    row(['二、关联强度分布'])
    for k,v in Counter(r['相关性'] for r in rs).most_common(): row([k,v])
    row([])
    row(['三、十七派分布（仅有关联）'])
    row(['派系','条数','其中强关联','占有关联比'])
    for t in TAXONOMY:
        sub=[r for r in rel if r['主分类编号']==t['id']]
        row([f"{t['id']:02d}_{t['name']}",len(sub),sum(1 for r in sub if r['相关性']=='强'),f"{(len(sub)/len(rel)*100):.1f}%" if rel else '0%'])
    row([])
    row(['四、二创文学艺术重点六派'])
    for t in TAXONOMY:
        if t['id'] not in FOCUS: continue
        sub=[r for r in rel if r['主分类编号']==t['id']]
        note={1:'依靠歌曲与原作品画面剪辑抒发或误导，表达创作者对角色的情感共鸣',2:'依靠填词或原创歌曲，抒发强调并分析角色情感',3:'主要目的所在：视觉小说、连接文本的视频与纯文本作品，纳四海为一心',4:'依据原作、官方衍生与线下采访做剧情/人物/心理分析',5:'原作片段配文本与AI配音的独立叙事演出，多为角色互动，与二创派有本质区别',6:'以绘画、动作、建模重点突出对某角色的喜爱或宣传'}[t['id']]
        row([f"{t['id']:02d}_{t['name']}",len(sub),note])
    row([])
    row(['五、月度发布节奏（有关联）'])
    row(['月份','条数','强关联'])
    for m in [f'{year}-{i:02d}' for i in range(1,13)]:
        sub=[r for r in rel if r['精确时间'][:7]==m]
        row([m,len(sub),sum(1 for r in sub if r['相关性']=='强')])
    row([])
    row(['六、CP 热度（有关联）'])
    for k,v in Counter(c for r in rel for c in (r['CP标签'] or '').split('、') if c).most_common(15): row([k,v])
    row([])
    row(['七、说明'])
    row(['关联判定采用两级证据制：作品名、乐队名、角色全名等唯一指向企划的证据判为「强」；ansy、爱素、素睦、sumimi 等日常大量撞名的简称/罗马音需与其他线索共现才判「中」；仅命中「迷子」「my heart will go」等泛用词判为「无关」并剔除。'])
    row(['派系为机器初筛结果，需人工复核；同一作品若被多个关键词重复命中，按证据最强的记录合并，真实标签优先。'])
    row([f'本年度带平台原始标签的记录 {tagged} 条，占 {tagged/len(rs)*100:.1f}%；标签能显著提升分类准确度，其余仅靠标题与简介推断。'])
    row(['采集通道：B站按 37 个相关词条 × 月窗口 × 发布时间排序检索，并并入按「标签含 mygo」抓取的历史表格；Pixiv 需自备 refresh token，LOFTER 需自行导出后导入，本次未覆盖，故本表不代表企划全量二创。'])
    for c in ws['1']:
        if c.value and str(c.value).startswith(('一','二','三','四','五','六','七')): c.font=Font(bold=True)
    for w,i in zip([26,10,12,12],range(1,5)): ws.column_dimensions[get_column_letter(i)].width=w
    ws.column_dimensions['C'].width=76; ws.column_dimensions['B'].width=12
    Path(path).parent.mkdir(parents=True,exist_ok=True); wb.save(path); return len(rel),drop

def export_archive(records,outdir):
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True);rs=deduplicate(records)
    write_xlsx(out/'全平台总数据库.xlsx',sorted([r for r in rs if r['相关性'] in RELATED],key=lambda r:(str(r['年份']),r['精确时间'])))
    (out/'all_records.json').write_text(json.dumps(rs,ensure_ascii=False,indent=2),encoding='utf-8')
    years=sorted({int(r['年份']) for r in rs if str(r['年份']).isdigit()});unknown=[r for r in rs if not str(r['年份']).isdigit()]
    for y in years:
        yd=out/str(y);yd.mkdir(exist_ok=True)
        all_yr=[r for r in rs if str(r['年份'])==str(y)]
        yr=[r for r in all_yr if r['相关性'] in RELATED]
        for t in TAXONOMY:
            sub=sort_records([r for r in yr if r['主分类编号']==t['id']]);write_xlsx(yd/(f"{t['id']:02d}_{t['name']}.xlsx"),sub,t['name'])
        foc=sort_records([r for r in yr if r['主分类编号'] in FOCUS])
        write_xlsx(yd/'重点-二创文学艺术六派.xlsx',foc,'二创文学艺术六派')
        if yr: write_xlsx(yd/'本年度全部相关.xlsx',sort_records(yr),'全部相关作品')
        write_summary(yd/'年度总结.xlsx',y,all_yr)
    if unknown:
        ud=out/'未知年份';ud.mkdir(exist_ok=True);write_xlsx(ud/'未知年份待核验.xlsx',unknown,'未知年份')
    summary=[]
    for y in years:
        sub=[r for r in rs if str(r['年份'])==str(y)];summary.append({'年份':y,'总数':len(sub),**dict(Counter(r['主分类'] for r in sub))})
    (out/'年度统计.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return len(rs),years,len(unknown)
