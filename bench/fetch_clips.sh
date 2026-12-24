#!/bin/sh
# Downloads the first 10 minutes of each clip and its human-made subtitles.
set -e
mkdir -p audio refs
tail -n +2 clips.tsv | while IFS="$(printf '\t')" read -r clip lang id _; do
  yt-dlp -q -f bestaudio -x --audio-format wav --postprocessor-args "ffmpeg:-ar 16000 -ac 1" -o "audio/$clip.full.%(ext)s" -- "$id"
  ffmpeg -loglevel error -y -i "audio/$clip.full.wav" -t 600 "audio/$clip.wav" && rm "audio/$clip.full.wav"
  yt-dlp -q --skip-download --write-subs --sub-langs "$lang" --sub-format vtt -o "refs/$clip" -- "$id"
done
