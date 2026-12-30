"""Resolve spoken camera numbers from TriCaster shortcut_states, never from bus order."""
import re
import time
import threading
from Director.domain import norm,parse,sources
from Director.tricaster import xml

from channel_plan import CHANNELS
from signals import camera,index,NUM,DeviceSignals,word

def labels(data):
    values={}
    for e in xml(data).iter('shortcut_state'):
        m=re.fullmatch(r'([a-z0-9]+)_(long_name|short_name|name)',e.get('name','').lower())
        if m and m[1] in CHANNELS:
            values.setdefault(m[1],{})[m[2]]=e.get('value','').strip()
    if not values:raise ValueError('未读取到 TC2 通道名称')
    return values

class Names:
    def __init__(self):
        self.io=threading.Lock()
        self.last=(None,{},0,'等待同步')
    def sync(self,dev):
        with self.io:
            try:
                raw=dev.request('/v1/dictionary?key=shortcut_states')
                table=labels(raw)
                details={e.get('name'):e.get('value','')[:80] for e in xml(raw).iter('shortcut_state')
                              if re.fullmatch(r'v[1-8]_(?:[abcd]_row_named_input|toggle_mix_effect_mode|set_mix_effect_bin_index)|(?:dsk|gfx|buffer|ddr)\d+_(?:long_name|short_name|name|row_named_input|selected_item|playing|on_air)',e.get('name',''))}
                self.last=(dev,table,time.monotonic(),'',details)
                return table
            except Exception as e:
                self.last=(dev,{},0,'名称未同步 · '+str(e)[:80])
                return {}
    def snapshot(self,dev):
        record=self.last
        owner,table,stamp,err=record[:4]
        if owner is not dev or dev is None:return {},{},'等待同步'
        if err:return {},{},err
        if time.monotonic()-stamp>8:return {},{},'名称已过期'
        return table,record[4],''
    def view(self,dev):
        table,_,err=self.snapshot(dev)
        return index(table),err

names=Names()

FILL=r'(?:麻烦你|麻烦|请帮我|请|帮我|帮忙|给我|直接|马上|立刻|现在就|现在|赶紧|快|先)+'
NEG=r'吗|呢|没有|是不是|如何|怎么|如果|假如|他说|试试|测试|别|不要|不许|等下|等一下|算了|还是|切了吗|[?？]'

def resolve(text,table,pvw,program=None):
    s=word(text).rstrip('.')
    s=re.sub(r'^(?:呃|嗯|啊|额|唉|那个|这个|就是)+','',s)
    s=re.sub(r'(?:谢谢|辛苦了|一下吧?|1下|一下|吧|啊|哦|哈|啦|了)+$','',s)
    if s in ('切预监','预监切出去','切出预监','硬切当前预监','take','切出当前预监','把预监切出去','把预监切到主输出','把预监放到主输出','把预监切上主输出','把预监推出去','走预监'):
        return ('take',pvw),''
    if re.search(NEG,s):raise ValueError('疑问、条件或否定未消歧，保持现状')
    s=re.sub('^'+FILL, '', s)
    signal=lambda label:DeviceSignals(table,sources,program).resolve(re.sub(r'^(?:把|将)','',label))
    def done(action,label,k):
        if k.startswith('v'):shown='ME'+k[1:]
        elif camera(label):shown='CAM'+camera(label)
        elif k.startswith('input'):shown='输入'+k[5:]
        else:shown=label
        return (action,k),shown
    # 宾语在前的口语句式：把 X 切出去 / X 切到主输出 / 把 X 放到预监
    m=re.fullmatch(r'(?:把|将)?(.+?)(?:切出去?|切到主输出|切到pgm|切进主输出|切上主输出|上主输出|切到主画面|切到主输出上)',s)
    if m:
        k=signal(m[1]); return done('take',m[1],k)
    m=re.fullmatch(r'(?:把|将)?(.+?)(?:放|送|丢|弄|推|切)(?:到|进|入)?(?:预监|pvw)',s)
    if m:
        k=signal(m[1]); return done('preview',m[1],k)
    m=re.fullmatch(r'(?:把|将)?(.+?)(?:放|送|丢|弄|推)(?:到|进|入)?(?:主输出|pgm)',s)
    if m:
        k=signal(m[1]); return done('take',m[1],k)
    m=re.fullmatch(r'(?:'+FILL[:-1]+r')?(?:(准备|预备|预切|预监给|预监|硬切|切到|切回|切|回|上pvw|送)(.+?)|(.+?)(准备|预备|放预监|上预监|送预监|上pvw|送pvw|预备|单人备一下|备一下|备着))',s)
    if not m:
        # 裸目标词（如“北京嘉宾”）：默认预监，不切出
        try:
            k=signal(s); return done('preview',s,k)
        except ValueError:
            raise ValueError('未匹配支持的完整口令，没有执行。可用信号卡预监后再切。') from None
    label=m[2] or m[3]
    act='take' if m[1] in ('硬切','切到','切回','切','回') else 'preview'
    try:k=signal(label)
    except ValueError as e:raise ValueError(str(e)) from None
    return done(act,label,k)
