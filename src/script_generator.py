"""
script_generator.py — Claude API integration for pop culture video scripts.

Generates structured scripts with hook / body / CTA and applies
quality-gate checks before returning.
"""

import json
import os
import re
import time
from typing import Dict, List, Optional

import anthropic

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------

SCRIPT_PROMPT = """\
You are a viral short-form video scriptwriter specialising in pop culture \
content for TikTok, YouTube Shorts, and Instagram Reels.

Generate a video script about: {topic}
Category: {category_label}

STRICT RULES
1. HOOK (first line only): Must make someone stop scrolling in 2 seconds.
   Use one of these proven openers:
   - "Nobody talks about what really happened when..."
   - "You completely forgot this happened in [year]..."
   - A shocking specific fact (dollar amount, secret decision, wild coincidence)
   - A direct, provocative question
   The hook must be specific, punchy, and impossible to ignore.

2. BODY: Exactly 3–5 short beats. Each beat = 1–2 sentences max.
   - Use REAL names, REAL dates, REAL numbers — no vague waffle.
   - Build tension or escalate toward a satisfying payoff.
   - No beat should be longer than 40 words.

3. CTA: One of:
   - A question to drive comments ("Which side were you on?")
   - "Follow for daily pop culture deep dives"
   - A teaser ("Part 2 is wild…")

4. Length: 150–250 words total (targets ~60 seconds at natural speaking pace).

5. Tone: Conversational, punchy, slightly dramatic. Write how a person talks,
   not how Wikipedia reads.

6. Prefer historical/throwback moments that won't expire.

Return ONLY valid JSON — no markdown fences, no extra text:
{{
  "hook": "The single scroll-stopping opening sentence",
  "body": ["Beat 1", "Beat 2", "Beat 3", "Beat 4"],
  "cta": "The call to action",
  "full_script": "Hook. Beat 1. Beat 2. Beat 3. Beat 4. CTA — as natural flowing spoken text",
  "word_count": 185,
  "energy_score": 8.5,
  "notes": "Optional quality note or empty string"
}}

Energy score: Rate the hook strength and overall energy honestly on a 1–10 scale.
Be strict — reserve 9–10 for genuinely exceptional hooks.
"""

# ---------------------------------------------------------------------------
# Quality thresholds
# ---------------------------------------------------------------------------

MIN_WORDS = 150
MAX_WORDS = 250
MIN_ENERGY = 7.0
MIN_HOOK_LEN = 20
BANNED_HOOK_OPENERS = (
    "in this video",
    "today we",
    "welcome",
    "hi everyone",
    "hey guys",
    "what's up",
)


class ScriptGenerator:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-sonnet-4-6",
    ):
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY not set. "
                "Export it or use --demo to load sample scripts."
            )
        self.client = anthropic.Anthropic(api_key=key)
        self.model = model

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def generate_one(self, topic_data: Dict) -> Dict:
        """Generate and quality-check a single script."""
        prompt = SCRIPT_PROMPT.format(
            topic=topic_data["topic"],
            category_label=topic_data.get("category_label", topic_data.get("category", "")),
        )

        message = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )

        raw = message.content[0].text.strip()
        parsed = self._parse_response(raw, topic_data["topic"])

        result = {**topic_data, **parsed, "status": "generated"}
        return self._apply_quality_checks(result)

    def generate_batch(
        self,
        topics: List[Dict],
        delay: float = 0.4,
    ) -> List[Dict]:
        """Generate scripts for a list of topics with polite rate-limiting."""
        results = []
        for i, topic_data in enumerate(topics):
            label = topic_data["topic"][:55]
            print(f"  [{i + 1:>2}/{len(topics)}] {label:<55}", end=" ", flush=True)
            try:
                script = self.generate_one(topic_data)
                flag_marker = "[FLAGGED]" if script.get("flagged") else "[OK]     "
                wc = script.get("word_count", "?")
                energy = script.get("energy_score", "?")
                print(f"{flag_marker}  {wc}w  energy {energy}/10")
                results.append(script)
            except Exception as exc:
                print(f"[ERROR]   {exc}")
                results.append(
                    {
                        **topic_data,
                        "hook": "",
                        "body": [],
                        "cta": "",
                        "full_script": "",
                        "word_count": 0,
                        "energy_score": 0.0,
                        "flagged": True,
                        "flag_reason": f"Generation error: {exc}",
                        "notes": str(exc),
                        "status": "generated",
                    }
                )
            if i < len(topics) - 1:
                time.sleep(delay)

        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _parse_response(self, raw: str, topic: str) -> Dict:
        """Strip markdown fences and parse JSON from the model response."""
        # Remove ```json ... ``` or ``` ... ``` wrappers
        cleaned = re.sub(r"^```[a-z]*\s*", "", raw.strip())
        cleaned = re.sub(r"\s*```$", "", cleaned.strip())

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Last-ditch: find the first {...} block
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass

        # Fallback — store raw output for human review
        return {
            "hook": "",
            "body": [],
            "cta": "",
            "full_script": raw,
            "word_count": len(raw.split()),
            "energy_score": 0.0,
            "notes": "JSON parse failed — raw output stored in full_script",
        }

    def _apply_quality_checks(self, script: Dict) -> Dict:
        """Flag scripts that fail quality thresholds."""
        flags: List[str] = []

        wc = int(script.get("word_count", 0))
        if wc < MIN_WORDS:
            flags.append(f"Too short ({wc} words; need {MIN_WORDS}+)")
        elif wc > MAX_WORDS:
            flags.append(f"Too long ({wc} words; cap {MAX_WORDS})")

        energy = float(script.get("energy_score", 0))
        if energy < MIN_ENERGY:
            flags.append(f"Low energy ({energy}/10; threshold {MIN_ENERGY})")

        hook = script.get("hook", "")
        if len(hook) < MIN_HOOK_LEN:
            flags.append(f"Hook too short ({len(hook)} chars)")
        if hook.lower().startswith(BANNED_HOOK_OPENERS):
            flags.append("Hook uses a banned opener")

        body = script.get("body", [])
        if len(body) < 3:
            flags.append(f"Too few body beats ({len(body)}; need 3–5)")

        script["flagged"] = bool(flags)
        script["flag_reason"] = "; ".join(flags) if flags else ""
        return script
