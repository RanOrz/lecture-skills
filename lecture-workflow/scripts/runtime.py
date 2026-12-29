"""Per-task bootstrap. Never install into the caller's Python."""
import base64, hashlib, json, os, platform, shutil, subprocess, sys, tarfile, tempfile, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get('LECTURE_HOME', Path.home()/'.lecture-skills')).expanduser().resolve()
WIN = os.name=='nt'
ARM = platform.machine().lower() in ('arm64','aarch64')
APPLE = sys.platform=='darwin' and ARM
ARM_TOOLS = {"darwin-arm64-ffmpeg": ["https://registry.npmjs.org/@ffmpeg-installer/darwin-arm64/-/darwin-arm64-4.1.5.tgz", "sha512-hYqTiP63mXz7wSQfuqfFwfLOfwwFChUedeCVKkBtl/cliaTM7/ePI9bVzfZ2c+dWu3TqCwLDRWNSJ5pqZl8otA=="], "darwin-arm64-ffprobe": ["https://registry.npmjs.org/@ffprobe-installer/darwin-arm64/-/darwin-arm64-5.0.1.tgz", "sha512-vwNCNjokH8hfkbl6m95zICHwkSzhEvDC3GVBcUp5HX8+4wsX10SP3B+bGur7XUzTIZ4cQpgJmEIAx6TUwRepMg=="], "linux-arm64-ffmpeg": ["https://registry.npmjs.org/@ffmpeg-installer/linux-arm64/-/linux-arm64-4.1.4.tgz", "sha512-dljEqAOD0oIM6O6DxBW9US/FkvqvQwgJ2lGHOwHDDwu/pX8+V0YsDL1xqHbj1DMX/+nP9rxw7G7gcUvGspSoKg=="], "linux-arm64-ffprobe": ["https://registry.npmjs.org/@ffprobe-installer/linux-arm64/-/linux-arm64-5.2.0.tgz", "sha512-X1VvWtlLs6ScP73biVLuHD5ohKJKsMTa0vafCESOen4mOoNeLAYbxOVxDWAdFz9cpZgRiloFj5QD6nDj8E28yQ=="]}
MODELS = {
 'listen':('Qwen3-ASR-1.7B-bf16','e1f6c266914abc5a46e8756e02580f834a6cf8a7',4076186653),
 'align':('Qwen3-ForcedAligner-0.6B-bf16','53c8c0e46733eec430e4b53dd6471d0e5dee45f8',1835539240)
}

def note(*args):
    print('[lecture]',*args,file=sys.stderr,flush=True)

def fetch(url, dest, digest, executable=None):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path=Path(tmp)/'download'
        note('下载',url)
        try:
            with urllib.request.urlopen(url,timeout=120) as r, path.open('wb') as f:
                shutil.copyfileobj(r,f)
        except OSError:
            if not shutil.which('curl'): raise
            subprocess.run(['curl','-fsSL','--retry','2','--proto','=https','--proto-redir','=https',url,'-o',str(path)],check=True)
        content=path.read_bytes()
        actual=('sha512-'+base64.b64encode(hashlib.sha512(content).digest()).decode()
                if executable else hashlib.sha256(content).hexdigest())
        if actual!=digest: raise RuntimeError('下载校验失败 '+url)
        if executable:
            with tarfile.open(path) as tar:
                member=tar.getmember('package/'+executable)
                if not member.isfile(): raise ValueError('无效的二进制文件')
                path=Path(tmp)/executable
                with tar.extractfile(member) as src,path.open('wb') as out:
                    shutil.copyfileobj(src,out)
                path.chmod(0o700)
        path.replace(dest)

def uv():
    tool=os.environ.get('LECTURE_UV') or shutil.which('uv')
    if not tool:
        launcher=(['powershell.exe','-NoProfile','-File',str(HERE/'run.ps1')] if WIN
                  else ['sh',str(HERE/'run.sh')])
        tool=subprocess.check_output(launcher+['--uv-path'],text=True).strip()
    os.environ['LECTURE_UV']=tool
    return tool

