"""Read audio locally and emit timed recognition blocks. No video output."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('listen')
import argparse, subprocess, json, os
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('video',type=Path)
    p.add_argument('result',type=Path)
    p.add_argument('--language',default='Chinese')
    p.add_argument('--cache',type=Path)
    args=p.parse_args()
    if args.cache:
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'lecture-cut/scripts'))
        from block_cache import cached
    import numpy as np
    cpu=os.environ.get('LECTURE_ENGINE')=='whisper'
    if cpu:
        from portable import load_whisper
        model=load_whisper()
    else:
        os.environ['HF_HUB_OFFLINE']='1'
        from qwen3_asr_mlx import Qwen3ASR
        model=Qwen3ASR.from_pretrained(Path(os.environ['LECTURE_MODEL_DIR']))
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(args.video.resolve()),'-map','0:a:0','-ar','16000','-ac','1','-f','s16le','-'])
    audio=np.frombuffer(raw,dtype='<i2').astype('float32')/32768
    start=0
    with args.result.open('x',encoding='utf8') as f:
        while start<len(audio):
            end=len(audio)
            if end-start>26*16000:
                left=start+19*16000
                energy=(audio[left:left+6*16000].reshape(-1,320)**2).mean(axis=1)
                end=left+(int(np.argmin(np.convolve(energy,np.ones(12),'valid')))+6)*320
            def recognize():
                if cpu:
                    return model.transcribe(audio[start:end],language=args.language.lower(),fp16=False,
                                      temperature=0,condition_on_previous_text=False)['text']
                return model.transcribe(audio[start:end],language=args.language,max_tokens=1000).text
            text=(cached(args.cache,__file__,audio[start:end],args.language,recognize)
                  if args.cache else recognize())
            print(json.dumps(dict(start=start/16000,end=end/16000,text=text),ensure_ascii=False),file=f,flush=True)
            print(end/16000,text[:24],flush=True)
            start=end
if __name__=='__main__':
    main()
