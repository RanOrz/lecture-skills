"""Break Whisper words at pauses and punctuation before falling back to length."""
import unicodedata

def stamp(t):
    h,rest = divmod(round(t*1000),3600000)
    m,rest = divmod(rest,60000)
    s,ms = divmod(rest,1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'

def make_srt(data):
    cues = []
    for segment in data['segments']:
        words = segment.get('words') or [dict(word=segment['text'],start=segment['start'],end=segment['end'])]
        while words:
            width = cut = soft = 0
            for i,w in enumerate(words):
                value = w['word']
                width += sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in value)
                if i and (width>46 or w['end']-words[0]['start']>6):
                    cut = soft or i
                    break
                cut = i+1
                if width>=12 and value.endswith(('，',',','、','：',':')):
                    soft = cut
                if value.endswith(('。','？','！','?','!','.','；')) or (cut<len(words) and words[cut]['start']-w['end']>=0.5):
                    break
            part,words = words[:cut],words[cut:]
            start,end = part[0]['start'],part[-1]['end']
            text = ''.join(w['word'] for w in part).strip()
            if not text:
                continue
            if cues:
                start = max(start,cues[-1][1])
                if end<=start:
                    cues[-1][2]+=text
                    continue
            cues.append([start,max(start+0.04,end),text])
    return ''.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{s}\n\n' for i,(a,b,s) in enumerate(cues,1))
