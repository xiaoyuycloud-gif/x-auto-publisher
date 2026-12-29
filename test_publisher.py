import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import publisher as p


class PublisherTests(unittest.TestCase):
    def test_blank_line_post_separators(self):
        self.assertEqual(p.split_posts("🚀 第一条\r\n第二行\r\n\r\n\r\n📈 第二条\r\n \t\r\n \t\r\n第三条"),
                         ["🚀 第一条\n第二行", "📈 第二条", "第三条"])
        self.assertEqual(p.split_posts("第一行\n\n第二行"), ["第一行\n\n第二行"])
        self.assertEqual(p.split_posts("第一条\n---\n第二条"), ["第一条", "第二条"])

    def test_text_and_image_pool(self):
        with tempfile.TemporaryDirectory() as d, patch.object(p, "INBOX", Path(d)):
            root = Path(d)
            (root / "posts.txt").write_text("第一条\n---\n第二条\n---\n第一条", encoding="utf-8-sig")
            (root / "images").mkdir()
            image = root / "images" / "a.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\nexample")
            state = p.initial()
            self.assertEqual(len(p.candidates(state)), 2)
            state["items"][p.digest("第一条".encode())] = {"status": "sent", "image_hashes": [p.digest(image.read_bytes())]}
            self.assertEqual(p.candidates(state), [])
            (root / "images" / "b.png").write_bytes(b"broken")
            with self.assertRaises(ValueError):
                p.candidates(state)

    def test_image_rolling_window(self):
        with tempfile.TemporaryDirectory() as d, patch.object(p, "INBOX", Path(d)):
            root = Path(d)
            (root / "posts.txt").write_text("新的帖子", encoding="utf-8")
            (root / "images").mkdir()
            image = root / "images" / "a.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\nexample")
            state = p.initial()
            h = p.digest(image.read_bytes())
            state["items"]["old"] = {"status": "sent", "image_hashes": [h]}
            for i in range(8):
                state["items"][str(i)] = {"status": "sent"}
            self.assertEqual(p.candidates(state), [])
            state["items"]["ninth"] = {"status": "sent"}
            self.assertEqual(len(p.candidates(state)), 1)
            state["items"]["pending"] = {"status": "queued", "image_hashes": [h]}
            self.assertEqual(p.candidates(state), [])

    def test_disabled_and_paused(self):
        s = p.initial()
        self.assertFalse(p.due(s, {"posting_enabled": False}, 100))
        s["pause"] = "review"
        self.assertFalse(p.due(s, {"posting_enabled": True}, 100))

    def test_due_time(self):
        s = p.initial()
        s["next_at"] = 200
        self.assertFalse(p.due(s, {"posting_enabled": True}, 199))
        self.assertTrue(p.due(s, {"posting_enabled": True}, 200))

    def test_interval(self):
        cfg = {"interval_min_minutes": 55, "interval_max_minutes": 65}
        for _ in range(100):
            self.assertTrue(55*60 <= p.next_time(cfg, 0) <= 65*60)

    def test_success_count(self):
        s = p.initial()
        s["items"] = {"a": {"status": "sent", "month": "2026-12"},
                      "b": {"status": "failed", "month": "2026-12"},
                      "c": {"status": "queued"}}
        self.assertEqual(p.count_month(s, "2026-12"), 1)

    def test_dedup_and_invalid_image(self):
        with tempfile.TemporaryDirectory() as d, patch.object(p, "INBOX", Path(d)):
            (Path(d)/"posts.txt").write_text('hello\n\n\nhello', encoding="utf-8")
            (Path(d)/"a.json").write_text('{"text":"hello"}', encoding="utf-8")
            (Path(d)/"b.json").write_text('{"text":"ignored"}', encoding="utf-8")
            self.assertEqual(len(p.candidates(p.initial())), 1)
            (Path(d)/"images").mkdir()
            (Path(d)/"images"/"bad.jpg").write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                p.candidates(p.initial())


if __name__ == "__main__":
    unittest.main()
