"""
scheduler.py — Assign assembled scripts to channels and produce a posting calendar.

Strategy: round-robin scripts across channels, one post per channel per day,
starting from tomorrow (or a user-supplied date).
"""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional


class Scheduler:
    def __init__(self, output_dir: str = "output/schedules"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Calendar generation
    # ------------------------------------------------------------------

    def create_calendar(
        self,
        scripts: List[Dict],
        channels: List[str],
        start_date: Optional[str] = None,
        post_times: Optional[Dict[str, str]] = None,
    ) -> List[Dict]:
        """
        Assign scripts to channels one-per-day-per-channel.

        Args:
            scripts:    List of assembled script dicts.
            channels:   List of channel identifiers (e.g. ['tiktok_main', 'ig_main']).
            start_date: ISO date string 'YYYY-MM-DD'. Defaults to tomorrow.
            post_times: Per-channel posting time, e.g. {'tiktok_main': '18:00'}.
                        Defaults to 18:00 for every channel.

        Returns:
            List of calendar entry dicts, sorted by datetime.
        """
        if not scripts:
            return []
        if not channels:
            raise ValueError("At least one channel is required.")

        # Resolve start date
        if start_date:
            base = datetime.strptime(start_date, "%Y-%m-%d")
        else:
            base = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

        # Default posting time per channel
        default_time = "18:00"
        times = {ch: default_time for ch in channels}
        if post_times:
            times.update(post_times)

        # Each channel tracks its own "next available" date
        channel_next_date: Dict[str, datetime] = {ch: base for ch in channels}

        calendar: List[Dict] = []
        for i, script in enumerate(scripts):
            channel = channels[i % len(channels)]
            post_date = channel_next_date[channel]
            post_time = times[channel]

            calendar.append(
                {
                    "script_id": script["id"],
                    "topic": script["topic"],
                    "category": script.get("category", ""),
                    "channel": channel,
                    "date": post_date.strftime("%Y-%m-%d"),
                    "time": post_time,
                    "datetime": post_date.strftime(f"%Y-%m-%d {post_time}"),
                    "status": "scheduled",
                }
            )

            # Advance this channel's next date by 1 day
            channel_next_date[channel] = post_date + timedelta(days=1)

        calendar.sort(key=lambda e: e["datetime"])
        return calendar

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_calendar(self, calendar: List[Dict]) -> Path:
        """Write CSV, JSON, and a human-readable summary. Returns CSV path."""
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

        csv_path = self.output_dir / f"calendar_{ts}.csv"
        json_path = self.output_dir / f"calendar_{ts}.json"
        summary_path = self.output_dir / f"calendar_{ts}_summary.txt"

        # CSV
        fieldnames = ["datetime", "channel", "topic", "category", "script_id", "status"]
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(calendar)

        # JSON
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(calendar, f, indent=2, ensure_ascii=False)

        # Human-readable summary grouped by channel
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write("POSTING CALENDAR\n")
            f.write("=" * 60 + "\n")
            stats = self.get_posting_stats(calendar)
            for ch, s in stats.items():
                f.write(
                    f"\n  Channel : {ch}\n"
                    f"  Posts   : {s['total_posts']}\n"
                    f"  Range   : {s['first_post']}  →  {s['last_post']}\n"
                )
            f.write("\n" + "=" * 60 + "\n\n")

            current_channel = None
            for entry in sorted(calendar, key=lambda e: (e["channel"], e["datetime"])):
                if entry["channel"] != current_channel:
                    f.write(f"\n[{entry['channel'].upper()}]\n")
                    f.write("-" * 50 + "\n")
                    current_channel = entry["channel"]
                f.write(f"  {entry['datetime']}   {entry['topic'][:50]}\n")

        print(f"  CSV     : {csv_path}")
        print(f"  JSON    : {json_path}")
        print(f"  Summary : {summary_path}")
        return csv_path

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def get_posting_stats(self, calendar: List[Dict]) -> Dict[str, Dict]:
        groups: Dict[str, List[Dict]] = {}
        for entry in calendar:
            groups.setdefault(entry["channel"], []).append(entry)

        return {
            ch: {
                "total_posts": len(entries),
                "first_post": min(e["date"] for e in entries),
                "last_post": max(e["date"] for e in entries),
                "unique_days": len({e["date"] for e in entries}),
            }
            for ch, entries in groups.items()
        }
