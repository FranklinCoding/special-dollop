import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List

WORDS_PER_SECOND = 2.5
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
FPS = 30
MAX_VIDEO_DURATION = 60.0


class AssemblyExporter:
    def __init__(self, output_dir: str = "output/capcut"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, script: Dict) -> Path:
        config = self._build_config(script)
        slug = self._slugify(script["topic"][:35])
        sid = script["id"]
        path = self.output_dir / (sid + "_" + slug + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(config, fh, indent=2, ensure_ascii=False)
        return path

    def _build_config(self, script: Dict) -> Dict:
        full_script = script.get("full_script", "")
        wc = script.get("word_count") or len(full_script.split())
        dur = min(wc / WORDS_PER_SECOND, MAX_VIDEO_DURATION)
        dur = max(dur, 30.0)
        sid = script["id"]
        broll_q = script["topic"][:40] + " vintage celebrity"
        step11 = "11. Mark assembled: python pipeline.py --review " + sid
        tts_cmd = "python -m scripts.tts --out output/audio/" + sid + ".mp3"
        whisper_cmd = "whisper output/audio/" + sid + ".mp3 --output_format srt"
        return {
            "_meta": {
                "tool": "PopCultureContentEngine",
                "schema_version": "1.0",
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "script_id": sid,
                "topic": script["topic"],
                "category": script.get("category", ""),
            },
            "video_spec": {
                "resolution": str(VIDEO_WIDTH) + "x" + str(VIDEO_HEIGHT),
                "aspect_ratio": "9:16",
                "fps": FPS,
                "duration_seconds": round(dur, 2),
                "format": "mp4",
                "platforms": ["TikTok", "YouTube Shorts", "Instagram Reels"],
            },
            "voiceover": {
                "text": full_script,
                "engine_options": [
                    "CapCut built-in TTS (free, fastest)",
                    "ElevenLabs API (highest quality, paid)",
                    "Azure Cognitive Services TTS (reliable, cheap)",
                ],
                "speed": 1.05,
                "note": "Speed 1.0-1.1x feels natural for short-form content.",
            },
            "captions": {
                "style": "dynamic_word_highlight",
                "font": "Impact",
                "font_size": 72,
                "color": "#FFFFFF",
                "stroke_color": "#000000",
                "stroke_width": 4,
                "position": "center_lower_third",
                "animation": "pop_in",
                "sync_to_voiceover": True,
                "note": "CapCut: Text -> Auto Captions, or import Whisper SRT.",
                "timed_segments": self._build_caption_segments(script, dur),
            },
            "background": {
                "type": "b_roll_collage",
                "suggested_search_query": broll_q,
                "royalty_free_sources": ["Pexels", "Pixabay", "Storyblocks"],
                "color_grade": "cinematic_warm",
                "brightness_multiplier": 0.85,
                "note": "Tight cuts hide imperfect b-roll.",
            },
            "music": {
                "volume": 0.12,
                "fade_in_seconds": 1.0,
                "fade_out_seconds": 2.0,
                "suggested_genre": "lo-fi hip hop or dramatic pop",
                "note": "Keep at 10-15% so voiceover stays clear.",
            },
            "text_overlays": [{
                "id": "hook_title",
                "text": script.get("hook", "").upper()[:80],
                "start_second": 0.0,
                "end_second": round(min(3.5, dur * 0.1), 2),
                "font_size": 56,
                "color": "#FFD700",
                "stroke_color": "#000000",
                "stroke_width": 3,
                "position": "upper_center",
                "animation_in": "slam",
                "animation_out": "fade",
            }],
            "cut_rhythm": self._build_cut_rhythm(dur),
            "export_settings": {
                "resolution": "1080x1920",
                "video_codec": "H.264",
                "video_bitrate": "8000k",
                "audio_codec": "AAC",
                "audio_bitrate": "192k",
                "container": "MP4",
                "quality_preset": "highest",
            },
            "capcut_manual_steps": [
                "1. Open CapCut -> New Project -> 9:16 (1080x1920).",
                "2. Generate TTS from voiceover.text (CapCut TTS or ElevenLabs).",
                "3. Import TTS audio as the primary audio track.",
                "4. Add background music at 10-15% volume from royalty-free library.",
                "5. Search b-roll using suggested_search_query on Pexels/Storyblocks.",
                "6. Cut b-roll to timestamps in cut_rhythm (5-8 second clips).",
                "7. Enable auto-captions (Text -> Auto Captions) and apply style above.",
                "8. Add hook overlay: gold Impact font, upper screen, slam animation.",
                "9. Apply a warm cinematic LUT from CapCut filter library.",
                "10. Export: 1080x1920, H.264, Highest quality.",
                step11,
            ],
            "automation_hooks": {
                "tts_elevenlabs": tts_cmd,
                "auto_caption_whisper": whisper_cmd,
                "ffmpeg_note": "# ffmpeg -i broll.mp4 -i audio.mp3 -vf subtitles=captions.srt -c:v libx264 -b:v 8M output/final.mp4",
                "capcut_api_note": "No public API as of 2025. See https://www.capcut.com/developer",
            },
        }

    def _build_caption_segments(self, script: Dict, total_duration: float) -> List[Dict]:
        hook = script.get("hook", "")
        body = script.get("body", [])
        cta = script.get("cta", "")
        hook_end = round(total_duration * 0.10, 2)
        cta_start = round(total_duration * 0.92, 2)
        beat_dur = (cta_start - hook_end) / max(len(body), 1)
        segs = [{"text": hook, "start": 0.0, "end": hook_end}]
        for i, beat in enumerate(body):
            segs.append({"text": beat,
                          "start": round(hook_end + i * beat_dur, 2),
                          "end": round(hook_end + (i + 1) * beat_dur, 2)})
        segs.append({"text": cta, "start": cta_start, "end": round(total_duration, 2)})
        return segs

    def _build_cut_rhythm(self, total_duration: float) -> List[Dict]:
        cuts, t, n = [], 0.0, 1
        pattern = [5.0, 6.0, 7.0, 6.0, 5.5, 8.0]
        while t < total_duration:
            dur = pattern[(n - 1) % len(pattern)]
            end = min(t + dur, total_duration)
            cuts.append({
                "clip_number": n,
                "start": round(t, 2),
                "end": round(end, 2),
                "duration": round(end - t, 2),
                "transition": "cut" if n % 5 != 0 else "dissolve_0.3s",
            })
            t, n = end, n + 1
        return cuts

    @staticmethod
    def _slugify(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
