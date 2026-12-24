from PIL import Image,ImageOps,ImageFont,ImageDraw
from pathlib import Path
import json,sys,os
root=Path(__file__).resolve().parent
def save(im,name):
 tmp=root/('.new-'+name);im.save(tmp);tmp.replace(root/name)
def compose(p):
 cfg=json.loads((root/'registry.json').read_text(encoding='utf8'))
 key=p['key'];layout=cfg['templates'][key];layout.update(inputs=p['inputs'],namesOn=p['titles'])
 im=Image.open(root/layout['background']).convert('RGB')
 overlay=Image.new('RGBA',im.size);d=ImageDraw.Draw(overlay)
 font='C:/Windows/Fonts/msyhbd.ttc' if os.name=='nt' else '/System/Library/Fonts/STHeiti Medium.ttc'
 for box,i in zip(layout['boxes'],layout['inputs']):
  x,y,w,h=box
  im.paste(ImageOps.fit(Image.open(root/('TX%02d.png'%i)),(w,h)),(x,y))
  y+=h;d.rectangle((x,y,x+w-1,y+98),'white');d.rectangle((x,y,x+13,y+98),dict(ME1='#ff8035',ME2='#00ddc7',ME3='#ffc04c')[key])
  for text,size,xx,anc in [(cfg['names'][i-1],49,x+38,'lm'),(cfg['roles'][i-1],33,x+w-26,'rm')]:
   d.text((xx,y+50),text,font=ImageFont.truetype(font,size),fill='#11213a',anchor=anc)
 if p['titles']:im.paste(overlay,mask=overlay)
 save(overlay,layout['titles']);save(im,key+'.png')
 tmp=root/'registry.tmp';tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(root/'registry.json')
if __name__=='__main__':compose(json.loads(sys.argv[1]))
