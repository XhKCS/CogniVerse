"""Call the same pinned KaTeX renderer used by the offline evaluator."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


def check_renderable(latex: str, *, node: str, project_root: Path) -> bool | None:
    if not latex:
        return False
    script = project_root / "scripts" / "render" / "check.mjs"
    if not script.is_file():
        return None
    try:
        completed = subprocess.run(
            [node, str(script)],
            input=json.dumps({"sample_id": "web", "latex": latex}) + "\n",
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        record = json.loads(completed.stdout.strip().splitlines()[-1])
        return bool(record.get("ok"))
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None
