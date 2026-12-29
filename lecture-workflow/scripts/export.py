"""Export confirmed chapter selections with independent local subtitle clocks."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('export')
import argparse
import tempfile
import json
import platform
import importlib.metadata as packages
from pathlib import Path
import re
import os
import shutil
import subprocess
import sys
from checkpoint import key,restore,store,save
from plan import load, choose

cut = Path(__file__).resolve().parents[2]/'lecture-cut'/'scripts'
sys.path.insert(0,str(cut))
from cues import stamp
from render import timestamp,probe,framing_config,strip
from quality import verify,review,audit,digest,RULES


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
    p.set_defaults(crop=None)
    p.add_argument('--resume-dir',type=Path)
    p.add_argument('--framing',type=Path,required=True)
    p.add_argument('--confirmed',required=True)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    data,groups,leaves=load(a.map)
    mode,box,size=framing_config(Path(data["source"]),a.framing,a.crop)
    verify(a.framing,a.confirmed,a.map)
    token=review(a.framing)
    inputs=[a.map,a.srt,a.notes,a.framing]
    hashes=list(map(digest,inputs))
    items=choose(data,groups,leaves,a.ids)
    if not a.notes.is_file() or a.notes.suffix.lower()!='.md':
        p.error('请指定分段笔记 Markdown 文件')
    cues=read_srt(a.srt)
    jobs=[]
    for item in items:
        label=item['id'].zfill(2) if item['id'].isdigit() else item['id']
        stem=label+'-'+re.sub(r'[/\\:\x00-\x1f]','-',item['title'])
        text=local_srt(cues,item)
        with tempfile.TemporaryDirectory() as tmp:
            strip(Path(tmp),text,round((item['end']-item['start'])*1000),size[0])
        jobs.append((stem,item,text))
        print(stem,item['start'],item['end'],text.count('-->'),flush=True)
    if a.check:
        return
    a.root.mkdir(parents=True,exist_ok=True)
    base=Path(data['source']).stem+'-课程成片'
    with tempfile.TemporaryDirectory(dir=a.root,prefix='.lecture-') as tmp:
        folder=Path(tmp)/'batch'
        folder.mkdir()
        shutil.copyfile(a.notes,folder/a.notes.name)
        report=dict(version='1.2.0-rc2',confirmed=a.confirmed,mode=mode,box=box,size=size,
                    rules=RULES,inputs=hashes,python=platform.python_version(),jobs=[],
                    ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
                    font=digest(Path(os.environ['LECTURE_FONT'])),dependencies={})
        for package in ['Pillow','opencv-python-headless','opencv-python','numpy']:
            try:
                report['dependencies'][package]=packages.version(package)
            except packages.PackageNotFoundError:
                pass
        if a.resume_dir:
            a.resume_dir.mkdir(parents=True,exist_ok=True)
            context={k:v for k,v in report.items() if k not in ('inputs','jobs')}
            context['exporter']=digest(Path(__file__))
        for stem,item,text in jobs:
            sub=folder/(stem+'.srt')
            video=folder/(stem+'.mp4')
            sub.write_text(text,encoding='utf8')
            length=round(item['end']-item['start'],6)
            if a.resume_dir:
                cache=a.resume_dir/(key([context,item,text])+'.mp4')
                record=restore(cache,video,sub,digest)
                if record:
                    audit(probe(video),size,length)
                    report['jobs'].append(dict(record,reused=True))
                    print('复用已验收章节',stem,flush=True)
                    continue
            result=subprocess.run([sys.executable,'-B',str(cut/'render.py'),data['source'],str(sub),str(video),
                        '--start',str(item['start']),'--seconds',str(length),
                        '--framing',str(a.framing.resolve()),'--confirmed',token],
                        check=True,stdout=subprocess.PIPE,text=True,encoding='utf8',env=dict(os.environ,PYTHONIOENCODING='utf8'))
            warnings=json.loads(result.stdout.split('抽帧复核')[-1].strip())
            print(stem,'抽帧复核',warnings,flush=True)
            report['jobs'].append(dict(item=item,file=video.name,cues=text.count('-->'),
                durations=audit(probe(video),size,length),srt_sha256=digest(sub),
                video_sha256=digest(video),frame_review=warnings))
            if a.resume_dir:
                store(cache,video,report['jobs'][-1])
                print('已保存断点',stem,flush=True)
        verify(a.framing,a.confirmed,a.map)
        if hashes!=list(map(digest,inputs)):
            raise ValueError('任务输入在处理期间发生变化')
        framing_config(Path(data['source']),a.framing,None)
        (folder/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        for n in range(1,10000):
            target=a.root/(base if n==1 else f'{base}-{n}')
            if target.exists():
                continue
            if a.resume_dir:
                save(a.resume_dir/'pending.json',dict(path=str(target.resolve()),report=digest(folder/'quality.json')))
            try:
                folder.rename(target)
                break
            except FileExistsError:
                continue
        else:
            raise FileExistsError(base)
        if a.resume_dir:
            save(a.resume_dir/'delivery.json',dict(path=str(target.resolve()),report=digest(target/'quality.json')))
        print(target)


if __name__=='__main__':
    main()
