# -*- coding: utf-8 -*-
"""帧序列(VFR concat) + 烧中文字幕 -> 1080P MP4。改 BASE/subs/OUT。"""
import json, subprocess, sys
from pathlib import Path
import imageio_ffmpeg

BASE = Path(r"D:\tmp_record"); FR = BASE / "frames"; OUT = BASE / "out.mp4"
rows = sorted(json.loads((BASE / "frames.json").read_text(encoding="utf-8")), key=lambda r: r["t"])
t0 = rows[0]["t"]; total = rows[-1]["t"] - t0
lines = []
for i, r in enumerate(rows):
    dur = (rows[i + 1]["t"] - r["t"]) if i < len(rows) - 1 else 0.35
    lines += [f"file 'frames/{r['f']}'", f"duration {max(0.02, dur):.3f}"]
lines.append(f"file 'frames/{rows[-1]['f']}'")
(BASE / "concat.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

subs = [(0.0, total, "示例字幕：第 1 段\n第二行")]  # 按需扩展
def ts(s):
    h=int(s//3600); m=int((s%3600)//60); x=s%60; return f"{h:02d}:{m:02d}:{x:06.3f}".replace(".", ",")
(BASE / "subs.srt").write_text("\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(subs, 1)), encoding="utf-8")

ff = imageio_ffmpeg.get_ffmpeg_exe()
style = ("FontName=Microsoft YaHei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
         "BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=40")
vf = (f"fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,"
      f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,subtitles=subs.srt:force_style='{style}'")
cmd = [ff, "-y", "-hide_banner", "-loglevel", "warning", "-f", "concat", "-safe", "0", "-i", "concat.txt",
       "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
       "-movflags", "+faststart", "-an", str(OUT)]
r = subprocess.run(cmd, cwd=str(BASE), capture_output=True, text=True, encoding="utf-8", errors="replace")
print("exit", r.returncode)
if r.returncode != 0: print(r.stderr[-2000:]); sys.exit(1)
print("OUT", OUT, OUT.stat().st_size // 1024 // 1024, "MB")
