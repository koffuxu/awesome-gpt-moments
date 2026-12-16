"""Measurements only. The caller supplies an anchor after viewing the contact sheet."""
import subprocess as sp, json, cv2 as cv, numpy as np
from scipy import signal as sig, ndimage as nd
from scipy.io import wavfile
from pathlib import Path
cv.setNumThreads(1)
R=48000
def run(*args):
    sp.run([str(x) for x in args],check=True)
def write(p,d):
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):
    return json.loads(p.read_text(encoding='utf8'))
def inspect(v,d):
    d.mkdir(parents=True,exist_ok=True)
    source=json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',v]))
    vs=next(s for s in source['streams'] if s['codec_type']=='video')
    audio=next((s for s in source['streams'] if s['codec_type']=='audio'),None)
    run('ffmpeg','-v','error','-y','-i',v,'-map','0:v:0','-vf',"fps=30,scale='trunc(min(960,iw)/2)*2':-2,setsar=1",'-an','-c:v','libx264','-crf','15','-pix_fmt','yuv420p',d/'source.mp4')
    cap=cv.VideoCapture(str(d/'source.mp4'));N=int(cap.get(7))
    if N<3:raise ValueError('视频有效帧不足')
    meta=dict(width=int(cap.get(3)),height=int(cap.get(4)),frames=N,seconds=N/30,
              original={'size':[vs['width'],vs['height']],'fps':vs['avg_frame_rate'],'frames':vs.get('nb_frames'),'audio_rate':audio.get('sample_rate') if audio else None})
    write(d/'meta.json',meta)
    sheets=[]
    for i in np.linspace(0,N-2,9).astype(int):
        cap.set(1,int(i));ok,f=cap.read()
        if not ok:raise ValueError('视频解码失败')
        f=cv.resize(f,(420,round(420*f.shape[0]/f.shape[1])))
        cv.rectangle(f,(0,0),(121,32),(30,34,50),-1)
        cv.putText(f,'#'+str(i),(5,24),0,.7,(255,255,255),2,cv.LINE_AA)
        sheets.append(f)
    cap.release()
    cv.imwrite(str(d/'contact.jpg'),np.vstack([np.hstack(sheets[i:i+3]) for i in range(0,9,3)]))
    if audio:
        run('ffmpeg','-v','error','-y','-i',v,'-map','0:a:0','-af','aresample=48000:async=1:first_pts=0','-ac','1','-ar',R,'-t',N/30,d/'raw.wav')
    print(json.dumps(meta,ensure_ascii=False))
def sounds(d,meta):
    n=meta['frames']*1600
    y=np.zeros(n)
    if meta['original']['audio_rate']:
        x=wavfile.read(d/'raw.wav')[1].astype(float)/32768
        y[:min(n,len(x))]=x[:n]
    x=sig.sosfiltfilt(sig.butter(4,[155,10700],fs=R,btype='bandpass',output='sos'),y)
    f,t,z=sig.stft(x,R,nperseg=1440,noverlap=1080)
    bg=np.percentile(abs(z),23,axis=1)
    mask=nd.gaussian_filter(np.clip(1-2*bg[:,None]**2/(abs(z)**2+1e-15),.08,1),(1.4,2))
    y=sig.istft(z*mask,R,nperseg=1440,noverlap=1080)[1][:n]
    y=.88*np.tanh(y*min(100,.42/max(np.percentile(abs(y),99.5),1e-6)))
    wavfile.write(d/'clean.wav',R,(y*32767).astype('int16'))
    level=20*np.log10(np.sqrt((y.reshape(-1,1600)**2).mean(1))+1e-7)
    threshold=max(np.percentile(level,25)+7,np.percentile(level,99)-21,-61)
    live=nd.binary_closing(level>threshold,iterations=1)
    events=[(s.start,s.stop) for s, in nd.find_objects(nd.label(live)[0]) if s.stop-s.start>=2]
    return level,events
