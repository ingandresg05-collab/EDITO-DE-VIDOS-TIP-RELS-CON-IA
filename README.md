# ReelForge

A small, local-first toolkit for reproducible vertical video editing. It turns a JSON scene list into a 9:16 MP4 using Python and FFmpeg, with no paid API or upload service.

Inspired by practical short-form editing workflows: preserve clip speed, trim instead of rushing, synchronize the visual timeline with narration, use gentle transitions, and keep captions clear of bottom controls.

## Features

- Frame-aligned 9:16 timeline, with hard cuts or crossfades.
- Video trimming at native playback speed and still-image scenes.
- Center-crop to fill the canvas; choose 1080×1920 or 2160×3840.
- Optional narration and looping music, with voice-triggered ducking and a peak limiter.
- Optional user-supplied SRT captions with bottom margin. Verify platform-specific safe areas in the preview.
- H.264 MP4, AAC audio when supplied and fast-start metadata.
- Local media only. No credentials or third-party media are included.

## Quick start

Requires Python 3.10+ and FFmpeg/ffprobe on PATH, with libx264 and the subtitles (libass) filter. FFmpeg 7.1.5 was used for initial validation. On macOS, a common installation route is Homebrew: `brew install ffmpeg`. On Debian/Ubuntu: `sudo apt install ffmpeg`.

```sh
python3 examples/demo.py
python3 reelforge.py examples/demo.json examples/demo-output.mp4
python3 -m unittest discover -s tests -v
```

The demo uses generated test patterns and tones rather than any commercial footage or song. The tone called "voice-demo" is a synthetic test signal, not speech.

## Compose your own reel

Put the media in the same directory as the manifest (or a subdirectory), and use relative paths.

```json
{
  "fps": 30,
  "size": [1080, 1920],
  "transition": 0.3,
  "scenes": [
    {"type": "video", "src": "opening.mp4", "start": 1, "duration": 4},
    {"type": "image", "src": "title.png", "duration": 3},
    {"type": "video", "src": "ending.mp4", "duration": 5}
  ],
  "voice": "narration.wav",
  "music": "licensed-music.wav",
  "subtitles": "captions.srt"
}
```

`python3 reelforge.py project.json finished.mp4`

The transition is measured in seconds and overlaps consecutive scenes. With the above settings, the total is 11.4 seconds. Start offsets and durations are rounded to frames. A too-short video is rejected instead of speeding it up or freezing it. Original clip audio is discarded intentionally; supply narration and music separately. Omitting the optional audio or subtitles keys disables them. Existing output files are protected unless you pass `--overwrite`.

To extract a thumbnail at a point that aligns with the edited timeline:

```sh
ffmpeg -ss 00:00:04 -i finished.mp4 -frames:v 1 thumbnail.png
```

## Scope and limitations

This is an initial working release, not a full commercial editor. Rendering uses FFmpeg, not Remotion. It does not generate speech, transcribe audio, invent soundtracks or generate video clips. It does not support automatic reframing, timeline editing UI, custom brand assets, multi-track clip audio, or platform-specific safe-area templates. Review the actual output before publishing. Caption placement, voice loudness, and music levels may need adjustment for your content.

## Contribute

Open a reproducible issue with your OS, Python/FFmpeg versions, manifest with non-private sample assets, expected/actual outputs, and the error message. Pull requests should include tests and should not include private content, credentials, or media without redistribution rights.

MIT license.
