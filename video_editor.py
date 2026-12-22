import os, subprocess, json, tempfile
from pathlib import Path

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-3000:])
    return p.stdout

def probe_has_audio(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "a:0",
               "-show_entries", "stream=codec_type", "-of", "json", path])
    return bool(json.loads(out).get("streams"))

def transcribe(path):
    key = os.getenv("GROQ_API_KEY")
    if not key:
        return []
    try:
        from groq import Groq
        client = Groq(api_key=key)
        with open(path, "rb") as f:
            result = client.audio.transcriptions.create(
                file=(Path(path).name, f.read()),
                model=os.getenv("STT_MODEL", "whisper-large-v3-turbo"),
                response_format="verbose_json",
                timestamp_granularities=["segment"]
            )
        return getattr(result, "segments", []) or []
    except Exception:
        return []

def make_srt(segments, path):
    def stamp(seconds):
        ms = int(float(seconds) * 1000)
        h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    with open(path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            if isinstance(seg, dict):
                start, end, text = seg.get("start", 0), seg.get("end", 0), seg.get("text", "")
            else:
                start, end, text = seg.start, seg.end, seg.text
            f.write(f"{i}\n{stamp(start)} --> {stamp(end)}\n{text.strip()}\n\n")

def process_video(input_path, output_path, music_path=None, logo_path=None):
    segments = transcribe(input_path)
    temp_srt = tempfile.mktemp(suffix=".srt")
    has_audio = probe_has_audio(input_path)
    try:
        if segments:
            make_srt(segments, temp_srt)
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
        if segments:
            escaped = temp_srt.replace("\\", "/").replace(":", r"\:")
            vf += f",subtitles='{escaped}':force_style='FontName=DejaVu Sans,FontSize=18,Outline=2,Shadow=1,Alignment=2,MarginV=100'"
        cmd = ["ffmpeg", "-y", "-i", input_path]
        if music_path:
            cmd += ["-i", music_path]
        if logo_path:
            cmd += ["-i", logo_path]
        cmd += ["-vf", vf]
        if logo_path:
            cmd += ["-filter_complex", "[0:v][2:v]overlay=W-w-30:H-h-30"]
        if music_path:
            if has_audio:
                cmd += ["-filter_complex", "[0:a]volume=0.25[a0];[1:a]volume=0.75[a1];[a0][a1]amix=inputs=2:duration=first[aout]",
                        "-map", "0:v", "-map", "[aout]"]
            else:
                cmd += ["-map", "0:v", "-map", "1:a"]
        elif has_audio:
            cmd += ["-map", "0:v", "-map", "0:a"]
        else:
            cmd += ["-map", "0:v", "-an"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", output_path]
        # Avoid conflicting filter_complex when logo and music are both selected.
        if logo_path and music_path:
            raise RuntimeError("Logo and music overlay combination is not enabled in this basic build.")
        run(cmd)
    finally:
        try: os.remove(temp_srt)
        except OSError: pass
