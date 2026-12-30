"""Local-only evidence bundles, verification and visual lookup. Run from repo root."""
import argparse
import csv
import hashlib
import io
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

if __package__:
    from . import trace_image as trace
else:
    import trace_image as trace

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT/'output/protection'
BOARD = ROOT/'publish/board_catalog.json'
LEDGER = ROOT/'publish/ledger.csv'
PLAT = {'小红书':1,'抖音':2,'Instagram':3,'X':4}
SUFFIX = {'.png','.jpg','.jpeg','.webp'}
ROLES = ('原始输出','提示词','参考来源','设计修改','工程','发布截图')


def load(p):
    return json.loads(p.read_text(encoding='utf8'))


def save(p, obj):
    with p.open('x', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def picture(p):
    with Image.open(p) as im:
        return ImageOps.exif_transpose(im).convert('RGB')


def index():
    HOME.mkdir(parents=True,exist_ok=True)
    rows, thumbs, skipped = [], [], []
    for item in load(BOARD)['items']:
        path = ROOT/'output'/item['media']
        if path.suffix.lower() not in SUFFIX or not path.is_file():
            skipped.append(item['id'])
            continue
        with Image.open(path) as im:
            thumbs.append(trace.thumbnail(im))
        rows.append([item.get('card'),item['id'],str(path)])
    if not rows:
        raise ValueError('没有可索引静图')
    np.savez_compressed(HOME/'board.npz',rows=np.array(rows,dtype=str),images=np.stack(thumbs),
                        skipped=np.array(skipped,dtype=str))
    return {'indexed':len(rows),'skipped':len(skipped)}


def find(query, top=3):
    if not (HOME/'board.npz').exists() or BOARD.stat().st_mtime > (HOME/'board.npz').stat().st_mtime:
        index()
    with np.load(HOME/'board.npz') as db:
        images,rows = db['images'],db['rows']
    target = trace.normalize(trace.gray(query,32))
    scores = np.full(len(images),-2.)
    # Approximate shortlist across several crops, then register at full resolution.
    for margin in (0,2,5):
        pos = np.rint(np.linspace(margin,63-margin,32)).astype(int)
        mini = images[:,pos[:,None],pos]
        scores = np.maximum(scores,(trace.normalize(mini)*target).mean((1,2)))
    hits = []
    for j in np.argsort(-scores)[:max(8,top)]:
        card,work,path = rows[j].tolist()
        if Path(path).is_file():
            info = trace.compare(picture(path),query)
            hits.append(dict(card=card,work=work,source=path,similarity=info['similarity'],
                             original_box=info['original_box']))
    hits = sorted(hits,key=lambda h:-h['similarity'])[:top]
    for path in sorted(HOME.glob('*/proof.json')):
        report = load(path)
        for row in report['items']:
            for hit in hits:
                if row['work'] != hit['work']:
                    continue
                link = path.with_name('receipt.json')
                ref = dict(bundle=path.parent.name,platform=report['platform'],
                           url=load(link)['url'] if link.exists() else None)
                if row.get('skip'):
                    ref['skip'] = row['skip']
                else:
                    src = path.parent/row['source']['file']
                    if src.is_file() and sha(src)==row['source']['sha256']:
                        ref['test'] = trace.compare(picture(src),query,[report['code']])
                    else:
                        ref['error'] = '底图缺失或被改动'
                hit.setdefault('versions',[]).append(ref)
    return hits


def store(base, source, role):
    p = Path(source).expanduser().resolve()
    if not p.is_file() or any(x.startswith('.') for x in p.parts) or p.suffix.lower() in {'.pem','.key'}:
        raise ValueError(f'请检查留档文件 {p.name}')
    digest = sha(p)
    dest = base/'proof'/role/digest/p.name
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():
        shutil.copyfile(p,dest)
    if sha(dest)!=digest:
        raise ValueError('留档副本校验失败')
    return dict(source=str(p),file=str(dest.relative_to(base)),sha256=digest)


def prepare(spec, base):
    platform = spec['platform']
    code = int(spec['number'])*10+PLAT[platform]
    if not spec['items'] or not 10<code<2**32:
        raise ValueError('批次编号或图片缺失')
    base.mkdir(parents=True,exist_ok=False)
    folder = base/platform
    folder.mkdir()
    report = dict(version=2,created=datetime.now(timezone.utc).isoformat(),platform=platform,
                  code=code,items=[],materials={},missing=[],exceptions=[])
    for role in ROLES:
        files = spec.get('materials',{}).get(role,[])
        if not files:
            report['missing'].append(role)
        report['materials'][role] = [store(base,f,role) for f in files]
    for j,item in enumerate(spec['items'],1):
        src = store(base,item['source'],'发布底图')
        row = dict(work=item['work'],source=src)
        if not item.get('work'):
            raise ValueError('缺少台账作品 ID')
        if item.get('master'):
            row['master'] = store(base,item['master'],'母版')
        else:
            report['missing'].append(f'{j} 母版')
        if item.get('signed') is not True:
            report['exceptions'].append(f'{j} 落款未确认')
        original = base/src['file']
        reason = (item.get('skip') or '').strip()
        if original.suffix.lower() not in SUFFIX:
            raise ValueError('仅支持静图')
        dest = folder/(f'{j:03d}'+(original.suffix if reason else '.png'))
        with Image.open(original) as im:
            if getattr(im,'is_animated',False):
                raise ValueError('动图不适用')
            if reason:
                shutil.copyfile(original,dest)
                row['skip'] = reason
                report['exceptions'].append(f'{j} 无暗码 {reason}')
            else:
                im = ImageOps.exif_transpose(im)
                if im.mode=='RGBA' and im.getchannel('A').getextrema()==(255,255):
                    im=im.convert('RGB')
                marked = trace.mark(im,code)
                marked.save(dest,icc_profile=im.info.get('icc_profile'))
                actual = picture(dest)
                buf = io.BytesIO()
                actual.resize((1080,round(1080*im.height/im.width)),Image.Resampling.LANCZOS).save(buf,'JPEG',quality=75)
                for label,test in [('png',actual),('jpeg75',Image.open(buf))]:
                    row[label] = trace.compare(im,test,[code])
                    if row[label]['matches']!=[str(code)]:
                        raise ValueError(f'{j} {label} 回读失败，未签发清单')
        row.update(file=dest.name,sha256=sha(dest))
        report['items'].append(row)
    save(base/'proof.json',report)
    return dict(folder=str(folder),missing=report['missing'],exceptions=report['exceptions'])


def check(folder, platform=None):
    base = folder.parent
    rep = load(base/'proof.json')
    if folder.name!=rep['platform'] or (platform and platform!=rep['platform']):
        raise ValueError('平台不符')
    files = sorted(p.name for p in folder.iterdir() if p.suffix.lower() in SUFFIX)
    if not files or files!=[i['file'] for i in rep['items']]:
        raise ValueError('图片数量或顺序不符')
    evidence = [f for group in rep['materials'].values() for f in group]
    for item in rep['items']:
        if sha(folder/item['file'])!=item['sha256']:
            raise ValueError('备发图已改变')
        evidence.extend(item[key] for key in ('master','source') if key in item)
    if any(sha(base/f['file'])!=f['sha256'] for f in evidence):
        raise ValueError('留档内容已改变')
    if (base/'receipt.json').exists():
        receipt = load(base/'receipt.json')
        if receipt['proof_sha256']!=sha(base/'proof.json') or any(
                sha(base/f['file'])!=f['sha256'] for f in receipt['screenshots']):
            raise ValueError('发布存证已改变')
    return rep


def finish(folder, screenshots, url):
    rep = check(folder)
    works = ';'.join(i['work'] for i in rep['items'])
    with LEDGER.open(encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['works']==works and r['url']
                and r['platform']==rep['platform'] and (not url or url==r['url'])]
    if len(rows)!=1:
        raise ValueError('须有唯一匹配的已发台账，重发请指定 --url')
    row = rows[0]
    receipt = {k:row[k] for k in ('platform','date','title','url','works')}
    receipt['proof_sha256'] = sha(folder.parent/'proof.json')
    receipt['screenshots'] = [store(folder.parent,f,'发布截图') for f in screenshots]
    receipt['missing'] = [x for x in rep['missing'] if x!='发布截图' or not screenshots]
    save(folder.parent/'receipt.json',receipt)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('index')
    for name in ('find','read'):
        p=sub.add_parser(name)
        p.add_argument('query',type=Path)
        p.add_argument('--box',type=int,nargs=4)
        if name=='read':
            p.add_argument('source',type=Path)
            p.add_argument('codes',type=int,nargs='+')
    p=sub.add_parser('prepare')
    p.add_argument('spec',type=Path)
    p.add_argument('batch')
    p=sub.add_parser('check')
    p.add_argument('folder',type=Path)
    p.add_argument('--platform',choices=PLAT)
    p=sub.add_parser('finish')
    p.add_argument('folder',type=Path)
    p.add_argument('screenshots',nargs='*',type=Path)
    p.add_argument('--url')
    a=parser.parse_args()
    if a.action=='index':
        return index()
    if a.action=='prepare':
        if Path(a.batch).name!=a.batch or a.batch in ('','.','..'):
            raise ValueError('批次名不能含路径')
        return prepare(load(a.spec),HOME/a.batch)
    if a.action=='finish':
        return finish(a.folder.resolve(),a.screenshots,a.url)
    if a.action=='check':
        r=check(a.folder.resolve(),a.platform)
        if a.platform and (a.folder.resolve().parent/'receipt.json').exists():
            raise ValueError('已发存档不可重复代填')
        return {k:r[k] for k in ('platform','code','exceptions','missing')}
    q=picture(a.query)
    if a.box:
        q=q.crop(a.box)
    return find(q) if a.action=='find' else trace.compare(picture(a.source),q,a.codes)


if __name__=='__main__':
    print(json.dumps(main(),ensure_ascii=False,indent=2))
