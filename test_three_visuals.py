import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
import mixed
import publisher as p
import rewards_mock as mock

class ThreeVisualTests(unittest.TestCase):
    def test_rotation(self):
        for offset in (0,3):
            order = [mixed.rotation_style(n, offset) for n in range(90)]
            for i in range(0, 90, 3):
                self.assertEqual(set(order[i:i+3]), {"art","dashboard","rewards"})
            self.assertTrue(all(a != b for a,b in zip(order, order[1:])))
        self.assertNotEqual([mixed.rotation_style(n,0) for n in range(90)],
                            [mixed.rotation_style(n,3) for n in range(90)])

    def test_progress(self):
        vals = [mock.progress(i) for i in range(1200)]
        self.assertTrue(all(440.0 <= x <= 490.0 for x in vals))
        self.assertGreater(len(set(vals)), 430)
        for i in range(1200):
            self.assertEqual(mock.progress(i), vals[i])
            self.assertIn(f"{vals[i]:.1f}K / 500K", mock.caption(i))
            self.assertTrue(mock.caption(i).startswith("Mock progress: "))

    def test_only_progress_changes(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            a,b=folder/"a.png",folder/"b.png"
            mock.render(a,1)
            v=next(i for i in range(2,40) if mock.progress(i)!=mock.progress(1))
            mock.render(b,v)
            with Image.open(a) as im1, Image.open(b) as im2:
                self.assertEqual(im1.size,(1200,1415))
                diff=ImageChops.difference(im1,im2)
                x0,y0,x1,y1=diff.getbbox()
                self.assertGreaterEqual(y0,1150)
                self.assertLessEqual(y1,1210)
                self.assertGreater(im1.crop((42,1337,175,1395)).getbbox()[2],0)
                self.assertLess(a.stat().st_size,5000000)

    def test_generation_and_replay(self):
        for offset in (0,3):
            state=p.initial()
            with tempfile.TemporaryDirectory() as d:
                folder=Path(d)
                for n in range(9):
                    cfg={"dashboard_cards":True,"rewards_mock_cards":True,"style_offset":offset}
                    key,text,imgs,kind=mixed.options(state,cfg,folder,p.recent_image_hashes(state))[0]
                    path,digest=imgs[0]
                    visual=mixed.rotation_style(n,offset)
                    self.assertEqual(path.name.startswith("card-rewards_mock-"),visual=="rewards")
                    self.assertEqual(path.name.startswith("card-dashboard_v2-"),visual=="dashboard")
                    self.assertEqual(path.name.startswith("card-art-"),visual=="art")
                    self.assertNotIn(digest,p.recent_image_hashes(state))
                    if visual=="rewards":
                        variant=int(path.name.split("-")[2])
                        self.assertIn(f"{mock.progress(variant):.1f}K",text)
                    item=dict(file=kind,text=text,images=[path.name],image_hashes=[digest],status="sent")
                    state["items"][key]=item
                    path.unlink()
                    mixed.restore(item,folder)
                    self.assertEqual(p.digest(path.read_bytes()),digest)
