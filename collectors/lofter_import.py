# -*- coding: utf-8 -*-
from pathlib import Path
import csv,json
from archive_core import ALIASES,pick

def normalize_row(row):
    out=dict(row)
    for key in ALIASES:
        value=pick(row,key)
        if value not in ('',None):out[key]=value
    out.setdefault('platform','LOFTER')
    return out

def import_lofter(folder):
    folder=Path(folder);rows=[]
    if not folder.exists():return rows
    for p in list(folder.glob('*.json'))+list(folder.glob('*.csv')):
        try:
            if p.suffix.lower()=='.json':
                data=json.loads(p.read_text(encoding='utf-8'));data=data.get('items',[]) if isinstance(data,dict) else data
                rows.extend(normalize_row(x) for x in data)
            else:
                with p.open(encoding='utf-8-sig',newline='') as f:rows.extend(normalize_row(x) for x in csv.DictReader(f))
        except Exception as e:print(f'[LOFTER导入失败] {p.name}: {e}')
    return rows
