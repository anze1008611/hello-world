"""用代码合成一段平静的背景音乐（无外部采样）。

和弦进行 Cmaj7 – Am7 – Fmaj7 – G6，每个和弦 4 拍，72 BPM；
柔和铺底（正弦 + 微失谐）+ 八分音符琶音 + 简单延迟混响，首尾淡入淡出。
用法：python make_music.py <时长秒> <输出.wav>
"""
import sys, wave
import numpy as np

DUR, OUT = float(sys.argv[1]), sys.argv[2]
SR, BPM = 44100, 72
beat = 60 / BPM
n = int(DUR * SR)
t = np.arange(n) / SR
mix = np.zeros((2, n))

def hz(midi): return 440 * 2 ** ((midi - 69) / 12)
CHORDS = [[48, 55, 59, 64], [45, 52, 55, 60], [41, 48, 52, 57], [43, 50, 52, 59]]  # C Am F G
chord_len = 4 * beat

def env(length, a, r):
    m = int(length * SR); e = np.ones(m)
    ai, ri = int(a * SR), int(r * SR)
    e[:ai] = np.linspace(0, 1, ai); e[-ri:] *= np.linspace(1, 0, ri)
    return e

k = 0
while k * chord_len < DUR:
    start = int(k * chord_len * SR)
    ch = CHORDS[k % 4]
    # 铺底：每个和弦音两支轻微失谐的正弦，左右声像分开
    L = chord_len + 1.5
    seg = np.arange(int(L * SR)) / SR
    e = env(L, 1.2, 1.6)
    for j, m in enumerate(ch):
        f = hz(m)
        v = (np.sin(2 * np.pi * f * seg) + np.sin(2 * np.pi * f * 1.003 * seg)) * e * 0.05
        pan = 0.35 + 0.3 * (j / 3)
        end = min(n, start + len(v))
        mix[0, start:end] += v[:end - start] * (1 - pan)
        mix[1, start:end] += v[:end - start] * pan
    # 低音
    bass = np.sin(2 * np.pi * hz(ch[0] - 12) * seg) * e * 0.10
    end = min(n, start + len(bass)); mix[:, start:end] += bass[:end - start]
    # 琶音：八分音符，上行再下行
    arp = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[0] + 24, ch[3] + 12, ch[2] + 12, ch[1] + 12, ch[2] + 12]
    for i, m in enumerate(arp):
        s0 = start + int(i * beat / 2 * SR)
        nl = int(1.4 * SR); seg2 = np.arange(nl) / SR
        f = hz(m)
        v = (np.sin(2 * np.pi * f * seg2) + 0.3 * np.sin(4 * np.pi * f * seg2)) * np.exp(-seg2 * 3.5) * 0.045
        v[:200] *= np.linspace(0, 1, 200)
        end = min(n, s0 + nl)
        if s0 < n:
            pan = 0.3 if i % 2 else 0.7
            mix[0, s0:end] += v[:end - s0] * (1 - pan); mix[1, s0:end] += v[:end - s0] * pan
    k += 1

# 延迟混响：左右交叉反馈
for d, g in [(0.31, 0.35), (0.47, 0.25), (0.73, 0.15)]:
    di = int(d * SR)
    mix[0, di:] += mix[1, :-di] * g
    mix[1, di:] += mix[0, :-di] * g

# 首尾淡入淡出 + 归一化
fade = np.ones(n)
fi, fo = int(2.5 * SR), int(4 * SR)
fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
mix *= fade
mix *= 0.5 / np.abs(mix).max()          # 背景音乐，峰值约 -6 dBFS
pcm = (mix.T * 32767).astype(np.int16)
with wave.open(OUT, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('wrote', OUT, f'{DUR:.1f}s')
