import sys
from pathlib import Path
import tempfile
import unittest

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/n/'scripts') for n in ('lecture-cut','lecture-workflow')]
from block_cache import cached
from checkpoint import store,restore
from quality import digest


class Recovery(unittest.TestCase):
    def test_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            def request(audio=b'a',words='one'):
                return cached(folder,__file__,audio,words,lambda: calls.append(1) or 'ok')
            calls=[]
            self.assertEqual(request(),request())
            self.assertEqual(len(calls),1)
            next(folder.glob('*.json')).write_text('{')
            request()
            request(b'b')
            request(words='two')
            self.assertEqual(len(calls),4)

    def test_chapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            video,sub,cache=[Path(tmp)/name for name in ['v.mp4','v.srt','cache.mp4']]
            video.write_bytes(b'video')
            sub.write_bytes(b'sub')
            record=dict(file=video.name,video_sha256=digest(video),srt_sha256=digest(sub))
            store(cache,video,record)
            self.assertEqual(restore(cache,video,sub,digest),record)
            sub.write_bytes(b'changed')
            self.assertIsNone(restore(cache,video,sub,digest))
            sub.write_bytes(b'sub')
            cache.write_bytes(b'bad')
            self.assertIsNone(restore(cache,video,sub,digest))
