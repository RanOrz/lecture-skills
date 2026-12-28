"""Produce a selection sheet with a source-timed transcript appendix."""
if __name__ == '__main__':
    import sys
    if not set(sys.argv[1:]).intersection({'-h','--help'}):
        from runtime import ready
        ready('report')
import argparse,json
from pathlib import Path
from plan import load

def clock(t):
    seconds=round(t)
    return f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}'

def span(item):
    return clock(item['start'])+'–'+clock(item['end'])

def main():
    p=argparse.ArgumentParser()
    for key in ['map','asr','out']:
        p.add_argument(key,type=Path)
    a=p.parse_args()
    data,groups,parts=load(a.map)
    raw=a.asr.read_text(encoding='utf8')
    blocks=json.loads(raw)['segments'] if a.asr.suffix=='.json' else [json.loads(line) for line in raw.splitlines() if line.strip()]
    if not blocks or not any(b['text'].strip() for b in blocks):
        raise ValueError('缺少识别结果')
    if a.asr.suffix=='.jsonl':
        position=0
        for b in blocks:
            if abs(b['start']-position)>.05 or b['end']<=b['start']:
                raise ValueError('音频识别缺段或时间顺序异常')
            position=b['end']
        if abs(position-data['duration'])>.5:
            raise ValueError('请核查音轨与片尾是否一致')
    lines=['# '+data.get('title',Path(data['source']).stem),'',data.get('overview',''),'',
           '请结合取景对比图确认。回复编号默认接受所展示的取景，也可提出调整。可回复章号、小节号、多个编号或“全部”。选“全部”会按章分别保存到桌面，如需一个视频请选“合并整片”。时间显示到秒，实际选段使用分段表中的精确时间。','',
           '| 编号 | 章节 | 原片时间 | 内容 |','|---|---|---|---|']
    for g in groups.values():
        lines.append(f"| {g['id']} | {g['title']} | {span(g)} | {'、'.join(x['title'] for x in g['parts'])} |")
    for g in groups.values():
        lines+=['',f"## {g['id']} {g['title']}",'',f"**时间** {span(g)}",'','**总结** '+g.get('summary',''),'']
        for x in g['parts']:
            lines += [f"### {x['id']} {x['title']}","",span(x),'',x.get('summary',''),'']
    lines+=['## 原文 · 音频识别稿','','以下为本次音轨的自动转写，按源时间分块，跨章处保留上下文。中英文术语、数字和同音词可能有误，剪辑前需校对。','']
    for b in blocks:
        labels='、'.join(g['id'] for g in groups.values() if g['start']<b['end'] and g['end']>b['start'])
        lines+=[f"**[{span(b)}]**　章节 {labels}",'',b['text'].strip() or '（未识别到语音）','']
    with a.out.open('x',encoding='utf8') as f:
        f.write('\n'.join(lines))
if __name__=='__main__':
    main()
