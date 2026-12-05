"""Cut each finished lesson to a <=59 s Story ending just before a new voice line, with a 0.5 s fade."""
import subprocess, sys
OPEN = 2.8
# start (s) of the first voice line that would run past 59 s, from each lesson's SRT
CUT = {'l01': 53, 'l04': 52, 'l05': 48, 'l06': 53, 'l10': 44, 'l12': 49}
for lid in sys.argv[1:]:
    t = OPEN + CUT[lid] - 0.15
    src = f'/home/claude/lessons/out/{lid}/video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-t', f'{t:.2f}',
                    '-vf', f'fade=t=out:st={t-0.5:.2f}:d=0.5', '-af', f'afade=t=out:st={t-0.5:.2f}:d=0.5',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-c:a', 'aac', '-b:a', '160k',
                    f'/home/claude/lessons/out/{lid}/story.mp4'], check=True)
    print(lid, 'story', round(t, 2), 's')
