# Voice + original music bed (ducked) + SFX. Writes mix.wav. Final loudness set to -14 LUFS at mux.
import json, numpy as np, soundfile as sf
from scipy.signal import lfilter, butter, sosfilt, resample_poly
D = json.load(open('segs.json')); S = {s['key']: s for s in D['segs']}; ORDER = [s['key'] for s in D['segs']]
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


# opening hit at 0
hl = int(.9 * sr); ht = np.arange(hl) / sr
place(sfx, np.sin(2 * np.pi * (44 * ht + 80 * (1 - np.exp(-ht * 25)) / 25)) * np.exp(-ht * 6), 0, .5)
def pop_(at, g=.16, f=900):
    if at is None: return
    l = int(.09 * sr); et = np.arange(l) / sr; place(sfx, np.sin(2 * np.pi * (f + 900 * et / .09) * et) * np.exp(-et * 40), at, g)
def ding(at, g=.3):
    if at is None: return
    for m, d in [(84, 0), (91, .09)]:
        l = int(.9 * sr); et = np.arange(l) / sr
        place(sfx, (np.sin(2 * np.pi * midi(m) * et) + .4 * np.sin(2 * np.pi * midi(m) * 2.01 * et)) * np.exp(-et * 4), at + d, g)
    l = int(.08 * sr); place(sfx, bpf(rng.standard_normal(l), 2000, 8000) * np.exp(-np.arange(l) / sr * 50), at - .05, g * .6)
# scene changes
for kk in ['k1', 'k2', 'f0', 'f1a', 'f2a', 'f3a', 'f4', 'y1', 'r1', 'c1']:
    b = S[kk]['start'] - .12; whoosh(b - .25, .3 if kk in ('k1','f0','f1a','y1','r1','c1') else .18); sub(b, .18 if kk in ('k1','f0','f1a','y1','r1','c1') else .1)
def stampfx(at, g=.4):
    if at is None: return
    place(sfx, thud, at + .05, g)
    l = int(.06 * sr); place(sfx, bpf(rng.standard_normal(l), 1500, 6000) * np.exp(-np.arange(l) / sr * 60), at + .05, g * .5)
