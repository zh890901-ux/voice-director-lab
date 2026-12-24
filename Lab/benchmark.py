"""Fixed set of 1000 distinct Mandarin director utterances and expected fields."""
import json,csv,random,itertools,time,statistics
from pathlib import Path
from agent import compile_plan,new,Agent
root=Path(__file__).resolve().parent
def cases():
    rng=random.Random(563)
    people=[('主持人','H'),('上海记者','S'),('香港记者','K'),('交易员','T'),('专家','E'),('企业嘉宾','G')]
    def picks(*lists):return rng.sample(list(itertools.product(*lists)),50)
    for u,v in rng.sample(list(itertools.permutations(people,2)),25):
        for me,b in [(1,'金融街'),(3,'蓝版')]:
            yield '双窗绑条',f'ME{me}准备双视窗，左边{u[0]}右边{v[0]}，背景用{b}，分别配人名条',{'me.assign':[u[1],v[1]],'gfx.bind':True,'me.background':b,'video.preview':'M'+str(me)}
    for u,v,w in rng.sample(list(itertools.permutations(people,3)),50):
        yield '三窗讨论',f'麻烦给我在ME2做个三窗，左边{u[0]}，中间{v[0]}，右边{w[0]}，先别切',{'me.assign':[u[1],v[1],w[1]],'video.preview':'M2'}
    for u,v,w,z in rng.sample(list(itertools.permutations(people,4)),50):
        yield '四窗对谈',f'预监四窗，左上{u[0]}右上{v[0]}，左下{w[0]}，右下{z[0]}，背景用夜景',{'me.assign':[x[1] for x in (u,v,w,z)],'me.background':'夜景'}
    for (x,k),b,n in picks(people,['金融街','虚拟演播室','夜景','交易大厅','数据大屏'],[1,2,3,4]):
        yield '色键合成',f'在ME{n}把{x}绿幕抠像，背景换成{b}，送预监',{'key.preset':k,'me.background':b,'video.preview':'M'+str(n)}
    for (u,k),b,(v,y) in picks(people[:3],['蓝版','金融街','财经演播室','城市夜景'],people[3:]+[('发布厅','F'),('行情','D')]):
        yield '嵌套合成',f'ME1用{u}绿幕抠像，背景用{b}，然后ME2做双窗左ME1右{v}',{'me.reserve':['M1','M2'],'key.preset':k,'me.assign':[k,'M1',y],'video.preview':['M1','M2']}
    for u,v,w in rng.sample(list(itertools.permutations(people,3)),50):
        yield '临时换窗',f'准备双窗左{u[0]}右{v[0]}，然后预监右窗换成{w[0]}，先别切',{'me.assign':[u[1],v[1],u[1],w[1]]}
    for (u,k),(v,z),pos in picks([('行情','D'),('发布厅','F'),('小片一','V1')],people,['右下','左下','右上','左上']):
        yield '画中画',f'备个画中画，大图{u}，{pos}小窗{v}，送预监',{'me.assign':[k,z],'slot':pos}
    for (u,k),d,h in picks(people[1:],range(1,6),[4,5,6,8,9]):
        yield '延时人名',f'{u}单人切稳{d}秒以后再上他的姓名条，挂{h}秒收掉',{'event.wait':k,'timer.delay':d,'gfx.off':h}
    for (u,k),d,t in picks(people[1:],range(1,6),[1,2,3,4]):
        yield '延时标题',f'准备{u}，然后{u}切出后过{d}秒再上标题{t}，显示八秒',{'video.preview':k,'event.wait':k,'timer.delay':d,'gfx.off':8,'gfx.on':['消费新变化','消费观察','快讯','市场追踪'][t-1]}
    for n,v,w in picks(range(1,9),['自动推声','跟声','帮我给声'],['上对应标题','挂配套片条','再上对应的标题']):
        yield '手切联动',f'等我手切小片{n}，{v}{w}，片尾我回',{'event.wait':'V'+str(n),'audio.follow':'V'+str(n),'clip.exit':'V'+str(n)}
    for n,d in picks(range(1,9),range(1,10)):
        yield '余时提醒',f'提前准备小片{n}，然后小片{n}还剩{d}秒提醒我',{'clip.cue':'V'+str(n),'clip.remaining':d}
    for (u,k),v,x in picks(people,['降','加','降低','推高'],['一','二','三','半个','2.5']):
        yield '增益调整',f'帮我把{u}声音{v}{x}分贝，然后查{u}声音状态',{'audio.delta':(k,{'一':1,'二':2,'三':3,'半个':.5,'2.5':2.5}[x]*(1 if v in ('加','推高') else -1)),'audio.status':k}
    for (u,k),v in picks(people,range(1,16)):
        yield '绝对推子',f'请把{u}推子给到负{v}分贝，然后准备二机',{'audio.set':(k,-v),'video.preview':'B'}
    for (u,k),b,d in picks(people[:1]+people[3:4]+people[5:],[1,2,3],range(1,7)):
        yield '独立发送',f'{u}往辅助{b}加{d}分贝，然后查辅助{b}开着吗',{'send.delta':(k,d),'bus':'AUX'+str(b),'audio.status':'AUX'+str(b)}
    for (u,k),t in picks([('主输出','MASTER'),('辅助一','AUX1'),('辅助二','AUX2'),('辅助三','AUX3')],range(1,17)):
        yield '母线与监测',f'{u}推子调到负{t}分贝，然后查主输出响度',{'bus.set':(k,-t),'loud.read':True}
    for (u,k),n in picks(people,range(1,16)):
        yield '插播返回',f'流程跳到第{n}条，然后插入快讯保留返回点，然后恢复原流程，然后准备{u}',{'cue.move':n,'cue.insert':True,'cue.resume':True,'video.preview':k}
    for (u,k),v,w in picks(people[1:],['准备','预监给','预切'],['切预监','切出预监','硬切预监','预监切出去']):
        yield '切换与包装',f'{v}{u}，然后{w}，然后上{u}人名条',{'video.take':k,'gfx.name':k}
    for u,v in picks([x[0] for x in people]+['行情','小片一','片头','发布厅'],['是不是要切','假如我说切','主持人刚才说切','文稿里写着切','能不能马上切','他说先准备']):
        yield '转述拦截',f'{v}{u}，然后切预监',{}
    for (u,k),v in picks(people,['然后降负三分贝','然后把它开起来','然后撤所有包装','然后停推流','然后切黑场','然后停录','然后上那个标题','然后推一点','然后开麦还是关麦','然后切到不存在的机位']):
        yield '整句拦截','准备'+u+'，'+v,{}
    for i in range(50):
        if i<20:
            u=['上海记者','香港记者','专家'][i%3];s=f'{u}送辅助{i%3+1}，然后流程跳到第{i+1}条'
        elif i<35:s=f'流程跳到第{i}条，然后ME2双窗左ME2右主持人'
        else:s=f'流程跳到第{i}条，然后上海声音加三分贝，然后上海声音降两分贝'
        yield '回授与冲突',s,{}
