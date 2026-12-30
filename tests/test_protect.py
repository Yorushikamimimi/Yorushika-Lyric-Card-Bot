import io
import subprocess
import sys
import numpy as np
import pytest
from PIL import Image, ImageEnhance
from publish import protect as p


def sample(seed):
    data = np.random.default_rng(seed).integers(10,220,(50,42,3),dtype=np.uint8)
    return Image.fromarray(data).resize((640,800))


def test_robust():
    src = sample(1)
    a = p.trace.mark(src,3172)
    assert abs(np.asarray(a,int)-np.asarray(src,int)).max()<=2
    cropped = a.crop((18,31,633,780)).resize((458,560))
    buf = io.BytesIO()
    ImageEnhance.Brightness(cropped).enhance(1.05).save(buf,'JPEG',quality=75)
    query = Image.open(buf)
    screen = Image.new('RGB',(540,900))
    screen.paste(query,(36,160))
    query = screen.crop((36,160,494,720))
    r = p.trace.compare(src,query,[3171,3172])
    assert r['matches']==['3172']
    assert np.allclose(r['original_box'],[18,31,633,780],atol=3)
    for other in (src,sample(2),Image.new('RGB',src.size)):
        assert not p.trace.compare(src,other,[3172])['matches']


def test_workflow(tmp_path,monkeypatch):
    monkeypatch.setattr(p,'HOME',tmp_path/'db')
    monkeypatch.setattr(p,'BOARD',tmp_path/'board.json')
    monkeypatch.setattr(p,'LEDGER',tmp_path/'ledger.csv')
    a,b = tmp_path/'a.png',tmp_path/'b.png'
    sample(1).save(a)
    sample(2).save(b)
    p.save(p.BOARD,dict(items=[dict(id='one',media=str(a),card='鹿1'),dict(id='two',media=str(b))]))
    batch=p.HOME/'batch'
    folder=batch/'抖音'
    p.prepare(dict(number=1,platform='抖音',items=[dict(source=a,work='one',signed=True,master=a)]),batch)
    r=p.check(folder,'抖音')
    assert r['code']==12 and '工程' in r['missing']
    with pytest.raises(ValueError):
        p.check(folder,'小红书')
    post=folder/'001.png'
    hit=p.find(p.picture(post))[0]
    assert hit['card']=='鹿1' and hit['versions'][0]['test']['matches']==['12']
    p.LEDGER.write_text('platform,works,url,date,title\n抖音,one,https://example.org,2026-01-01,test\n')
    assert p.finish(folder,[b],None)['url']=='https://example.org'
    p.check(folder)
    # Wrong platform and already-published batches stop before invoking browser.
    for plat in ['xhs','dy']:
        result=subprocess.run(['sh','publish/ego/run.sh','fill_post',plat,str(folder)],
                              env={'PATH':str(p.Path(sys.executable).parent)+':/usr/bin:/bin'},
                              capture_output=True,text=True)
        assert result.returncode!=0 and 'ValueError' in result.stderr
    post.rename(folder/'002.png')
    with pytest.raises(ValueError,match='顺序'):
        p.check(folder)
    b.replace(post)
    (folder/'002.png').rename(tmp_path/'moved.png')
    with pytest.raises(ValueError,match='备发图'):
        p.check(folder)
