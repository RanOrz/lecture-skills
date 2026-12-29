"""Shared preview fingerprints and media acceptance checks."""
import hashlib
import json
import math
import subprocess
from pathlib import Path

POLICY = Path(__file__).with_name('quality.json')
RULES = json.loads(POLICY.read_text(encoding='utf8'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def review(plan, chapters=None):
    files = [POLICY, Path(__file__), Path(__file__).with_name('framing.py'),
             Path(__file__).with_name('render.py'), plan]
    cfg = json.loads(plan.read_text(encoding='utf8'))
    if not cfg['samples']:
        raise ValueError('没有预览图')
    for sample in cfg['samples']:
        name = sample['file']
        image = plan.parent / name
        if Path(name).name != name or image.is_symlink() or not image.stat().st_size:
            raise ValueError('无效预览图')
        files.append(image)
    if chapters:
        files.append(chapters)
    return hashlib.sha256(''.join(map(digest, files)).encode()).hexdigest()[:24]


def verify(plan, expected, chapters=None):
    if not expected or review(plan, chapters) != expected:
        raise ValueError('缺少确认编号或方案已改变，请重新展示预览并确认')


def audit(meta, size, duration):
    result = {}
    for kind in ('video', 'audio'):
        streams = [s for s in meta['streams'] if s['codec_type'] == kind]
        if len(streams) != 1:
            raise ValueError('音视频轨道数量异常 '+kind)
        stream = streams[0]
        if kind == 'video' and [stream['width'], stream['height']] != list(size):
            raise ValueError('成片尺寸不符')
        seconds = float(stream['duration'])
        if not math.isfinite(seconds) or abs(seconds-duration) > RULES['max_drift']:
            raise ValueError('音视频时长不符 '+kind)
        result[kind] = seconds
    if abs(result['video']-result['audio']) > RULES['max_drift']:
        raise ValueError('音视频长度差过大')
    return result


def inspect_frames(path, seconds):
    from PIL import Image
    warnings = []
    for frac in (.1, .5, .9):
        t = max(0, seconds*frac-.05)
        pixels = subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),
            '-frames:v','1','-vf','scale=160:90','-pix_fmt','rgb24','-f','rawvideo','-'])
        image = Image.frombytes('RGB',(160,90),pixels)
        for edge, rect in [('左',(0,0,10,90)),('右',(150,0,160,90)),
                           ('上',(0,0,160,6)),('下',(0,84,160,90))]:
            colors = image.crop(rect).getcolors(2000)
            grey = sum(n for n,c in colors if max(c)-min(c)<6 and 218<=min(c)<=245)
            if grey > .94*sum(n for n,c in colors):
                warnings.append([round(t,3),edge+'侧疑似灰边'])
    return warnings