def probe(py, code):
    return subprocess.run([str(py),'-B','-c',code],stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode==0

def isolated(label, packages, test):
    env=HOME/(('rc12-' if label in ('vision','render') else 'v1-')+label)
    py=env/('Scripts/python.exe' if WIN else 'bin/python')
    if py.exists() and probe(py,test): return py
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    tool=uv()
    if not py.exists():
        subprocess.run([tool,'venv','--no-project','--python','3.11',str(env)],check=True)
    note('在专用环境安装',*packages)
    params=[tool,'pip','install','--python',str(py)]
    if label=='whisper' and sys.platform.startswith('linux'):
        params+=['--torch-backend','cpu']
    subprocess.run(params+packages,check=True)
    if not probe(py,test): raise RuntimeError(f'{label} 导入失败，请检查系统兼容性和安装日志')
    return py

def media_ok():
    try:
        subprocess.check_output(['ffprobe','-version'],stderr=subprocess.DEVNULL)
        return b' libx264 ' in subprocess.check_output(['ffmpeg','-hide_banner','-encoders'],stderr=subprocess.DEVNULL)
    except (OSError,subprocess.CalledProcessError):
        return False

def media():
    if media_ok(): return
    if ARM and not WIN:
        folder=HOME/'arm-tools-v1'
        for name in ('ffmpeg','ffprobe'):
            dest=folder/name
            if not dest.is_file():
                url,digest=ARM_TOOLS[sys.platform+'-arm64-'+name]
                fetch(url,dest,digest,name)
    else:
        py=isolated('ffmpeg',['ffmpeg-binaries==1.1.0'],'import ffmpeg; assert ffmpeg.FFMPEG_FOLDER')
        folder=subprocess.check_output([str(py),'-c','import ffmpeg;print(ffmpeg.FFMPEG_FOLDER)'],text=True).strip()
    os.environ['PATH']=str(folder)+os.pathsep+os.environ.get('PATH','')
    if not media_ok(): raise RuntimeError('需要能运行的 FFmpeg（含 libx264）和 FFprobe')

def font_path():
    from PIL import ImageFont
    cached=HOME/'fonts/NotoSansCJKsc-Regular.otf'
    for name in (os.environ.get('LECTURE_FONT'),'/System/Library/Fonts/STHeiti Medium.ttc',
                 '/System/Library/Fonts/PingFang.ttc',Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/msyh.ttc',
                 '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',cached):
        if not name or not Path(name).is_file(): continue
        try:
            ImageFont.truetype(str(name),34)
            return str(name)
        except OSError: continue
    fetch('https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf',
          cached,'2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b')
    return str(cached)

def qwen_path(task):
    from huggingface_hub import snapshot_download,constants
    name,rev,size=MODELS[task]
    repo='mlx-community/'+name
    path=Path(constants.HF_HUB_CACHE)/('models--'+repo.replace('/','--'))/'snapshots'/rev
    required=['config.json','tokenizer_config.json','preprocessor_config.json','vocab.json','merges.txt','model.safetensors']
    def complete(p):
        return all((p/f).is_file() and (p/f).stat().st_size for f in required) and (p/'model.safetensors').stat().st_size==size
    if complete(path): return path
    note('下载本地模型',name,round(size/1e9,2),'GB')
    path=Path(snapshot_download(repo_id=repo,revision=rev,allow_patterns=['*.json','*.txt','*.safetensors','*.jinja']))
    if not complete(path): raise RuntimeError('模型文件不完整 '+name)
    return path

def ready(task):
    media()
    if task in ('plan','report'): return
    fixed = task=='framing' and '--fixed' in sys.argv and '--viewport' in sys.argv
    if task in ('export','render') and '--framing' in sys.argv:
        path=Path(sys.argv[sys.argv.index('--framing')+1])
        fixed=json.loads(path.read_text(encoding='utf8'))['mode']=='fixed'
    if task in ('framing','render','export') and not fixed and '--crop' not in sys.argv:
        options=[('vision',['pillow>=10,<14','opencv-python-headless>=4.10,<6','numpy>=1.26'],'import cv2,numpy; from PIL import ImageFont,ImageDraw')]
    elif task in ('render','export','framing'):
        options=[('render',['pillow>=10,<14'],'from PIL import ImageFont, ImageDraw; assert ImageFont.core.getfont')]
    else:
        options=[('whisper',['openai-whisper==20250625'],'import whisper,torch; from whisper.timing import find_alignment')]
        if task in MODELS and APPLE and os.environ.get('LECTURE_BACKEND')!='whisper':
            # Distinguish missing MLX from an existing installation blocked by the host.
            if probe(sys.executable,"import importlib.util; assert importlib.util.find_spec('mlx')") and not probe(sys.executable,"import mlx.core as mx; mx.eval(mx.ones((1,)))"):
                note('当前进程不能访问 Metal，使用 CPU')
                os.environ['LECTURE_BACKEND']='whisper'
        if task in MODELS and APPLE and os.environ.get('LECTURE_BACKEND')!='whisper':
            check='import mlx.core as mx; mx.eval(mx.ones((1,))); '
            if task=='listen':
                options.insert(0,('asr',['qwen3-asr-mlx==0.3.0'],check+'from qwen3_asr_mlx import Qwen3ASR'))
            else:
                options.insert(0,('align',['mlx-audio==0.6.13'],check+'from mlx_audio.stt.utils import load_model'))
    for label,packages,test in options:
        if label in ('vision','render'):
            pins={'pillow':'12.3.0','opencv-python-headless':'5.1.0.95','numpy':'2.4.6'}
            names=['pillow'] if label=='render' else list(pins)
            packages=[name+'=='+pins[name] for name in names]
            test+='; from importlib.metadata import version; assert '+ ' and '.join(
                f'version("{name}")=="{pins[name]}"' for name in names)
        try:
            py=sys.executable
            if not probe(py,test):
                py=isolated(label,packages,test)
            if str(py)!=sys.executable:
                if os.environ.get('LECTURE_RESTART')==task:
                    raise RuntimeError('运行环境不可用 '+task)
                env=dict(os.environ,LECTURE_RESTART=task)
                raise SystemExit(subprocess.call([str(py),'-B',*sys.argv],env=env))
            if label in ('render','vision'):
                os.environ['LECTURE_FONT']=font_path()
            elif label in ('asr','align'):
                os.environ['LECTURE_MODEL_DIR']=str(qwen_path(task))
                os.environ['LECTURE_ENGINE']='mlx'
            else:
                os.environ['LECTURE_ENGINE']='whisper'
            note(task,'已就绪',label)
            return
        except Exception as exc:
            if label not in ('asr','align'): raise
            note('MLX 未就绪，将使用 Whisper CPU',exc)
            os.environ['LECTURE_BACKEND']='whisper'
            os.environ.pop('LECTURE_RESTART',None)

if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)>1 else 'check'
    if command=='check':
        import importlib.util
        hf_root=Path(os.environ.get('HF_HUB_CACHE',Path(os.environ.get('HF_HOME',Path.home()/'.cache/huggingface'))/'hub'))
        whisper_root=Path(os.getenv('XDG_CACHE_HOME',Path.home()/'.cache'))/'whisper'
        print(json.dumps(dict(platform=platform.platform(),python=sys.version.split()[0],
            media=media_ok(),uv=bool(shutil.which('uv') or os.getenv('LECTURE_UV') or
            (HOME/('uv-0.11.6.exe' if WIN else 'uv-0.11.6')).exists()),
            home=str(HOME),managed=[p.name for p in HOME.glob('v1-*')],
            available=[m for m in ('PIL','mlx','mlx_audio','whisper','qwen3_asr_mlx') if importlib.util.find_spec(m)],
            cached_whisper=[p.stem for p in whisper_root.glob('*.pt')],
            cached_qwen=[key for key,(name,rev,size) in MODELS.items()
              if any(p.is_file() and p.stat().st_size==size for p in hf_root.glob('models--mlx-community--'+name+'/snapshots/'+rev+'/model.safetensors'))],
            free_GB=round(shutil.disk_usage(Path.home()).free/1e9,1)),ensure_ascii=False))
    elif command in ('ffprobe','ffmpeg'):
        media()
        raise SystemExit(subprocess.call([command,*sys.argv[2:]]))
    elif command in ('render','align','listen','transcribe','export','plan','report'):
        ready(command)
    else:
        raise SystemExit('check | ffmpeg | ffprobe | render | align | listen | transcribe')
