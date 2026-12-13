import unittest,pathlib
from datetime import datetime
from zoneinfo import ZoneInfo
from collectors.bilibili import windows,_pubtime
class BilibiliTimeTests(unittest.TestCase):
 def test_shanghai_month_window(self):
  a,b=next(windows('2025-04-01','2025-04-30','Asia/Shanghai'))
  self.assertEqual(a.isoformat(),'2025-04-01T00:00:00+08:00')
  self.assertEqual(b.isoformat(),'2025-05-01T00:00:00+08:00')
 def test_zero_pubtime_is_missing(self):self.assertIsNone(_pubtime({'pubdate':0},ZoneInfo('Asia/Shanghai')))
 def test_window_end_day_included(self):
  ws=list(windows('2022-01-01','2022-01-31','Asia/Shanghai'))
  self.assertEqual(len(ws),1)
  a,b=ws[0]
  self.assertEqual(a.isoformat(),'2022-01-01T00:00:00+08:00')
  self.assertEqual(b.isoformat(),'2022-02-01T00:00:00+08:00')
  self.assertTrue(a<=datetime(2022,1,31,23,59,tzinfo=ZoneInfo('Asia/Shanghai'))<b)
 def test_full_year_window_count(self):self.assertEqual(len(list(windows('2022-01-01','2022-12-31','Asia/Shanghai'))),12)
 def test_search_receives_inclusive_dates(self):
  import collectors.bilibili as B, asyncio, tempfile, json
  seen=[]
  ts=int(datetime(2022,3,5,12,tzinfo=ZoneInfo('Asia/Shanghai')).timestamp())
  async def fake(kw,page,start,end):
   seen.append((kw,page,start,end))
   if page==2:raise RuntimeError('模拟接口失败')
   return {'result':[{'bvid':'BV1AA','title':'MyGO 演奏','author':'u','pubdate':ts,'description':'d'},{'bvid':'BV1BB','title':'MyGO 翻唱','author':'u','pubdate':ts,'description':'d'}],'numPages':5}
  orig=B._search; B._search=fake
  try:
   with tempfile.TemporaryDirectory() as d:
    cfg={'timezone':'Asia/Shanghai','request_interval_min':0,'request_interval_max':0,'bilibili_max_pages_per_window':5,'retry_delays':[]}
    rows=B.fetch_bilibili(['mygo'],'2022-03-05','2022-03-05',cfg,cache_dir=str(pathlib.Path(d)/'c'),failed_path=str(pathlib.Path(d)/'l/failed.csv'))
    self.assertEqual(len(rows),2,'未采集到窗口内条目')
    self.assertEqual(seen[0][2],'2022-03-05');self.assertEqual(seen[0][3],'2022-03-06','结束日期未覆盖单日窗口当天')
    self.assertTrue(all(a<b for _,_,a,b in seen),'起止日期非法会触发库内 ValueError')
    cf=list((pathlib.Path(d)/'c').glob('*.json'))[0]
    st=json.loads(cf.read_text(encoding='utf-8'))
    self.assertFalse(st['complete']);self.assertEqual(st['next_page'],2,'失败页未记录续采位置')
    calls2=[]
    async def fake2(kw,page,start,end):
     calls2.append((page,start,end));return {'result':[],'numPages':5}
    B._search=fake2
    rows2=B.fetch_bilibili(['mygo'],'2022-03-05','2022-03-05',cfg,cache_dir=str(pathlib.Path(d)/'c'),failed_path=str(pathlib.Path(d)/'l/failed.csv'))
    self.assertEqual(calls2[0][0],2,'第二次运行未从失败页续采')
    self.assertEqual(len(rows2),2,'续采后条目重复累计')
    self.assertTrue(json.loads(cf.read_text(encoding='utf-8'))['complete'])
  finally:B._search=orig
if __name__=='__main__':unittest.main()
