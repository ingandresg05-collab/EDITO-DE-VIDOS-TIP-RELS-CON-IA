#!/usr/bin/env python3
"""Compose a local, frame-aligned vertical reel using FFmpeg."""
import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path


def run(*args, cwd=None):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                    "-y", *map(str, args)], check=True, cwd=cwd)


def duration(path, video=False):
    cmd = ["ffprobe", "-v", "error"]
    if video:
        cmd += ["-select_streams", "v:0", "-show_entries", "stream=duration"]
    else:
        cmd += ["-show_entries", "format=duration"]
    result = subprocess.check_output([*cmd, "-of", "json", str(path)], text=True)
    data = json.loads(result)
    value = data.get("streams", [{}])[0].get("duration") if video else data.get("format", {}).get("duration")
    if value in (None, "N/A") and video:
        return duration(path)
    return float(value)


def frames(seconds, fps, label, zero=False):
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
        raise ValueError(f"{label}: expected finite seconds")
    n = round(seconds * fps)
    if n < (0 if zero else 1) or seconds < 0:
        raise ValueError(f"{label}: duration is too short or negative")
    return n


def local(base, value):
    if not isinstance(value, str) or not value:
        raise ValueError("Expected a relative media path")
    p = (base / value).resolve()
    if not p.is_relative_to(base) or not p.is_file():
        raise ValueError(f"Media must be an existing file within the manifest directory: {value}")
    return p


def plan(data):
    fps = data.get("fps", 30)
    size = data.get("size", [1080, 1920])
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("fps must be an integer from 1 to 60")
    if not isinstance(size, list) or len(size) != 2 or any(type(x) is not int or x < 144 or x > 3840 or x % 2 for x in size) or size[0]*16 != size[1]*9:
        raise ValueError("size must be even 9:16 dimensions (e.g. [1080,1920])")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 100:
        raise ValueError("Provide 1–100 scenes")
    fade = frames(data.get("transition", 0), fps, "transition", zero=True)
    counts = []
    for i, scene in enumerate(scenes):
        if not isinstance(scene, dict) or scene.get("type") not in ("image", "video"):
            raise ValueError(f"Scene {i+1}: type must be image or video")
        n = frames(scene.get("duration"), fps, f"scene {i+1}")
        if len(scenes) > 1 and n <= 2 * fade:
            raise ValueError("Each scene must be longer than twice the transition")
        counts.append(n)
    total = sum(counts) - fade * (len(counts)-1)
    if total > fps*600:
        raise ValueError("Maximum reel length is ten minutes")
    return fps, size, fade, counts, total


def render(manifest, output, overwrite=False):
    manifest, output = Path(manifest).resolve(), Path(output).resolve()
    if output.suffix.lower() != ".mp4" or (output.exists() and not overwrite):
        raise ValueError("Choose a new .mp4 output or use --overwrite")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    fps, (w,h), fade, counts, total = plan(data)
    base = manifest.parent
    inputs = [(local(base,s["src"]), s) for s in data["scenes"]]
    audio = {k: local(base,data[k]) for k in ("voice","music","subtitles") if data.get(k)}
    if output in [manifest, *[x[0] for x in inputs], *audio.values()]:
        raise ValueError("Output must not replace source media")
    output.parent.mkdir(parents=True, exist_ok=True)
    sec = lambda n: f"{n/fps:.9f}"
    with tempfile.TemporaryDirectory(prefix="reelforge-") as tmp:
        work = Path(tmp)
        clips = []
        for i, ((src, s), count) in enumerate(zip(inputs, counts)):
            dest = work/f"scene{i}.mp4"
            start = frames(s.get("start", 0), fps, "start", zero=True)
            if s["type"] == "image" and start:
                raise ValueError("Image scenes cannot have a start offset")
            if s["type"] == "video" and (start+count)/fps > duration(src, video=True) + 0.5/fps:
                raise ValueError(f"Scene {i+1}: clip too short; shorten the scene or choose another clip")
            args = ["-loop","1","-framerate",str(fps)] if s["type"] == "image" else ["-ss", sec(start)]
            vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps},format=yuv420p"
            run(*args,"-i",src,"-map","0:v:0","-an","-vf",vf,"-frames:v",count,
                "-c:v","libx264","-preset","fast","-crf","18","-threads","2",dest)
            clips.append(dest)
        visual = work/"visual.mp4"
        if fade and len(clips)>1:
            args = [item for c in clips for item in ("-i", c)]
            filters = [f"[{i}:v]fps={fps},settb=1/{fps}[v{i}]" for i in range(len(clips))]
            elapsed = counts[0]
            previous = "v0"
            for i in range(1,len(clips)):
                label = f"x{i}"
                filters.append(f"[{previous}][v{i}]xfade=transition=fade:duration={sec(fade)}:offset={sec(elapsed-fade)}[{label}]")
                elapsed += counts[i]-fade
                previous = label
            run(*args,"-filter_complex_threads","1","-filter_complex",";".join(filters),"-map",f"[{previous}]",
                "-frames:v",total,"-c:v","libx264","-pix_fmt","yuv420p","-threads","2",visual)
        else:
            listing = work/"clips.txt"
            listing.write_text("".join(f"file '{c.name}'\n" for c in clips))
            run("-f","concat","-safe","1","-i",listing,"-c","copy",visual)
        args = ["-i",visual]
        if "voice" in audio: args += ["-i",audio["voice"]]
        if "music" in audio: args += ["-stream_loop","-1","-i",audio["music"]]
        filters = []
        maps = ["-map","0:v:0"]
        if "voice" in audio and "music" in audio:
            filters += ["[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,asplit=2[voice][key]",
                        "[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.18[music]",
                        "[music][key]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=350[duck]",
                        "[voice][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"]
        elif "voice" in audio:
            filters += ["[1:a]apad,alimiter=limit=0.95[a]"]
        elif "music" in audio:
            filters += ["[1:a]volume=0.18[a]"]
        if filters:
            args += ["-filter_complex",";".join(filters)]
            maps += ["-map","[a]","-c:a","aac","-b:a","192k"]
        else:
            maps += ["-an"]
        if "subtitles" in audio:
            if audio["subtitles"].suffix.lower() != ".srt":
                raise ValueError("Subtitles must be an SRT file")
            shutil.copyfile(audio["subtitles"], work/"captions.srt")
            args += ["-vf","subtitles=captions.srt:force_style='Alignment=2,MarginV=75,FontSize=18,Outline=2'","-c:v","libx264","-threads","2"]
        else:
            args += ["-c:v","copy"]
        staged = work/"result.mp4"
        run(*args,*maps,"-t",sec(total),"-movflags","+faststart",staged,cwd=work)
        shutil.copyfile(staged,output)
    return {"output":str(output),"frames":total,"seconds":total/fps,"size":[w,h],"fps":fps}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--overwrite",action="store_true")
    a = p.parse_args()
    try:
        print(json.dumps(render(a.manifest,a.output,a.overwrite),indent=2))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as e:
        p.exit(1,f"ReelForge: {e}\n")


if __name__ == "__main__":
    main()
