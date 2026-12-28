"""Look up internal evidence and (optionally) build one offline index."""
from pathlib import Path
import argparse, copy, hashlib, json, os, re, sys, unicodedata
from urllib.parse import urlsplit,quote
S=Path(__file__).resolve().parents[1]
P=next(p for p in S.parents if (p/'VISUAL_GUIDE.md').is_file())
R=S/'references'
OUT=P/'output/画风索引-20261228/夜鹿画风图鉴.html'
DB=json.loads((R/'catalog.json').read_text())
def norm(z):
 return re.sub(r'[\W_]+',' ',unicodedata.normalize('NFKC',z).casefold()).strip()
def hits(z,q):
 def tokens(z):
  for k,v in z.items():
   if k in ('peers','path','url','sha256','source','refs','frames','detail'):continue
   if k=='aliases' or isinstance(v,(str,int)): yield str(v)
  for ref in z['refs']:yield ref.get('caption') or ref.get('role','')
 text=norm(' '.join(tokens(z)))
 return all(w in text for w in norm(q).split())
def local(p):
 f=(P/p).resolve()
 if not f.is_relative_to(P/'output')or not f.is_file():raise ValueError('找不到本机原图或超出 output 范围 '+str(p))
 return f
def verify():
 from PIL import Image
 stats={'entries':0,'local_refs':0,'online_refs':0,'case_media':0}
 verified={}
 def media(x):
  f=local(x['path'])
  if f not in verified:
   with Image.open(f)as im: wh=im.size;im.verify()
   verified[f]=(wh,hashlib.sha256(f.read_bytes()).hexdigest())
  if verified[f]!=((x['width'],x['height']),x['sha256']):raise ValueError('尺寸或指纹不一致 '+str(f))
 def url(x):
  if not (x.startswith('https://') and urlsplit(x).hostname):raise ValueError(x)
 ids={x['id']for x in DB['items']}
 assert ids=={k+str(n).zfill(2)for k,c in [('A',9),('S',31),('V',36)] for n in range(1,c+1)}
 assert {x['family']for x in DB['items']}==set(DB['families'])
 for x in DB['items']:
  assert x['refs']and set(x['peers']).issubset(ids) and len(set(x['peers']))==len(x['peers']) and x['id'] not in x['peers']
  assert all(x[s].strip()for s in ('title','kind','medium','palette','composition','transfer','avoid'))
  if x['id'].startswith('V'):assert len(x['refs'])==2 and x['strokes']
  else:url(x['source'])
  stats['entries']+=1
  for y in x['refs']:
   if y.get('path'):
    media(y);stats['local_refs']+=1
   else:
    assert x['id']=='A09'and y['local']==False;url(y['source']);stats['online_refs']+=1
   if y.get('timecode'):
    h,m,s=map(float,y['timecode'].split(':'))
    assert abs(y['seconds']-3600*h-60*m-s)<.0001
  for t in x.get('related',{}).get('frames',[]):
   f=local(t['path']);assert hashlib.sha256(f.read_bytes()).hexdigest()==t['sha256']
 assert len(DB['cases'])==len({x['id']for x in DB['cases']})==8
 for x in DB['cases']:
  assert set(x['related']).issubset(ids)
  for pic in x['photos']+x.get('extra',[])+x.get('further',[]):media(pic);stats['case_media']+=1
  for _,p in x['links']:
   if p.startswith('https://'):url(p)
   else:
    f=local(p.split('#')[0])
    if '#'in p:assert 'id="'+p.split('#')[1]+'"'in f.read_text()
 assert stats['entries']==76 and stats['local_refs']==118 and stats['online_refs']==1
 stats['cases']=len(DB['cases']);stats['distinct_main_and_case_files']=len(verified)
 print(json.dumps(stats,ensure_ascii=False))
def build():
 def link(t):
  if not t or t.startswith('https://'):return t
  p,sep,h=t.partition('#')
  return quote(os.path.relpath(local(p),OUT.parent),safe='/.-_')+sep+h
 d=copy.deepcopy(DB)
 for x in d['items']:
  for ref in x['refs']:ref['path']=link(ref['path']);ref.pop('sha256',None)
  x.pop('related',None)
 for x in d['cases']:
  for f in x['photos']+x.get('extra',[])+x.get('further',[]):
   f['path']=link(f['path']);f.pop('sha256',None)
  for k in x['links']:k[1]=link(k[1])
 template=(R/'atlas.html').read_text()
 assert template.count('__CATALOG__')==1
 payload=json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
 return template.replace('__CATALOG__',payload)
def main():
 ap=argparse.ArgumentParser(description='夜鹿画风图鉴 · 在项目本机查原图与原帧')
 ap.add_argument('query',nargs='*',help='日文曲名、中文别名、编号、画面特征')
 ap.add_argument('--check',action='store_true',help='逐件核验尺寸、摘要和索引关联')
 ap.add_argument('--build',action='store_true',help='核验后重建本机 HTML，不取新图')
 ap.add_argument('--json',action='store_true',help='将命中的完整证据输出为 JSON')
 ap.add_argument('--group',choices='ASV',help='A 专辑及书简，S 单曲，V 本机 MV')
 a=ap.parse_args()
 if a.check or a.build:
  verify()
  if (R/'atlas.html').is_file():
   t=build()
   if a.build:
    OUT.parent.mkdir(parents=True,exist_ok=True)
    if not OUT.exists()or OUT.read_text()!=t:
     temp=OUT.with_suffix('.pending')
     with temp.open('x',encoding='utf-8')as file:file.write(t)
     os.replace(temp,OUT)
    print(OUT)
   if OUT.exists()and OUT.read_text()!=t:raise ValueError('本机图鉴和索引不一致。确认后加 --build')
  elif a.build:raise FileNotFoundError('references/atlas.html')
  if not a.query and not a.group:return
 term=' '.join(a.query)
 hits0=[x for x in DB['items']if (not a.group or x['id'].startswith(a.group))and hits(x,term)]
 hits0.sort(key=lambda x: (norm(x['id'])!=norm(term),norm(x['title'])!=norm(term)))
 if a.json:
  keys={x['id']for x in hits0}
  print(json.dumps({'items':hits0,'cases':[x for x in DB['cases']if set(x['related'])&keys]},ensure_ascii=False,indent=1));return
 if not hits0:print('无匹配。请试编号、原题或更短的画面词。');return
 for x in hits0:
  print(f"{x['id']}  {x['title']}  ·  {x['kind']}  ·  {x['family']}")
  if term:
   for ref in x['refs']:
    print(' ',ref.get('timecode',ref.get('role','')),ref.get('path')or ref.get('source'))
   for key in ['medium','palette','composition','strokes','transfer','avoid','note']:
    if x.get(key):print(' ',key,x[key])
   for c in DB['cases']:
    if x['id']in c['related']:
     print('  对照',c['title'],'#case/'+c['id'])
     for img in c['photos']+c.get('further',[])+c.get('extra',[]):print('   ',img['label'],img['path'])
     print('  ',c['notes'][-1][-1])
   if x.get('source'):print('  ',x['source'])
 print(len(hits0),'条匹配。先开原图，举证与创作建议分开。')
if __name__=='__main__':main()
