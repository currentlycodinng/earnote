import json
import os
import urllib.request

from .note import format_time, join

CHUNK_CHARS = {"dense": 2500, "default": 7000}


class LLM:
    def __init__(self, url, model):
        self.url = url.rstrip("/") + "/chat/completions"
        self.model = model
        self.key = os.environ.get("EARNOTE_LLM_KEY")
        self.ollama = ":11434/" in self.url

    def ask(self, prompt):
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
        if self.ollama:
            body["reasoning_effort"] = "none"
        request = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)["choices"][0]["message"]["content"].strip()


def chunks(groups, language):
    limit = CHUNK_CHARS["dense" if language in {"ja", "zh", "ko", "th"} else "default"]
    batch, size = [], 0
    for group in groups:
        speaker = f" {group[0]['speaker']}:" if group[0].get("speaker") else ""
        line = f"[{format_time(group[0]['start'])}]{speaker} {join(group, language)}"
        if batch and size + len(line) > limit:
            yield "\n".join(batch)
            batch, size = [], 0
        batch.append(line)
        size += len(line)
    if batch:
        yield "\n".join(batch)


def summarize(llm, groups, language, target):
    if any(group[0].get("speaker") for group in groups):
        layout = "each paragraph starts with its timestamp and its speaker"
        who = "Say who said or did what, using the speaker labels or the names they use for each other."
    else:
        layout = "each paragraph starts with its timestamp; there are no speaker labels"
        who = ("Refer to people only by the names they use. Never write \"the speaker\", \"the second speaker\" "
               "or similar, and do not assume a change of paragraph means a change of speaker.")
    notes = [
        llm.ask(
            f"Below is part of a transcript; {layout}. List its main points in {target} as short bullet points. "
            f"Keep concrete names and numbers exactly as said. {who} Start every bullet with the [m:ss] timestamp "
            "of the paragraph it comes from. Output only the bullets.\n\n" + part
        )
        for part in chunks(groups, language)
    ]
    return llm.ask(
        f"These are notes on consecutive parts of one recording. Write in {target}, using only what is in the notes. "
        f"{who} Follow this template exactly:\n\n"
        "## Summary\n<one plain paragraph on what the recording says, with its concrete numbers>\n\n"
        "## Key points\n- [m:ss] <point>\n- [m:ss] <point>\n\n"
        "Give 5 to 8 key points, the most important ones only, each starting with the [m:ss] timestamp from the notes. "
        "No other text.\n\nNotes:\n" + "\n\n".join(notes)
    )


def translate(llm, groups, language, target):
    return [
        llm.ask(f"Translate this transcript paragraph into natural {target}. Output only the translation.\n\n{join(group, language)}")
        for group in groups
    ]
