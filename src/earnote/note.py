import json
import re
from datetime import date
from pathlib import Path

NO_SPACE_LANGUAGES = {"ja", "zh", "th"}
PARAGRAPH_SECONDS = 60


def paragraphs(sentences, seconds=PARAGRAPH_SECONDS):
    groups = []
    for sentence in sentences:
        if (
            not groups
            or sentence.get("speaker") != groups[-1][0].get("speaker")
            or sentence["start"] - groups[-1][0]["start"] >= seconds
        ):
            groups.append([])
        groups[-1].append(sentence)
    return groups


def join(group, language):
    return ("" if language in NO_SPACE_LANGUAGES else " ").join(s["text"] for s in group)


def format_time(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def parse_time(label):
    seconds = 0
    for part in label.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def timestamp(seconds, meta):
    label = format_time(seconds)
    if not meta.get("youtube"):
        return f"[{label}]"
    separator = "&" if "?" in meta["source"] else "?"
    return f"[{label}]({meta['source']}{separator}t={int(seconds)}s)"


def link_timestamps(text, meta):
    pattern = r"\[[^\]]*\]\([^)]*\)|\(?\[?(?<![\d:])(\d{1,2}(?::\d{2}){1,2})(?![\d:])\]?\)?"
    return re.sub(pattern, lambda m: timestamp(parse_time(m.group(1)), meta) if m.group(1) else m.group(0), text)


def render(meta, groups, language, engine, summary=None, translations=None):
    fields = {
        "title": meta["title"],
        "source": meta["source"],
        "channel": meta.get("channel"),
        "published": meta.get("published"),
        "duration": meta.get("duration"),
        "language": language,
        "speakers": meta.get("speakers"),
        "transcribed": f"{date.today().isoformat()}, {engine}",
    }
    lines = ["---"]
    lines += [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in fields.items() if value]
    lines += ["---", "", f"# {meta['title']}", ""]
    if summary:
        lines += [link_timestamps(summary.strip(), meta), ""]
    lines += ["## Transcript", ""]
    for i, group in enumerate(groups):
        speaker = f" {group[0]['speaker']}:" if group[0].get("speaker") else ""
        lines += [f"**{timestamp(group[0]['start'], meta)}{speaker}** {join(group, language)}", ""]
        if translations and translations[i]:
            lines += ["> " + translations[i].strip().replace("\n", "\n> "), ""]
    return "\n".join(lines)


def note_path(out_dir, title):
    name = re.sub(r'[\\/:*?"<>|\s]+', " ", title).strip()[:120] or "transcript"
    path = Path(out_dir) / f"{name}.md"
    count = 2
    while path.exists():
        path = Path(out_dir) / f"{name} ({count}).md"
        count += 1
    return path
