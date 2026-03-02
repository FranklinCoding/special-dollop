# Pop Culture Content Engine

An automated pipeline that generates viral short-form video scripts via the Claude API, exports CapCut assembly configs, and schedules posts across multiple social channels.

---

## Quick Start

```bash
# 1. Clone and enter the repo
git clone <repo-url> && cd special-dollop

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set your API key
cp .env.example .env
# Edit .env and add your Anthropic API key

# 4. Run the demo (no API call)
python pipeline.py --demo
python pipeline.py --status
```

---

## CLI Commands

```bash
# Generate scripts via Claude API
python pipeline.py --generate 10
python pipeline.py --generate 20 --topics celebrity_feuds film_secrets

# Show queue status
python pipeline.py --status

# Load sample scripts without hitting the API
python pipeline.py --demo

# Review / flag a script
python pipeline.py --review SCRIPT_ID
python pipeline.py --flag SCRIPT_ID

# Export CapCut assembly configs for reviewed scripts
python pipeline.py --export-assembly

# Generate posting calendar
python pipeline.py --schedule --channels tiktok_main ig_main
python pipeline.py --schedule --channels tiktok_main --start-date 2026-04-01
```

---

## Pipeline Stages

```
generated → reviewed → assembled → scheduled → posted
```

| Stage | How to advance |
|-------|---------------|
| `generated` | Script created by Claude API or loaded via `--demo` |
| `reviewed` | `python pipeline.py --review SCRIPT_ID` |
| `assembled` | `python pipeline.py --export-assembly` |
| `scheduled` | `python pipeline.py --schedule` |
| `posted` | Manual — mark after publishing to social media |

---

## Folder Structure

```
special-dollop/
├── pipeline.py              # CLI entry point
├── requirements.txt         # Python dependencies
├── .env                     # API key (not committed)
├── .env.example             # Template for .env
│
├── config/
│   └── topics.yaml          # 50 seed topics across 5 categories
│
├── src/
│   ├── topic_loader.py      # Loads and round-robins topics from YAML
│   ├── script_generator.py  # Claude API integration + quality gates
│   ├── queue_manager.py     # SQLite queue (data/scripts.db)
│   ├── assembly_exporter.py # CapCut JSON config generator
│   └── scheduler.py         # Round-robin posting calendar
│
├── data/
│   └── scripts.db           # SQLite database (auto-created)
│
├── examples/
│   └── sample_scripts.json  # 5 hardcoded scripts for --demo mode
│
└── output/
    ├── capcut/              # CapCut JSON configs (one per script)
    └── schedules/           # Posting calendars (CSV + JSON)
```

---

## CapCut Assembly Guide

After running `--export-assembly`, each reviewed script gets a JSON config in `output/capcut/`.

**Filename format:** `{script_id}_{topic_slug}.json`

**What the config includes:**
- `video_spec` — 1080×1920, 9:16, 30 FPS, max 60 seconds
- `voiceover` — full script text ready for TTS (ElevenLabs or CapCut AI)
- `captions` — timed caption segments (hook / body beats / CTA)
- `text_overlays` — hook title overlay with slam animation
- `background` — B-roll search query and color grading preset
- `music` — suggested genre, volume at 12%
- `cut_rhythm` — clip durations (5s, 6s, 7s pattern)
- `export_settings` — H.264, 8000k bitrate
- `capcut_manual_steps` — step-by-step import instructions
- `automation_hooks` — FFmpeg and Whisper commands for automation

**To use in CapCut:**
1. Open CapCut Desktop
2. Create a new 9:16 project
3. Follow the steps in `capcut_manual_steps` inside the JSON
4. Use `voiceover.text` as your TTS input
5. Import B-roll clips matching `background.broll_query`

---

## Topic Customization

Topics live in `config/topics.yaml`. Each category has a `label` and a `topics` list.

**Category keys** (used with `--topics` flag):
- `celebrity_feuds`
- `film_secrets`
- `music_drama`
- `tv_moments`
- `throwback_retrospectives`

**To add a topic:**
```yaml
celebrity_feuds:
  label: "Celebrity Feuds & Drama"
  topics:
    - "Your New Topic: Subtitle Here"   # add to the list
```

**To add a new category:**
```yaml
sports_drama:
  label: "Sports Drama & Scandals"
  topics:
    - "Topic One"
    - "Topic Two"
```

Then use it with: `python pipeline.py --generate 5 --topics sports_drama`
