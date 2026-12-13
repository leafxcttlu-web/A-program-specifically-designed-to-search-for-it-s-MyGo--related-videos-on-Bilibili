import unittest,tempfile
from pathlib import Path
from archive_core import normalize,deduplicate,export_archive,load_records
class RegressionTests(unittest.TestCase):
 def test_chinese_headers_classify(self):
  r=normalize({'平台':'Bilibili','标题':'丰川祥子同人文 第一话','标签':'同人文、小说','发布时间':'2024-01-02'})
  self.assertEqual(r['主分类编号'],3);self.assertIn('豊川祥子',r['角色标签'])
 def test_roundtrip_preserves_year_category(self):
  with tempfile.TemporaryDirectory() as d:
   export_archive([{'平台':'Bilibili','标题':'MyGO 爱素同人文 第一章','发布时间':'2022-04-01T10:00:00+08:00','标签':'小说','主分类编号':3,'主分类':'二创派','原始链接':'https://x/a'}],Path(d)/'out')
   again=deduplicate(load_records(Path(d)/'out'/'all_records.json'))[0]
   self.assertEqual(again['年份'],2022);self.assertEqual(again['主分类编号'],3)
 def test_manual_category_priority(self):self.assertEqual(normalize({'title':'同人小说','published_at':'2024-01-01','manual_category':4})['主分类编号'],4)
 def test_existing_category_preserved(self):
  r=normalize({'标题':'随便','精确时间':'2023-02-01','主分类编号':9});self.assertEqual(r['年份'],2023);self.assertEqual(r['主分类编号'],9)
 def test_1970_invalid_year(self):self.assertEqual(normalize({'title':'test','published_at':'1970-01-01T08:00:00+08:00'})['年份'],'')
 def test_id_case_dedup(self):
  rows=[{'平台':'Bilibili','BV号/作品ID':'BV1aa','标题':'x'},{'平台':'Bilibili','BV号/作品ID':'bv1aa','标题':'x','原始链接':'https://bilibili.com/video/BV1aa'}]
  self.assertEqual(len(deduplicate(rows)),1)
 def test_series_order(self):
  with tempfile.TemporaryDirectory() as d:
   export_archive([{'平台':'Pixiv','标题':'《星夜》MyGO第二话','发布时间':'2024-01-02','标签':'同人文'},{'平台':'Pixiv','标题':'《星夜》MyGO第一话','发布时间':'2024-01-01','标签':'同人文'}],d)
   from openpyxl import load_workbook
   ws=load_workbook(Path(d)/'2024'/'03_二创派.xlsx',data_only=True).active
   rows=list(ws.values);i=rows[0].index('标题')
   self.assertEqual([x[i] for x in rows[1:]],['《星夜》MyGO第一话','《星夜》MyGO第二话'])
 def test_guga(self):self.assertEqual(normalize({'title':'MyGO 咕嘎视频 GMod'})['主分类编号'],16)
 def test_live_interview_not_offline(self):self.assertNotEqual(normalize({'title':'对2nd LIVE的展望 官方访谈'})['主分类编号'],8)
 def test_general_bangdream_not_rhythm_game(self):self.assertNotEqual(normalize({'title':'原来邦多利是这样的企划啊'})['主分类编号'],14)
 def test_negative_cp_phrase_not_tagged(self):
  r=normalize({'title':'不是爱素，讨论其他组合'})
  self.assertNotIn('爱素',r['CP标签'])
 def test_illegal_chars_removed(self):
  r=normalize({'平台':'Bilibili','标题':'\x08【RuLu - 指切迷子】Guitar Solo','发布时间':'2022-09-01'})
  self.assertNotIn('\x08',r['标题'])
  with tempfile.TemporaryDirectory() as d: export_archive([r],d)
 def test_scope_not_from_search_keyword(self):
  r=normalize({'平台':'Bilibili','标题':'假面骑士Na-Go 观后','发布时间':'2022-06-01','classification_hint':'搜索来源关键词：mygo'})
  self.assertEqual(r['派系范围'],'未识别');self.assertEqual(r['相关性'],'弱')
 def test_relevance_strong_when_title_matches(self):
  r=normalize({'平台':'Bilibili','标题':'MyGO 演奏カバー','发布时间':'2022-06-01'})
  self.assertEqual(r['派系范围'],'MyGO');self.assertEqual(r['相关性'],'强')
 def test_dedup_merges_missing_fields(self):
  rows=[{'平台':'Bilibili','BV号/作品ID':'BV1CC','标题':'MyGO 同人文','发布时间':'2022-05-01'},{'平台':'Bilibili','BV号/作品ID':'BV1CC','标题':'MyGO 同人文','发布时间':'2022-05-01','作者':'UP主甲','原始链接':'https://www.bilibili.com/video/BV1CC'}]
  out=deduplicate(rows)
  self.assertEqual(len(out),1);self.assertEqual(out[0]['作者'],'UP主甲');self.assertIn('BV1CC',out[0]['原始链接'])
 def test_merge_keeps_strongest_evidence(self):
  weak={'平台':'Bilibili','bv号':'BV1TESTMERGE01','视频名字':'某视频','发布时间':'2023-05-05 12:00:00','作者名称':'UP甲'}
  strong={'平台':'Bilibili','bv号':'BV1TESTMERGE01','视频名字':'某视频','发布时间':'2023-05-05 12:00:00','作者名称':'UP甲','标签':'MyGO,千早爱音,长崎素世,爱素,MAD'}
  for order in ([weak,strong],[strong,weak]):
   merged=deduplicate(order)
   self.assertEqual(len(merged),1)
   r=merged[0]
   self.assertEqual(r['相关性'],'强')
   self.assertIn('爱素',r['CP标签'])
   self.assertTrue(r['标签（派系+CP范围）'])
   self.assertIn('同ID多源合并',r['分类依据'])
 def test_bare_id_alias_not_used(self):
  r=normalize({'平台':'Bilibili','标题':'MyGO','id':'99887766','发布时间':'2022-05-01'})
  self.assertEqual(r['BV号/作品ID'],'')
 def test_naive_time_normalized(self):
  r=normalize({'平台':'Bilibili','标题':'MyGO 手书','发布时间':'2022-05-01T02:00:00','原始标签':'x'})
  self.assertEqual(r['精确时间'],'2022-05-01T02:00:00+08:00');self.assertEqual(r['原始时间字符串'],'2022-05-01T02:00:00')
 def test_series_for_mad(self):
  r=normalize({'平台':'Bilibili','标题':'【MyGO混剪】星河 第二篇','发布时间':'2022-05-01','tags':'mad'})
  self.assertEqual(r['主分类编号'],1);self.assertEqual(r['系列名称'],'MyGO混剪')
 def test_gmod_plain_goes_other_game(self):
  self.assertEqual(normalize({'title':'GMod 沙盒整活实况','tags':'gmod'})['主分类编号'],15)
 def test_unknown_year_exported(self):
  with tempfile.TemporaryDirectory() as d:
   export_archive([{'平台':'LOFTER','标题':'无日期作品'}],d);self.assertTrue((Path(d)/'未知年份'/'未知年份待核验.xlsx').exists())
if __name__=='__main__':unittest.main()
