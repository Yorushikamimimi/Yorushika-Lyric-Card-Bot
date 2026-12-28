"""Build only from the reviewed manifests and local research images. No external fetch."""
from pathlib import Path
import hashlib,json
from PIL import Image
S=Path(__file__).resolve().parents[1]
P=next(x for x in S.parents if (x/'VISUAL_GUIDE.md').is_file())
A='output/画风索引-20261228/'
R='output/五场Live与MV深挖-20261227/'
D='output/七方向试样-20261228/'
J=D+'巡礼/鹿471/'
B=D+'核查/覆盖/'
def j(name):return json.loads((P/A/name).read_text())
def data():
 groups={
 '薄雾与逆光':'A01 S03 V06 V18 V19 V21 V23',
 '局部与质感':'A02 S16 V16 V29 V34 V36',
 '实景与线描':'A03 A04 V03 V11 V14 V26 V31 V32',
 '叠印与拼贴':'A05 S04 S05 S06 S15 S22 S24 V02 V12 V25',
 '纸张与微影':'A06 A08 A09 S28',
 '水色与室内':'A07 S11 S13 V04 V09 V13 V27 V10',
 '暗部与点光':'S18 S19 S25 V08 V22 V30',
 '景深与动势':'S09 S10 S14 S20 S21 S31 V01 V20 V33',
 '几何与视角':'S07 S08 S23 V05 V35 S12',
 '版画与黑白':'S01 S02 S26 S30 V07 V15 V17 V24',
 '厚涂与色面':'S17 S27 S29 V28'}
 records=j('专辑/albums.json')+j('MV/mv.json')
 by={x['id']:x for x in records}
 keys=[k for v in groups.values()for k in v.split()]
 assert len(keys)==len(set(keys))==len(by)==len(records)==76 and set(keys)==set(by)
 for tag,ids in groups.items():
  for k in ids.split():
   r=by[k];r['family']=tag
   r['kind']=r.get('kind','MV')
   r['peers']=[p['id'] for p in records if p['id']!=k and p['title']==r['title']]
   if k[0]=='A':assert r.get('seen')
 for row in records:
  for ref in row['refs']:
   ref.pop('url',None)
   ref.pop('legacy_sha256',None)
   if not ref['path']:
    ref.pop('width',None);ref.pop('height',None)
 for k,vals in {
 'A03':['首专','所以我放弃了音乐','斯德哥尔摩','瑞典','老城','街角','巡礼','Tyska Skolgränd','Baggensgatan','艾米','Amy','木盒','蓝墨水','藍二乗','八月、某、月明かり'],
 'A04':['艾尔玛','Elma','长椅','瑞典','树荫','维斯比','哥特兰岛','城墙'],
 'A07':['幻灯','第一夜','音乐画集','日杂','加藤隆'],
 'V27':['日杂','红椅','画集','幻灯','幻燈','加藤隆'],
 'V36':['鹦鹉螺','诺蒂勒斯','老城','斯德哥尔摩','巡礼','街角','琴盒','连廊','首专','艾尔玛','エルマ','瑞典'],
 'V25':['画室','左右盲','火箭'],'V13':['画室','火星人','果盘'],'V24':['分屏','卧室','四格','十六格'],'A05':['撕纸','档案'],'A08':['包装','数字版'],'A09':['信封','书信'],'V16':['长椅','墙','维斯比','木偶','人偶','空位','桌面照片','哥特兰岛','エルマ'],'V29':['蓝二乘','方瓶','蓝墨水','墨瓶','tsuki-yo','木盒','首专','信纸'],'V04':['方瓶','墨瓶','蚂蚁','眼睛','首专'],'V08':['富山','雨晴海岸','女岩','巡礼','海上岩石','道口','镰仓','取景'],
 'V18':['首专同名曲','所以我放弃了音乐'],'V26':['游行','幻灯片'],'A02':['败犬','ただ君に晴れ','只为你放晴'],'A06':['创作']}.items():by[k]['aliases']=vals
 for k in by:
  for i in by[k]['peers']:
   if by[i].get('local_title'):by[k].setdefault('aliases',[]).append(by[i]['local_title'])
 for k,extra in {'A03':['A04','V36'],'A04':['A03','V36'],'V36':['A03','A04'],'A07':['V27'],'V27':['A07'],'V13':['V25'],'V25':['V13']}.items():
  by[k]['peers']+=extra
 for k,more in {'A03':['V04','V29'],'V04':['V29','A03'],'V29':['V04','A03'],'V08':['A02'],'A02':['V08'],'V16':['A04'],'A04':['V16']}.items():by[k]['peers']+=more
 for x in records:
  x['peers']=list(dict.fromkeys(x['peers']))
  if 'aliases'in x:x['aliases']=list(dict.fromkeys(x['aliases']))
 def photo(p,label):
  with Image.open(P/p)as im:w,h=im.size
  return dict(path=p,label=label,width=w,height=h,sha256=hashlib.sha256((P/p).read_bytes()).hexdigest())
 def ref(k,idx=0):return by[k]['refs'][idx]['path']
 def old(key):return R+'f1280/'+key+'.jpg'
 def added(key):return R+'补证-20261228/'+key+'.jpg'
 def raw(id):return R+'native/'+id+'/original.png'
 def pub(k):return by[k]['source']
 cases=[
 dict(id='street',nav='老城街口',title='首专封面与《ノーチラス》',kind='跨专辑对照',related=['A03','A04','V36'],layout='cover',
 photos=[photo(ref('A03'),'首专封面 · だから僕は音楽を辞めた'),photo(J+'取景/V36-154.5.png','ノーチラス　02:34.500'),photo(J+'取景/V36-157.5.png','ノーチラス　02:37.500')],
 notes=[['看街道','先找左侧的铁艺悬灯和巷尾连廊，再看右边突出的墙角、小路牌和靠墙的单车。转角外沿的弧线也能对上。'],['看变化','上一镜左墙亮，提琴盒的人朝右。中间切过一张文字画面。再回来时，亮处换到右墙和前景路面，人物朝左。'],['判断到哪一步','街口由封面和原片相互印证。《ノーチラス》收在后作《エルマ》。路口名称据巡礼实拍交叉核对。第二次手中物看不清，无法确认是信。']],
 extraTitle='新稿 · 同一机位的两次到访',extraIntro='非官方像素巡礼。AI 绘制街景，使用项目人物母版。访客、衣装和第二张的小照片属于二创。试着盖住标题，看街景与明暗变化是否还认得出来。',
 extra=[photo(J+'送审/01-琴盒.png','鹿471 · 01　琴盒'),photo(J+'送审/02-旧照片.png','鹿471 · 02　旧照片')],
 further=[photo(J+'取景/V36-154.092.png','上轮抽样　02:34.092'),photo(J+'取景/V36-156.125.png','转场　02:36.125'),photo(J+'取景/V36-158.750.png','抬手　02:38.750')],
 links=[['首专发行页',pub('A03')],['《エルマ》专页','https://sp.universal-music.co.jp/yorushika/elma/'],['路口实拍','https://molly-2kki.hatenablog.com/entry/2025/05/18/233133'],['另一份现场记录','https://note.com/bluegoat_tweet/n/n24ee50f832ed'],['制作与验证',J+'制作说明.md']]),
 dict(id='studio',nav='画室陈设',title='《左右盲》与《火星人》',kind='跨作品对照',related=['V13','V25','S13','S26'],layout='pair',
 photos=[photo(ref('V13'),'左右盲　00:16.000'),photo(ref('V25'),'火星人　02:06.500')],
 notes=[['定位','从左向右看梯子和画架、双半球地图、后墙窄柜、右前景的花与玻璃瓶。'],['三处差异','梯后蓝色线画与火箭海报、右下盘中果实的青绿与暗红、明窗与右墙斜向大字都可以对照。'],['不能据此推断','相近布局与色差不能证明水果成熟、场景资产共用、两支 MV 有前后传关系。']],
 extraTitle='鹿470 · 两页试稿',extraIntro='第一张先看整体，第二张核对局部。旁边保留六个时点的对照和转场检查。',
 extra=[photo(D+'03画室/待验收/鹿470-01-左右盲与火星人-画室全景.png','画室全景'),photo(D+'03画室/待验收/鹿470-02-左右盲与火星人-三处局部.png','三处局部')],
 further=[photo(D+'核查/画室/三处前后对照.jpg','两镜各三处时点'),photo(D+'核查/画室/B-转场.jpg','火星人 · 逐帧转场')],
 links=[['核验表',D+'核查/画室/核查.md'],['《左右盲》制作资料','https://morie-inc.com/works/lrconfusion/'],['《火星人》制作资料','https://www.pics.tokyo/works/yorushika_martian/']]),
 dict(id='night',nav='第一夜',title='《幻燈》封面与《第一夜》',kind='画集、影像与日杂',related=['A07','V27'],layout='cover',
 photos=[photo(ref('A07'),'幻燈 · 音乐画集封面'),photo(ref('V27'),'第一夜　01:03.500'),photo(ref('V27',1),'第一夜　02:54.732')],
 notes=[['区分出处','《第一夜》在《幻燈》第二章，曲序 16。五盏灯来自画集封面，绿衣人影、列车和并排红椅取自 MV。'],['看画法','封面用深蓝灰托住暖光，灯下垂直拖痕散进花叶。室内画用透明叠色和窄线，红椅沿窗下重复，以空位拉开人物。'],['迁移到新图','可换成夜间候船厅，移动光源和座椅朝向，保留冷窗、暖光和空位的比例。保留色光关系时，也要能说清新场景发生了什么。']],
 extraTitle='鹿474 · 日杂试排与工艺校样',extraIntro='试稿另取本机 03:05.920 的原帧。保留红椅和车窗，用画面颜色定刊头。MV 原作加藤隆。另测竖排的标点和长音符，原试稿保持不动。',
 extra=[photo(D+'07工艺日杂/工程/frame.png','第一夜 · 原帧 03:05.920'),photo(D+'07工艺日杂/送审/04-第一夜-夜鹿画報.png','试稿 · 第一夜'),photo(A+'工具/实测/竖排对照.png','竖排 · Pango 与 HarfBuzz')],
 links=[['七层 SVG 源稿',D+'07工艺日杂/工程/第一夜.svg'],['画集曲序',pub('A07')],['乐队官网的 MV 记录','https://yorushika.com/news/detail/11557'],['画法对读',A+'专辑/来源与复现.md'],['免费工具与测试',A+'工具/免费美术工具.md']]),
 dict(id='room',nav='房间与分屏',title='《あぶく》与《第一夜》',kind='旧研究第 27 组订正',related=['V24','V27'],layout='series',
 photos=[photo(added('V24_154.5'),'あぶく　02:34.500'),photo(added('V24_156.5'),'四格　02:36.500'),photo(added('V24_159.0'),'十六格　02:39.000'),photo(added('V24_161.5'),'单幅　02:41.500')],
 further=[photo(added('V27_203.0'),'第一夜　03:23.000'),photo(old('V27_206.5'),'四个人形　03:26.500'),photo(added('V27_208.1'),'五个人形　03:28.100')],
 notes=[['前一支','书架、碎花墙和床提供位置参照。四格、十六格里的动作各不相同。最后回到单幅。'],['后一支','看下排左边的红沙发、中央的门和右侧窗帘。布置稳定，三个时点画面里依次有一、四、五个绿裙人形。'],['撤回旧解读','旧图无法证明“手举起椅子”或“房间缩小”。现在比的是切分画面与重复人形。不能据此判断角色人数、拍摄比例或制作软件。']],
 extraTitle='被误读的画面',extraIntro='第一张只见前景双手伸入。第二张可见桌椅、书架与人物，单帧无法推出房间的尺度发生了变化。',
 extra=[photo(old('V24_207.1'),'あぶく　03:27.100'),photo(ref('V27'),'第一夜　01:03.500')],links=[['订正后的调研',R+'index.html#s27'],['旧引图重查',B+'研究图25-29.jpg']]),
 dict(id='platform',nav='站台重现',title='《盗作》两次出现的站台',kind='2025 现场影像',related=['A05'],layout='pair',photos=[photo(raw('D25_932.7'),'バスを降りて　15:32.700'),photo(raw('D25_4947.9'),'前世　01:22:27.900')],
 notes=[['看位置','两次相隔 1 小时 6 分 55.2 秒。对照白管栏杆的转折、台面下石墙的缺口、后方露绿的小方口以及前景铁轨。'],['看差异','竖字有变化。下图另取同一片源的车头与空座，它们和上面两次站台出现属于四个时点。'],['边界','同一段演出中的画面呼应成立。未核站名、路线和车辆身份。与《盗作》专辑共用名称，封面单独查看。']],
 further=[photo(old('D25_907.6'),'车头　15:07.600'),photo(old('D25_4818.8'),'空座　01:20:18.800')],links=[['第 8 组镜头',R+'index.html#s8']]),
 dict(id='bench',nav='长椅反例',title='《エルマ》与《心に穴が空いた》',kind='从椅背看两处的差异',related=['A04','V16'],layout='cover',photos=[photo(ref('A04'),'エルマ · 专辑封面'),photo(J+'取景/V16-166.5.png','心に穴が空いた　02:46.500'),photo(J+'取景/V16-169.png','同片　02:49.000')],
 notes=[['相似的地方','树荫、墙、长椅和坐姿让人联想到同一类记忆。'],['对不上的地方','封面椅背像有两座小塔，坐面厚而起伏。MV 中木板和支架的形状不同。石墙和草地的纹理不能代替椅子的结构。'],['保留用途','适合比较空位、阴影和人物材料。报道将这支 MV 定位到哥特兰岛。实地记录把封面长椅放在维斯比城墙西北端内侧。仍不能据此认定同一张长椅。']],
 extraTitle='同一支 MV 里再看一次长椅',extraIntro='坐着人偶的近景之后，注意桌面左侧照片里的石墙、空木椅和亮色小路。可以比较人偶在座与照片里空着的位置。照片太小，无法核清是否同一件实物。',
 extra=[photo(B+'V16_171.0.jpg','人偶与木椅　02:51.000'),photo(B+'V16_178.167.jpg','桌面左侧　02:58.167'),photo(B+'V16_189.833.jpg','不同时点的俯视　03:09.833')],
 links=[['发行页',pub('A04')],['维斯比现场记录','https://polaris-outdoor-blog.com/%E3%80%90%E7%B7%8F%E9%9B%86%E7%B7%A8%E3%80%91%E6%AC%A7%E5%B7%9E%E9%81%A0%E5%BE%812024%E3%82%92%E3%83%80%E3%82%A4%E3%82%B8%E3%82%A7%E3%82%B9%E3%83%88%E3%81%A7%E6%8C%AF%E3%82%8A%E8%BF%94%E3%82%8B-4/'],['拍摄地报道','https://realsound.jp/2019/06/post-380155.html'],['取帧说明',D+'核查/两处补查.md']]),
 dict(id='ink',nav='方瓶与木盒',title='《藍二乗》和《八月、某、月明かり》',kind='首专第 2、3 轨',related=['A03','V29','V04'],layout='cover',
 photos=[photo(ref('A03',1),'书信木盒 · 2025 年再售商品图'),photo(B+'V29_16.833.jpg','藍二乗　00:16.833'),photo(B+'V04_0.833.jpg','八月、某、月明かり　00:00.833')],
 notes=[['看包装','首专初回木盒再现青年写给エルマ的信、歌词和沿途照片。曲序与包装由首发公告核对。左边另列的是后来再售的同名专辑套装。'],['看瓶肩和标签','实拍的蓝墨水瓶标着 tsuki-yo，底部有向下的蓝色尖角。另一支画的是眼睛，三只蚂蚁分别在瓶肩和桌面两侧。'],['能下的判断','适合对照同形器物在实拍和绘画中的变化。瓶子标签不同，也看不出蓝墨水被放进了木盒。']],
 further=[photo(B+'V04_60.0.jpg','瓶身出现横向液面　01:00.000'),photo(B+'V29_213.5.jpg','手中的纸　03:33.500')],
 extraTitle='《藍二乗》结尾的三个时点',extraIntro='看白纸的下缘、盒盖的角度和桌面右边的蓝色瓶子，中间还穿插了树叶和云。白纸上的内容没有核清。',
 extra=[photo(B+'V29_214.8.jpg','纸边入盒　03:34.800'),photo(B+'V29_218.833.jpg','倾斜的盒盖　03:38.833'),photo(B+'V29_221.0.jpg','白纸仍可见　03:41.000')],
 links=[['初回规格与曲序','https://yorushika.com/news/detail/10450'],['首专发行页',pub('A03')],['盖合前后',D+'核查/两处补查.md']]),
 dict(id='shore',nav='雨晴海岸',title='《ただ君に晴れ》与旅行第一期',kind='旧作回看',related=['V08','A02'],layout='pair',
 photos=[photo(B+'V08_160.333.jpg','ただ君に晴れ　02:40.333'),photo('output/pixel-spots-20261124/发帖原图/03-夏-雨晴海岸.png','鹿79 · 雨晴海岸　原创像素稿')],
 notes=[['地点的依据','富山县观光官网写明 MV 曾在雨晴海岸取景。女岩的辨认另有现场照片可对照。'],['画面上的共同点','看主岩顶上的树、左侧的小岩群和山线。MV 的窄亮光落在海面。像素稿换成夏日蓝天、雪山和像素人物。'],['过去与现在','这次补查能确认地点关联。11 月的像素稿是原创风景，不能倒推出当时按这一帧制作。']],
 extraTitle='另一张也有道口，能认成同一处吗',extraIntro='MV 的道口两侧紧贴民房，白牌在左，红栏杆在右。旧镰仓稿画了侧向列车和大片海面。现有材料不足以把镰仓高校前标作这一镜的取景地。',
 extra=[photo(B+'V08_48.167.jpg','同片道口　00:48.167'),photo('output/pixel-spots-20261124/发帖原图/02-夏-镰仓高校前.png','鹿79 · 镰仓高校前　原创像素稿')],
 links=[['专辑第 7 轨',pub('A02')],['富山县观光官网','https://www.info-toyama.com/articles/amaharashi-yuhei'],['女岩实地记录','https://note.com/momokabeni/n/n4591487c7d24'],['本机查证',D+'核查/两处补查.md']])]
 return dict(version='2026-12-28',families=list(groups),items=records,cases=cases)
if __name__=='__main__':
 out=S/'references'/'catalog.json'
 built=json.dumps(data(),ensure_ascii=False,indent=1)+'\n'
 if out.exists(): assert out.read_text()==built, 'Keep the previous edition. Build a fresh edition in a copy.'
 else:out.write_text(built)
 print('Verified',out.name,len(built.encode()))
