"""Cache JSON-safe inference results by audio samples, engine and request."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def hash_json(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def cached(folder,script,audio,params,compute):
    if folder is None:
        return compute()
    folder.mkdir(parents=True,exist_ok=True)
    signature=hash_json([hashlib.sha256(Path(script).read_bytes()).hexdigest(),
                         os.getenv('LECTURE_ENGINE'),os.getenv('LECTURE_WHISPER','medium'),os.getenv('LECTURE_MODEL_DIR'),
                         hashlib.sha256(audio).hexdigest(),params])
    path=folder/(signature+'.json')
    try:
        result=json.loads(path.read_text(encoding='utf8'))
        value=result['data']
        if result['checksum']==hash_json([signature,value]):
            print('复用语音分块',signature[:10],flush=True)
            return value
    except (FileNotFoundError,ValueError,KeyError,TypeError):
        pass
    value=compute()
    with tempfile.NamedTemporaryFile('w',dir=folder,delete=False,encoding='utf8') as f:
        json.dump(dict(data=value,checksum=hash_json([signature,value])),f,ensure_ascii=False)
    os.replace(f.name,path)
    return value