def analyse(d,anchor,radius):
    info=read(d/'meta.json')
    i,x,y=map(int,anchor.split(','))
    cap=cv.VideoCapture(str(d/'source.mp4'))
    if not 0<=i<info['frames']: raise ValueError('锚帧越界')
    cap.set(1,i);raw=cap.read()[1];g=cv.cvtColor(raw,cv.COLOR_BGR2GRAY)
    H,W=g.shape;r=max(8,min(radius,x,y,W-1-x,H-1-y))
    if min(x,y,W-1-x,H-1-y)<r:raise ValueError('笔尾坐标越界')
    ref=g[y-r:y+r,x-r:x+r]
    if ref.std()<4:raise ValueError('锚区缺少纹理，请让选区覆盖笔尾边缘')
    cap.set(1,0);q=[]; contact=[];last=None
    for j in range(info['frames']):
        ok,f=cap.read()
        if not ok: raise ValueError('视频截断')
        z=cv.cvtColor(f,cv.COLOR_BGR2GRAY)
        def best(z):
            a,b,c,(u,v)=cv.minMaxLoc(cv.matchTemplate(z,ref,cv.TM_CCOEFF_NORMED))
            return u+r,v+r,float(b)
        if last and j!=i:
            a,b=last;pad=max(90,r*3);l=max(a-pad,0);t=max(b-pad,0)
            u,v,k=best(z[t:b+pad,l:a+pad]);u+=l;v+=t
            if k<.52:u,v,k=best(z)
        else:u,v,k=best(z)
        if j==i:u,v,k=x,y,1
        last=(u,v) if k>.5 else None
        q.append([u,v,round(k,3)])
        if j in set(np.linspace(0,info['frames']-2,9).astype(int)):
            cv.circle(f,(u,v),int(r*.67),(0,215,255),3)
            contact.append(cv.resize(f,(400,round(400*H/W))))
    cap.release()
    if len(contact)==9:cv.imwrite(str(d/'check.jpg'),np.vstack([np.hstack(contact[k:k+3]) for k in range(0,9,3)]))
    q=np.array(q);level,events=sounds(d,info)
    speed=np.linalg.norm(np.diff(nd.gaussian_filter1d(q[:,:2],.8,axis=0),axis=0),axis=1)
    groups=[]
    for a,b in events:
        prev=groups[-1][1] if groups else 0
        if not groups or a-prev>=13 or (a-prev>=5 and max(speed[max(0,prev-2):a+1],default=0)>max(W*.009,np.percentile(speed,95))):
            groups.append([a,b])
        else:groups[-1][1]=b
    sec=lambda ranges:[[round(a/30,3),round(b/30,3)] for a,b in ranges]
    data=dict(**info,anchor=[i,x,y],radius=r,track_xy_score=q.tolist(),dbfs=np.round(level,1).tolist(),events=sec(events),candidates=sec(groups),
              low_match_ratio=round(float(np.mean(q[:,2]<.55)),3))
    write(d/'09-分析原始数据.json',data)
    plots(d,data,groups)
    print(json.dumps({k:data[k] for k in ('low_match_ratio','events','candidates')},ensure_ascii=False))
def plots(d,data,groups):
    q=np.asarray(data['track_xy_score']);a=np.asarray(data['dbfs']);n=len(q)
    canvas=np.full((660,1500,3),250,np.uint8)
    for k,(name,v) in enumerate([('Tail X (px)',q[:,0]),('Tail Y (px)',q[:,1]),('Audio (dBFS)',a)]):
        top=62+199*k
        for x in range(11):
            u=60+x*138;cv.line(canvas,(u,top),(u,top+145),(218,222,229),1)
            if k==2:cv.putText(canvas,'%.2fs'%(x*data['seconds']/10),(u-25,644),0,.54,(68,70,78),1,16)
        for l,r in groups:cv.rectangle(canvas,(60+int(1380*l/n),top),(60+int(1380*r/n),top+145),(247,232,216),-1)
        tr=np.stack([np.linspace(60,1440,n),top+142-139*(v-v.min())/max(1,np.ptp(v))],1).astype('int32')
        cv.polylines(canvas,[tr],False,(221,91,35),2,16)
        cv.putText(canvas,name,(56,top-10),0,.87,(45,52,65),2,16)
    cv.imwrite(str(d/'04-声音分析图.png'),canvas)
    canvas=np.full((700,1400,3),251,np.uint8)
    xy=q[:,:2];pts=((xy-xy.min(0))*min([1250,535]/np.maximum(np.ptp(xy,0),1))+[75,94]).astype('int32')
    for j in range(1,n):
        if min(q[j-1,2],q[j,2])>.55:cv.line(canvas,pts[j-1],pts[j],(230-int(180*j/n),95,30+int(196*j/n)),3,16)
    cv.putText(canvas,'PEN TAIL   /   BLUE to RED   /   Includes lifts',(55,54),0,.93,(58,53,42),2,16)
    cv.imwrite(str(d/'03-笔尾轨迹图.png'),canvas)
