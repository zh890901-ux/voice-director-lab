"""Publish twelve silent rehearsal inputs and three rendered layouts."""
import ctypes as c,sys,os,time,json
from pathlib import Path
from PIL import Image
BASE=Path(__file__).resolve().parent
class Create(c.Structure):
 _fields_=[('name',c.c_char_p),('group',c.c_char_p),('video',c.c_bool),('audio',c.c_bool)]
class Frame(c.Structure):
 _fields_=[(n,c.c_int) for n in 'w h format fps den'.split()]+[('aspect',c.c_float),('progressive',c.c_int),('tc',c.c_int64),('data',c.c_char_p),('stride',c.c_int),('metadata',c.c_char_p),('timestamp',c.c_int64)]
def main():
 lib=c.CDLL(os.getenv('LAB_NDI_LIBRARY','Processing.NDI.Lib.x64.dll' if os.name=='nt' else '/Library/NDI SDK for Apple/lib/macOS/libndi.dylib'))
 def fn(k,ret,*args):
  f=getattr(lib,'NDIlib_'+k);f.restype=ret;f.argtypes=args;return f
 ptr=c.c_void_p
 create=fn('send_create',ptr,c.POINTER(Create))
 source=fn('send_get_source_name',c.POINTER(c.c_char_p),ptr)
 send=fn('send_send_video_v2',None,ptr,c.POINTER(Frame))
 free=fn('send_destroy',None,ptr)
 connected=fn('send_get_no_connections',c.c_int,ptr,c.c_uint32)
 if not fn('initialize',c.c_bool)():raise RuntimeError('NDI 初始化失败')
 streams={};names={}
 try:
  for key in ['TX%02d'%i for i in range(1,13)]+['ME1','ME2','ME3']:
   p=create(Create(('FS-LAB-'+key).encode(),None,False,False))
   if not p:raise RuntimeError(key)
   names[key]=source(p)[0].decode()
   print(key,names[key],flush=True)
   streams[key]=[p,0,None]
  (BASE/'sources.json').write_text(json.dumps(names,ensure_ascii=False),encoding='utf8')
  while True:
   start=time.monotonic()
   for key,item in streams.items():
    p,stamp,frame=item
    path=BASE/(key+'.png')
    if stamp!=path.stat().st_mtime_ns:
     stamp=path.stat().st_mtime_ns
     im=Image.open(path).convert('RGBA')
     if key.startswith('TX'):im=im.resize((640,360))
     w,h=im.size
     frame=Frame(w,h,int.from_bytes(b'BGRX','little'),10,1,16/9,1,2**63-1,im.tobytes('raw','BGRA'),4*w,None,0)
     item[1:]=[stamp,frame]
    if connected(p,0)>0 or '--check' in sys.argv:send(p,c.byref(frame))
   if '--check' in sys.argv:break
   time.sleep(max(.001,.1-time.monotonic()+start))
 finally:
  for p,_,_ in streams.values():free(p)
  fn('destroy',None)()
if __name__=='__main__':main()
