import numpy as np, json, base64, os, shutil, subprocess as sp, cv2 as cv
from pathlib import Path
from scipy.io import wavfile
from scipy import signal
from analysis import R,run,read,write
def decode(path):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',path,'-vn','-f','f32le','-ac','2','-ar',str(R),'-']),'float32').reshape(-1,2)
def sound(root,d,job):
    y=wavfile.read(d/'clean.wav')[1].astype(float)/32768
    track=np.zeros((int(59.5*R),2));idx=int(51.5*R)
    bed=decode(root/'assets/sfx/bed.m4a')
    track[:idx]=bed[:idx]
    track[24*R:28*R]=0
    def mix(at,start,seconds,vol,stretch=None):
        src=y[round(R*start):round(R*(start+seconds))]
        if not len(src):return
        if stretch:src=signal.resample(src,round(R*stretch))
        n=len(src);i=round(R*at);env=np.minimum(1,np.minimum(np.arange(n),np.arange(n)[::-1])/500)
        track[i:i+n]+=(vol*env*src)[:,None]
    for a,b,l in [(0,job['first'],3.19),(14,job['first'],5.5)]:mix(a,b,l,.75)
    for i,s in enumerate(job['replay']):mix(24+2*i,s,2,.98)
    order=job['order']
    for j,i in enumerate(order):
        if i<len(job['groups']):
            l,h=job['groups'][i];mix(35.5+8*j/len(order),l,h-l,.56,8/len(order))
    track[:idx]=.95*np.tanh(1.91*track[:idx])
    tail=decode(root/'assets/outro/agi.mp4')
    track[idx:]=tail[:8*R]
    wavfile.write(d/'mix.wav',R,np.int16(np.clip(track,-1,1)*32767))
def covers(d,job,cfg,fr):
    # Export real frame and a deterministic brief for the host's image tool.
    shutil.copy(fr/f"{job['cover']}.jpg",d/'cover-source.jpg')
    count=job['answer_count']
    write(d/'covers.json',dict(lines=cfg['cover_lines'],count=count,slots=['?']*count,
          outputs=['06-横版封面.png','07-竖版封面.png'],ratios=['4:3','3:4']))
def build(root,d,mode,cfg,a,rec,res,args):
    from playwright.sync_api import sync_playwright
    if not cfg['send_after_selection']:raise ValueError('必须先选模型和思考模式再发送')
    tracks=np.array(a['track_xy_score']);n=len(tracks);duration=n/30
    groups=rec['groups'];first=max(0,min((groups[0][0] if groups else 0)-.3,duration-5.5))
    candidates=[s for s in groups if s[1]-s[0]>.08] or a['events'] or [[0,duration]]
    starts=rec.get('replays') or [candidates[0][0]-.25,candidates[-1][0]-.3]
    replay=[round(max(0,min(x,duration-2))*30)/30 for x in starts]
    gaps=[(u[1],v[0]) for u,v in zip(groups,groups[1:]) if v[0]>u[1]]
    dx=np.abs(tracks[5:,0]-tracks[:-5,0]);valid=(tracks[:-5,2]>.55)&(tracks[5:,2]>.55)
    j=int(np.argmax(dx*valid)) if len(dx) else 0
    guess=list(res['guess']);order=rec.get('order',list(range(len(guess))))
    chars={}
    for ch in guess:
        for folder in [args.strokes,root/'node_modules/hanzi-writer-data',root/'assets/strokes']:
            if folder and (folder/f'{ch}.json').is_file():
                chars[ch]=read(folder/f'{ch}.json')['medians'];break
    y=wavfile.read(d/'clean.wav')[1].astype(float)/32768
    snd=np.max(abs(y.reshape(-1,80)),1)
    fc=a['original']['frames']
    job=dict(model=cfg['display_model'],thinking=cfg['display_thinking'],question=rec['prompt'],quote=rec['quote'].replace('**',''),
             guess=guess,answer=res['answer'],hits=res['hits'],label=res['status'],n=n,duration=duration,groups=groups,order=order,
             width=a['width'],height=a['height'],radius=a['radius'],replay=replay,first=first,photo=res['photo'],notes=rec.get('notes',[]),
             characters=chars,audio=bool(snd.max()>.001),count=int(fc or n),unit='帧' if fc else '分析帧',gap=max(gaps,key=lambda v:v[1]-v[0],default=None),
             frameLabel=str(fc or n)+(' 帧' if fc else ' 分析帧'),size=' × '.join(map(str,a['original']['size'])),move=[j/30,min(j+5,n-1)/30],
             answer_count=res['count'],cover=int(rec.get('cover_frame',a['anchor'][0])))
    if rec.get('prompt_excerpt') and rec['prompt_excerpt'] in rec['prompt']:job['question']=rec['prompt_excerpt']
    if len(job['question'])>90 or len(job['quote'])>50:
        raise ValueError('为避免截字，长问题请设置 prompt_excerpt 为原文中的短句，quote 不超过 50 字。')
    fr=d/'raw';fr.mkdir(exist_ok=True)
    if not (fr/f'{n-1}.jpg').exists():
        run('ffmpeg','-v','error','-y','-i',d/'source.mp4','-start_number',0,'-q:v',1,fr/'%d.jpg')
    covers(d,job,cfg,fr)
    if mode=='covers':return
    shutil.copy(root/'assets/mark.svg',d/'mark.svg')
    shutil.copy(root/'templates/movie.html',d/'movie.html')
    (d/'data.js').write_text('const job='+json.dumps(job)+', tracks='+json.dumps(tracks.tolist())+', snd='+json.dumps(snd.round(6).tolist())+';',encoding='utf8')
    write(d/'storyboard.json',job)
    exe=args.chromium or os.environ.get('CHROMIUM_PATH')
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=str(exe) if exe else None)
        pg=b.new_page(viewport={'width':1920,'height':1080})
        pg.goto((d/'movie.html').as_uri())
        cd=pg.context.new_cdp_session(pg)
        def snap(i):
            pg.evaluate('i=>output(i)',i)
            return base64.b64decode(cd.send('Page.captureScreenshot',{'format':'jpeg','quality':97,'optimizeForSpeed':True})['data'])
        if mode=='preview':
            for i in [37,163,173,188,199,218,229,287,369,491,679,747,805,892,1034,1153,1280,1401,1512]:
                (d/f'preview-{i:04d}.jpg').write_bytes(snap(i))
            b.close();return
        sound(root,d,job)
        cmd=['ffmpeg','-y','-v','error','-f','image2pipe','-c:v','mjpeg','-framerate','30','-i','-','-i',root/'assets/outro/agi.mp4','-i',d/'mix.wav',
             '-filter_complex','[0:v]scale=1920:1080:in_range=full:out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p,setpts=PTS-STARTPTS[body];[1:v]fps=30,setsar=1,format=yuv420p,setpts=PTS-STARTPTS[tail];[body][tail]concat=n=2:v=1:a=0[v]',
             '-map','[v]','-map','2:a','-r','30','-t','59.5','-c:v','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-colorspace','bt709','-c:a','aac','-b:a','224k','-movflags','+faststart',d/'rendering.mp4']
        with sp.Popen(cmd,stdin=sp.PIPE) as proc:
            for i in range(1545):proc.stdin.write(snap(i))
            proc.stdin.close()
            if proc.wait():raise RuntimeError('编码失败')
        b.close()
    (d/'rendering.mp4').replace(d/'05-视频成片.mp4')
