"""Create an editable draft from just the selected duration."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('transcribe')
import argparse
import json
from cues import make_srt
import subprocess
import tempfile
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('video', type=Path)
p.add_argument('output', type=Path)
p.add_argument('--seconds', type=float)
p.add_argument('--language', default='zh')
p.add_argument('--model', default='medium')
p.add_argument('--prompt', default='以下是简体中文课程讲解。')
a = p.parse_args()
if a.seconds is not None and a.seconds <= 0:
    p.error('时长应为正数')
limit = ['-t', str(a.seconds)] if a.seconds else []
with tempfile.TemporaryDirectory() as d:
    wav = Path(d) / 'speech.wav'
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',
                    str(a.video.resolve()),*limit,'-vn','-ac','1','-ar','16000',str(wav)],check=True)
    subprocess.run([sys.executable,'-m','whisper',str(wav),'--language',a.language,'--model',a.model,
                    '--initial_prompt',a.prompt,'--word_timestamps','True',
                    '--output_dir',d,
                    '--output_format','json','--fp16','False','--threads','6'],check=True)
    draft = make_srt(json.loads(wav.with_suffix('.json').read_text(encoding='utf8')))
    if not draft.strip():
        raise SystemExit('未识别到语音，请检查音轨。')
    with a.output.open('x',encoding='utf8') as out:
        out.write(draft)
