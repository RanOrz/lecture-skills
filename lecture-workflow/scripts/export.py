"""Export confirmed chapter selections with independent local subtitle clocks."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('export')
import argparse
from pathlib import Path
import re
import os
import shutil
import subprocess
import sys
from plan import load, choose

cut = Path(__file__).resolve().parents[2]/'lecture-cut'/'scripts'
sys.path.insert(0,str(cut))
from cues import stamp
from render import timestamp,probe,framing_config


def read_srt(path):
    result=[]
    for block in re.split(r'\n\s*\n',path.read_text(encoding='utf-8-sig').strip()):
        lines=block.splitlines()
        if lines and lines[0].isdigit():
            lines.pop(0)
        a,b=map(timestamp,lines[0].split('-->'))
        text=' '.join(lines[1:]).strip()
        if not text or not 0<=a<b or (result and a<result[-1][1]):
            raise ValueError('请检查字幕顺序、时间重叠和内容 '+block)
        result.append((a,b,text))
    return result


def local_srt(cues,item):
    lo,hi=(round(item[k]*1000) for k in ('start','end'))
    result=[]
    for a,b,text in cues:
        if b<=lo or a>=hi:
            continue
        if a<lo or b>hi:
            if min(b,hi)-max(a,lo)<=350 and b-a>700:
                continue
            if a<lo-350 or b>hi+350:
                raise ValueError(f'请按原声在章节切点拆开字幕 {item["title"]} {text}')
        start,stop=max(lo,a)-lo,min(hi,b)-lo
        result.append(f'{len(result)+1}\n{stamp(start/1000)} --> {stamp(stop/1000)}\n{text}\n\n')
    if not result:
        raise ValueError('缺少字幕 '+item['title'])
    return ''.join(result)


def desktop():
    if os.name=='nt':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key,'Desktop')[0]))
    if sys.platform.startswith('linux') and shutil.which('xdg-user-dir'):
        value=subprocess.check_output(['xdg-user-dir','DESKTOP'],text=True).strip()
        if value and Path(value)!=Path.home():
            return Path(value)
    return Path.home()/'Desktop'


def main():
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path)
    p.add_argument('srt',type=Path)
    p.add_argument('notes',type=Path)
    p.add_argument('ids',nargs='+')
    p.add_argument('--root',type=Path,default=desktop())
    p.add_argument('--crop')
    p.add_argument('--framing',type=Path)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    data,groups,leaves=load(a.map)
    framing_config(Path(data["source"]),a.framing,a.crop)
    items=choose(data,groups,leaves,a.ids)
    if not a.notes.is_file() or a.notes.suffix.lower()!='.md':
        p.error('请指定分段笔记 Markdown 文件')
    cues=read_srt(a.srt)
    jobs=[]
    for item in items:
        label=item['id'].zfill(2) if item['id'].isdigit() else item['id']
        stem=label+'-'+re.sub(r'[/\\:\x00-\x1f]','-',item['title'])
        text=local_srt(cues,item)
        jobs.append((stem,item,text))
        print(stem,item['start'],item['end'],text.count('-->'),flush=True)
    if a.check:
        return
    a.root.mkdir(parents=True,exist_ok=True)
    base=Path(data['source']).stem+'-课程成片'
    for n in range(1,10000):
        folder=a.root/(base if n==1 else f'{base}-{n}')
        try:
            folder.mkdir()
            break
        except FileExistsError:
            continue
    else:
        raise FileExistsError(base)
    shutil.copyfile(a.notes,folder/a.notes.name)
    for stem,item,text in jobs:
        sub=folder/(stem+'.srt')
        video=folder/(stem+'.mp4')
        sub.write_text(text,encoding='utf8')
        length=round(item['end']-item['start'],6)
        subprocess.run([sys.executable,'-B',str(cut/'render.py'),data['source'],str(sub),str(video),
                        '--start',str(item['start']),'--seconds',str(length),
                        *(['--crop',a.crop] if a.crop else ['--framing',str(a.framing.resolve())])],check=True)
        streams=probe(video)['streams']
        for kind in ('audio','video'):
            stream=next(s for s in streams if s['codec_type']==kind)
            if abs(float(stream['duration'])-length)>.2:
                raise ValueError('请核查时长 '+str(video))
    print(folder)


if __name__=='__main__':
    main()
