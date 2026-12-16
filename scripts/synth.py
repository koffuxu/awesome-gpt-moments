# Original instrumental and UI effects. No captured handwriting in this layer.
import numpy as np
from scipy.io import wavfile as wav
from scipy import signal as sig
from pathlib import Path
rng=np.random.default_rng(748)
R=48000
def filt(a,f,kind='lowpass',order=3):
 return sig.sosfiltfilt(sig.butter(order,f,btype=kind,fs=R,output='sos'),a,axis=0)
score=np.zeros((round(R*51.5),2))
def tm(d):return np.arange(round(d*R))/R
def add(at,dat,pan=0,tar=score):
 s=round(at*R);end=min(s+len(dat),len(tar));dat=dat[:end-s]
 if dat.ndim==1:dat=dat[:,None]*np.sqrt([1-pan,1+pan])
 tar[s:end]+=dat
def env(t,a=.01,rel=.1):
 return np.clip(t/a,0,1)*np.clip((t[-1]-t)/rel,0,1)
def key(at,n,v=.1,dec=1,pan=0):
 t=tm(4*dec);ph=2*np.pi*t*440*2**((n-69)/12)
 q=sum(g*np.sin(k*ph*(1+.00015*k*k))*np.exp(-t/dec*(.9+k*.26)) for k,g in [(1,1),(2,.4),(3,.16),(4,.12),(6,.04)])
 q+=.16*np.sin(ph*1.0027)*np.exp(-t/dec)
 add(at,q*v*env(t,.006,.11),pan)
def pad(at,ch,d=4):
 t=tm(d+.8)
 for i,n in enumerate(ch):
  ph=2*np.pi*t*440*2**((n-69)/12)
  q=sum(np.sin(ph*rat+.27*np.sin(t*(1.7+i*.22)+i)+i)*v for rat,v in [(1,.6),(1.002,.28),(2,.19),(3,.075)])
  add(at,q*env(t,.7,1.2)*(.044 if i==0 else .019),(-1)**i*.56)
def whoosh(at,v=.04,d=.57):
 t=tm(d)
 n=filt(rng.normal(size=len(t)),[300,4200],'bandpass')
 add(at-.78*d,n*v*np.exp(-((t-.78*d)/(.17*d))**2),.24)
def impact(at,v=.12):
 t=tm(1.3)
 add(at,v*np.sin(6.283*(48.99*t-2*np.exp(-t*20)))*np.exp(-t*3.3)*env(t,.003,.16))
def tick(at,v=.04):
 t=tm(.066)
 add(at,v*env(t,.001,.01)*np.exp(-t*108)*(np.sin(6.28*t*1020)+.6*rng.normal(size=len(t))),rng.uniform(-.55,.55))
chords=[[38,50,57,60,65],[34,46,53,57,62],[41,48,53,60,64],[36,48,55,62,64],[31,43,50,58,65],[33,45,52,57,61]]
for bar,(a,chord) in enumerate([(0,0),(4,1),(8,2),(12,3),(16,0),(20,5),(28,0),(32,1),(36,4),(40,5),(44,1),(48,2)]):
 ch=chords[chord]
 pad(a,ch,4)
 if bar in [3,4,8,9,10,11]:
  pad(a,[ch[1],ch[2]+12,ch[3]+12,ch[4]+12],3.6)
 for j in range(16):
  tt=a+j*.25
  if j in [0,3,6,8,11,14]:
   m=ch[[0,3,6,8,11,14].index(j)%5]
   if j==0:m=ch[1]
   if j==3:m=ch[3]+12
   if j==8:m=ch[2]
   if j==14:m=ch[4]+12
   key(tt,m,.055 if j not in (0,3) else .076,.61 if j else 1.16,.35*(-1)**j)
  if (tt>3 and tt<14) or 19.6<tt<23.6 or 28<tt<35.4 or 43.5<tt<50:
   if j%4==0:impact(tt,.087 if j%8==0 else .048)
   if j%2==1:tick(tt,.018)
  if j in [0,6,10] and a>=28:key(tt,ch[0]+12,.041,.49,-.28)
for at in [2.99,7.88,10.92,13.83,14.64,19.46,23.72,30.95,35.43,43.5,47.43,48.88,51.26]:whoosh(at,.117,.68)
for at in (0,3.44,11,13.97,19.51,28,31,35.5,43.54,47.6,49.68):impact(at,.156)
def typefx(start,d,n):
 for i in range(n):
  a=start+d*(i+1)/n
  t=tm(.059);f=1240+rng.uniform(-190,290)
  q=rng.normal(size=len(t))*.8+np.sin(t*f*6.28)*.6+np.sin(t*f*.43*6.28)
  add(a,.064*q*np.exp(-t*122)*env(t,.001,.01),.14)
typefx(3.25,2.1,31)
for at in [5.48,6.02,6.33,6.94,7.56]:tick(at,.135)
typefx(9.28,1.38,18)
typefx(43.92,.76,7)
typefx(44.77,1.18,6)
for tt in [7.51,8.37,11,23.47,30.96,47.05,49.82]:
 tick(tt,.115)
 key(tt,81,.056,.24);key(tt+.083,88,.049,.19)
for i in range(4):
 key([31.4,32.1,32.95,33.26][i],62+[0,3,7,12][i],.068,.41)
 key(37.13+2*i,[74,77,81,86][i],.063,.48)
 key(49.68+.105*i,[65,72,76,81][i],.072,1.23)
for delay,amp in [(.206,.13),(.317,.085),(.404,.062),(.66,.045)]:
 k=round(delay*R);score[k:]+=score[:-k,::-1]*amp
score*=np.interp(tm(51.5),[0,2.55,2.9,13.7,14.1,19.31,19.6,23.7,24,28,28.07,35.2,35.5,43.34,43.5,47,49.7,50.7,51.5],[.56,.62,1.1,1.14,.48,.47,1.02,1,0,0,1.0,1,.48,.48,1,1.04,1.15,.86,0])[:,None]
assert not score[24*R:28*R].any()
wav.write(str(Path(__file__).resolve().parents[1]/"assets/sfx/bed.wav"),R,np.int16(np.clip(score,-1,1)*32767))
