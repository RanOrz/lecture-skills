"""Run with Python, numpy and opencv-python-headless. No course media required."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lecture-cut/scripts'))
from framing import detect, page, track
from render import framing_config


class FramingTests(unittest.TestCase):
    def test_moving_page_and_dark_fallback(self):
        image=np.full((500,800,3),238,np.uint8)
        image[60:420,100:740]=255
        self.assertEqual(page(image),(100,60,740,420))
        image[:50,:50]=0
        self.assertEqual(page(image),(0,0,800,500))
        self.assertEqual(page(np.zeros_like(image)),(0,0,800,500))

    def test_conflicting_screens(self):
        self.assertEqual(detect([None,((10,10,720,500),50)],800,600),
                         ((800,600,0,0),False))

    def test_short_clips_and_end_of_stream(self):
        for count in (1,5,15,31):
            frames=(np.zeros((90,160,3),np.uint8) for _ in range(count))
            self.assertEqual(len(list(track(frames,25,(320,180)))),count)

    def test_missing_preview(self):
        with self.assertRaises(ValueError):
            framing_config(Path('unused'),None,None)


if __name__=='__main__':
    unittest.main()
