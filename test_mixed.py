from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch
import mixed
import publisher as p

class MixedTest(unittest.TestCase):
    def test_clock(self):
        state = p.initial()
        cfg = p.load(p.CONFIG, {})
        for minutes in (55, 65):
            with patch.object(p.random, 'randint', return_value=minutes) as draw:
                p.confirmed(state, cfg, '1970-01-01T00:01:00Z')
                draw.assert_called_once_with(55, 65)
                self.assertEqual(state["next_at"], 60+minutes*60)

    def test_rotation(self):
        state = p.initial()
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for kind in mixed.KINDS * 4:
                recent = p.recent_image_hashes(state)
                key, text, images, mode = mixed.options(state, {"goal":3000}, folder, recent)[0]
                self.assertEqual(kind, mode)
                self.assertNotIn(key, state["items"])
                self.assertEqual(len(text.split('\n\n')), 3)
                value = int(text.splitlines()[0].split()[0][1:])
                self.assertTrue(500 <= value <= 3000 and value % 10 == 0)
                self.assertTrue(text.startswith(f'+{value} verified followers '))
                self.assertTrue(images[0][0].name.startswith('card-art-'))
                path, h = images[0]
                self.assertNotIn(h, recent)
                self.assertLess(path.stat().st_size, 5000000)
                item = dict(file=mode, text=text, images=[path.name], image_hashes=[h], status="sent")
                state["items"][key] = item
                path.unlink()
                mixed.restore(item, folder)
                self.assertEqual(p.digest(path.read_bytes()), h)

    def test_entire_bank_and_fallback(self):
        import json
        bank = json.loads((Path(mixed.__file__).parent/'content/captions.json').read_text())
        self.assertEqual(len(bank), 1000)
        self.assertEqual(len({tuple(r) for r in bank}), 1000)
        state = p.initial()
        with patch.object(mixed, "paired", side_effect=lambda text, *a: text):
            for i in range(1003):
                mode = mixed.KINDS[i % 3]
                text = mixed.options(state, {"goal":3000}, None, set())
                if i < 1000:
                    self.assertEqual(bank[i][0], mode)
                    self.assertIn(text.splitlines()[2], [row[2] for row in bank if row[0] == mode])
                else:
                    self.assertIn(text.splitlines()[2], mixed.QUESTIONS if mode == 'question' else mixed.LINES)
                lines = text.split("\n\n")
                self.assertEqual(len(lines), 3)
                value = int(lines[0].split()[0][1:])
                self.assertTrue(500 <= value <= 3000 and value % 10 == 0)
                self.assertTrue(lines[0].startswith(f'+{value} verified followers '))
                self.assertIn(lines[2], mixed.TARGET_CLOSERS)
                self.assertTrue(all(1 <= len(line.split()) <= 6 for line in lines))
                self.assertLessEqual(len(text), 100)
                key = p.digest(text.encode())
                self.assertNotIn(key, state["items"])
                state["items"][key] = {"file":mode, "status":"sent"}

    def test_number_card_cycle(self):
        import styles
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            seen = set()
            for n in range(24):
                kind = mixed.KINDS[n % 3]
                title = "3,000"
                subtitle = "Verified Followers"
                text = f"Road to 3,000 verified followers 🎯\n\nKeep going! {n}"
                _, _, images, _ = mixed.paired(text,title,subtitle,kind,n,Path(d),seen)[0]
                path, digest = images[0]
                self.assertEqual(path.name.split("-")[1], "art")
                self.assertNotIn(digest, seen)
                seen.add(digest)
                with Image.open(path) as image:
                    self.assertEqual(image.size,(1200,1200))
                    self.assertEqual(image.format,'PNG')
                    image.verify()
                self.assertLess(path.stat().st_size, 5000000)

    def test_metal_palette_replay(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'card-metal-2-test.png'
            mixed.render(path, 'Stay curious', 'A daily reminder', 'quote', 2)
            expected = p.digest(path.read_bytes())
            path.unlink()
            mixed.restore(dict(images=[path.name], text='Stay curious', file='quote'),Path(d))
            self.assertEqual(p.digest(path.read_bytes()), expected)

    def test_previous_number_replay(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "card-number-5-test.png"
            mixed.render_number(path, "3,000", "Verified Followers", 5)
            expected = p.digest(path.read_bytes())
            path.unlink()
            mixed.restore(dict(images=[path.name], text="Goal: 3,000 verified followers 🎯", file="quote"),Path(d))
            self.assertEqual(p.digest(path.read_bytes()), expected)

    def test_random_range_and_stability(self):
        state = p.initial()
        values = [int(mixed.pick_target(state, n, 3)) for n in range(1000)]
        self.assertTrue(all(500 <= value <= 3000 and value % 10 == 0 for value in values))
        self.assertGreater(len(set(values)), 225)
        self.assertEqual(mixed.pick_target(state, 7, 3), mixed.pick_target(state, 7, 3))
        state["items"]["test"] = {"status":"sent", "text":f"+{values[7]} verified followers 🎯"}
        self.assertNotEqual(mixed.pick_target(state, 7, 3), str(values[7]))

    def test_art_style_variety(self):
        import art_cards
        schemes = [art_cards.selection(n)[0][0] for n in range(120)]
        for n in range(0, 120, 8):
            self.assertEqual(len(set(schemes[n:n+8])), 8)
        self.assertTrue(all(a != b for a,b in zip(schemes, schemes[1:])))
        self.assertEqual(len({art_cards.selection(n)[1] for n in range(8)}), 4)
    
    def test_previous_eight_style_replay(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "card-num_gold-2-test.png"
            mixed.poster(path, "1090", "Verified Followers", "quote")
            expected = p.digest(path.read_bytes())
            path.unlink()
            mixed.restore(dict(images=[path.name], text="+1090 verified followers 🎯", file="quote"),Path(d))
            self.assertEqual(p.digest(path.read_bytes()), expected)
