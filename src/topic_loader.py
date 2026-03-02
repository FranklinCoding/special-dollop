"""
topic_loader.py — Load and rotate topics from topics.yaml.
"""

import random
import yaml
from pathlib import Path
from typing import Dict, List, Optional


class TopicLoader:
    def __init__(self, config_path: str = "config/topics.yaml"):
        self.config_path = Path(config_path)
        self._data = self._load()

    def _load(self) -> Dict:
        with open(self.config_path, encoding="utf-8") as f:
            return yaml.safe_load(f)

    @property
    def categories(self) -> Dict:
        return self._data.get("categories", {})

    def get_category_names(self) -> List[str]:
        return list(self.categories.keys())

    def get_topics(self, category: str) -> List[str]:
        return list(self.categories.get(category, {}).get("topics", []))

    def sample_topics(
        self,
        n: int,
        categories: Optional[List[str]] = None,
    ) -> List[Dict]:
        """
        Sample n topics rotating round-robin across categories.
        Avoids repeats within a session; resets pool if exhausted.
        """
        cats = categories or self.get_category_names()
        # Validate requested categories exist
        cats = [c for c in cats if c in self.categories]
        if not cats:
            raise ValueError(f"No valid categories found. Available: {self.get_category_names()}")

        # Build per-category shuffle pools
        pools: Dict[str, List[str]] = {}
        for cat in cats:
            pool = self.get_topics(cat)
            random.shuffle(pool)
            pools[cat] = pool

        result = []
        cat_index = 0
        for _ in range(n):
            # Find next category that still has topics (cycle)
            attempts = 0
            while attempts < len(cats):
                cat = cats[cat_index % len(cats)]
                if pools[cat]:
                    break
                # Refill exhausted pool
                refill = self.get_topics(cat)
                random.shuffle(refill)
                pools[cat] = refill
                cat_index += 1
                attempts += 1

            cat = cats[cat_index % len(cats)]
            topic_str = pools[cat].pop()
            result.append(
                {
                    "topic": topic_str,
                    "category": cat,
                    "category_label": self.categories[cat].get("label", cat),
                }
            )
            cat_index += 1

        return result

    def all_topics_flat(self) -> List[Dict]:
        """Return every topic across all categories as a flat list."""
        result = []
        for cat, data in self.categories.items():
            for topic in data.get("topics", []):
                result.append(
                    {
                        "topic": topic,
                        "category": cat,
                        "category_label": data.get("label", cat),
                    }
                )
        return result
