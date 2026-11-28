import csv
import importlib.util
import tempfile
import unittest
import sys
import types
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_csv_dicts(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


class FetcherRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 测试仅加载脚本逻辑，不安装或访问 B 站 API。
        fake_search = types.ModuleType("bilibili_api.search")
        fake_search.SearchObjectType = types.SimpleNamespace(VIDEO="video")
        fake_search.OrderVideo = types.SimpleNamespace(PUBDATE="pubdate")
        fake_search.search_by_type = lambda **kwargs: {}
        fake_package = types.ModuleType("bilibili_api")
        fake_package.__path__ = []
        fake_package.search = fake_search
        fake_package.sync = lambda value: value
        fake_package.video = types.SimpleNamespace(Video=lambda **kwargs: None)
        sys.modules.setdefault("bilibili_api", fake_package)
        sys.modules.setdefault("bilibili_api.search", fake_search)
        cls.fetcher = load_module("fetch_mygo_test", "fetch_mygo.py")

    def setUp(self):
        self.fetcher.rows.clear()
        self.fetcher.seen_bvid.clear()
        self.fetcher.done_windows.clear()

    def test_legacy_page_and_bvid_markers_are_migrated(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / "capture.csv"
            done_path = Path(str(csv_path) + ".done.txt")
            csv_path.write_text(
                "视频名字,bv号,发布时间,作者名称,标签\n"
                "已落盘,BV_SAVED,2026-01-01 00:00:00,作者,mygo\n",
                encoding="utf-8-sig",
            )
            done_path.write_text(
                "PAGE|2026-01-01 00:00:00|2026-01-02 00:00:00|1\n"
                "BV_ONLY_IN_OLD_JOURNAL\n",
                encoding="utf-8",
            )
            fetcher = self.fetcher
            old_values = (fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END)
            try:
                fetcher.OUT_CSV = str(csv_path)
                fetcher.DONE_LOG = str(done_path)
                fetcher.DATE_START = "2026-01-01"
                fetcher.DATE_END = "2026-01-02"
                fetcher.load_state()
                migrated = done_path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(migrated, ["RANGE|2026-01-01|2026-01-02"])
                self.assertIn("BV_SAVED", fetcher.seen_bvid)
                self.assertNotIn("BV_ONLY_IN_OLD_JOURNAL", fetcher.seen_bvid)
            finally:
                fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END = old_values
                fetcher.rows.clear()
                fetcher.seen_bvid.clear()
                fetcher.done_windows.clear()

    def test_split_windows_returns_the_count_it_already_queried(self):
        calls = []

        def fake_count(a, b):
            calls.append((a, b))
            return 1000 if (b - a).total_seconds() > 3600 else 10

        original = self.fetcher.total_count
        self.fetcher.total_count = fake_count
        try:
            start = datetime(2026, 1, 1)
            windows = self.fetcher.split_windows(start, start + timedelta(hours=2))
        finally:
            self.fetcher.total_count = original

        self.assertEqual(len(calls), 3)  # 父窗口一次，两个叶窗口各一次
        self.assertEqual(len(windows), 2)
        self.assertEqual([item[2] for item in windows], [10, 10])

    def test_window_csv_is_persisted_before_its_done_marker(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / "capture.csv"
            done_path = Path(str(csv_path) + ".done.txt")
            fetcher = self.fetcher
            old_values = (fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END, fetcher.search_page)
            try:
                fetcher.OUT_CSV = str(csv_path)
                fetcher.DONE_LOG = str(done_path)
                fetcher.DATE_START = "2026-01-01"
                fetcher.DATE_END = "2026-01-01"
                fetcher.load_state()
                item = {
                    "bvid": "BV_WINDOW",
                    "title": "标签命中测试视频",
                    "pubdate": 1767225600,
                    "author": "测试作者",
                    "tag": "mygo,测试",
                }
                fetcher.search_page = lambda *args: [item]
                start = datetime(2026, 1, 1)
                result = fetcher.fetch_window(start, start + timedelta(days=1), 1, 1, 1, 0)
                self.assertEqual(result, 1)

                with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
                    saved_rows = list(csv.DictReader(file))
                markers = done_path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(saved_rows[0]["bv号"], "BV_WINDOW")
                self.assertIn("WINDOW|2026-01-01 00:00:00|2026-01-02 00:00:00", markers)
            finally:
                fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END, fetcher.search_page = old_values
                fetcher.rows.clear()
                fetcher.seen_bvid.clear()
                fetcher.done_windows.clear()

    def test_resume_state_uses_csv_bvid_and_completed_window_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / "capture.csv"
            done_path = Path(str(csv_path) + ".done.txt")
            csv_path.write_text(
                "视频名字,bv号,发布时间,作者名称,标签\n"
                "标题,BV_EXIST,2026-01-01 00:00:00,作者,mygo\n",
                encoding="utf-8-sig",
            )
            done_path.write_text(
                "RANGE|2026-01-01|2026-01-02\n"
                "WINDOW|2026-01-01 00:00:00|2026-01-02 00:00:00\n",
                encoding="utf-8",
            )
            fetcher = self.fetcher
            old_values = (fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END)
            try:
                fetcher.OUT_CSV = str(csv_path)
                fetcher.DONE_LOG = str(done_path)
                fetcher.DATE_START = "2026-01-01"
                fetcher.DATE_END = "2026-01-02"
                fetcher.load_state()
                self.assertIn("BV_EXIST", fetcher.seen_bvid)
                self.assertIn("WINDOW|2026-01-01 00:00:00|2026-01-02 00:00:00", fetcher.done_windows)
                self.assertEqual(len(fetcher.rows), 1)
            finally:
                fetcher.OUT_CSV, fetcher.DONE_LOG, fetcher.DATE_START, fetcher.DATE_END = old_values
                fetcher.rows.clear()
                fetcher.seen_bvid.clear()
                fetcher.done_windows.clear()



class ClassificationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = load_module("classify_pai_test", "classify_pai.py")

    def test_official_bucket_is_fallback(self):
        name, _ = self.classifier.classify("官方 MV 翻唱", "")
        self.assertEqual(name, "七 翻唱派")

    def test_mujica_topic_priority_is_preserved(self):
        name, _ = self.classifier.classify("视觉小说", "Ave Mujica")
        self.assertEqual(name, "十三 mujica")

    def test_ai_cover_and_ai_stage_are_not_conflated(self):
        ai_name, _ = self.classifier.classify("AI唱春日影", "")
        stage_name, _ = self.classifier.classify("AI换脸短剧", "")
        self.assertEqual(ai_name, "八 AI派")
        self.assertEqual(stage_name, "十 剧场派")

    def test_streaming_classification_deduplicates_and_preserves_unrelated_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_a = root / "source_a.csv"
            source_b = root / "source_b.csv"
            output = root / "output"
            output.mkdir()
            (output / "keep_me.csv").write_text("keep\n", encoding="utf-8")
            (output / "派系-旧结果.csv").write_text("stale\n", encoding="utf-8")
            fields = ["视频名字", "bv号", "发布时间", "作者名称", "标签"]

            rows_a = [
                {"视频名字": "吉他演奏", "bv号": "BV_A", "发布时间": "2026-07-01 10:00:00", "作者名称": "作者甲", "标签": "mygo,吉他"},
                {"视频名字": "官方 MV 翻唱", "bv号": "BV_B", "发布时间": "2026-07-02 10:00:00", "作者名称": "作者乙", "标签": "mygo"},
            ]
            rows_b = [
                {"视频名字": "重复 BV 的另一标题", "bv号": "BV_A", "发布时间": "2026-07-01 10:00:00", "作者名称": "作者甲", "标签": "mygo"},
            ]
            for path, rows in ((source_a, rows_a), (source_b, rows_b)):
                with path.open("w", encoding="utf-8-sig", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)

            classifier = self.classifier
            old = (classifier.SOURCES, classifier.OUTDIR, classifier.D_LO, classifier.D_HI, classifier.VN_CSV)
            try:
                classifier.SOURCES = [str(source_a), str(source_b)]
                classifier.OUTDIR = str(output)
                classifier.D_LO = "2026-07-01"
                classifier.D_HI = "2026-07-31"
                classifier.VN_CSV = str(root / "no_vn_sidecar.csv")
                classifier.main()
            finally:
                classifier.SOURCES, classifier.OUTDIR, classifier.D_LO, classifier.D_HI, classifier.VN_CSV = old

            self.assertTrue((output / "keep_me.csv").exists())
            self.assertFalse((output / "派系-旧结果.csv").exists())
            guitar_rows = read_csv_dicts(output / "派系-二演奏派.csv")
            cover_rows = read_csv_dicts(output / "派系-七翻唱派.csv")
            self.assertEqual([row["bv号"] for row in guitar_rows], ["BV_A"])
            self.assertEqual([row["bv号"] for row in cover_rows], ["BV_B"])


class SlimRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slim = load_module("filter_slim_test", "filter_slim.py")

    @staticmethod
    def write_pai(path, rows):
        fields = ["视频名字", "bv号", "发布时间", "作者名称", "归类依据"]
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_r1_r2_r3_r4_and_empty_title_safety(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / "分类"
            src.mkdir()

            ordinary_rows = [
                {"视频名字": "同名原创作品", "bv号": "BV_DUP_OLD", "发布时间": "2026-01-01 00:00:00", "作者名称": "作者甲", "归类依据": "原创"},
                {"视频名字": "同名原创作品", "bv号": "BV_DUP_NEW", "发布时间": "2026-01-02 00:00:00", "作者名称": "作者甲", "归类依据": "原创"},
                {"视频名字": "春日影音乐系列 ep1", "bv号": "BV_EP1", "发布时间": "2026-01-03 00:00:00", "作者名称": "作者乙", "归类依据": "系列"},
                {"视频名字": "春日影音乐系列 ep2", "bv号": "BV_EP2", "发布时间": "2026-01-04 00:00:00", "作者名称": "作者乙", "归类依据": "系列"},
                {"视频名字": "春日影音乐系列 ep3", "bv号": "BV_EP3", "发布时间": "2026-01-05 00:00:00", "作者名称": "作者乙", "归类依据": "系列"},
                {"视频名字": "测试", "bv号": "BV_JUNK", "发布时间": "2026-01-06 00:00:00", "作者名称": "作者丙", "归类依据": ""},
                # 空标题不能因为同一作者而被当成重传。
                {"视频名字": "", "bv号": "BV_EMPTY_1", "发布时间": "2026-01-07 00:00:00", "作者名称": "作者丁", "归类依据": ""},
                {"视频名字": "", "bv号": "BV_EMPTY_2", "发布时间": "2026-01-08 00:00:00", "作者名称": "作者丁", "归类依据": ""},
            ]
            # 生成 16 条同账号有效投稿，普通派 R4 应只保留最早 15 条。
            ordinary_rows.extend(
                {"视频名字": f"有效原创片段第{i}号", "bv号": f"BV_UP_{i}", "发布时间": f"2026-02-{i:02d} 00:00:00", "作者名称": "高产作者", "归类依据": "原创"}
                for i in range(1, 17)
            )
            self.write_pai(src / "派系-六meme派.csv", ordinary_rows)

            # 重点派只执行 R1+R2，不应受 R3/R4 影响。
            key_rows = [
                {"视频名字": f"重点派有效项目第{i}条", "bv号": f"BV_KEY_{i}", "发布时间": f"2026-03-{i:02d} 00:00:00", "作者名称": "重点派作者", "归类依据": "标签"}
                for i in range(1, 18)
            ]
            key_rows.extend([
                {"视频名字": "测试", "bv号": "BV_KEY_JUNK", "发布时间": "2026-03-20 00:00:00", "作者名称": "重点派作者", "归类依据": ""},
                {"视频名字": "", "bv号": "BV_KEY_EMPTY_1", "发布时间": "2026-03-21 00:00:00", "作者名称": "重点派作者", "归类依据": ""},
                {"视频名字": "", "bv号": "BV_KEY_EMPTY_2", "发布时间": "2026-03-22 00:00:00", "作者名称": "重点派作者", "归类依据": ""},
            ])
            self.write_pai(src / "派系-九二创派.csv", key_rows)

            output_dir, before, after = self.slim.process_dir(str(src))
            output = Path(output_dir)
            normal_kept = read_csv_dicts(output / "派系-六meme派.csv")
            key_kept = read_csv_dicts(output / "派系-九二创派.csv")
            removed = read_csv_dicts(output / "回收-被删条目.csv")

            normal_bvs = {row["bv号"] for row in normal_kept}
            self.assertIn("BV_DUP_OLD", normal_bvs)
            self.assertNotIn("BV_DUP_NEW", normal_bvs)
            self.assertIn("BV_EP1", normal_bvs)
            self.assertNotIn("BV_EP2", normal_bvs)
            self.assertIn("BV_EP3", normal_bvs)
            self.assertNotIn("BV_EMPTY_1", normal_bvs)
            self.assertNotIn("BV_EMPTY_2", normal_bvs)
            self.assertNotIn("BV_JUNK", normal_bvs)
            self.assertEqual(sum(bv.startswith("BV_UP_") for bv in normal_bvs), 15)

            key_bvs = {row["bv号"] for row in key_kept}
            self.assertIn("BV_KEY_JUNK", key_bvs)
            self.assertIn("BV_KEY_EMPTY_1", key_bvs)
            self.assertIn("BV_KEY_EMPTY_2", key_bvs)
            self.assertEqual(len(key_bvs), 20)
            self.assertEqual(before, after + len(removed))


if __name__ == "__main__":
    unittest.main()
