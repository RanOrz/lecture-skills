"""Course workflow. Human decisions remain explicit between durable stages."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from checkpoint import lock, save
from plan import load, choose

W=Path(__file__).resolve().parent
C=W.parents[1]/'lecture-cut'/'scripts'
sys.path.insert(0,str(C))
from quality import digest, review, verify
from render import framing_config


def run(script,*args):
    subprocess.run([sys.executable,'-B',str(script),*map(str,args)],check=True)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def identity(video):
    return [video.stat().st_size,video.stat().st_mtime_ns]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('job',type=Path)
    cmd=p.add_subparsers(dest='action',required=True)
    start=cmd.add_parser('start')
    start.add_argument('video',type=Path)
    start.add_argument('--asr',type=Path,help='已有的原片时间轴 JSONL')
    start.add_argument('--language',default='Chinese')
    start.add_argument('--root',type=Path)
    for name in ['status','resume','review','align','export']:
        cmd.add_parser(name)
    preview=cmd.add_parser('preview')
    preview.add_argument('--fixed',action='store_true')
    preview.add_argument('--viewport')
    preview.add_argument('--size')
    preview.add_argument('--times',nargs='+',type=float)
    confirm=cmd.add_parser('confirm')
    confirm.add_argument('token')
    confirm.add_argument('ids',nargs='+')
    a=p.parse_args()
    job=a.job.resolve()
    if a.action=='start':
        job.mkdir(mode=0o700,parents=True,exist_ok=False)
    with lock(job/'.lock'):
        execute(job,a)


def execute(job,a):
    state=job/'state.json'
    chapters=job/'chapters.json'
    transcript=job/'音频识别.jsonl'
    notes=job/'分段笔记.md'
    blocks=job/'语音校对.jsonl'
    srt=job/'校对.srt'
    cache=job/'cache'
    receipt=cache/'delivery.json'
    action=a.action
    if action=='start':
        src=a.video.resolve(strict=True)
        s=dict(source=str(src),identity=identity(src),language=a.language,
               asr=str(a.asr.resolve()) if a.asr else None,options=[],
               root=str(a.root.resolve()) if a.root else None)
    else:
        s=read(state)
        src=Path(s['source'])
    if action=='status':
        print(json.dumps(s,ensure_ascii=False,indent=2))
        print('章节缓存',len(list(cache.glob('*.mp4'))),'语音缓存',
              sum(len(list((cache/k).glob('*.json'))) for k in ('asr','align')))
        return
    if identity(src)!=s['identity']:
        raise ValueError('原片发生变化，请新建任务')
    pending=cache/'pending.json'
    if pending.exists() and not receipt.exists():
        r=read(pending)
        published=Path(r['path'])/'quality.json'
        if published.is_file() and digest(published)==r['report']:
            save(receipt,r)
    if receipt.exists():
        r=read(receipt)
        folder=Path(r['path'])
        report=folder/'quality.json'
        if digest(report)!=r['report']:
            raise ValueError('交付报告已改变，请复核')
        for row in read(report)['jobs']:
            video=folder/row['file']
            if digest(video)!=row['video_sha256'] or digest(video.with_suffix('.srt'))!=row['srt_sha256']:
                raise ValueError('交付文件已改变，请复核')
        s.update(stage='done',output=str(folder))
        save(state,s)
        print('已经交付',folder,'如需再次制作请新建任务')
        return
    if action=='resume':
        action=s['stage']
        if action.startswith('wait_'):
            print('等待人工操作',action,s.get('token',''))
            return
    if action=='preview' and a.action=='preview':
        s['options']=['--fixed'] if a.fixed else []
        for arg in ('viewport','size','times'):
            v=getattr(a,arg)
            if v:
                s['options']+=['--'+arg]+(v if isinstance(v,list) else [v])
    def stage(name):
        s['stage']=name
        s.pop('error',None)
        save(state,s)
        print(name,flush=True)
    try:
        if action=='start':
            stage('start')
            with tempfile.TemporaryDirectory(dir=job) as tmp:
                temp=Path(tmp)/transcript.name
                if s['asr']:
                    shutil.copyfile(s['asr'],temp)
                else:
                    run(W/'listen.py',src,temp,'--language',s['language'],'--cache',cache/'asr')
                temp.replace(transcript)
            s['transcript']=digest(transcript)
            action='preview'
        if digest(transcript)!=s['transcript']:
            raise ValueError('原始识别稿已变化，请在校对副本上操作')
        if action=='preview':
            s.pop('ids',None)
            s.pop('token',None)
            stage('preview')
            base=Path(tempfile.mkdtemp(prefix='frames-',dir=job))/'preview'
            run(C/'framing.py',src,base,*s['options'])
            s['plan']=str(base/'framing.json')
            stage('wait_chapters')
            print('请准备 chapters.json',s['plan'])
            return
        plan=Path(s['plan'])
        if action=='review':
            s.pop('ids',None)
            stage('review')
            with tempfile.TemporaryDirectory(dir=job) as tmp:
                temp=Path(tmp)/notes.name
                run(W/'report.py',chapters,transcript,temp)
                run(W/'plan.py',chapters,'--framing',plan)
                temp.replace(notes)
            s.update(token=review(plan,chapters),notes=digest(notes))
            stage('wait_confirmation')
            print(notes,plan.parent,'联合确认编号',s['token'])
            return
        if action=='confirm' and (s['stage']!='wait_confirmation' or a.token!=s['token']):
            raise ValueError('请使用本次已展示的联合编号')
        if action!='confirm' and not s.get('ids'):
            raise ValueError('尚未确认范围')
        verify(plan,s['token'],chapters)
        framing_config(src,plan,None)
        if digest(notes)!=s['notes']:
            raise ValueError('分段笔记变化，请重新 review')
        if action=='confirm':
            from runtime import media
            media()
            items=choose(*load(chapters),a.ids)
            s['ids']=a.ids
            stage('wait_correction')
            print(items)
            return
        if action=='align':
            s['alignment_pending']=True
            stage('align')
            with tempfile.TemporaryDirectory(dir=job) as tmp:
                temp=Path(tmp)/srt.name
                before=digest(blocks)
                run(C/'align.py',src,blocks,temp,'--language',s['language'],'--cache',cache/'align')
                if digest(blocks)!=before:
                    raise ValueError('校对稿已变化')
                if srt.exists():
                    shutil.copyfile(srt,job/('subtitle-'+digest(srt)+'.bak'))
                temp.with_suffix('.words.jsonl').replace(srt.with_suffix('.words.jsonl'))
                temp.replace(srt)
                s['aligned']=before
                s['alignment_pending']=False
            stage('wait_subtitle_check')
            return
        if action=='export':
            if s.get('alignment_pending'):
                raise ValueError('上次对齐尚未完成，请先恢复对齐')
            if s.get('aligned') and s['aligned']!=digest(blocks):
                raise ValueError('请对改动后的校对稿重新 align')
            stage('export')
            run(W/'export.py',chapters,srt,notes,*s['ids'],'--framing',plan,
                '--confirmed',s['token'],'--resume-dir',cache,
                *(['--root',s['root']] if s['root'] else []))
            s['output']=read(receipt)['path']
            stage('done')
            return
        raise ValueError('无法恢复该步骤，请查看 status')
    except (Exception,KeyboardInterrupt) as e:
        if s.get('stage')==action:
            s['error']=str(e) or type(e).__name__
            save(state,s)
        raise


if __name__=='__main__':
    main()
