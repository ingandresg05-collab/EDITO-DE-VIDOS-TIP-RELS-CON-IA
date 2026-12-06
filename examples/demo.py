"""Create original synthetic demo assets; requires FFmpeg."""
from pathlib import Path
import subprocess
import json

root = Path(__file__).resolve().parent
for name, pattern in [("intro","testsrc2"),("detail","smptebars")]:
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
                    f"{pattern}=size=640x360:rate=30","-t","3","-c:v","libx264",
                    "-pix_fmt","yuv420p",str(root/f"{name}.mp4")],check=True)
for name,freq,seconds in [("voice-demo",440,2),("music-demo",220,1)]:
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
                    f"sine=frequency={freq}:duration={seconds}","-c:a","pcm_s16le",
                    str(root/f"{name}.wav")],check=True)
manifest={"fps":30,"size":[360,640],"transition":0.3,
          "scenes":[{"type":"video","src":"intro.mp4","duration":2},
                    {"type":"video","src":"detail.mp4","start":0.5,"duration":2}],
          "voice":"voice-demo.wav","music":"music-demo.wav","subtitles":"demo.srt"}
(root/"demo.json").write_text(json.dumps(manifest,indent=2)+"\n")
(root/"demo.srt").write_text("1\n00:00:00,000 --> 00:00:01,700\nReelForge demo: normal speed\n\n2\n00:00:01,850 --> 00:00:03,500\nFrame-aligned crossfade\n")