# PAIN: typing, ad appears, NONE warning, keywordless proof
for i in range(0, 30, 2): tick(-.4 + (i + 1) / 30 + .02, 2600 + (i % 3) * 300, .07)
pop_(wt('p1', 'searches') - .1, .18, 800)
buzz(wt('p1', 'keyword') - .15, .18)
stampfx(wt('p1', 'keywordless') - .1 + .2)
tone(S['p2']['start'], 76, .16)
# POKE 1: toggles, chips, new searches
tick(wt('k1', 'AI') - .05, 2200, .25)
tick(wt('k1', 'search') - .15, 1800, .15); tone(wt('k1', 'comes'), 72, .14)
pop_(wt('k1', 'broad') - .05, .16, 900); pop_(wt('k1', 'keywordless') - .05, .16, 1100)
for i in range(3): pop_(wt('k1', 'new') - .15 + i * .18, .14, 1000 + i * 250)
# POKE 2: green ticks, red rows, budget drains, warning
for i in range(2): tone(wt('k2', 'sales') - .1 + i * .2, 79 + i * 3, .16)
for i in range(2): buzz(wt('k2', 'spend') - .1 + i * .2, .12)
bu = wt('k2', 'budget') - .1; L = int(1.6 * sr); et = np.arange(L) / sr
place(sfx, np.sin(2 * np.pi * (700 * et - 160 * et * et)) * np.exp(-et * 1.5) * .6, bu, .14)
wh = wt('k2', 'where') - .1; L = int(1.0 * sr); et = np.arange(L) / sr
place(sfx, (np.sin(2 * np.pi * 98 * et) + .5 * np.sin(2 * np.pi * 103.8 * et)) * np.minimum(1, np.minimum(et / .2, (1.0 - et) / .3)), wh, .16)
# METAPHOR: waiter walks in, domes lift, ticks/cross, bill slides, step pills
k = wt('f0', 'waiter') - .2
while k < wt('f0', 'waiter') + .5: tick(k, 900, .1); k += .17
so = wt('f0', 'Some') - .15
for i in range(3): whoosh(so + i * .15, .08, True, .25)
gr = wt('f0', 'great') - .15
for i in range(2): tone(gr + i * .15, 79 + i * 2, .16)
buzz(gr + .3, .12)
whoosh(wt('f0', 'bill') - .25, .2, True, .4)
for i in range(3): tick(wt('f0', 'Here') - .05 + i * .18, 2400 + i * 300, .22)
# STEP 1: match type highlight, source values, proof
for i in range(2): tick(wt('f1b', 'AI') - .1 + i * .12, 2600, .2)
pop_(wt('f1b', 'broad') - .1, .16, 900); pop_(wt('f1b', 'keywordless') - .1, .16, 1100)
stampfx(wt('f1b', 'source') - .1 + .2)
# STEP 2: negative button, strike, brand chip, proof
pop_(wt('f2b', 'Add') - .1, .16, 900); tick(wt('f2b', 'negative') + .05, 2200, .25); buzz(wt('f2b', 'negative') + .05, .1)
tone(wt('f2b', 'brand') - .15, 76, .16)
stampfx(wt('f2b', 'exclusions') + .1 + .2)
# STEP 3: proof, toggle click off, others glow
stampfx(wt('f3b', 'switch') - .1 + .2)
tick(wt('f3b', 'off') - .1, 2000, .3); tone(wt('f3b', 'off'), 64, .14)
for i in range(2): tick(wt('f3b', 'Leave') - .1 + i * .15, 2600, .18)
# TIP: proof, 14 days ticking, ready
stampfx(wt('f4', 'Google') - .1 + .2)
for i in range(14): tick(wt('f4', 'two') - .1 + i * .11, 2200 + i * 60, .12)
tone(wt('f4', 'negatives') - .1, 84, .16)
# PAYOFF: counters
for i in range(7): tick(wt('y1', 'keep') - .05 + i * .15, 2600 + i * 100, .1)
coin(wt('y1', 'keep') + 1.1, .2)
for i in range(7): tick(wt('y1', 'stop') - .05 + i * .14, 2400 - i * 100, .1)
ding(wt('y1', 'stop') + 1.0, .22)
# RECAP
for p, n in [('Find', 0), ('Block', 0), ('Lock', 0)]:
    c = wt('r1', p, n)
    if c: tick(c, 2600, .22); tick(c + .06, 3300, .16)
c = wt('r1', 'groups') + .45; tick(c, 2600, .22); tick(c + .06, 3300, .16)
# CTA: Follow tap
tick(S['c1']['start'] - .12 + 1.9, 2200, .35)

# music from 0, short drop-out before the waiter metaphor, back with a hit
mgate = np.ones(N)
hh = S['f0']['start'] - .12; d0 = int((hh - .5) * sr); d1 = int(hh * sr)
mgate[d0:d1] = np.linspace(1, 0, 2400).tolist() + [0] * (d1 - d0 - 2400)
sub(hh, .35, 45); whoosh(hh - .35, .25, True, .35)
# voice
v, vsr = sf.read('voice.wav'); v = resample_poly(v, 2, 1) if vsr == 24000 else v
voice = np.zeros(N); nv = min(len(v), N); voice[:nv] = v[:nv]; voice = hp(voice, 90); voice = voice / np.max(np.abs(voice))
voice = voice + 0.3 * sosfilt(butter(2, [2500, 5000], 'bandpass', fs=sr, output='sos'), voice)   # presence
voice = voice / np.max(np.abs(voice))
voice = np.tanh(voice * 2.4) / np.tanh(2.4)
venv = lfilter([1 - np.exp(-1 / (sr * .06))], [1, -np.exp(-1 / (sr * .06))], np.abs(voice))
duck = np.clip(1 - venv * 4, .35, 1); fade = np.clip((END - t) / 0.25, 0, 1)
mix = voice + music * .12 * duck * fade * mgate + sfx * .4
mix = mix / np.max(np.abs(mix)) * .93
sf.write('mix.wav', np.stack([mix, mix], 1).astype(np.float32), sr)
print('ok', round(END, 2))
