"""Small synchronous LAN adapter. No proxy, redirects, retries or arbitrary shortcuts."""
import http.client
import ipaddress
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlencode

NETWORKS = [ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
SOURCE = re.compile(r'(?:input[1-9][0-9]?|ddr[1-4]|v[1-8]|gfx[12]|bfr[1-9][0-9]?|black)$')

def xml(data):
    if b'<!' in data.upper() or b'\x00' in data:
        raise ValueError('设备返回非预期 XML')
    root = ET.fromstring(data)
    for e in root.iter():
        e.tag = e.tag.split('}')[-1].lower()
    return root

def switcher(data):
    root=xml(data)
    e=next((n for n in root.iter() if 'main_source' in n.attrib and 'preview_source' in n.attrib),None)
    if e is None:
        raise ValueError('未读到主切换行，请核对会话与软件版本')
    a,b=[e.get(k).strip().lower() for k in ('main_source','preview_source')]
    if not a or not b: raise ValueError('主切换行为空')
    bar=e.find('tbar')
    stable=bar is not None and float(bar.get('speed','nan'))==0 and float(bar.get('position','nan')) in (0,1)
    return a,b,stable

def tally(data):
    return {e.get('name').lower():[e.get(k,'').lower() in ('true','1') for k in ('on_pgm','on_prev')]
            for e in xml(data).iter('column') if e.get('name')}

class TriCaster:
    def __init__(self,host,port=80):
        ip=ipaddress.IPv4Address(host)
        if not any(ip in n for n in NETWORKS) or not 1<=port<=65535:
            raise ValueError('仅支持内网 IPv4 地址和有效端口')
        self.host,self.port=str(ip),port

    def request(self,path):
        conn=http.client.HTTPConnection(self.host,self.port,timeout=1.2)
        try:
            conn.request('GET',path,headers={'Connection':'close','Cache-Control':'no-cache'})
            res=conn.getresponse()
            if not 200<=res.status<300:raise ValueError('TC HTTP '+str(res.status)+'，请检查 LivePanel、权限和地址')
            data=res.read(2097153)
            if len(data)>2097152:raise ValueError('设备回包超限')
            return data
        finally:
            conn.close()
    def state(self):
        return switcher(self.request('/v1/dictionary?key=switcher'))
    def lights(self):
        return tally(self.request('/v1/dictionary?key=tally'))
    def write(self,action,target):
        if action=='preview' and SOURCE.fullmatch(target):
            q={'name':'main_b_row_named_input','value':target}
        elif action=='take' and not target:
            q={'name':'main_background_take'}
        else:raise ValueError('未开放此设备动作')
        self.request('/v1/shortcut?'+urlencode(q))
    def write_window(self,me,row,target):
        if not (re.fullmatch('v[1-8]',me) and row in ('a','b','c','d') and re.fullmatch('input[1-9][0-9]?|ddr[1-4]',target)):
            raise ValueError('无效 ME 信号或层')
        self.request('/v1/shortcut?'+urlencode(dict(name=me+'_'+row+'_row_named_input',value=target)))

    def rename_channel(self,target,field,value):
        if not re.fullmatch(r'input(?:[1-9]|[1-3][0-9]|4[0-4])|ddr[1-4]|v[1-8]|net[12]|gfx[12]|bfr(?:[1-9]|1[0-5])|previz',target):
            raise ValueError('未知通道')
        if field not in ('long_name','short_name') or not re.fullmatch(r'[a-zA-Z0-9一-鿿 _-]{1,32}',value):
            raise ValueError('不支持的名称字段或内容')
        self.request('/v1/shortcut?'+urlencode(dict(name=target+'_'+field,value=value)))

    def set_me_mode(self,me,mode):
        if not (re.fullmatch('v[1-8]',me) and mode in ('effect','mix')):
            raise ValueError('无效的 ME 模式')
        name=me+('_select_effect_mode' if mode=='effect' else '_select_bkgd_mode')
        self.request('/v1/shortcut?'+urlencode(dict(name=name,value='true')))
