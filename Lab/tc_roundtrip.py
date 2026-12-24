"""Single, supervised rehearsal on verified source types. Never retry a write."""
import logging
import time
import re

def rehearse(c,request):
    with c.guard:
        c.tick()
        if not c.dev or c.busy or c.pending or not c.ready() or c.arm or request.get('epoch')!=c.epoch or request.get('rev')!=c.rev:
            raise ValueError('先锁定并等待两次稳定回读，再开始彩排')
        a,b,_=c.rows
        if (a,b)==('v1','ddr1'):
            alt='v2'
        elif all(re.fullmatch('input[1-6]',k) for k in (a,b)):
            alt=next(x for x in ('input2','input1','input3') if x not in (a,b))
        else:
            raise ValueError('彩排需 V1 / DDR1 或两行均为 INPUT1 至 INPUT6')
        c.action(dict(op='arm',host=c.dev.host,scope='both',rev=c.rev))
        epoch=c.epoch
    steps=[]
    def record(note):
        status=c.view()
        line=f"{note} · PGM {status['pgm']} / PVW {status['pvw']}"
        steps.append(line)
        logging.info('TC2 %s',line)
    def check(pair):
        with c.guard:
            c.tick()
            if c.epoch!=epoch or not c.arm or not c.ready() or c.rows!=(*pair,True):
                raise ValueError('台面已变化或接管，停止后续动作，请现场核对')
    def move(text,before,after):
        with c.guard:
            check(before)
            c.action(dict(op='plan',text=text,rev=c.rev))
            ticket=c.pending[0]
        c.confirm(ticket)
        time.sleep(.18)
        c.poll()
        check(after)
        record(text)
    try:
        record('原始台面')
        move(alt+'准备',(a,b),(a,alt))
        move('切预监',(a,alt),(alt,a))
        time.sleep(.75)
        move('切预监',(alt,a),(a,alt))
        move(b+'准备',(a,alt),(a,b))
        record('已恢复两行')
        return steps
    finally:
        with c.guard:
            if c.epoch==epoch:c.stop()
