import subprocess
from pathlib import Path


class FetchError(Exception):
    pass


def fetch(source, workdir):
    if Path(source).is_file():
        path = Path(source)
        return path, {"title": path.stem, "source": str(path.resolve())}

    import yt_dlp

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(workdir / "download.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "extract_flat": "in_playlist",
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            info = ydl.extract_info(source, download=False)
            if info.get("_type") == "playlist":
                raise FetchError("That link is a playlist or a feed. Pass the link to a single episode or video.")
            info = ydl.process_ie_result(info, download=True)
        except yt_dlp.utils.DownloadError as error:
            raise FetchError(f"Could not download {source}: {error}. If this keeps happening, update yt-dlp.") from None
        path = Path(ydl.prepare_filename(info))

    published = info.get("upload_date")
    if published:
        published = f"{published[:4]}-{published[4:6]}-{published[6:]}"
    return path, {
        "title": info.get("title") or path.stem,
        "source": info.get("webpage_url") or source,
        "channel": info.get("channel") or info.get("uploader"),
        "published": published,
        "youtube": (info.get("extractor_key") or "").lower().startswith("youtube"),
    }


def to_wav(path, workdir):
    wav = workdir / "audio.wav"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
        check=True,
    )
    return wav


def duration(wav):
    return (Path(wav).stat().st_size - 44) / 32000
