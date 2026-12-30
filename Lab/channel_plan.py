"""Program-scoped labels and explicit TC2 channel-name transactions."""
import json,re,secrets,time,unicodedata
from signals import word,camera,safe_label

CHANNELS={f'{prefix}{i}':label+str(i) for prefix,label,n in [
    ('input','输入',44),('ddr','播放器',4),('v','ME',8),('gfx','GFX',2),
    ('bfr','Buffer',15),('net','NET',2)] for i in range(1,n+1)}
CHANNELS['previz']='预演'
FIELDS={'长名':'long_name','短名':'short_name'}
TARGETS={word(v):k for k,v in CHANNELS.items()}|{k:k for k in CHANNELS}

def channel_id(x):
    x=word(x)
    x=re.sub(r'^(?:通道|输入通道)(\d+)$',r'input\1',x)
    x=re.sub(r'^(\d+)号(?:输入|通道)$',r'input\1',x)
    x=re.sub(r'^(\d+)号播放器$',r'ddr\1',x)
    return TARGETS.get(x)

def validate_label(value,k):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9一-鿿 _-]{1,32}',value) or not safe_label(word(value)):
        raise ValueError('名称请使用 1–32 个汉字、字母、数字、空格、横线或下划线，不能包含动作')
    if re.search('然后|同时|接着|再把|改名|命名|改成|改为|改叫|改名字|先别|不要|如果|假如|或者|再上|再改|再切|再换|还是|算了|取消|说错|不对|吗|呢|的话|并且|以及|别改|延迟',value):
        raise ValueError('一次只改一个名称')
    if channel_id(value) and channel_id(value)!=k:raise ValueError('名称与物理通道编号冲突')
    return value

def assignments(raw):
    if not isinstance(raw,dict) or len(raw)>len(CHANNELS):raise ValueError('信号表格式无效')
    out={};seen={}
    for k,row in raw.items():
        if k not in CHANNELS or not isinstance(row,dict):raise ValueError('未知通道')
        entry={}
        for field,limit in [('name',32),('aliases',100),('note',100)]:
            v=row.get(field,'')
            if not isinstance(v,str) or len(v)>limit:raise ValueError(CHANNELS[k]+' 内容过长')
            entry[field]=v.strip()
        for label in labels_for(entry):
            x=word(validate_label(label,k))
            if seen.setdefault(x,k)!=k:raise ValueError(label+' 分配给了多个通道')
        if any(entry.values()):out[k]=entry
    return out

def labels_for(row):
    return [v.strip() for v in [row.get('name',''),*re.split('[，,、]',row.get('aliases',''))] if v.strip()]

def parse_rename(text,table=None):
    s=unicodedata.normalize('NFKC',text).strip().rstrip('。.')
    if not re.search('改名|命名|改叫|名字|长名|短名|改称|改为|改成|设为|名称',s):return None
    m=re.fullmatch(r'(?:请|帮我|请帮我)?(?:把|将)?\s*(.+?)(?:的)?(长名|短名|名字|名称)?\s*[,、]?\s*(?:改名(?:为|叫|成)?|命名(?:为|成)?|改叫|改称|改成|改为|设为)\s*[,、]?\s*(.+)',s)
    k=channel_id(m[1]) if m else None
    if m and not k and camera(m[1]) and table is not None:
        from signals import index
        ids=index(table).get(camera(m[1]),[])
        if len(ids)!=1:raise ValueError('机位未同步或重名，请用物理编号')
        k=ids[0]
    if not k:raise ValueError('请说物理编号，例如“把输入一长名改为上海记者”或“DDR1短名改为主片”')
    return k,FIELDS.get(m[2],'long_name'),validate_label(m[3].strip(),k)

def load_profiles(path,validate):
    obj=json.loads(path.read_text('utf8'))
    if 'profiles' not in obj:return {obj['title']:validate(obj)},obj['title']
    return {k:validate(v) for k,v in obj['profiles'].items()},obj['active']

def store(path,profiles,active):
    tmp=path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(dict(active=active,profiles=profiles),ensure_ascii=False,indent=2)+'\n','utf8')
    tmp.replace(path)

class Rename:
    pending=None
    def plan(self,tc,names,r,parsed):
        self.pending=None
        k,field,value=parsed
        with tc.guard:
            d=tc.dev
            if not d or not tc.ready() or (tc.epoch,tc.rev)!=(r['epoch'],r['rev']):raise ValueError('台面变化，请重新发令')
            tc.pending=None
        table=names.sync(d)
        if field not in table.get(k,{}):raise ValueError('未读到 '+k+' 对应名称字段，不写入')
        if parse_rename(r['text'],table)!=parsed:raise ValueError('通道已变化，请重新发令')
        self.check(table,k,value)
        old=table[k][field]
        if old==value:raise ValueError('设备已是目标名称')
        ticket=dict(id=secrets.token_hex(16),channel=k,field=field,old=old,value=value)
        self.pending=(ticket,d,r['epoch'],r['rev'],time.monotonic()+30,r['text'])
        return ticket

    def check(self,table,k,value):
        for other,row in table.items():
            if other!=k and any(word(x)==word(value) or (camera(value) and camera(value)==camera(x)) for x in row.values()):
                raise ValueError('名称已由 '+other.upper()+' 使用，请先解除重名')

    def apply(self,tc,names,r):
        item=self.pending
        self.pending=None
        if not item or item[0]['id']!=r.get('id'):raise ValueError('改名候选已失效')
        t,d,epoch,rev,expires,original=item
        k,f,new=t['channel'],t['field'],t['value']
        with tc.io:
            table=names.sync(d)
            if table.get(k,{}).get(f)!=t['old']:raise ValueError('名称已变更或无法回读，未写入')
            if parse_rename(original,table)!=(k,f,new):raise ValueError('机位映射已变化，未写入')
            self.check(table,k,new)
            with tc.guard:
                tc.tick()
                if tc.dev!=d or not tc.ready() or tc.busy or not (tc.arm or tc.quick) or (tc.epoch,tc.rev)!=(epoch,rev) or time.monotonic()>expires:
                    raise ValueError('需开启预监权限且台面稳定，请重新发令')
                tc.invalidate()
            try:
                d.rename_channel(k,f,new)
                for delay in (.06,.12,.24,.24,.24,.24,.24,.24,.24):
                    time.sleep(delay)
                    got=names.sync(d).get(k,{}).get(f)
                    if got==new:
                        with tc.guard:tc.log(k.upper()+' 已改名并回读 '+new)
                        return t
                raise ValueError('设备回读不一致')
            except Exception as exc:
                with tc.guard:tc.fault('改名未核实，已锁定，请同步名称')
                raise ValueError('已尝试写入，结果不确定，请核对真机，勿重复发送') from exc
