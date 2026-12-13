# -*- coding: utf-8 -*-
import argparse,json,logging,sys
from pathlib import Path
from datetime import datetime
from collections import Counter
from archive_core import export_archive,load_records,deduplicate
from collectors.bilibili import fetch_bilibili
from collectors.pixiv import fetch_pixiv
from collectors.lofter_import import import_lofter

def setup_logging():
    Path('logs').mkdir(exist_ok=True);stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
    logging.basicConfig(level=logging.INFO,format='%(asctime)s [%(levelname)s] %(message)s',handlers=[logging.FileHandler(f'logs/run-{stamp}.log',encoding='utf-8'),logging.StreamHandler(sys.stdout)])
    return stamp

def main():
    p=argparse.ArgumentParser(description='MyGO / Ave Mujica Archive 2.1')
    p.add_argument('--config',default='config.json');p.add_argument('--start');p.add_argument('--end');p.add_argument('--platforms',default='bilibili,pixiv,lofter');p.add_argument('--import-file',action='append',default=[]);p.add_argument('--reprocess',action='store_true',help='忽略已有分类并重新分类')
    a=p.parse_args();stamp=setup_logging();cfg=json.loads(Path(a.config).read_text(encoding='utf-8'));start=a.start or cfg['start_date'];end=a.end or cfg['end_date'];platforms={x.strip().lower() for x in a.platforms.split(',') if x.strip()}
    logging.info('运行开始 stamp=%s start=%s end=%s platforms=%s reprocess=%s',stamp,start,end,sorted(platforms),a.reprocess)
    logging.info('配置摘要 keywords=%d timezone=%s request_interval=%s-%s bilibili_max_pages=%s',len(cfg.get('keywords',[])),cfg.get('timezone'),cfg.get('request_interval_min'),cfg.get('request_interval_max'),cfg.get('bilibili_max_pages_per_window'))
    records=[]
    if 'bilibili' in platforms:
        try:records+=fetch_bilibili(cfg['keywords'],start,end,cfg)
        except Exception:logging.exception('B站采集器异常终止')
    if 'pixiv' in platforms and cfg.get('pixiv_enabled',False):
        try:records+=fetch_pixiv(cfg['keywords'],start,end)
        except Exception:logging.exception('Pixiv采集器异常终止')
    elif 'pixiv' in platforms:logging.info('Pixiv默认关闭；设置 refresh token 并启用配置后运行')
    if 'lofter' in platforms:
        imported=import_lofter(cfg.get('lofter_import_dir','imports/lofter'));records+=imported;logging.info('LOFTER导入%d条',len(imported))
    for f in a.import_file:
        data=load_records(f);records+=data;logging.info('导入文件 %s：%d条',f,len(data))
    normalized=deduplicate(records,reprocess=a.reprocess);count,years,unknown=export_archive(normalized,cfg.get('output_dir','output'))
    logging.info('归档完成 records=%d years=%s unknown_year=%d category_counts=%s',count,years,unknown,dict(Counter(x['主分类'] for x in normalized)))
if __name__=='__main__':main()
