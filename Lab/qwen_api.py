"""Minimal DashScope compatible chat completions client."""
import json,ssl,urllib.request,urllib.error,urllib.parse

import os
from pathlib import Path

def tls_context():
    ctx = ssl.create_default_context()
    if not os.environ.get("SSL_CERT_FILE") and not os.environ.get("SSL_CERT_DIR"):
        if Path("/etc/ssl/cert.pem").is_file():
            ctx.load_verify_locations(cafile="/etc/ssl/cert.pem")
        else:
            try:
                import certifi
            except ImportError:
                pass
            else:
                ctx.load_verify_locations(cafile=certifi.where())
    return ctx

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def completion(data,key,region,timeout):
    host='dashscope-intl.aliyuncs.com' if region=='intl' else 'dashscope.aliyuncs.com'
    req=urllib.request.Request('https://'+host+'/compatible-mode/v1/chat/completions',json.dumps(data).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=tls_context())).open(req,timeout=timeout) as response:
            try: payload=json.load(response)
            except (ValueError,UnicodeDecodeError):raise ValueError('千问返回内容不是有效 JSON') from None
            try: text=payload['choices'][0]['message']['content']
            except (KeyError,IndexError,TypeError):raise ValueError('千问响应缺少识别结果') from None
            if not isinstance(text,str) or not text.strip():raise ValueError('千问返回了空结果')
            return text.replace(key,'[已隐藏]')
    except urllib.error.HTTPError as ex:
        reason={301:'地域地址发生跳转，请检查所选地域',302:'地域地址发生跳转，请检查所选地域',400:'请求格式、模型名称或模型权限错误',401:'密钥无效，或密钥所属地域与所选地域不一致',403:'账户没有该模型权限，或账户状态受限',404:'模型或 API 地址不存在',408:'服务端请求超时',429:'账户额度不足或请求频率受限'}.get(ex.code,'百炼服务拒绝请求')
        raise ValueError('千问 HTTP '+str(ex.code)+' · '+reason) from None
    except urllib.error.URLError as ex:
        if isinstance(ex.reason,ssl.SSLCertVerificationError):
            raise ValueError('百炼 HTTPS 证书校验失败，请检查代理的 HTTPS 解密证书或系统证书配置；证书校验未关闭') from None
        if isinstance(ex.reason,TimeoutError):raise ValueError('连接百炼超时，请检查本机网络、代理和 DNS') from None
        if isinstance(ex.reason,ConnectionRefusedError):
            proxies=urllib.request.getproxies()
            proxy=proxies.get('https') or proxies.get('all') or proxies.get('http')
            if proxy:
                u=urllib.parse.urlsplit(proxy)
                endpoint=(u.hostname or '代理')+(':'+str(u.port) if u.port else '')
                raise ValueError('本机代理 '+endpoint+' 拒绝连接，请确认代理客户端正在运行；服务需重启后才能读取新的代理端口') from None
            raise ValueError('百炼连接被拒绝，请检查本机网络出口是否允许访问 443 端口') from None
        if isinstance(ex.reason,OSError):raise ValueError('无法连接百炼：'+str(ex.reason)[:100]) from None
        raise ValueError('百炼连接失败：'+str(ex.reason)[:100]) from None
    except TimeoutError:raise ValueError('连接百炼超时，请检查本机网络、代理和 DNS') from None
