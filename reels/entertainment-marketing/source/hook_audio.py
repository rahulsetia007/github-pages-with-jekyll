import json,sys,numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
src=sys.argv[1]; sr=48000; END=6.6; N=int(END*sr); t=np.arange(N)/sr; rng=np.random.default_rng(3)
D=json.load(open(src+'/segs.json')); S={s['key']:s for s in D['segs']}
bp=lambda x,a,b:sosfilt(butter(2,[a,b],'bandpass',fs=sr,output='sos'),x)
def place(buf,sig,at,g=1):
    i=int(at*sr); n=min(len(sig),N-i); buf[i:i+n]+=sig[:n]*g
sfx=np.zeros(N); mus=np.zeros(N)
# 1 record scratch at 0 (pitch swoop on filtered noise)
L=int(.45*sr); et=np.arange(L)/sr; f=900+700*np.sin(2*np.pi*4.5*et)
x=rng.standard_normal(L); sc=np.zeros(L)
for j in range(12):
    a,b=j*L//12,(j+1)*L//12; fc=f[(a+b)//2]; sc[a:b]=bp(x,fc*.7,fc*1.4)[a:b]
sc*=np.exp(-et*3); place(sfx,sc/np.abs(sc).max(),0,.8)
# 2 sub drop under the hook
L=int(1.0*sr); et=np.arange(L)/sr
place(sfx,np.sin(2*np.pi*(40*et+90*(1-np.exp(-et*20))/20))*np.exp(-et*4),0.02,.9)
# 3 "nope" buzzer (game-show wrong answer) when the hand pushes the ad
L=int(.55*sr); et=np.arange(L)/sr
bz=(np.sign(np.sin(2*np.pi*110*et))+np.sign(np.sin(2*np.pi*116*et)))*.5*np.minimum(1,(.55-et)/.08)
place(sfx,bp(bz,80,2500),1.05,.45)
# 4 swipe whoosh as the ad flies off
L=int(.4*sr); et=np.arange(L)/sr; x=rng.standard_normal(L); w=np.zeros(L)
for j in range(10):
    a,b=j*L//10,(j+1)*L//10; fc=600*2**(j/10*3); w[a:b]=bp(x,fc*.7,fc*1.5)[a:b]
place(sfx,w*np.sin(np.pi*et/.4)**2/np.abs(w).max(),1.55,.7)
# 5 rising tension (0.3s silence gap) then beat DROP on p2
drop=S['p2']['start']
L=int(1.0*sr); et=np.arange(L)/sr; r=bp(rng.standard_normal(L),1500,6000)*(et/1.0)**2
place(sfx,r/np.abs(r).max(),drop-1.05,.35)
kl=int(.3*sr); kt=np.arange(kl)/sr; kick=np.sin(2*np.pi*(48*kt+90*(1-np.exp(-kt*30))/30))*np.exp(-kt*10)
hat=bp(rng.standard_normal(int(.04*sr)),7000,15000)*np.exp(-np.arange(int(.04*sr))/sr*110)
beat=.5
for b in range(int((END-drop)/beat)+1):
    bt=drop+b*beat; place(mus,kick,bt,1); place(mus,hat,bt+.25,.25)
L=int(1.2*sr); et=np.arange(L)/sr
place(sfx,np.sin(2*np.pi*(36*et+70*(1-np.exp(-et*22))/22))*np.exp(-et*3.5),drop,1)  # impact
place(sfx,bp(rng.standard_normal(L),3000,12000)*np.exp(-et*4),drop,.25)  # crash
v,vsr=sf.read(src+'/voice.wav'); v=resample_poly(v,2,1) if vsr==24000 else v
voice=np.zeros(N); voice[:]=v[:N]; voice/=np.abs(voice).max(); voice=np.tanh(voice*2.4)/np.tanh(2.4)
mix=voice+sfx*.45+mus*.22; mix=mix/np.abs(mix).max()*.93
sf.write('hook.wav',np.stack([mix,mix],1).astype(np.float32),sr); print('ok')
