#!/usr/bin/env bash
# 試運転用のサンプル音源を作る（正弦波の FLAC 6 曲。タグとジャケット付き。曲名などはすべて架空）。
#
#   ./scripts/make-sample-music.sh [出力先]     # 既定: ./sample-music
#
# ffmpeg がホストにあればそれを使い、無ければ API イメージ（ffmpeg 同梱）で生成する。
# 後者は先に .env を用意しておくこと（docker compose が .env を読むため）。
set -euo pipefail

OUT="${1:-./sample-music}"
mkdir -p "$OUT"
OUT_ABS="$(cd "$OUT" && pwd)"

ffmpeg_run() {
  if command -v ffmpeg >/dev/null 2>&1; then
    (cd "$OUT_ABS" && ffmpeg "$@")
  else
    docker compose run --rm --no-deps -T -v "$OUT_ABS:/out" -w /out --entrypoint ffmpeg api "$@"
  fi
}

# アーティスト / アルバム / ジャケットの色 / 曲名（3曲）
make_album() {
  local artist="$1" album="$2" color="$3"; shift 3
  mkdir -p "$OUT_ABS/$artist/$album"
  local n=1 title file
  for title in "$@"; do
    file="$artist/$album/$(printf '%02d' "$n") $title.flac"
    ffmpeg_run -y -loglevel error \
      -f lavfi -i "sine=frequency=$((220 + n * 110)):duration=20" \
      -f lavfi -i "color=c=$color:s=512x512" \
      -map 0:a -map 1:v -frames:v 1 -c:a flac -c:v mjpeg -disposition:v attached_pic \
      -metadata:s:v "comment=Cover (front)" \
      -metadata "title=$title" -metadata "album=$album" \
      -metadata "artist=$artist" -metadata "album_artist=$artist" \
      -metadata "track=$n" -metadata "date=2026" \
      "$file"
    echo "  + $file"
    n=$((n + 1))
  done
}

make_album "Sample Orchestra" "First Light" steelblue "Morning" "Noon" "Evening"
make_album "ほしぞら合唱部" "夜空のうた" darkslateblue "ながれぼし" "つきあかり" "よあけまえ"
echo "done: $OUT_ABS"
