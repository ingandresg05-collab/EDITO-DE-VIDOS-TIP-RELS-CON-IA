import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reelforge import plan, render, local


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {"fps":30,"size":[360,640],"transition":0.3,
                         "scenes":[{"type":"video","src":"a.mp4","duration":2},
                                   {"type":"image","src":"b.png","duration":2}]}

    def test_overlap(self):
        self.assertEqual(plan(self.manifest)[-1],111)

    def test_hard_cut(self):
        self.manifest["transition"]=0
        self.assertEqual(plan(self.manifest)[-1],120)

    def test_negative_duration_rejected(self):
        self.manifest["scenes"][0]["duration"]=-1
        with self.assertRaises(ValueError):
            plan(self.manifest)

    def test_invalid_aspect_rejected(self):
        self.manifest["size"]=[640,640]
        with self.assertRaises(ValueError):
            plan(self.manifest)

    def test_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)/"project"
            base.mkdir()
            (base.parent/"outside.txt").touch()
            with self.assertRaises(ValueError):
                local(base,"../outside.txt")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg missing")
    def test_export_with_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=320x240:rate=30","-t","2",
                            "-c:v","libx264",str(base/"a.mp4")],check=True)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "color=c=blue:s=360x640","-frames:v","1","-threads","1",
                            str(base/"b.png")],check=True)
            manifest=base/"edit.json"
            manifest.write_text(json.dumps(self.manifest))
            output=base/"result.mp4"
            render(manifest,output)
            probe=json.loads(subprocess.check_output(["ffprobe","-v","error",
               "-select_streams","v:0","-show_entries","stream=width,height,nb_frames",
               "-of","json",str(output)],text=True))["streams"][0]
            self.assertEqual((probe["width"],probe["height"],int(probe["nb_frames"])),(360,640,111))
            with self.assertRaises(ValueError):
                render(manifest,output)


if __name__ == "__main__":
    unittest.main()
