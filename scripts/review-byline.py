"""Render the model and effort recorded for a review."""

import json
from pathlib import Path
import re
import sys


EFFORT = r"minimal|low|medium|high|xhigh|max"


def label(model, effort):
    if not isinstance(model, str):
        return ""
    model = re.sub(r"^(?:codex|claude|vibe|opencode)/", "", model.strip(), flags=re.I)
    if not re.fullmatch(r"[\w][\w .:/-]*", model, re.ASCII) or model.lower() in {
        "codex", "claude", "vibe", "opencode", "unknown",
    }:
        return ""
    if match := re.fullmatch(r"gpt-(\d+(?:\.\d+)*)(?:-(sol|luna))?", model, re.I):
        model = f"GPT-{match[1]}" + (f" {match[2].title()}" if match[2] else "")
    return f"{model} · {effort} effort" if isinstance(effort, str) and re.fullmatch(EFFORT, effort) else model


def read_record(path):
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a JSON object")
    return data


def recorded(record):
    return label(record.get("model"), next((record[key] for key in ("effective_effort", "variant", "effort")
                                           if isinstance(record.get(key), str) and re.fullmatch(EFFORT, record[key])), None))


def byline(round_dir, header):
    draft = read_record(round_dir / "draft.metrics.json")
    if draft.get("phase") in (None, "drafting") and (writer := recorded(draft)):
        return writer
    if match := re.fullmatch(rf"(.+?)\s*·\s*({EFFORT}) effort", header):
        return label(match[1], match[2])
    model = re.split(r"\s*[,()]|\s+(?:effort\s|(?:light|quick|standard|heavy|deep) review\b)", header, maxsplit=1)[0]
    if match := re.search(rf"(?:\beffort\s+({EFFORT})\b|\(\s*({EFFORT})\b)", header):
        if writer := label(model, match[1] or match[2]):
            return writer
    workers = read_record(round_dir / "models.json")
    labels = dict.fromkeys(recorded(worker) for worker in workers.values()
                           if isinstance(worker, dict) and worker.get("status") != "failed"
                           and worker.get("code", 0) == 0)
    return " + ".join(filter(None, labels)) or label(model, None)


if __name__ == "__main__":
    try:
        print(byline(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else ""))
    except (OSError, ValueError) as error:
        sys.exit(f"review-byline: {error}")
