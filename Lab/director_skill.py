"""Reusable director phrase matcher. No device I/O, network or audio capture.
Put next to 导播口令映射.csv. Pass agent.compile_plan as compiler for Lab simulation.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from time import monotonic
import copy
import csv
import json
import re
import sys
import unicodedata


def norm(text):
    # Preserve questions, signs and decimal points. Never match a substring.
    return re.sub(r'[\s。，,！!、；;:：]+', '', unicodedata.normalize('NFKC', text)).lower()


@lru_cache(maxsize=1)
def vocabulary():
    lex = {}
    with Path(__file__).with_name('导播口令映射.csv').open(encoding='utf-8-sig', newline='') as fh:
        src = csv.reader(fh)
        next(src)
        for phrase, group, op, standard, gate, args, condition in src:
            key = norm(phrase)
            if not key or key in lex:
                raise ValueError('口令重名，请消歧后重新载入')
            lex[key] = dict(group=group, op=op, standard=standard, gate=gate,
                            args=json.loads(args), condition=condition)
    return lex


def lookup(text):
    return copy.deepcopy(vocabulary().get(norm(text)))


@dataclass
class Turn:
    """One PTT turn. Serialize updates for each turn. Use the same monotonic clock."""
    turn_id: str
    scene_version: str
    revision: int = -1
    deadline: float | None = None
    closed: bool = False
    previous: str = ''
    draft: dict = field(default_factory=dict)

    def release(self, at=None):
        # Call on button UP before awaiting any pending upload or transcript.
        if self.deadline is None:
            self.deadline = (monotonic() if at is None else at) + 4.8
        return self.deadline

    def cancel(self, reason='已取消'):
        self.closed = True
        self.draft.clear()
        return dict(stage='HOLD', reason=reason)

    def update(self, turn_id, scene_version, revision, transcript, *, final=False,
               compiler=None, state=None, now=monotonic):
        if self.closed or turn_id != self.turn_id or revision <= self.revision:
            return dict(stage='IGNORE')
        if scene_version != self.scene_version:
            return self.cancel('台面版本已变')
        if self.deadline is not None and now() >= self.deadline:
            return self.cancel('判断超时')
        self.revision = revision
        entry = lookup(transcript)
        current = norm(transcript)
        self.draft = entry or {}
        stable = current == self.previous and bool(current)
        self.previous = current
        tag = dict(turn=turn_id, rev=revision, scene=scene_version)
        # A provider's sentence-final cannot authorize execution while PTT is held.
        if not final or self.deadline is None:
            return dict(**tag, stage='DRAFT', repeated=stable, candidate=entry)
        if not current or len(current)>220:
            return self.cancel('空口令或超长')
        if entry and entry['gate']=='拦截':
            return self.cancel(entry['condition'])
        if not entry and re.search(r'不|没|别|还是|等等|算了|取消|如果|他说|文稿|[?？]|或者|是吗|假如|莫切|先停', current):
            return self.cancel('否定、转述或范围不明，请核对')
        if not entry and compiler is None:
            return self.cancel('词表未命中，需要本地语法校验')
        standard = entry['standard'] if entry else transcript
        steps = []
        if compiler is not None:
            if state is None:
                return self.cancel('缺少台面快照')
            plan = compiler(standard, copy.deepcopy(state))
            if now() >= self.deadline:
                return self.cancel('校验已过期')
            if not plan['ok']:
                return self.cancel(plan['reason'])
            steps = plan['steps']
            if entry and entry['gate'] in ('仅预监','确认后挂起') and any(
                    x['op'] in ('video.take','video.mix') for x in steps):
                return self.cancel('预置或联动中不允许代切')
        self.closed = True
        return dict(**tag, stage='REVIEW' if compiler else 'LOOKUP_ONLY',
                    candidate=entry, text=standard, steps=steps)


if __name__=='__main__':
    vocabulary()
    try:
        from agent import compile_plan, new
    except ImportError:
        compile_plan = None
    samples = sys.argv[1:] or ['一号机准备', '切二机，不对，切三机', 'MASTER 降 3 dB',
        'ME2双窗，左主持人右上海记者，蓝版，等我手动切出后2秒再分别上人名条', '切二机，别切']
    for i, phrase in enumerate(samples):
        turn=Turn(str(i),'TC1.demo')
        turn.release()
        result=turn.update(str(i),'TC1.demo',1,phrase,final=True,compiler=compile_plan,
                           state=new() if compile_plan else None)
        print(json.dumps({'original':phrase,**result},ensure_ascii=False))

