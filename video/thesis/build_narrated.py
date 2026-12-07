"""生成旁白版所需的字幕时间、分镜和混音。

输入：narration.json（旁白文本）、voice/<场景>.mp3（ElevenLabs 生成）、voice/words.json（逐字时间戳或句末时间）
输出：
  scenes/narration.js                 每个场景的时长和字幕（场景以 ?narrated=1 打开时使用）
  storyboard-narrated.json            旁白版分镜
  ../out/thesis-narrated-mix.wav      旁白 + 背景音乐混音
用法（在 video/ 目录下）：
  python3 thesis/build_narrated.py && node build.mjs thesis/storyboard-narrated.json
"""
import json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
ORDER = ['01-cover', '02-terrain', '03-background', '04-status', '05-mechanism',
         '06-route', '07-architecture', '08-analysis', '09-plan', '10-outcome']
ORIG = {'01-cover': 9, '02-terrain': 16, '03-background': 18, '04-status': 18, '05-mechanism': 16,
        '06-route': 16, '07-architecture': 14, '08-analysis': 16, '09-plan': 14, '10-outcome': 14}
LEAD, TAIL = 0.8, 1.6          # 旁白在场景开始后 0.8 s 进入，结束后留 1.6 s
HARD, SOFT = '。；！？：', '，、'
MAX_CHARS = 30

words = json.load(open('voice/words.json'))

def segments(scene):
    w = words[scene]
    if isinstance(w, dict):                       # 只有句末时间：起点取上一句终点
        out, t = [], 0.0
        for text, end in w['segments']:
            out.append([text, t, end]); t = end
        return out
    out, cur, t0 = [], '', None
    for i, x in enumerate(w):
        if t0 is None: t0 = x['start']
        if cur and cur[-1].isascii() and cur[-1].isalnum() and x['text'][:1].isascii() and x['text'][:1].isalnum():
            cur += ' '          # 英文词之间补空格，如 3D Tiles
        cur += x['text']
        last = x['text'][-1]
        nxt = w[i + 1]['text'] if i + 1 < len(w) else ''
        if last in HARD or (last in SOFT and len(cur) >= 12) or (len(cur) >= MAX_CHARS and nxt[:1] not in HARD + SOFT):
            out.append([cur, t0, x['end']]); cur, t0 = '', None
    if cur: out.append([cur, t0, w[-1]['end']])
    return out

def tidy(segs):
    # 很短的片段（如“因此，”“统一数据：”）并入下一句
    merged = []
    for s in segs:
        if merged and len(merged[-1][0]) <= 6 and len(merged[-1][0]) + len(s[0]) <= MAX_CHARS + 4:
            merged[-1] = [merged[-1][0] + s[0], merged[-1][1], s[2]]
        else:
            merged.append(list(s))
    if len(merged) > 1 and len(merged[-1][0]) <= 6:
        a = merged.pop(); merged[-1] = [merged[-1][0] + a[0], merged[-1][1], a[2]]
    return [[t.rstrip('，。；：、'), a, b] for t, a, b in merged]

def dur_of(f):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', f]).decode())

nar, starts, t = {}, {}, 0.0
for sc in ORDER:
    a = dur_of(f'voice/{sc}.mp3')
    d = max(ORIG[sc], math.ceil(LEAD + a + TAIL))
    caps = []
    segs = tidy(segments(sc))
    for i, (text, s0, s1) in enumerate(segs):
        c0 = LEAD + s0
        c1 = LEAD + s1 + 0.2
        if i + 1 < len(segs): c1 = min(c1, LEAD + segs[i + 1][1])
        caps.append([round(c0, 2), round(max(c1, c0 + 0.8), 2), text])
        if len(text) > MAX_CHARS + 4: print('  长字幕', sc, len(text), text, file=sys.stderr)
    nar[sc] = {'dur': d, 'caps': caps}
    starts[sc] = t; t += d
    print(f'{sc}: 旁白 {a:.1f}s → 场景 {d}s, 字幕 {len(caps)} 条')
total = t
print('总时长', total)

open('scenes/narration.js', 'w').write('// 由 build_narrated.py 生成\nwindow.NARRATION = ' +
                                       json.dumps(nar, ensure_ascii=False, indent=1) + ';\n')
json.dump({'fps': 30, 'output': 'out/thesis-proposal-narrated.mp4', 'audio': 'out/thesis-narrated-mix.wav',
           'scenes': [{'file': f'thesis/scenes/{sc}.html', 'params': {'narrated': '1'}} for sc in ORDER]},
          open('storyboard-narrated.json', 'w'), ensure_ascii=False, indent=2)

# 混音：背景音乐降到约 -22 dB，旁白按场景起点延迟后叠加，最后限幅
out_dir = os.path.join(HERE, '..', 'out')
music = os.path.join(out_dir, 'thesis-music-narrated.wav')
subprocess.check_call([sys.executable, '-I', 'make_music.py', str(total), music])
args = ['ffmpeg', '-y', '-loglevel', 'error', '-i', music]
for sc in ORDER: args += ['-i', f'voice/{sc}.mp3']
f = ['[0:a]volume=0.28[m]']
for i, sc in enumerate(ORDER, 1):
    ms = int((starts[sc] + LEAD) * 1000)
    f.append(f'[{i}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.35,adelay={ms}|{ms}[v{i}]')
f.append('[m]' + ''.join(f'[v{i}]' for i in range(1, len(ORDER) + 1)) +
         f'amix=inputs={len(ORDER) + 1}:normalize=0:duration=first,alimiter=limit=0.89[out]')
args += ['-filter_complex', ';'.join(f), '-map', '[out]', '-ar', '44100', os.path.join(out_dir, 'thesis-narrated-mix.wav')]
subprocess.check_call(args)
print('混音完成')
