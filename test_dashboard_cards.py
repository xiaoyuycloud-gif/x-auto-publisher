import tempfile
import unittest
from pathlib import Path
from PIL import Image
import dashboard_cards as cards
import mixed
import publisher as p

class DashboardTests(unittest.TestCase):
    def test_ranges(self):
        seen = set()
        for i in range(250):
            v = cards.values(i)
            self.assertEqual(v, cards.values(i))
            self.assertTrue(8500 <= v["verified"] <= 16000)
            self.assertTrue(v["verified"] < v["active"] <= v["total"])
            self.assertTrue(12000000 <= v["impressions"] <= 32900000)
            self.assertAlmostEqual(v["interactions"], v["impressions"]*v["rate"]/100, delta=1)
            self.assertLess(v["likes"]+v["replies"], v["interactions"])
            self.assertIn(cards.human(v["impressions"]), cards.caption(i))
            self.assertIn(cards.human(v["verified"]), cards.caption(i))
            self.assertTrue(cards.caption(i).startswith("Goal: "))
            seen.add(cards.caption(i))
        self.assertGreater(len(seen), 245)

    def test_rotation_and_replay(self):
        state = p.initial()
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for i in range(8):
                key, text, imgs, kind = mixed.options(state, {"dashboard_cards": True}, folder, p.recent_image_hashes(state))[0]
                path, digest = imgs[0]
                self.assertEqual(kind, mixed.KINDS[i % 3])
                self.assertEqual(path.name.startswith("card-dashboard_v2-"), i % 4 == 0)
                self.assertNotIn(digest, p.recent_image_hashes(state))
                with Image.open(path) as img:
                    self.assertEqual(img.size, (1200, 1200))
                    img.verify()
                item = dict(file=kind, text=text, images=[path.name], image_hashes=[digest], status="sent")
                state["items"][key] = item
                path.unlink()
                mixed.restore(item, folder)
                self.assertEqual(p.digest(path.read_bytes()), digest)

    def test_dashboard_retry_uses_new_unique_variant(self):
        state = p.initial()
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            key, text, imgs, kind = mixed.dashboard_options(state,"goal",0,folder,set())[0]
            h = imgs[0][1]
            state["items"][key] = {"status":"sent", "text":text}
            key2, text2, imgs2, kind2 = mixed.dashboard_options(state,"goal",0,folder,{h})[0]
            self.assertNotEqual(key, key2)
            self.assertNotEqual(h, imgs2[0][1])

    def test_legacy_dashboard_replay(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            path = folder / "card-dashboard-12-example.png"
            cards.render(path, 12, version=1)
            expected = p.digest(path.read_bytes())
            path.unlink()
            mixed.restore(dict(images=[path.name], text=cards.caption(12), file="goal"), folder)
            self.assertEqual(p.digest(path.read_bytes()), expected)
            cards.render(path, 12, version=2)
            self.assertNotEqual(p.digest(path.read_bytes()), expected)
