"""Render an SRT as a timed transparent strip, using one overlay for any cue count."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('render')
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path
import os

def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                       '-show_format','-of','json',str(path.resolve())]))

def timestamp(value):
    h,m,s,ms = map(int,re.split('[:,.]',value))
    return ((h*60+m)*60+s)*1000+ms

def strip(folder, srt, end):
    from PIL import Image, ImageDraw, ImageFont
    from runtime import font_path
    font = ImageFont.truetype(font_path(),34)
    blank = Image.new('RGBA',(1488,54))
    blank.save(folder/'gap.png')
    events = {0:'gap.png'}
    previous = 0
    for i, block in enumerate(re.split(r'\n\s*\n',srt.strip()),1):
        lines = block.strip().splitlines()
        if lines and lines[0].isdigit():
            lines.pop(0)
        start,stop = map(timestamp,lines[0].split('-->'))
        if start >= end:
            continue
        stop = min(stop,end)
        text = ' '.join(lines[1:]).strip()
        if start < previous or stop <= start or not text:
            raise ValueError(f'请检查第 {i} 条字幕的时间或内容')
        previous = stop
        l,t,r,b = font.getbbox(text)
        width = (r-l+41)//2*2
        if width > 1448 or b-t > 54:
            raise ValueError(f'请拆分过长的第 {i} 条字幕')
        im = blank.copy()
        draw = ImageDraw.Draw(im)
        x = (1488-width)//2
        draw.rectangle((x,0,x+width-1,53),fill='black')
        draw.text((x+20-l,(54-b-t)//2),text,font=font,fill='white')
        events[start] = f'{i}.png'
        im.save(folder/events[start])
        events[stop] = 'gap.png'
    if not previous:
        raise ValueError('选定范围内没有字幕')
    events[end] = 'gap.png'
    times = sorted(events)
    version = subprocess.check_output(['ffmpeg','-version'],text=True,errors='replace')
    modern = re.search(r'ffmpeg version n?(\d+)\.',version)
    manifest = folder/'strip.ffconcat'
    with manifest.open('w') as f:
        print('ffconcat version 1.0',file=f)
        for j,ms in enumerate(times):
            print('file',events[ms],file=f)
            if modern and int(modern[1])>=5:
                print('option framerate 1000',file=f)
            if j+1 < len(times):
                print('duration',(times[j+1]-ms)/1000,file=f)
    return manifest

def main():
    p = argparse.ArgumentParser()
    for key in ('video','srt','output'):
        p.add_argument(key,type=Path)
    p.add_argument('--start',type=float,default=0)
    p.add_argument('--seconds',type=float)
    p.add_argument('--crop',help='width:height:x:y in displayed pixels, or full')
    a = p.parse_args()
    meta = probe(a.video)
    video = next(s for s in meta['streams'] if s['codec_type']=='video')
    audio = next(s for s in meta['streams'] if s['codec_type']=='audio')
    w,h = video['width'],video['height']
    if any(s.get('rotation',0)%180 for s in video.get('side_data_list',[])):
        w,h = h,w
    if a.crop=='full' or (not a.crop and w*676==h*1488):
        box = (w,h,0,0)
    elif a.crop:
        box = tuple(map(int,a.crop.split(':')))
    elif w==2*h:
        box = tuple(round(v*w/4320)*2 for v in (1488,676,148,246))
    else:
        p.error('请根据抽帧指定 --crop 宽:高:左:上 或 --crop full')
    cw,ch,x,y = box
    if min(box)<0 or min(cw,ch)<2 or cw+x>w or ch+y>h or any(v%2 for v in box):
        p.error('裁剪框越界或坐标不是偶数')
    if a.start<0:
        p.error('起点不能为负数')
    duration = float(meta['format']['duration'])-a.start
    if a.seconds is not None:
        duration = min(duration,a.seconds)
    if duration<=0 or a.output.exists():
        p.error('请指定有效时长和未占用的输出文件名')
    crop = ':'.join(map(str,box))
    print('crop',crop,flush=True)
    graph = (f'[0:v:0]crop={crop},scale=1488:676:force_original_aspect_ratio=decrease:'
             'force_divisible_by=2,pad=1488:676:(ow-iw)/2:(oh-ih)/2,setsar=1[main];'
             '[main][1:v]overlay=0:H-h-10:eof_action=pass[v]')
    with tempfile.TemporaryDirectory() as tmp:
        manifest = strip(Path(tmp),a.srt.read_text(encoding='utf-8-sig'),round(duration*1000))
        sound = ['-c:a','copy'] if audio['codec_name']=='aac' and a.seconds is None and not a.start else ['-c:a','aac','-b:a','128k']
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n',
            *(['-ss',str(a.start)] if a.start else []),'-i',str(a.video.resolve()),'-f','concat','-safe','0','-i',str(manifest),
            '-filter_complex',graph,'-map','[v]','-map','0:a:0','-t',str(duration),
            '-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',
            *sound,'-movflags','+faststart',str(a.output.resolve())],check=True)
    result = probe(a.output)
    streams = result['streams']
    if not (any(s.get('width')==1488 and s.get('height')==676 for s in streams)
            and any(s['codec_type']=='audio' for s in streams)
            and abs(float(result['format']['duration'])-duration)<0.25):
        raise RuntimeError('请复查输出尺寸、音轨和时长')
    print(a.output,result['format']['duration'])

if __name__=='__main__':
    main()
