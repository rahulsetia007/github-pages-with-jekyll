# Hook sound: tension riser under the green screen clip -> short silence -> climax hit on the green wipe -> beat + voice.
import json,numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
sr=48000; HOOK=2.8; OFF=3.1; END=8.4; N=int(END*sr); rng=np.random.default_rng(3)
bp=lambda x,a,b:sosfilt(butter(2,[a,b],'bandpass',fs=sr,output='sos'),x)
def place(buf,sig,at,g=1):
    i=int(at*sr); n=min(len(sig),N-i); buf[i:i+n]+=sig[:n]*g
def midi(m): return 440*2**((m-69)/12)
sfx=np.zeros(N); mus=np.zeros(N)
# riser: pitch climbs + noise sweep + accelerating ticks, all building to the hit
L=int((HOOK-.12)*sr); et=np.arange(L)/sr; T=L/sr; g=(et/T)**2
f=110*2**(et/T*3); ph=2*np.pi*np.cumsum(f)/sr
place(sfx,(np.sin(ph)+.5*np.sin(2*ph)+.3*np.sign(np.sin(ph*1.003)))*g*.5,0)
nz=rng.standard_normal(L); sw=np.zeros(L)
for j in range(16):
    a,b=j*L//16,(j+1)*L//16; fc=400*2**(j/16*4); sw[a:b]=bp(nz,fc*.7,fc*1.4)[a:b]
place(sfx,sw/np.abs(sw).max()*g*.6,0)
k=0.0; gap=.32
while k<HOOK-.2:
    l=int(.05*sr); tt=np.arange(l)/sr; place(sfx,np.sin(2*np.pi*(1800+k*500)*tt)*np.exp(-tt*70),k,.25+.3*k/HOOK); k+=gap; gap=max(.07,gap*.82)
# card flies off on the hand push
L=int(.35*sr); et=np.arange(L)/sr; x=rng.standard_normal(L); w=np.zeros(L)
for j in range(10):
    a,b=j*L//10,(j+1)*L//10; fc=700*2**(j/10*3); w[a:b]=bp(x,fc*.7,fc*1.5)[a:b]
place(sfx,w*np.sin(np.pi*et/.35)**2/np.abs(w).max(),1.45,.5)
# CLIMAX on the wipe: sub boom + punchy kick + crash + reverse-style tail
L=int(2.0*sr); et=np.arange(L)/sr
place(sfx,np.sin(2*np.pi*(34*et+120*(1-np.exp(-et*18))/18))*np.exp(-et*2.2),HOOK,1.3)
place(sfx,bp(rng.standard_normal(L),2500,14000)*np.exp(-et*2.5),HOOK,.5)
place(sfx,np.tanh(4*np.sin(2*np.pi*(60*et+200*(1-np.exp(-et*40))/40))*np.exp(-et*14)),HOOK,.6)
L=int(.5*sr); et=np.arange(L)/sr; x=rng.standard_normal(L); w=np.zeros(L)
for j in range(10):
    a,b=j*L//10,(j+1)*L//10; fc=6000*2**(-j/10*3); w[a:b]=bp(x,fc*.7,fc*1.4)[a:b]
place(sfx,w*np.exp(-et*5)/np.abs(w).max(),HOOK,.4)   # whoosh down with the green wipe
# beat starts right after the hit (same 120 bpm house groove)
kl=int(.3*sr); kt=np.arange(kl)/sr; kick=np.sin(2*np.pi*(48*kt+90*(1-np.exp(-kt*30))/30))*np.exp(-kt*10)
hat=bp(rng.standard_normal(int(.04*sr)),7000,15000)*np.exp(-np.arange(int(.04*sr))/sr*110)
for b in range(40):
    bt=HOOK+.5+b*.5
    if bt>=END: break
    place(mus,kick,bt,.9); place(mus,hat,bt+.25,.2)
    l=int(.45*sr); tt=np.arange(l)/sr; place(mus,np.sin(2*np.pi*midi([45,41,48,43][(b//4)%4])*tt)*np.exp(-tt*5),bt,.5)
v,vsr=sf.read('voice.wav'); v=resample_poly(v,2,1) if vsr==24000 else v
voice=np.zeros(N); n=min(len(v),N-int(OFF*sr)); voice[int(OFF*sr):int(OFF*sr)+n]=v[:n]
voice/=np.abs(voice).max(); voice=voice+.3*bp(voice,2500,5000); voice/=np.abs(voice).max(); voice=np.tanh(voice*2.4)/np.tanh(2.4)
mix=voice+sfx*.5+mus*.15; mix=mix/np.abs(mix).max()*.93
sf.write('hook.wav',np.stack([mix,mix],1).astype(np.float32),sr); print('ok')
