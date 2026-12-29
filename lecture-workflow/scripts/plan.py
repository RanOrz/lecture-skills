"""Validate a chapter map and print edit ranges. Never renders media."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('plan')
import argparse
import math
import json
import subprocess
from pathlib import Path

def load(path):
    data=json.loads(path.read_text(encoding='utf8'))
    src=Path(data['source'])
    info=src.stat()
    if [info.st_size,info.st_mtime_ns]!=data['identity']:
        raise ValueError('源文件已变更，请重新确认分段')
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(src)]))
    # Different ffprobe builds account for AAC padding differently.
    if not math.isfinite(data['duration']) or abs(data['duration']-duration)>.12:
        raise ValueError('片长与分段表不一致')
    duration=data['duration']
    groups={}
    leaves=[]
    numbers=set()
    for group in data['groups']:
        key=group['id']
        if key in groups or not key.isdigit() or not group['parts']:
            raise ValueError('章节编号重复、无效或缺少小节')
        if int(key) in numbers or not group['title'].strip():
            raise ValueError('章节编号冲突或缺少标题')
        numbers.add(int(key))
        group['start']=group['parts'][0]['start']
        groups[key]=group
        for n,part in enumerate(group['parts'],1):
            if not part['title'].strip():
                raise ValueError('小节标题为空')
            part['id']=key+'.'+str(n)
            if not 0<=part['start']<duration or (leaves and leaves[-1]['start']>=part['start']):
                raise ValueError('分段起点须递增且在视频内')
            leaves.append(part)
    if not leaves or leaves[0]['start']!=0:
        raise ValueError('必须覆盖开头')
    for i,item in enumerate(leaves):
        item['end']=leaves[i+1]['start'] if i+1<len(leaves) else duration
    for g in groups.values():
        g['end']=g['parts'][-1]['end']
    return data,groups,leaves

def choose(data,groups,leaves,ids):
    if ids==['全部']:
        ids=list(groups)
    elif ids==['合并整片']:
        return [dict(id='全部',title='完整课程',start=0,end=data['duration'])]
    index={**groups,**{x['id']:x for x in leaves}}
    if not ids or set(ids)-index.keys():
        raise ValueError('请选择有效编号，或单独选择全部、合并整片')
    result=[]
    for k in sorted(set(ids),key=lambda k:(index[k]['start'],-index[k]['end'])):
        item=index[k]
        if not result or item['start']>=result[-1]['end']:
            result.append({key:item[key] for key in ['id','title','start','end']})
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path)
    p.add_argument('ids',nargs='*')
    p.add_argument('--framing',type=Path)
    args=p.parse_args()
    data,groups,leaves=load(args.map)
    if args.framing:
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'lecture-cut/scripts'))
        from quality import review
        from render import framing_config
        print(framing_config(Path(data['source']),args.framing,None))
        print('联合确认编号',review(args.framing,args.map))
    if args.ids:
        print(json.dumps(choose(data,groups,leaves,args.ids),ensure_ascii=False,indent=2))
    else:
        print(len(groups),'章',len(leaves),'段',data['duration'],'秒')
