"""Tag detection and coloring (Notion-style pills)."""
from __future__ import annotations

import hashlib

# Notion-inspired palette, tuned for a dark background. (background, text)
TAG_PALETTE = [
    ("#4a5568", "#e2e8f0"),  # slate
    ("#6b4f3a", "#f0d9c0"),  # brown
    ("#9a5b2d", "#ffe0c2"),  # orange
    ("#8a7320", "#fdf0c2"),  # yellow
    ("#3f6f52", "#d4f0de"),  # green
    ("#345e8a", "#cfe4ff"),  # blue
    ("#5a4a8a", "#e0d6ff"),  # purple
    ("#8a4a6b", "#ffd6e8"),  # pink
    ("#8a3f3f", "#ffd4d4"),  # red
    ("#2f7d6e", "#c8f3ea"),  # teal
]

# Difficulty tags get a fixed traffic-light color instead of a hashed one.
SEMANTIC_TAGS = {
    "easy": ("#3f6f52", "#d4f0de"),    # green
    "medium": ("#8a7320", "#fdf0c2"),  # amber
    "hard": ("#8a3f3f", "#ffd4d4"),    # red
}


def color_for_tag(tag: str) -> tuple[str, str]:
    """Deterministic, stable color for a tag string (same text -> same color)."""
    key = tag.strip().lstrip("#").lower()
    if key in SEMANTIC_TAGS:
        return SEMANTIC_TAGS[key]
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    idx = int(h[:8], 16) % len(TAG_PALETTE)
    return TAG_PALETTE[idx]


def looks_like_tag_column(header: str) -> bool:
    """True if a column header suggests it holds tags (rendered as pills)."""
    h = str(header).strip().lower()
    return h in ("tag", "tags", "label", "labels", "lab", "labs",
                 "platform", "platforms")
