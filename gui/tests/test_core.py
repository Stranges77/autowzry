# -*- coding: utf-8 -*-
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui import config_store, hero_library, log_parser, runner  # noqa: E402
import stop_policy  # noqa: E402


class ConfigStoreTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "assets").mkdir()
        for hero in ("云缨", "瑶"):
            (self.root / "assets" / f"hero_{hero}.png").write_bytes(
                b"\x89PNG\r\n\x1a\n"
            )
        (self.root / "assets" / "hero_cards.csv").write_text(
            "英雄名,文件\n云缨,hero_云缨.png\n瑶,hero_瑶.png\n", encoding="utf-8"
        )
        (self.root / "configs").mkdir()
        (self.root / "configs" / "WZRY.0.运行模式.txt").write_text(
            "# 换英雄\n"
            '# self.刷熟练度英雄 = "云缨"\n'
            "self.人机难度 = 1\n"
            "self.青铜段位 = (self.人机难度 == 1)\n"
            "s1 = 30\n"
            'if self.jinristep <= s1: self.对战模式 = "5v5匹配"\n'
            "self.自动选择英雄 = True\n"
            "uptime = 22.9\n"
            "self.对战时间 = [0.01, uptime]\n"
            "if self.jinristep > s1: self.对战时间[1] = self.对战时间[0] + 0.1\n"
            "self.保留的旧配置 = False\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_load_heroes(self):
        heroes = config_store.load_heroes(self.root)
        self.assertEqual(heroes, ["云缨", "瑶"])
        self.assertIsNotNone(config_store.hero_card_path("云缨", self.root))

    def test_read_default_skips_commented_hero(self):
        got = config_store.read_run_mode(self.root)
        self.assertEqual(got["hero"], "云缨")
        self.assertEqual(got["backup_hero"], "")
        self.assertEqual(got["difficulty"], 1)
        self.assertFalse(got["close_game_on_stop"])

    def test_write_run_mode_roundtrip_and_exec(self):
        config_store.write_run_mode(
            "瑶", 3, self.root, backup_hero="云缨", close_game_on_stop=True
        )
        # 重复保存不能产生两个块
        config_store.write_run_mode(
            "瑶", 3, self.root, backup_hero="云缨", close_game_on_stop=True
        )
        path = self.root / "configs" / "WZRY.0.运行模式.txt"
        raw = path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8")
        self.assertEqual(text.count(config_store.GUI_BLOCK_START), 1)
        self.assertEqual(text.count(config_store.GUI_BLOCK_END), 1)
        self.assertIn("s1 = 30", text)
        self.assertIn("self.保留的旧配置 = False", text)
        self.assertIn('self.备用英雄 = "云缨"', text)
        self.assertEqual(
            config_store.read_run_mode(self.root),
            {
                "hero": "瑶",
                "backup_hero": "云缨",
                "difficulty": 3,
                "close_game_on_stop": True,
            },
        )

        # 模拟脚本按行执行：GUI 块里的赋值应覆盖前面的同名设置
        obj = types.SimpleNamespace(
            jinristep=1,
            人机难度=1,
            青铜段位=False,
            自动选择英雄=False,
            对战时间=[0, 0],
            保留的旧配置=True,
            停止时关闭游戏=False,
        )
        ns = {"self": obj}
        for line in text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            exec(compile(line, "<run-mode>", "exec"), ns)
        self.assertEqual(obj.刷熟练度英雄, "瑶")
        self.assertEqual(obj.备用英雄, "云缨")
        self.assertEqual(obj.人机难度, 3)
        self.assertFalse(obj.青铜段位)
        self.assertTrue(obj.停止时关闭游戏)

    def test_write_rejects_bad_values(self):
        with self.assertRaises(ValueError):
            config_store.write_run_mode("不存在", 1, self.root)
        with self.assertRaises(ValueError):
            config_store.write_run_mode("云缨", 9, self.root)
        with self.assertRaises(ValueError):
            config_store.write_run_mode(
                "云缨", 1, self.root, backup_hero="不存在"
            )
        with self.assertRaises(ValueError):
            config_store.write_run_mode(
                "云缨", 1, self.root, backup_hero="云缨"
            )

    def test_detect_bundled_adb(self):
        adb = self.root / "tools" / "adb" / "adb.exe"
        adb.parent.mkdir(parents=True)
        adb.write_bytes(b"test")
        detected = config_store._detect_adb(self.root)
        self.assertEqual(Path(detected).resolve(), adb.resolve())

    def test_hero_search_keyword_and_alias(self):
        heroes = ["云缨", "安琪拉", "蚩奼", "司空震"]
        self.assertEqual(
            config_store.search_hero_names("蚩", heroes),
            ["蚩奼"],
        )
        self.assertEqual(
            config_store.search_hero_names("蚩姹", heroes),
            ["蚩奼"],
        )
        self.assertEqual(
            config_store.search_hero_names("上官", ["上官婉儿", "云缨"]),
            ["上官婉儿"],
        )
        self.assertEqual(
            config_store.search_hero_names("安其拉", heroes),
            ["安琪拉"],
        )
        self.assertEqual(config_store.search_hero_names("", heroes), [])

    def test_runtime_has_no_time_based_auto_stop(self):
        source = (ROOT / "wzry.py").read_text(encoding="utf-8")
        self.assertNotIn("hour_in_span", source)
        self.assertNotIn("当前运行时段结束", source)
        self.assertNotIn("只战一天", source)
        self.assertIn("_健康系统触发停止", source)
        self.assertIn("检测到健康系统强制休息提示", source)
        self.assertNotIn("sleep(5*60)", source)

    def test_restart_flow_uses_current_state_templates(self):
        source = (ROOT / "wzry.py").read_text(encoding="utf-8")
        self.assertIn("tpl_login_start_current.png", source)
        self.assertIn("tpl_popup_close_x.png", source)
        self.assertIn("tpl1693446444598.png", source)
        self.assertIn("tpl1723551024328.png", source)
        self.assertIn("def 快速登录到大厅", source)
        self.assertIn("def 等待大厅与活动弹窗稳定", source)
        self.assertNotIn("self.APPOB.重启APP(", source)


class StopPolicyTest(unittest.TestCase):
    def test_keep_close_and_legacy_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stop.txt"
            self.assertIsNone(stop_policy.read_close_game_choice(path))

            path.write_text("stop", encoding="utf-8")
            self.assertFalse(stop_policy.should_close_game(path))
            self.assertTrue(stop_policy.should_close_game(path, configured=True))

            path.write_text(
                stop_policy.make_stop_file_content(close_game=False),
                encoding="utf-8",
            )
            self.assertIs(stop_policy.read_close_game_choice(path), False)
            self.assertFalse(stop_policy.should_close_game(path, configured=True))

            path.write_text(
                stop_policy.make_stop_file_content(close_game=True),
                encoding="utf-8",
            )
            self.assertIs(stop_policy.read_close_game_choice(path), True)
            self.assertTrue(stop_policy.should_close_game(path, configured=False))


class LogParserTest(unittest.TestCase):
    def test_new_divider_format(self):
        parser = log_parser.LogParser()
        s = parser.feed(
            "[09-16 17:54:32]0>  ●  第 18 局  开始        本次启动 15:03  ·  已运行 171 分钟",
            now=1000.0,
        )
        self.assertEqual(s.game_no, 18)
        self.assertEqual(s.phase, "准备（进房间）")
        self.assertEqual(s.game_started_at, 1000.0)

        phases = []
        for line in [
            "[09-16 17:54:37]0>进入人机匹配房间",
            "[09-16 17:55:10]0>第1屏匹配到[云缨]卡片(500, 300)(匹配0.98, 整张模板, 尺度1.00), 已点击",
            "[09-16 17:55:15]0>已选中[云缨], 选英雄共耗时8.0s",
            "[09-16 17:55:20]0>加载游戏中.....",
            "[09-16 17:56:00]0>开始结束人机匹配:5v5匹配",
            "[09-16 17:56:05]0>判断对战中:正在对战",
            "[09-16 17:57:00]0>判断对战中:没有对战",
        ]:
            phases.append(parser.feed(line, now=1001.0).phase)
        self.assertEqual(
            phases,
            ["进房间", "选英雄", "选英雄成功", "加载对局", "对战中", "对战中", "结算中"],
        )

        s = parser.feed(
            "[09-16 17:58:00]0>  ■  第 18 局  结束        本局用时 8.1 分钟  ·  已打 18 局  ·  共运行 179 分钟",
            now=1100.0,
        )
        self.assertEqual(s.games_done, 18)
        self.assertEqual(s.last_duration_min, 8.1)
        self.assertEqual(s.phase, "等待下一局")
        self.assertIsNone(s.game_started_at)

    def test_old_divider_format(self):
        parser = log_parser.LogParser()
        self.assertEqual(
            parser.feed("[09-16 15:03:13]0>   第 1 局  开始", now=1.0).game_no, 1
        )
        self.assertEqual(
            parser.feed("[09-16 15:05:46]0>开始结束人机匹配:5v5匹配").phase, "对战中"
        )
        s = parser.feed("[09-16 15:14:36]0>   第 1 局  结束      用时 11.4 分钟")
        self.assertEqual(s.games_done, 1)
        self.assertEqual(s.last_duration_min, 11.4)
        self.assertEqual(s.phase, "等待下一局")

    def test_crash_and_error(self):
        parser = log_parser.LogParser()
        s = parser.feed("[09-16 17:54:10]0>★检测到游戏进程不存在(闪退)")
        self.assertTrue(s.crash)
        self.assertEqual(s.phase, "闪退恢复中")
        s = parser.feed("[09-16 17:54:12]0>Traceback (most recent call last):")
        self.assertTrue(s.error)
        self.assertEqual(s.phase, "异常")

    def test_is_key_line(self):
        self.assertTrue(
            log_parser.is_key_line(
                "[09-16 17:54:32]0>  ●  第 18 局  开始        本次启动 15:03  ·  已运行 171 分钟"
            )
        )
        self.assertTrue(log_parser.is_key_line("[09-16 17:55:15]0>已选中[云缨], 选英雄共耗时8.0s"))
        self.assertTrue(log_parser.is_key_line("[09-16 17:56:05]0>判断对战中:正在对战"))
        self.assertFalse(
            log_parser.is_key_line(
                "[09-16 17:53:53]0>第[26]次寻找大厅元素: 批量检测3张图片 (单张截图)"
            )
        )

    def test_read_stats_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "循环统计.txt"
            p.write_text(
                "autowzry 循环统计\n"
                "更新时间  : 2026-09-16 17:54:17\n"
                "启动时间  : 15:03\n"
                "已打局数  : 17 局   (本次启动)\n"
                "本局用时  : 8.1 分钟   [5v5匹配]\n"
                "平均每局  : 9.8 分钟\n"
                "已运行    : 167 分钟\n",
                encoding="utf-8",
            )
            stats = log_parser.read_stats_file(p)
            self.assertEqual(stats["games_done"], 17)
            self.assertAlmostEqual(stats["last_game_min"], 8.1)
            self.assertAlmostEqual(stats["avg_min"], 9.8)
            self.assertAlmostEqual(stats["run_min"], 167.0)
            self.assertEqual(stats["start_time"], "15:03")


class RunnerTest(unittest.TestCase):
    def _make_project(self, script_text: str) -> tempfile.TemporaryDirectory:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / "wzry.py").write_text(script_text, encoding="utf-8")
        (root / "configs").mkdir()
        (root / "configs" / "config.win.yaml").write_text(
            "mynode: 0\n", encoding="utf-8"
        )
        return tmp

    def test_reader_loop_and_finish(self):
        tmp = self._make_project(
            "import sys\n"
            "print('[09-16 17:54:32]0>  ●  第 1 局  开始        本次启动 15:03  ·  已运行 0 分钟', flush=True)\n"
            "print('[09-16 17:54:37]0>进入人机匹配房间', flush=True)\n"
            "print('[09-16 17:54:40]0>已选中[云缨], 选英雄共耗时1.0s', flush=True)\n"
            "print('[09-16 17:54:41]0>  ■  第 1 局  结束        本局用时 0.1 分钟  ·  已打 1 局  ·  共运行 0 分钟', flush=True)\n"
            "sys.exit(0)\n"
        )
        try:
            lines = []
            states = []
            done = threading.Event()
            codes = []
            r = runner.ScriptRunner(
                tmp.name,
                sys.executable,
                "",
                on_line=lines.append,
                on_state=states.append,
                on_finished=lambda code: (codes.append(code), done.set()),
            )
            r.start("loop")
            self.assertTrue(done.wait(15), "子进程没有在预期时间内结束")
            self.assertEqual(codes, [0])
            self.assertTrue(any("第 1 局  开始" in x for x in lines))
            self.assertTrue(any(s.phase == "选英雄成功" for s in states))
            self.assertTrue(any(s.games_done == 1 for s in states))
            self.assertFalse(r.is_running())
        finally:
            tmp.cleanup()

    def test_stop_file_and_force_stop(self):
        tmp = self._make_project(
            "import time\n"
            "print('started', flush=True)\n"
            "time.sleep(30)\n"
        )
        stop_path = runner.get_stop_file_path()
        try:
            got_line = threading.Event()
            done = threading.Event()
            r = runner.ScriptRunner(
                tmp.name,
                sys.executable,
                "",
                on_line=lambda line: got_line.set(),
                on_finished=lambda code: done.set(),
            )
            r.start("loop")
            self.assertTrue(got_line.wait(10), "没有读到子进程输出")
            self.assertTrue(r.is_running())
            self.assertTrue(r.request_stop_after_match(close_game=True))
            self.assertTrue(stop_path.is_file())
            self.assertIs(stop_policy.read_close_game_choice(stop_path), True)
            r.force_stop()
            self.assertTrue(done.wait(10), "强制停止后没有收到结束回调")
            self.assertFalse(r.is_running())
        finally:
            try:
                stop_path.unlink()
            except Exception:
                pass
            tmp.cleanup()

    def test_adb_helpers_with_missing_path(self):
        self.assertFalse(runner.is_emulator_connected("", "127.0.0.1:5555"))
        ok, msg = runner.adb_connect("", "127.0.0.1:5555")
        self.assertFalse(ok)
        self.assertIn("找不到", msg)

    def test_parse_adb_devices(self):
        text = (
            "List of devices attached\n"
            "127.0.0.1:5555\tdevice\n"
            "127.0.0.1:5557\tdevice\n"
            "emulator-5554\toffline\n"
            "\n"
        )
        self.assertEqual(
            runner.parse_adb_devices(text),
            [
                ("127.0.0.1:5555", "device"),
                ("127.0.0.1:5557", "device"),
                ("emulator-5554", "offline"),
            ],
        )


class HeroLibraryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "assets").mkdir()
        self.photo = Image.new("RGB", (300, 300), (40, 120, 200))

    def tearDown(self):
        self._tmp.cleanup()

    def test_add_save_and_duplicate(self):
        crop = hero_library.crop_square(self.photo, (10, 20, 210, 220))
        result = hero_library.save_hero_card("测试英雄", crop, self.root, source="test")
        card = Path(result["card_path"])
        self.assertTrue(card.is_file())
        with Image.open(card) as saved:
            self.assertEqual(saved.size, (76, 76))
        rows = hero_library.read_csv_rows(self.root)
        self.assertTrue(any(r["英雄名"] == "测试英雄" for r in rows))
        self.assertIn("hero_测试英雄.png", [r["文件"] for r in rows])

        with self.assertRaises(hero_library.DuplicateHeroError):
            hero_library.save_hero_card("测试英雄", crop, self.root)

        result2 = hero_library.save_hero_card(
            "测试英雄", crop, self.root, overwrite=True, source="overwrite"
        )
        self.assertEqual(result2["name"], "测试英雄")
        rows = hero_library.read_csv_rows(self.root)
        self.assertEqual(sum(1 for r in rows if r["英雄名"] == "测试英雄"), 1)
        self.assertEqual(
            next(r for r in rows if r["英雄名"] == "测试英雄")["来源图"], "overwrite"
        )

    def test_crop_box_helpers_and_gray_warning(self):
        self.assertEqual(
            hero_library.clamp_square_box(-20, -10, 100, 200, 100),
            (0, 0, 100, 100),
        )
        self.assertEqual(
            hero_library.center_square_box((10, 20, 110, 220), 300, 300),
            (10, 70, 110, 170),
        )
        gray = Image.new("RGB", (120, 120), (120, 120, 120))
        result = hero_library.save_hero_card("灰色英雄", gray, self.root)
        self.assertTrue(result["warning"])
        self.assertLess(result["saturation"], hero_library.SATURATION_WARN_THRESHOLD)

    def test_rejects_illegal_name(self):
        with self.assertRaises(hero_library.HeroLibraryError):
            hero_library.validate_hero_name("bad/name")
        with self.assertRaises(hero_library.HeroLibraryError):
            hero_library.validate_hero_name("   ")

    def test_cli_add_hero_card(self):
        shot = Image.new("RGB", (1920, 1080), (80, 160, 220))
        shot_path = self.root / "shot.png"
        shot.save(shot_path)
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "add_hero_card.py"),
                "--name",
                "命令行英雄",
                "--image",
                str(shot_path),
                "--click",
                "1100,400",
                "--project-root",
                str(self.root),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        card = self.root / "assets" / "hero_命令行英雄.png"
        self.assertTrue(card.is_file())
        with Image.open(card) as saved:
            self.assertEqual(saved.size, (76, 76))
        rows = hero_library.read_csv_rows(self.root)
        self.assertTrue(any(r["英雄名"] == "命令行英雄" for r in rows))


if __name__ == "__main__":
    unittest.main()
