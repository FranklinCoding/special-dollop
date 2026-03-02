#!/usr/bin/env python3
"""Pop Culture Content Engine — CLI Orchestrator

Commands:
  python pipeline.py --generate 10
  python pipeline.py --generate 20 --topics celebrity_feuds film_secrets
  python pipeline.py --status
  python pipeline.py --export-assembly
  python pipeline.py --schedule --channels tiktok_main ig_main
  python pipeline.py --schedule --channels tiktok_main --start-date 2025-04-01
  python pipeline.py --demo
  python pipeline.py --review SCRIPT_ID
  python pipeline.py --flag SCRIPT_ID
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Auto-load .env if present
_env = Path(__file__).parent / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

from src.topic_loader import TopicLoader
from src.script_generator import ScriptGenerator
from src.queue_manager import QueueManager
from src.assembly_exporter import AssemblyExporter
from src.scheduler import Scheduler


# ---------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------

def cmd_generate(args, queue: QueueManager) -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY not set.")
        print("  export ANTHROPIC_API_KEY=your_key_here")
        print("  Or use --demo to load sample scripts without an API call.")
        sys.exit(1)

    loader = TopicLoader("config/topics.yaml")
    cats = args.topics if args.topics else None
    topics = loader.sample_topics(args.generate, categories=cats)

    print(f"\nGenerating {len(topics)} scripts via Claude API...")
    generator = ScriptGenerator(api_key=api_key)
    results = generator.generate_batch(topics)

    added = flagged = 0
    for r in results:
        queue.add_script(r)
        added += 1
        if r.get("flagged"):
            flagged += 1

    print(f"\n{added} scripts added to queue. {flagged} flagged for review.")
    print("Run --status to see the full queue.")


def cmd_status(queue: QueueManager) -> None:
    stats = queue.get_stats()
    print("\n=== Queue Status ===")
    pipeline_stages = ["generated", "reviewed", "assembled", "scheduled", "posted"]
    for stage in pipeline_stages:
        count = stats.get(stage, 0)
        bar = "#" * min(count, 30)
        print(f"  {stage:<12} {count:>4}  {bar}")
    print(f"  {chr(45)*30}")
    print(f"  {chr(102)+chr(108)+chr(97)+chr(103)+chr(103)+chr(101)+chr(100):<12} {stats.get(chr(102)+chr(108)+chr(97)+chr(103)+chr(103)+chr(101)+chr(100), 0):>4}  (may overlap above)")
    print(f"  total       {stats.get(chr(116)+chr(111)+chr(116)+chr(97)+chr(108), 0):>4}")

    recent = queue.get_recent(15)
    if recent:
        print("\n=== Recent Scripts (newest first) ===")
        for s in recent:
            flag = "[!]" if s.get("flagged") else "   "
            sid = s["id"]
            status = s.get("status", "?")
            topic = s["topic"][:52]
            wc = s.get("word_count", 0)
            print(f"  {flag} {sid}  [{status:<10}]  {topic:<52}  ({wc}w)")


def cmd_export_assembly(queue: QueueManager) -> None:
    scripts = queue.get_by_status("reviewed")
    if not scripts:
        print("No reviewed scripts ready for assembly.")
        print("Mark scripts reviewed:  python pipeline.py --review SCRIPT_ID")
        return
    exporter = AssemblyExporter("output/capcut")
    print(f"\nExporting {len(scripts)} CapCut configs...")
    for script in scripts:
        path = exporter.export(script)
        queue.update_status(script["id"], "assembled")
        print(f"  {path}")
    print(f"\n{len(scripts)} configs written to output/capcut/")


def cmd_schedule(args, queue: QueueManager) -> None:
    scripts = queue.get_by_status("assembled")
    if not scripts:
        print("No assembled scripts to schedule.")
        print("Run --export-assembly first.")
        return
    channels = args.channels or ["channel_1", "channel_2"]
    scheduler = Scheduler("output/schedules")
    calendar = scheduler.create_calendar(scripts, channels, start_date=args.start_date)
    print(f"\nScheduling {len(calendar)} posts across {len(channels)} channel(s)...")
    for entry in calendar:
        queue.update_status(entry["script_id"], "scheduled",
                            scheduled_date=entry["date"], channel=entry["channel"])
    scheduler.export_calendar(calendar)
    stats = scheduler.get_posting_stats(calendar)
    for ch, s in stats.items():
        total = s["total_posts"]
        first = s["first_post"]
        last = s["last_post"]
        print(f"  {ch}: {total} posts  ({first} to {last})")


def cmd_demo(queue: QueueManager) -> None:
    sample_path = Path("examples/sample_scripts.json")
    if not sample_path.exists():
        print("Sample scripts not found at examples/sample_scripts.json")
        return
    with open(sample_path, encoding="utf-8") as fh:
        scripts = json.load(fh)
    print(f"\nLoading {len(scripts)} sample scripts (no API call)...")
    topic_key = "topic"
    for s in scripts:
        queue.add_script(s)
        flag = "[!] " if s.get("flagged") else "    "
        print(f"  {flag}{s.get(topic_key, '')[:65]}")
    print(f"\n{len(scripts)} sample scripts loaded. Run --status to verify.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pop Culture Content Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--generate", type=int, metavar="N",
                        help="Generate N scripts via Claude API")
    parser.add_argument("--topics", nargs="+", metavar="CATEGORY",
                        help="Filter generation to specific categories")
    parser.add_argument("--status", action="store_true",
                        help="Show queue status")
    parser.add_argument("--export-assembly", action="store_true",
                        help="Export CapCut configs for reviewed scripts")
    parser.add_argument("--schedule", action="store_true",
                        help="Generate posting calendar from assembled scripts")
    parser.add_argument("--channels", nargs="+", metavar="CH",
                        help="Channel names for scheduling")
    parser.add_argument("--start-date", metavar="YYYY-MM-DD",
                        help="Calendar start date (default: tomorrow)")
    parser.add_argument("--demo", action="store_true",
                        help="Load example scripts without hitting the API")
    parser.add_argument("--review", metavar="ID",
                        help="Mark a script as reviewed/approved")
    parser.add_argument("--flag", metavar="ID",
                        help="Flag a script for human review")
    args = parser.parse_args()

    any_cmd = any([args.generate, args.status, args.export_assembly,
                   args.schedule, args.demo, args.review, args.flag])
    if not any_cmd:
        parser.print_help()
        return

    queue = QueueManager("data/scripts.db")

    if args.generate:
        cmd_generate(args, queue)
    if args.status:
        cmd_status(queue)
    if args.export_assembly:
        cmd_export_assembly(queue)
    if args.schedule:
        cmd_schedule(args, queue)
    if args.demo:
        cmd_demo(queue)
    if args.review:
        queue.update_status(args.review, "reviewed")
        print(f"Script {args.review} marked as reviewed.")
    if args.flag:
        queue.flag_script(args.flag)
        print(f"Script {args.flag} flagged for review.")


if __name__ == "__main__":
    main()
