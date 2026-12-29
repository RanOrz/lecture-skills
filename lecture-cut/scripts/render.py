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
from quality import RULES, verify, audit, inspect_frames

def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                       '-show_format','-of','json',str(path.resolve())]))

def timestamp(value):
    h,m,s,ms = map(int,re.split('[:,.]',value))
    return ((h*60+m)*60+s)*1000+ms

def strip(folder, srt, end, canvas=1280):
    from PIL import Image, ImageDraw, ImageFont
    from runtime import font_path
    font = ImageFont.truetype(font_path(),RULES['font_px'])
    blank = Image.new('RGBA',(canvas,54))
    blank.save(folder/'gap.png')
    events = {0:'gap.png'}
    previous = 0
    for i, block in enumerate(re.split(r'\n\s*\n',srt.strip()),1):
        lines = block.strip().splitlines()
        if lines and lines[0].isdigit():
            lines.pop(0)
        start,stop = map(timestamp,lines[0].split('-->'))
        if start >= end or stop > end+1:
            raise ValueError(f'第 {i} 条字幕超出成片范围，请先裁切字幕时间轴')
        stop = min(stop,end)
        text = ' '.join(lines[1:]).strip()
        if start < previous or stop <= start or not text:
            raise ValueError(f'请检查第 {i} 条字幕的时间或内容')
        previous = stop
        l,t,r,b = font.getbbox(text)
        width = (r-l+41)//2*2
        if width > canvas-40 or b-t > 54:
            raise ValueError(f'请拆分过长的第 {i} 条字幕')
        im = blank.copy()
        draw = ImageDraw.Draw(im)
        x = (canvas-width)//2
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

def framing_config(path,plan,crop):
    if crop and plan:raise ValueError('请选择一套取景参数')
    if plan:
        cfg=json.loads(plan.read_text(encoding='utf8'))
        if cfg['source']!=[str(path.resolve()),path.stat().st_size,path.stat().st_mtime_ns]:
            raise ValueError('原片变化，请重新预览')
        if cfg['mode'] not in ('fixed','dynamic'):raise ValueError('无效模式')
        return cfg['mode'],tuple(cfg['box']),tuple(cfg['size'])
    if not crop:raise ValueError('先运行 framing.py 并确认预览，再传 --framing 或 --crop')
    return 'fixed',None if crop=='full' else tuple(map(int,crop.split(':'))),(1488,676)


def main():
    p = argparse.ArgumentParser()
    for key in ('video','srt','output'):
        p.add_argument(key,type=Path)
    p.add_argument('--start',type=float,default=0)
    p.add_argument('--seconds',type=float)
    p.add_argument('--crop',help='width:height:x:y in displayed pixels, or full')
    p.add_argument('--framing',type=Path)
    p.add_argument('--confirmed')
    a = p.parse_args()
    if a.framing:
        verify(a.framing,a.confirmed)
    elif a.crop and a.confirmed != a.crop:
        p.error('旧版固定模式需用 --confirmed 重复确认裁剪值')
    meta = probe(a.video)
    video = next(s for s in meta['streams'] if s['codec_type']=='video')
    audio = next(s for s in meta['streams'] if s['codec_type']=='audio')
    w,h = video['width'],video['height']
    if any(s.get('rotation',0)%180 for s in video.get('side_data_list',[])):
        w,h = h,w
    mode,box,(W,H)=framing_config(a.video,a.framing,a.crop)
    if not all(type(n)==int and 320<=n<=8192 and n%2==0 for n in (W,H)):
        p.error('无效输出尺寸')
    if box is None:box=(w//2*2,h//2*2,0,0)
    if any(type(v)!=int for v in box):p.error('无效取景参数')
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
    with tempfile.TemporaryDirectory(dir=a.output.resolve().parent) as tmp:
        staged=Path(tmp)/'output.mp4'
        manifest=strip(Path(tmp),a.srt.read_text(encoding='utf-8-sig'),round(duration*1000),W)
        source=['-ss',str(a.start),'-i',str(a.video.resolve())]
        cmd=['ffmpeg','-v','error','-nostdin','-n']
        if mode=='dynamic':
            from framing import stream,info
            rate=info(a.video)[-1]
            cmd+=['-f','rawvideo','-pixel_format','bgr24','-video_size',f'{W}x{H}',
                  '-framerate',str(rate),'-i','pipe:0']
            main='[0:v]setsar=1[main];'
            audio_map='1:a:0'
            sub=2
        else:
            main=(f'[0:v:0]crop={crop},scale={W}:{H}:force_original_aspect_ratio=decrease:'
                  f'force_divisible_by=2,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:0xeeeeee,setsar=1[main];')
            audio_map='0:a:0'
            sub=1
        graph=main+f'[main][{sub}:v]overlay=0:H-h-{RULES["bottom_px"]}:eof_action=pass[v]'
        cmd+=source+['-f','concat','-safe','0','-i',str(manifest),'-filter_complex',graph,
              '-map','[v]','-map',audio_map,'-t',str(duration),'-c:v','libx264','-preset','veryfast',
              '-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(staged)]
        if mode=='dynamic':stream(a.video,a.start,duration,box,rate,(W,H),cmd)
        else:subprocess.run(cmd,check=True)
        lengths=audit(probe(staged),(W,H),duration)
        warnings=inspect_frames(staged,duration)
        if a.framing:
            verify(a.framing,a.confirmed)
        if a.output.exists():
            raise FileExistsError(a.output)
        staged.rename(a.output)
    print(a.output,lengths,'抽帧复核',json.dumps(warnings,ensure_ascii=False))

if __name__=='__main__':
    main()
