"""Local slide detection, preview and bounded-lookahead tracking."""
import argparse, json, subprocess as sp
from pathlib import Path
from collections import Counter, deque
from fractions import Fraction
if __name__=='__main__':
    from runtime import ready
    ready('framing')
import sys
manual = __name__=='__main__' and '--fixed' in sys.argv and '--viewport' in sys.argv
if not manual:
    import cv2
    import numpy as np
from render import probe
from quality import RULES, review

def info(path):
    meta=probe(path)
    v=next(s for s in meta['streams'] if s['codec_type']=='video')
    w,h=v['width'],v['height']
    if any(s.get('rotation',0)%180 for s in v.get('side_data_list',[])): w,h=h,w
    rate=Fraction(v.get('avg_frame_rate') or '25') if v.get('avg_frame_rate')!='0/0' else Fraction(25)
    return w,h,float(meta['format']['duration']),rate if 1<=rate<=60 else Fraction(30)

def identity(path):
    return [str(path.resolve()),path.stat().st_size,path.stat().st_mtime_ns]

def frame(path,t):
    data=sp.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path.resolve()),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
    return cv2.imdecode(np.frombuffer(data,np.uint8),1)

def screen(a):
    gray=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY)
    h,w=gray.shape
    cs=cv2.findContours(cv2.threshold(gray,99,255,0)[1],cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    if not cs:return None
    x,y,b,c=cv2.boundingRect(max(cs,key=cv2.contourArea))
    if b*c<w*h*.22 or b<c or b*c>w*h*.97:return None
    profile=np.median(gray[y:y+int(c*.2),x:x+b:4],axis=1)
    edges=np.where(abs(np.diff(profile))>4)[0]+1
    bar=next((int(q) for q in edges if .05*c<q<.16*c and profile[q-1]>241 and 228<profile[q]<244),0)
    return (x,y,b,c),bar

def detect(samples,w,h):
    valid=[s for s in samples if s]
    full=(w//2*2,h//2*2,0,0)
    if not valid:return full,False
    rect,count=Counter(r for r,b in valid).most_common(1)[0]
    if count<len(samples)*.6:return full,False
    x,y,b,c=rect
    bars=[k for r,k in valid if r==rect and k]
    bar=Counter(bars).most_common(1)[0][0] if len(bars)>=count*.3 else 0
    left,top=x+x%2,y+bar+(y+bar)%2
    return ((x+b-left)//2*2,(y+c-top)//2*2,left,top),True

def page(a):
    h,w=a.shape[:2]
    safe=(0,0,w,h)
    if min(h,w)<64:return safe
    gray=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY)
    mask=cv2.inRange(gray,233,242)[4:-4,4:-4]==0
    def span(v,n):
        p=np.flatnonzero(v>.32)
        if not len(p):return 0,n
        return (int(p[0])+4 if p[0]>5 else 0,int(p[-1])+5 if p[-1]<n-14 else n)
    l,r=span(mask.mean(0),w)
    t,b=span(mask.mean(1),h)
    if r-l<.52*w or b-t<.42*h or abs((r-l)/(b-t)-16/9)>.06:return safe
    # Never tighten a frame when handwriting or other dark marks lie outside the page.
    for edge in (gray[:max(0,t-4)],gray[b+4:],gray[:, :max(0,l-4)],gray[:,r+4:]):
        if np.count_nonzero(edge<155)>max(30,w*h*.00015):return safe
    return l,t,r,b

def fit(a,rect,size):
    l,t,r,b=rect
    W,H=size
    scale=min(W/(r-l),H/(b-t))
    m=np.array([[scale,0,(W-1-scale*(l+r-1))/2],[0,scale,(H-1-scale*(t+b-1))/2]])
    return cv2.warpAffine(a,m,size,flags=cv2.INTER_CUBIC,borderValue=(238,238,238))

def track(frames,fps,size):
    k=max(1,round(fps*.48))
    history=deque(maxlen=2*k+1)
    pending=deque()
    weights=np.exp(-.5*(np.arange(-k,k+1)/(k/2))**2)
    weights/=weights.sum()
    def emit():
        boxes=np.array(history)
        center=weights@((boxes[:,:2]+boxes[:,2:])/2)
        # Enclose the actual detected page even during rapid motion.
        distance=np.maximum(center-boxes[:,:2],boxes[:,2:]-center)
        half=np.maximum(distance[k],weights@distance+np.std(distance,axis=0)*.45)
        yield fit(pending.popleft(),[*center-half,*center+half],size)
    for a in frames:
        box=page(a)
        if not history:history.extend([box]*k)
        pending.append(a)
        history.append(box)
        if len(history)==2*k+1:yield from emit()
    if not pending:raise ValueError('没有解码到画面')
    for _ in range(k):
        history.append(history[-1])
        if len(history)==2*k+1:yield from emit()

def stream(path,start,duration,box,rate,size,encoder):
    w,h,x,y=box
    cmd=['ffmpeg','-v','error','-nostdin','-ss',str(start),'-i',str(path.resolve()),'-t',str(duration),
         '-vf',f'fps={rate},format=bgr24,crop={w}:{h}:{x}:{y}','-pix_fmt','bgr24','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as src, sp.Popen(encoder,stdin=sp.PIPE) as dst:
        try:
            frames=(np.frombuffer(buf,np.uint8).reshape(h,w,3) for buf in iter(lambda:src.stdout.read(w*h*3),b''))
            for out in track(frames,float(rate),size):dst.stdin.write(out.tobytes())
            dst.stdin.close()
            if src.wait() or dst.wait():raise RuntimeError('动态裁剪编码失败')
        finally:
            src.stdout.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('video',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--viewport',help='W:H:X:Y')
    p.add_argument('--times',type=float,nargs='+')
    p.add_argument('--fixed',action='store_true')
    p.add_argument('--size',default=RULES['size'])
    a=p.parse_args()
    w,h,d,_=info(a.video)
    size=tuple(map(int,a.size.split('x')))
    if max(size)>8192 or len(size)!=2 or min(size)<320 or any(n%2 for n in size):p.error('需要偶数宽高')
    times=a.times or [d*q for q in (.012,.16,.32,.4,.55,.72,.9,.98)]
    if any(t<0 or t>=d for t in times):p.error('预览时间越界')
    samples=[None]*len(times) if manual else [screen(frame(a.video,t)) for t in times]
    box,stable=detect(samples,w,h)
    if a.viewport:box=tuple(map(int,a.viewport.split(':')))
    b,c,x,y=box
    if min(box)<0 or min(b,c)<2 or b+x>w or c+y>h or any(n%2 for n in box):p.error('无效取景框')
    mode='fixed' if a.fixed or (not stable and not a.viewport) else 'dynamic'
    a.folder.mkdir(parents=True,exist_ok=False)
    report=dict(source=identity(a.video),box=box,mode=mode,size=size,stable=stable,samples=[])
    for i,t in enumerate(times):
        if manual:
            from PIL import Image,ImageDraw,ImageOps
            from io import BytesIO
            raw=Image.open(BytesIO(sp.check_output(['ffmpeg','-v','error','-ss',str(t),
                '-i',str(a.video.resolve()),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
            rect=(x,y,x+b,y+c)
            after=raw.crop(rect)
            ImageDraw.Draw(raw).rectangle(rect,outline='lime',width=5)
            pair=Image.new('RGB',(2*size[0],size[1]))
            for j,img in enumerate((raw,after)):
                pair.paste(ImageOps.pad(img,size,color='#eeeeee'),(j*size[0],0))
            name=f'{i:02}-{t:.2f}.jpg'
            pair.save(a.folder/name,quality=95)
            report['samples'].append(dict(time=t,file=name,rect=(0,0,b,c),screen=None))
            continue
        raw=frame(a.video,t)
        roi=raw[y:y+c,x:x+b].copy()
        rect=page(roi) if mode=='dynamic' else (0,0,b,c)
        l,u,r,v=rect
        after=fit(roi,rect,size)
        cv2.rectangle(raw,(x+l,y+u),(x+r-1,y+v-1),(170,225,20),5)
        before=fit(raw,(0,0,w,h),size)
        name=f'{i:02}-{t:.2f}.jpg'
        cv2.imencode('.jpg',np.hstack([before,after]))[1].tofile(str(a.folder/name))
        report['samples'].append(dict(time=t,file=name,rect=rect,screen=samples[i]))
    (a.folder/'framing.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('独立取景编号',review(a.folder/'framing.json'))
    print(mode,box,size,'请检查左右对比图及布局变化，等待用户选择')
if __name__=='__main__':main()