def check(r,y):
    if not y:return not r['ok'] and not r['steps']
    if not r['ok']:return False
    for name,value in y.items():
        if name=='slot':
            if [z['slot'] for z in r['steps'] if z['op']=='me.assign'][-1]!=value:return False
            continue
        if name=='bus':
            if not any(z.get('bus')==value for z in r['steps']):return False
            continue
        rows=[z for z in r['steps'] if z['op']==name]
        if not rows:return False
        if value is True:continue
        def extract(z):
            if isinstance(value,tuple):return (z['target'],z['db'])
            return next((z[k] for k in ('source','seconds','title','bg','cue','target') if k in z),None)
        if list(map(extract,rows))!=(value if isinstance(value,list) else [value]):return False
    return True
def run():
    data=list(cases());assert len(data)==len(set(x[1] for x in data))==1000
    results=[];groups={};times=[]
    for i,(group,text,expected) in enumerate(data):
        t=time.perf_counter_ns();s=new();r=compile_plan(text,s);times.append((time.perf_counter_ns()-t)/1000000)
        ok=check(r,expected)
        if not ok and group not in groups:print(group,text,r['reason'] or r['steps'])
        if not ok:groups[group]=True
        results.append([i+1,group,text,json.dumps(expected,ensure_ascii=False),r['reason'] or json.dumps(r['steps'],ensure_ascii=False),'通过' if ok else '未通过'])
    with (root/'results.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['编号','场景','原话','期望断言','结果','检查']);w.writerows(results)
    print('通过',sum(z[-1]=='通过' for z in results),'误放',sum(z[-1]!='通过' and z[3]=='{}' for z in results),'P95 ms',round(sorted(times)[949],3))
if __name__=='__main__':run()
