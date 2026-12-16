"""Agent-driven blind guess and production. All paths except packaged assets are job-relative."""
from pathlib import Path
import argparse,hashlib,json,yaml,zipfile,re,subprocess,shutil,datetime
from analysis import inspect, analyse, read, write
ROOT=Path(__file__).resolve().parents[1]
CFG=yaml.safe_load((ROOT/'config.yaml').read_text(encoding='utf8'))
RAW='09-分析原始数据.json'
def require(cond,why):
    if not cond:raise SystemExit(why)
def digest(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def norm(text):return re.sub(r'[^\w]','',text,flags=re.UNICODE)
def seal(d):
    require((d/'seal.json').exists(),'请先保存独立猜测或导入历史回答')
    for n,h in read(d/'seal.json').items():
        require(digest(d/n)==h,f'{n} 与保存时不同，请重新建立任务')
    return read(d/'record.json')
def lock(d,a):
    data=read(d/RAW);rec=read(a.record)
    for k in ('guess','reply','quote','reason','groups'):
        require(k in rec,'缺少 '+k)
    require(rec['quote'].strip() and rec['quote'] in rec['reply'],'引用必须逐字取自原回答')
    require(not rec['guess'] or rec['guess'] in rec['reply'],'首选必须在原回答中')
    require(not rec.get('prompt') or rec['prompt']==read(d/'input.json')['prompt'],'问题与输入不一致')
    rec['prompt']=read(d/'input.json')['prompt']; rec['mode']='import' if a.action=='produce' else 'blind'
    rec['model']=rec.get('model') or '未记录'
    rec['saved_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    prev=0
    for l,h in rec['groups']:
        require(prev<=l<h<=data['seconds']+.001,'分组时间应按顺序且不重叠');prev=h
    require(all(0<=s<=data['seconds'] for s in rec.get('replays',[])),'回放起点越界')
    require(len(rec.get('replays',[])) in [0,2],'提供两处回放时间或留空')
    n=len(norm(rec['guess']))
    require(sorted(rec.get('order',list(range(n))))==list(range(n)),'order 应为从零开始的位置排列')
    require(0<=rec.get('cover_frame',data['anchor'][0])<data['frames'],'封面帧越界')
    require(isinstance(rec.get('cover_frame',0),int),'封面帧必须为整数')
    require(all(isinstance(pair,dict) and all(isinstance(pair.get(key),str) for key in ('user','assistant')) for pair in rec.get('followups',[])),'后续对话应保留 user 和 assistant 原文')
    write(d/'record.json',rec)
    write(d/'seal.json',{f:digest(d/f) for f in ['record.json','input.json','source.mp4',RAW,'clean.wav']})
    (d/'02-真实问答记录.md').write_text(f"# 猜字记录\n\n{rec['mode']} · {rec['model']} · {rec['saved_utc']}\n\n## 用户\n\n{rec['prompt']}\n\n## AI 原回答\n\n{rec['reply']}\n",encoding='utf8')
    if rec.get('followups'):
        with (d/'02-真实问答记录.md').open('a',encoding='utf8') as out:
            for pair in rec['followups']:
                out.write(f"\n## 用户\n\n{pair['user']}\n\n## AI 后续回答\n\n{pair['assistant']}\n")
    (d/'01-猜字分析报告.md').write_text(f"# 书写分析\n\n原始信息 {data['original']}\n\n分析副本 {data['seconds']:.2f} 秒，{data['frames']} 帧。低匹配帧占 {data['low_match_ratio']:.1%}。\n\n## 观察到的声音段（秒）\n\n{data['events']}\n\n## 复核后的分组（秒）\n\n{rec['groups']}\n\n## 判断依据\n\n{rec['reason']}\n\n候选 {rec.get('candidates',[])}\n\n首选 {rec['guess'] or '无法判断'}\n\n笔尾位置包括抬笔和转腕。分组是估计，字形动画只作示意。\n",encoding='utf8')
    print(rec['reply'])
def verify(d,a):
    rec=seal(d)
    require(not (d/'result.json').exists(),'此任务已核对，请不要覆盖')
    ans=norm(a.answer);got=norm(rec['guess'])
    require(ans,'请提供非空答案')
    count=sum(u==v for u,v in zip(ans,got))
    label='一字不差' if got==ans else ('无法判断' if not got else ('部分猜中' if count else '未猜中'))
    out=dict(answer=a.answer,count=len(ans),guess=got,hits=count,status=label,photo=False)
    if a.photo:
        from PIL import Image,ImageOps
        with Image.open(a.photo) as im:
            im=ImageOps.exif_transpose(im).convert('RGB')
            if a.crop:
                l,t,r,b=map(int,a.crop.split(','))
                require(0<=l<r<=im.width and 0<=t<b<=im.height,'照片裁切框越界')
                im=im.crop((l,t,r,b))
            im.thumbnail((2304,1600));im.save(d/'answer.jpg',quality=98)
        out['photo']=True
    write(d/'result.json',out)
    with (d/'01-猜字分析报告.md').open('a',encoding='utf8') as f:
        f.write(f"\n## 核对结果\n\n{a.answer} · {label} · 同位置匹配 {count}/{len(ans)}\n")
    print(out)
def package(d):
    from PIL import Image
    item=seal(d);out=read(d/'result.json')
    paths=[]
    for i in range(1,10):
        fs=list(d.glob(f'{i:02d}-*'))
        require(len(fs)==1,f'第 {i} 项缺少或重复')
        p=fs[0];paths.append(p)
        if i in [6,7]:
            w,h=Image.open(p).size
            require((w*3==h*4 if i==6 else w*4==h*3),'封面宽高比错误')
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',paths[4]]))
    v=next(x for x in data['streams'] if x['codec_type']=='video')
    require((v['width'],v['height'])==(1920,1080) and v['avg_frame_rate']=='30/1' and float(data['format']['duration'])<60 and any(x['codec_type']=='audio' for x in data['streams']),'成片规格错误')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',paths[4],'-f','null','-'],check=True)
    with zipfile.ZipFile(d/'AI猜字挑战.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in paths+[d/'result.json',d/'record.json',d/'seal.json']:z.write(p,p.name)
    print(d/'AI猜字挑战.zip')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['guess','full','track','lock','produce','verify','preview','render','covers','pack'])
    p.add_argument('job',type=Path)
    for n in ('video','photo','record','chromium','strokes'):p.add_argument('--'+n,type=Path)
    for n in ('anchor','prompt','answer','crop'):p.add_argument('--'+n)
    p.add_argument('--radius',type=int,default=40)
    a=p.parse_args();d=a.job.resolve();ac=a.action
    if ac in ['guess','full']:
        require(a.video and not a.answer and not a.photo and not a.record,'盲猜只接受视频和问题')
        require(not d.exists() or not any(d.iterdir()),'指定新的空任务目录')
        inspect(a.video.resolve(),d)
        write(d/'input.json',{'prompt':a.prompt or CFG['prompt'],'mode':ac,'source_sha256':digest(a.video)})
        if a.anchor:analyse(d,a.anchor,a.radius)
    elif ac in ['track','lock','produce']:
        require(not (d/'seal.json').exists() and not (d/'result.json').exists(),'猜测已经保存')
        if ac=='track':analyse(d,a.anchor,a.radius)
        else:lock(d,a)
    elif ac=='verify':verify(d,a)
    elif ac=='pack':package(d)
    else:
        rec=seal(d);data=read(d/RAW);result=read(d/'result.json')
        from media import build
        build(ROOT,d,ac,CFG['video'],data,rec,result,a)
