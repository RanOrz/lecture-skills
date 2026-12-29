import json
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / name / 'scripts') for name in ('lecture-cut','lecture-workflow')]
from quality import review, verify, audit
from export import local_srt
from plan import choose
from framing import stream
from unittest.mock import patch
from fractions import Fraction


class QualityTests(unittest.TestCase):
    def test_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            image, plan, chapters = d/'a.jpg', d/'framing.json', d/'map.json'
            image.write_bytes(b'example')
            plan.write_text(json.dumps({'samples':[{'file':'a.jpg'}]}))
            chapters.write_text('{}')
            token = review(plan,chapters)
            verify(plan,token,chapters)
            for f in (image,plan,chapters):
                data = f.read_bytes()
                f.write_bytes(data+b' ')
                with self.assertRaises(ValueError):
                    verify(plan,token,chapters)
                f.write_bytes(data)
            with self.assertRaises(ValueError):
                verify(plan,None,chapters)

    def test_media(self):
        video = dict(codec_type='video', duration='5', width=1280,height=720)
        audio = dict(codec_type='audio', duration='5')
        audit(dict(streams=[video,audio]),(1280,720),5)
        for streams in ([video],[video,dict(audio,duration='nan')],
                        [video,dict(audio,duration='4.7')],[dict(video,width=640),audio]):
            with self.assertRaises(ValueError):
                audit(dict(streams=streams),(1280,720),5)

    def test_clock(self):
        item = dict(start=5,end=8,title='A')
        self.assertIn('00:00:00,480',local_srt([(5480,6000,'ok')],item))
        for cues in ([],[(4000,6000,'split')]):
            with self.assertRaises(ValueError):
                local_srt(cues,item)

    def test_chapter_selection(self):
        groups={str(i):dict(id=str(i),title=str(i),start=i,end=i+1) for i in range(3)}
        self.assertEqual(choose({},groups,[],['全部']),list(groups.values()))
        self.assertEqual(len(choose({},groups,[],['2','2'])),1)

    def test_convert_before_crop(self):
        with patch('framing.sp.Popen',side_effect=OSError) as start:
            with self.assertRaises(OSError):
                stream(Path('sample.mp4'),0,1,(640,360,0,0),Fraction(25),(640,360),[])
        cmd=start.call_args.args[0]
        self.assertIn('format=bgr24,crop=',cmd[cmd.index('-vf')+1])
