"""CPU speech fallback using Whisper for recognition and alignment."""
import os
from types import SimpleNamespace


def load_whisper():
    import whisper,torch
    torch.set_num_threads(min(6,os.cpu_count() or 1))
    size=os.environ.get('LECTURE_WHISPER','medium')
    if size not in ('tiny','base','small','medium'):
        raise ValueError('LECTURE_WHISPER must be tiny, base, small or medium')
    return whisper.load_model(size,device='cpu')


class PortableAligner:
    def __init__(self):
        self.model=load_whisper()
        self.aligner_processor=self

    def encode_timestamp(self,speech,language):
        if not hasattr(self,'tokenizer'):
            from whisper.tokenizer import get_tokenizer
            self.tokenizer=get_tokenizer(True,num_languages=self.model.num_languages,
                                        language=language.lower(),task='transcribe')
        return self.tokenizer.encode(' '+speech),None

    def align_parts(self,samples,parts,language):
        import whisper
        from whisper.timing import find_alignment
        from whisper.tokenizer import get_tokenizer
        self.tokenizer=get_tokenizer(True,num_languages=self.model.num_languages,
                                    language=language.lower(),task='transcribe')
        tokens=[t for s in parts for t in self.encode_timestamp(s,language)[0]]
        if len(samples)>30*16000 or len(tokens)>440:
            raise ValueError('请在停顿处把过长的识别块分为不超过 26 秒的短块后重试')
        mel=whisper.log_mel_spectrogram(whisper.pad_or_trim(samples),n_mels=self.model.dims.n_mels)
        aligned=find_alignment(self.model,self.tokenizer,tokens,mel,len(samples)//160)
        self.last=[]
        for w in aligned:
            for token in w.tokens:
                self.last.append(SimpleNamespace(text=token,start_time=float(w.start),
                    end_time=float(w.end),word=w.word))
        return self.last
