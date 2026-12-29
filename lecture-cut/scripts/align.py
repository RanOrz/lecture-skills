"""Force-align reviewed speech to local audio. Preserve source timestamps."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('align')
import argparse
import json
import os
from pathlib import Path
import subprocess
from cues import stamp


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('video', type=Path)
    parser.add_argument('blocks', type=Path)
    parser.add_argument('srt', type=Path)
    parser.add_argument('--language', default='Chinese')
    parser.add_argument('--cache',type=Path)
    args = parser.parse_args()
    from block_cache import cached
    from types import SimpleNamespace
    cache = args.srt.with_suffix('.words.jsonl')
    if args.srt.exists() or cache.exists():
        parser.error('请选择新的字幕文件名，避免覆盖已有字幕或逐词记录')
    os.environ['HF_HUB_OFFLINE'] = '1'
    import numpy as np
    if os.environ.get('LECTURE_ENGINE')=='whisper':
        from portable import PortableAligner
        model=PortableAligner()
    else:
        from mlx_audio.stt.utils import load_model
        model = load_model(os.environ['LECTURE_MODEL_DIR'])
    cues, records = [], []
    last = 0
    for i,line in enumerate(args.blocks.read_text(encoding='utf8').splitlines(),1):
        if not line.strip():
            continue
        row = json.loads(line)
        start, end = row['start'], row['end']
        if not last <= start < end:
            raise ValueError(f'第 {i} 块时间异常')
        last = end
        if not row['text'].strip():
            continue
        parts = [s.strip() for s in row['text'].split('|')]
        display = row.get('display',parts)
        if not isinstance(display,list) or len(parts)!=len(display) or not all(s.strip() for s in display):
            raise ValueError(f'第 {i} 块请为每个语音短句指定一行字幕')
        raw = subprocess.check_output(['ffmpeg','-v','error','-nostdin','-ss',str(start),
            '-i',str(args.video.resolve()),'-t',str(end-start),'-map','0:a:0',
            '-ar','16000','-ac','1','-f','s16le','-'])
        samples = np.frombuffer(raw,dtype='<i2').astype('float32')/32768
        def infer():
            if hasattr(model,'align_parts'):
                result=model.align_parts(samples,parts,args.language)
            else:
                result=model.generate(audio=samples,text=' '.join(parts),language=args.language)
            return [dict(text=w.text,word=getattr(w,'word',w.text),
                         start_time=float(w.start_time),end_time=float(w.end_time)) for w in result]
        data=cached(args.cache,__file__,raw,[args.language,parts],infer)
        words=[SimpleNamespace(**row) for row in data]
        pos = 0
        for speech,text in zip(parts,display):
            tokens,_ = model.aligner_processor.encode_timestamp(speech,args.language)
            items = words[pos:pos+len(tokens)]
            if not items or [w.text for w in items]!=tokens:
                raise ValueError(f'第 {i} 块需检查断句 {speech}')
            pos += len(items)
            timed = []
            for w in items:
                point=[getattr(w,'word',w.text),round(start+w.start_time,3),round(min(end,start+w.end_time),3)]
                if not timed or point!=timed[-1]:
                    timed.append(point)
            a,b = timed[0][1],timed[-1][2]
            if b<=a or (cues and a<=cues[-1][0]):
                raise ValueError(f'第 {i} 块时间异常，请合并过短字幕或核对语音 {speech}')
            cues.append((a,b,text.strip()))
            records.append(dict(block=i,speech=speech,display=text,words=timed))
        if pos!=len(words):
            raise ValueError(f'第 {i} 块分词未对齐')
        print('已对齐',i,end,flush=True)
    if not cues:
        parser.error('无有效语音')
    with args.srt.open('x',encoding='utf8') as out:
        for n,(a,b,text) in enumerate(cues,1):
            stop = min(b+.32,cues[n][0] if n<len(cues) else last)
            if b-a>7 or stop-a<.8 or b>stop+.1:
                print('复核',n,stamp(a),text)
            print(n,stamp(a)+' --> '+stamp(stop),text,'',sep='\n',file=out)
    with cache.open('x',encoding='utf8') as out:
        for r in records:
            print(json.dumps(r,ensure_ascii=False),file=out)


if __name__=='__main__':
    main()
