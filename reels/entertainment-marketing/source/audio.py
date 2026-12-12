# Voice + original music bed (ducked) + SFX. Writes mix.wav. Final loudness set to -14 LUFS at mux.
import json, numpy as np, soundfile as sf
from scipy.signal import lfilter, butter, sosfilt, resample_poly
D = json.load(open('segs.json')); HOOK = 2.8; OFF = D.get('voice_offset', 3.1); S = {s['key']: s for s in D['segs']}; ORDER = [s['key'] for s in D['segs']]
sr = 48000; END = D['segs'][-1]['start'] + D['segs'][-1]['dur'] + 0.9
N = int(END * sr); t = np.arange(N) / sr; rng = np.random.default_rng(6)
def hp(x, f): return sosfilt(butter(2, f, 'highpass', fs=sr, output='sos'), x)
def lp(x, f): return sosfilt(butter(2, f, 'lowpass', fs=sr, output='sos'), x)
def place(buf, sig, at, g=1.0):
    i = int(at * sr)
    if i < 0: sig = sig[-i:]; i = 0
    if i >= N: return
    n = min(len(sig), N - i); buf[i:i + n] += sig[:n] * g
def midi(m): return 440 * 2 ** ((m - 69) / 12)
# music: minimal techy groove, 120 bpm
BPM = 120; beat = 60 / BPM; bar = 4 * beat; music = np.zeros(N); side = np.ones(N)
kl = int(.3 * sr); kt = np.arange(kl) / sr
kick = np.sin(2 * np.pi * (48 * kt + 90 * (1 - np.exp(-kt * 30)) / 30)) * np.exp(-kt * 10)
hat = hp(rng.standard_normal(int(.04 * sr)), 8000) * np.exp(-np.arange(int(.04 * sr)) / sr * 110)
snap = hp(rng.standard_normal(int(.12 * sr)), 1500) * np.exp(-np.arange(int(.12 * sr)) / sr * 35)
for b in range(int(END / beat) + 1):
    bt = b * beat; place(music, kick, bt, .85)
    i = int(bt * sr); n = min(int(.25 * sr), N - i)
    if n > 0: side[i:i + n] = np.minimum(side[i:i + n], 1 - .6 * np.exp(-np.arange(n) / sr * 12))
    if b % 2 == 1: place(music, snap, bt, .25)
    for q in (.5, .75): place(music, hat, bt + beat * q, .12 if q == .5 else .06)
