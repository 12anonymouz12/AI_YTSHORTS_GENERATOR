import json
import re
import random
import subprocess
from dataclasses import dataclass
from pathlib import Path
import os

from config import AppConfig


@dataclass(slots=True)
class RenderResult:
    output_path: Path
    source_video: Path
    segment_start_seconds: float


class VideoEngine:
    SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def render_short(self, audio_path: Path, subtitle_path: Path, output_path: Path) -> RenderResult:
        gameplay_video = self._pick_gameplay_video()
        audio_duration = self._probe_duration(audio_path)
        video_duration = self._probe_duration(gameplay_video)
        segment_start = self._pick_segment_start(video_duration=video_duration, target_duration=audio_duration)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Generate a styled ASS subtitle file (Memory-efficient alternative to drawtext nodes)
        ass_path = subtitle_path.with_suffix(".ass")
        self._generate_ass_file(subtitle_path, ass_path)

        # Build filter: simple scale/crop + one subtitles filter
        # subtitles filter takes fontdir for local fonts
        rel_ass = self._to_relative_ff(ass_path)
        rel_fonts = self._to_relative_ff(self.config.project_root / "assets" / "fonts")
        
        # Windows libass path escaping (double escape backslashes if any)
        rel_ass_esc = rel_ass.replace(":", "\\:").replace("/", "\\/")
        
        # Build filter: crop to 9:16 first, THEN scale.
        # This is MUCH more memory efficient than scaling a huge video and then cropping.
        video_filter = (
            "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',"
            f"scale={self.config.output_width}:{self.config.output_height},"
            f"setsar=1,subtitles='{rel_ass}':fontsdir='{rel_fonts}'"
        )
        
        command = [
            self.config.ffmpeg_path,
            "-y",
            "-threads", "2",  # Limit threads to reduce memory pressure
            "-ss",
            f"{segment_start:.2f}",
            "-i",
            str(gameplay_video),
            "-i",
            str(audio_path),
            "-t",
            f"{audio_duration:.2f}",
            "-vf",
            video_filter,
            "-r",
            str(self.config.fps),
            "-c:v",
            "libx264",
            "-threads", "2",     # Limit encoder threads specifically
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-shortest",
            str(output_path),
        ]
        self._run_subprocess(command)
        return RenderResult(
            output_path=output_path,
            source_video=gameplay_video,
            segment_start_seconds=segment_start,
        )

    def _pick_gameplay_video(self) -> Path:
        candidates = [
            path
            for path in self.config.gameplay_dir.iterdir()
            if path.is_file() and path.suffix.lower() in self.SUPPORTED_VIDEO_EXTENSIONS
        ]
        if not candidates:
            raise FileNotFoundError(
                "No gameplay video found. Add at least one clip to assets/gameplay.",
            )
        return random.choice(candidates)

    def _probe_duration(self, file_path: Path) -> float:
        command = [
            self.config.ffprobe_path,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(file_path),
        ]
        result = self._run_subprocess(command)
        payload = json.loads(result.stdout)
        return float(payload["format"]["duration"])

    @staticmethod
    def _pick_segment_start(video_duration: float, target_duration: float) -> float:
        if video_duration <= target_duration + 1:
            return 0.0
        return random.uniform(0, max(0.0, video_duration - target_duration - 0.5))

    def _to_relative_ff(self, path: Path) -> str:
        """Convert a path to a project-relative string with forward slashes for FFmpeg filters."""
        try:
            # Always resolve relative to the configuration project root
            rel = path.resolve().relative_to(self.config.project_root.resolve())
            return str(rel).replace("\\", "/")
        except ValueError:
            # Fallback for paths outside root
            return str(path.resolve()).replace("\\", "/").replace(":", "\\:")

    def _build_video_filter(self, subtitle_path: Path, script_path: Path) -> str:
        entries = self._parse_srt(subtitle_path)
        base = (
            f"scale={self.config.output_width}:{self.config.output_height}:"
            "force_original_aspect_ratio=increase,"
            f"crop={self.config.output_width}:{self.config.output_height},"
            "setsar=1"
        )
        if not entries:
            script_path.write_text(base, encoding="utf-8")
            return base

    @staticmethod
    def _wrap_text(text: str, max_chars: int = 24) -> str:
        """Word-wrap to max_chars per line."""
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            if not current:
                current = word
            elif len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return "\n".join(lines)

    def _generate_ass_file(self, srt_path: Path, ass_path: Path) -> None:
        entries = self._parse_srt(srt_path)
        
        # ASS Header with Styles
        # PrimaryColor: &H00FFFFFF (White - ABGR)
        # OutlineColor: &H00000000 (Black)
        # Alignment: 2 (Bottom Center)
        # MarginV: 240 (Pixels from bottom)
        # Fontsize: 48
        # Bold: 1
        # BorderStyle: 1 (Outline + DropShadow)
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {self.config.output_width}
PlayResY: {self.config.output_height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,36,&H00FFFFFF,&H0000FFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,2,2,10,10,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        
        with ass_path.open("w", encoding="utf-8") as f:
            f.write(header)
            for s, e, text in entries:
                # Wrap text for ASS (using \N for newline)
                wrapped = self._wrap_text(text, max_chars=24).replace("\n", "\\N")
                
                # Format timestamps: H:MM:SS.CC (Centiseconds)
                start_ts = self._sec_to_ass_ts(s)
                end_ts = self._sec_to_ass_ts(e)
                
                f.write(f"Dialogue: 0,{start_ts},{end_ts},Default,,0,0,0,,{wrapped}\n")

    @staticmethod
    def _sec_to_ass_ts(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    @staticmethod
    def _parse_srt(subtitle_path: Path) -> list[tuple[float, float, str]]:
        content = subtitle_path.read_text(encoding="utf-8")
        entries: list[tuple[float, float, str]] = []
        for block in re.split(r"\n\n+", content.strip()):
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            ti = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
            if ti is None:
                continue
            text = " ".join(lines[ti + 1:]).strip()
            if not text:
                continue
            try:
                s_str, e_str = lines[ti].split("-->", 1)
                s = VideoEngine._ts_to_sec(s_str.strip())
                e = VideoEngine._ts_to_sec(e_str.strip())
                entries.append((s, e, text))
            except Exception:
                continue
        return entries

    @staticmethod
    def _ts_to_sec(ts: str) -> float:
        ts = ts.replace(",", ".")
        h, m, s = ts.split(":", 2)
        return int(h) * 3600 + int(m) * 60 + float(s)

    @staticmethod
    def _run_subprocess(command: list[str]) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Command failed with exit code {result.returncode}: {' '.join(command)}\n"
                f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}",
            )
        return result
