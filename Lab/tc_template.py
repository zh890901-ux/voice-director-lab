"""Build the three multi-window ME templates from rehearsal/registry.json.

The PNG layout boxes are given in 1920x1080 pixels.  TriCaster's Effect-mode
positioner uses scale 100 = full frame and position 0 = centre, with a range of
+-20 for position (one full frame dimension = 20).  All numbers are written as
single shortcuts; the TC then re-reads mode/rows, and the caller can grab a
frame over the LivePanel video websocket to confirm.
"""
import argparse,json,os,time
from pathlib import Path
from urllib.parse import urlencode

BASE=Path(__file__).resolve().parent
ROWS='abcd'

def registry():
    return json.loads((BASE/'rehearsal'/'registry.json').read_text('utf8'))

def box_to_tc(box):
    # 固件实测：scale 是倍数(1.0=100%)；position 单位=半帧高(540px)，即 x/y 都是 px/540
    x,y,w,h=box
    return dict(
        scale_x=round(w/1920,4),
        scale_y=round(h/1080,4),
        position_x=round((x+w/2-960)/540,3),
        position_y=round((y+h/2-540)/540,3))

def plan(key,cfg=None):
    cfg=cfg or registry()
    tpl=cfg['templates'][key]
    k='v'+key[2:]
    steps=[(k+'_select_effect_mode','true')]
    for i,(row,src) in enumerate(zip(ROWS,tpl['inputs'])):
        s=box_to_tc(tpl['boxes'][i])
        base=k+'_'+row
        steps += [
            (base+'_row_named_input','input'+str(src)),
            (base+'_positioning_and_crop_reset',None),
            (base+'_positioning_and_crop_enable','true'),
            (base+'_keep_aspectratio','false'),
            (base+'_apply_to_comp','true'),
            (base+'_scale_x',str(s['scale_x'])),
            (base+'_scale_y',str(s['scale_y'])),
            (base+'_position_x',str(s['position_x'])),
            (base+'_position_y',str(s['position_y'])),
        ]
    return steps

def apply_me(dev,key,cfg=None,dry=False):
    steps=plan(key,cfg)
    if not dry:
        for name,value in steps:
            q=dict(name=name)
            if value is not None:q['value']=value
            dev.request('/v1/shortcut?'+urlencode(q))
            time.sleep(.04)
    return dict(me=key,steps=len(steps),geometry=[box_to_tc(b) for b in (cfg or registry())['templates'][key]['boxes']])

def verify(dev,keys=('ME1','ME2','ME3'),retries=4):
    from Director.tricaster import xml
    for attempt in range(retries):
        root=xml(dev.request('/v1/dictionary?key=shortcut_states'))
        states=list(root.iter('shortcut_state'))
        if states:break
        time.sleep(.4)
    vals={e.get('name'):(e.get('value') or '').lower() for e in root.iter('shortcut_state')}
    out={}
    for key in keys:
        k='v'+key[2:]
        out[key]=dict(
            effect=vals.get(k+'_toggle_mix_effect_mode'),
            rows={r:vals.get(k+'_'+r+'_row_named_input') for r in ROWS if k+'_'+r+'_row_named_input' in vals},
            position_x=vals.get(k+'_a_position_x'),scale_x=vals.get(k+'_a_scale_x'))
    return out

def apply_all(dev,keys=('ME1','ME2','ME3'),dry=False):
    cfg=registry()
    reports=[apply_me(dev,key,cfg,dry) for key in keys]
    return dict(reports=reports,readback=verify(dev,keys) if not dry else {})

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--apply',action='store_true')
    ap.add_argument('--host',default=os.getenv('LAB_TC2','192.168.100.2'))
    ap.add_argument('--port',type=int,default=int(os.getenv('LAB_TC2_PORT','5952')))
    ap.add_argument('--me',nargs='*',default=['ME1','ME2','ME3'])
    ap.add_argument('--dry',action='store_true')
    a=ap.parse_args()
    cfg=registry()
    if not a.apply:
        for key in a.me:
            tpl=cfg['templates'][key]
            print('\n'+key,tpl['layers'],tpl['inputs'])
            for i,(row,src) in enumerate(zip(ROWS,tpl['inputs'])):
                print(' ',row,'INPUT'+str(src),box_to_tc(tpl['boxes'][i]))
        raise SystemExit
    import sys
    sys.path.insert(0,str(BASE.parent))
    from Director.tricaster import TriCaster
    dev=TriCaster(a.host,a.port)
    res=apply_all(dev,a.me,dry=a.dry)
    print(json.dumps(res,ensure_ascii=False,indent=2))
