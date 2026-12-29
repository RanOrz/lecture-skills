"""Durable job metadata and validated per-chapter cache."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile


def key(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def save(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w', encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


@contextmanager
def lock(path):
    with path.open('a+b') as f:
        if os.name=='nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def restore(cache, video, sub, digest):
    try:
        record=json.loads(cache.with_suffix('.json').read_text(encoding='utf8'))
        if (record['file'] != video.name or record['srt_sha256'] != digest(sub)
                or record['video_sha256'] != digest(cache)):
            return None
        shutil.copyfile(cache,video)
        return record
    except (FileNotFoundError,ValueError,KeyError,TypeError):
        return None


def store(cache, video, record):
    tmp=cache.with_suffix('.partial')
    shutil.copyfile(video,tmp)
    tmp.replace(cache)
    save(cache.with_suffix('.json'),record)