prog = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]; bass = [45, 41, 48, 43]
pad = np.zeros(N); bl = np.zeros(N); arp = np.zeros(N)
for k in range(int(END / bar) + 1):
    a = k * bar; i0 = int(a * sr); i1 = min(N, int((a + bar) * sr))
    if i0 >= N: break
    tt = t[i0:i1] - a; env = np.minimum(1, tt / .1) * np.minimum(1, (bar - tt) / .15)
    pad[i0:i1] += sum((2 * ((midi(m) * tt * (1 + d)) % 1) - 1) for m in prog[k % 4] for d in (0, .005)) * env / 6
    for e in range(8):
        j0 = i0 + int(e * beat / 2 * sr); j1 = min(i1, j0 + int(beat / 2 * .8 * sr))
        if j0 >= N: break
        et = np.arange(j1 - j0) / sr; bl[j0:j1] += np.sin(2 * np.pi * midi(bass[k % 4]) * et) * np.exp(-et * 6)
    for s16 in range(16):
        if s16 % 3: continue
        m = prog[k % 4][(s16 // 3) % 3] + 24; l = int(.18 * sr); et = np.arange(l) / sr
        place(arp, np.sign(np.sin(2 * np.pi * midi(m) * et)) * np.exp(-et * 22) * .5, a + s16 * beat / 4, .14)
pad = lp(pad, 1600); arp = lp(arp, 4500)
music = music + (pad * .5 + bl * .55 + arp) * side; music /= np.max(np.abs(music))
# sfx
sfx = np.zeros(N)
def wt(seg, pre, n=0):
    ws = [w['s'] for w in S[seg]['words'] if w['w'].startswith(pre)]
    return ws[n] if len(ws) > n else None
def tick(at, f=1500, g=.25):
    if at is None: return
    l = int(.06 * sr); et = np.arange(l) / sr; place(sfx, np.sin(2 * np.pi * f * et) * np.exp(-et * 60), at, g)
def bpf(x, a, b): return sosfilt(butter(2, [a, b], 'bandpass', fs=sr, output='sos'), x)
def whoosh(at, g=.35, up=True, dur=.45):
    if at is None: return
    l = int(dur * sr); et = np.arange(l) / sr; x = rng.standard_normal(l); out = np.zeros(l); C = 9
    for j in range(C):
        a0 = j * l // C; a1 = (j + 1) * l // C; f = 500 * 2 ** ((j if up else C - j) / C * 2.5)
        out[a0:a1] = bpf(x, f * .7, f * 1.5)[a0:a1]
    place(sfx, out * np.sin(np.pi * et / dur) ** 2 / np.max(np.abs(out)), at, g)
def sub(at, g=.18, f0=55):
    if at is None: return
    hl = int(.3 * sr); ht = np.arange(hl) / sr
    place(sfx, np.sin(2 * np.pi * (f0 * ht + 30 * (1 - np.exp(-ht * 30)) / 30)) * np.exp(-ht * 10), at, g)
hl2 = int(.5 * sr); ht2 = np.arange(hl2) / sr
thud = np.sin(2 * np.pi * (60 * ht2 + 60 * (1 - np.exp(-ht2 * 25)) / 25)) * np.exp(-ht2 * 8)
def coin(at, g=.18):
    if at is None: return
    l = int(.35 * sr); et = np.arange(l) / sr
    place(sfx, (np.sin(2 * np.pi * 2637 * et) + .6 * np.sin(2 * np.pi * 3520 * et) + .3 * np.sin(2 * np.pi * 5274 * et)) * np.exp(-et * 14), at, g)
def tone(at, m, g=.2, d=.35):
    if at is None: return
    l = int(d * sr); et = np.arange(l) / sr; place(sfx, (np.sin(2 * np.pi * midi(m) * et) + .3 * np.sin(4 * np.pi * midi(m) * et)) * np.exp(-et * 7), at, g)
def buzz(at, g=.25):
    l = int(.4 * sr); et = np.arange(l) / sr
    bz = (np.sign(np.sin(2 * np.pi * 110 * et)) + np.sign(np.sin(2 * np.pi * 116 * et))) * .5 * np.minimum(1, (.4 - et) / .08)
    place(sfx, bpf(bz, 80, 2500), at, g)

# HOOK (0-2.8s): tension riser + card whoosh, then the climax hit on the green wipe (as approved in hook_audio.py)
L = int((HOOK - .12) * sr); et = np.arange(L) / sr; T = L / sr; gg = (et / T) ** 2
f = 110 * 2 ** (et / T * 3); ph = 2 * np.pi * np.cumsum(f) / sr
place(sfx, (np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sign(np.sin(ph * 1.003))) * gg * .5, 0)
nz = rng.standard_normal(L); sw = np.zeros(L)
for j in range(16):
    a, b = j * L // 16, (j + 1) * L // 16; fc = 400 * 2 ** (j / 16 * 4); sw[a:b] = bpf(nz, fc * .7, fc * 1.4)[a:b]
place(sfx, sw / np.abs(sw).max() * gg * .6, 0)
k = 0.0; gap = .32
while k < HOOK - .2:
    l = int(.05 * sr); tt = np.arange(l) / sr; place(sfx, np.sin(2 * np.pi * (1800 + k * 500) * tt) * np.exp(-tt * 70), k, .25 + .3 * k / HOOK); k += gap; gap = max(.07, gap * .82)
L = int(.35 * sr); et = np.arange(L) / sr; x = rng.standard_normal(L); w = np.zeros(L)
for j in range(10):
    a, b = j * L // 10, (j + 1) * L // 10; fc = 700 * 2 ** (j / 10 * 3); w[a:b] = bpf(x, fc * .7, fc * 1.5)[a:b]
place(sfx, w * np.sin(np.pi * et / .35) ** 2 / np.abs(w).max(), 1.45, .5)
L = int(2.0 * sr); et = np.arange(L) / sr
place(sfx, np.sin(2 * np.pi * (34 * et + 120 * (1 - np.exp(-et * 18)) / 18)) * np.exp(-et * 2.2), HOOK, 1.3)
place(sfx, bpf(rng.standard_normal(L), 2500, 14000) * np.exp(-et * 2.5), HOOK, .5)
place(sfx, np.tanh(4 * np.sin(2 * np.pi * (60 * et + 200 * (1 - np.exp(-et * 40)) / 40)) * np.exp(-et * 14)), HOOK, .6)
L = int(.5 * sr); et = np.arange(L) / sr; x = rng.standard_normal(L); w = np.zeros(L)
for j in range(10):
    a, b = j * L // 10, (j + 1) * L // 10; fc = 6000 * 2 ** (-j / 10 * 3); w[a:b] = bpf(x, fc * .7, fc * 1.4)[a:b]
place(sfx, w * np.exp(-et * 5) / np.abs(w).max(), HOOK, .4)

# scene changes
for kk in ['k1', 'f0', 'f1a', 'y1', 'r1', 'c1']:
    b = S[kk]['start'] - .12; whoosh(b - .25); sub(b)
# PAIN: thumb flick, app icons, sales pitch, red X
whoosh(wt('p1', 'scroll'), .4, True, .5)
for i in range(12): tick(S['p2']['start'] + i * .04, 1900 + i * 60, .07)
tick(wt('p2', 'sales') - .15, 1200, .2)
place(sfx, thud, wt('p2', 'pitch'), .35); buzz(wt('p2', 'pitch'), .22)
# POKE: sign, the show, crowd gathering, hat, coins
place(sfx, thud, wt('k1', 'sign') - .2, .25)
sh = wt('k2', 'show')
for i in range(12): tick(sh + i * .1, 1500 + i * 80, .09)
tone(wt('k2', 'hat') - .1, 79, .2); tone(wt('k2', 'hat'), 84, .15)
ca = wt('k2', 'happy') - .3
for i in range(6): coin(ca + i * .16 + .4, .16)
# FIX intro: strike the ad, TikTok card lights, the 3 steps
whoosh(wt('f0', 'Don') + .3, .2, False, .3)
tone(wt('f0', 'TikToks'), 76, .2); tone(wt('f0', 'TikToks') + .1, 83, .15)
for i in range(3): tick(wt('f0', 'three') - .2 + i * .15, 2400 + i * 300, .22)
# steps
place(sfx, thud, wt('f1a', 'logo'), .25)
for p in ['surprising', 'funny', 'recognize']: tick(wt('f1b', p) - .1, 2600, .22)
for p in ['problem', 'struggle', 'fix']: tick(wt('f2b', p) - .05, 2200, .22); tick(wt('f2b', p), 2900, .14)
tone(wt('f3a', 'end') - .15, 79, .2)
whoosh(wt('f3b', 'One') - .1, .2, True, .35)
tone(wt('f3b', 'hear'), 84, .25); tone(wt('f3b', 'hear') + .12, 88, .2)
# PAYOFF: three rising tones, coins, a jingle on the smile
for p, m in [('stop', 72), ('watch', 76), ('buy', 79)]: tone(wt('y1', p), m, .25, .5)
for i in range(3): coin(wt('y1', 'buy') + .15 + i * .12, .15)
sm = wt('y1', 'smile') - .3
for i, m in enumerate([72, 76, 79, 84]): tone(sm + i * .12, m, .18, .4)
# RECAP
for p in ['show', 'story', 'last']:
    c = wt('r1', p)
    if c: tick(c, 2600, .22); tick(c + .06, 3300, .16)
# CTA: Follow tap
tick(S['c1']['start'] - .12 + 2.4, 2200, .35)

# music: silent through the hook, in after the hit, short drop-out before "Here's how", back with a hit
mgate = np.ones(N); i0 = int((HOOK + .5) * sr); mgate[:i0] = 0
ramp = int(.15 * sr); mgate[i0:i0 + ramp] = np.linspace(0, 1, ramp)
hh = wt('f0', 'Here'); d0 = int((hh - .5) * sr); d1 = int(hh * sr)
mgate[d0:d1] = np.linspace(1, 0, 2400).tolist() + [0] * (d1 - d0 - 2400)
sub(hh, .35, 45); whoosh(hh - .35, .25, True, .35)
# voice
v, vsr = sf.read('voice.wav'); v = resample_poly(v, 2, 1) if vsr == 24000 else v
voice = np.zeros(N); i0v = int(OFF * sr); nv = min(len(v), N - i0v); voice[i0v:i0v + nv] = v[:nv]; voice = hp(voice, 90); voice = voice / np.max(np.abs(voice))
voice = voice + 0.3 * sosfilt(butter(2, [2500, 5000], 'bandpass', fs=sr, output='sos'), voice)   # presence
voice = voice / np.max(np.abs(voice))
voice = np.tanh(voice * 2.4) / np.tanh(2.4)
venv = lfilter([1 - np.exp(-1 / (sr * .06))], [1, -np.exp(-1 / (sr * .06))], np.abs(voice))
duck = np.clip(1 - venv * 4, .35, 1); fade = np.clip((END - t) / 0.25, 0, 1)
mix = voice + music * .12 * duck * fade * mgate + sfx * .4
mix = mix / np.max(np.abs(mix)) * .93
sf.write('mix.wav', np.stack([mix, mix], 1).astype(np.float32), sr)
print('ok', round(END, 2))
