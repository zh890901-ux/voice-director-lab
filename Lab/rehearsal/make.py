from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import json,math,random
from functools import lru_cache
@lru_cache(None)
def font(n,cn):
 return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc' if cn else '/System/Library/Fonts/Supplemental/Arial Bold.ttf',n)
def t(p,s,n,c='white',anchor='lm'):
 d.text(p,s,font=font(n,not s.isascii()),fill=c,anchor=anchor)
def r(box,c):d.rectangle(box,c)
roles='主持人 上海记者 深圳记者 北京嘉宾 全景 香港连线 新加坡记者 行情图表 财经小片 远程专家 数据大屏 备用线路'.split()
names='周宁 林悦 陈航 王峥 演播室 许安 何晴 市场数据 短片 顾明 指数看板 备用'.split()
colors='1164cc cf4038 078878 7844b6 21476e 9c2853 006995 385747 a95016 5248bf 2c5479 4d5560'.split()
def save(im,key):
 im.save(key+'.png')
 if key.startswith(('TX','ME')):
  im.convert('RGB').resize((960,540)).save(key+'.jpg',quality=94)
for i,(role,color) in enumerate(zip(roles,colors),1):
 a=Image.new('RGB',(1920,1080),'#'+color);d=ImageDraw.Draw(a,'RGBA')
 for x in range(0,1920,60):d.line((x,0,x,1080),(255,255,255,30))
 for y in range(0,1080,60):d.line((0,y,1920,y),(255,255,255,30))
 for j in range(1,5):
  b=j*105;d.ellipse((960-b,540-b,960+b,540+b),outline=(255,255,255,75),width=3)
 d.rectangle((96,54,1824,1026),outline='white',width=3)
 t((130,110),'FS   /   TEST SIGNAL',38);t((1790,110),'16:9     HD     '+str(i).zfill(2),38,anchor='rm')
 t((960,450),str(i).zfill(2),370,anchor='mm')
 t((960,738),role,95,anchor='mm')
 for j,c in enumerate(['#eeeeee','yellow','cyan','#24db75','magenta','red','blue','#151515']):r((320+j*160,902,479+j*160,963),c)
 save(a,'TX%02d'%i)
layouts=[[(78,224,870,569),(972,224,870,569)],[(78,200,572,600),(674,200,572,600),(1270,200,572,600)],[(78,180,1036,640),(1138,250,704,500)]]
cfg={'roles':roles,'names':names,'templates':{}}
for m,(boxes,ids,theme) in enumerate(zip(layouts,[[1,2],[1,2,3],[4,6]],['GLOBAL MARKETS','ASIA OPEN','THE INTERVIEW']),1):
 key='ME'+str(m)
 accent=['#ff8035','#00ddc7','#ffc04c'][m-1]
 bg=Image.new('RGB',(1920,1080),['#0d1b39','#072e39','#281530'][m-1]);d=ImageDraw.Draw(bg,'RGBA')
 for i in range(40):
  x=i*74-600;d.polygon([(x,1080),(x+700,0),(x+772,0),(x+72,1080)],(160,200,255,round(14+11*math.sin(i*.5))))
 rng=random.Random(m);y=980
 for x in range(0,1920,18):
  z=min(1080,max(910,y+rng.randrange(-24,25)));d.line((x,y,x+18,z),(255,255,255,85),3);y=z
 r((78,74,90,131),accent);t((112,103),'金融街观察',48);t((430,106),theme,32);t((1842,106),'REHEARSAL    /    '+key,29,anchor='rm')
 save(bg,key+'-bg')
 titles=Image.new('RGBA',bg.size);d=ImageDraw.Draw(titles)
 cfg['templates'][key]=dict(inputs=ids,boxes=boxes,theme=theme,background=key+'-bg.png',titles=key+'-names.png',layers='ABC'[:len(ids)])
 for (x,y,w,h),i in zip(boxes,ids):
  bg.paste(ImageOps.fit(Image.open('TX%02d.png'%i),(w,h)),(x,y))
  y+=h;r((x,y,x+w-1,y+98),'white');r((x,y,x+13,y+98),accent);t((x+38,y+50),names[i-1],49,'#11213a');t((x+w-26,y+50),roles[i-1],33,'#334962','rm')
 save(titles,key+'-names');bg.paste(titles,mask=titles);save(bg,key)
json.dump(cfg,open('registry.json','w'),ensure_ascii=False,indent=2)
out=Image.new('RGB',(960,540))
for j,key in enumerate(['ME1','ME2','ME3']):out.paste(Image.open(key+'.jpg').resize((480,270)),(j%2*480,j//2*270))
for j in range(12):out.paste(Image.open('TX%02d.jpg'%(j+1)).resize((120,90)),(480+j%4*120,270+j//4*90))
out.save('preview.jpg',quality=92)
