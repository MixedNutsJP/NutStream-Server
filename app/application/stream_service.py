"""ストリーミング応答の組立（X-Accel ヘッダの素材を返す）。

Python はバイト列に触れない。実際の Range/206 送出は nginx が行う。
音質選択（quality）では、variant があれば `/_variants/` を、無ければ原音 `/_music/` を指す。
"""

from __future__ import annotations

from app.application.results import StreamTarget
from app.domain.errors import NotFoundError
from app.domain.models import Quality
from app.domain.ports import TrackRepository, VariantStore

_CONTENT_TYPE_BY_EXT: dict[str, str] = {
    ".flac": "audio/flac",
    ".mp3": "audio/mpeg",
}
_DEFAULT_CONTENT_TYPE = "application/octet-stream"


def _content_type_for(rel_path: str) -> str:
    lower = rel_path.lower()
    for ext, mime in _CONTENT_TYPE_BY_EXT.items():
        if lower.endswith(ext):
            return mime
    return _DEFAULT_CONTENT_TYPE


def _codec_for(content_type: str) -> str:
    return "flac" if content_type == "audio/flac" else "mp3"


class StreamService:
    def __init__(
        self,
        tracks: TrackRepository,
        variants: VariantStore,
        music_prefix: str,
        variants_prefix: str,
    ) -> None:
        self._tracks = tracks
        self._variants = variants
        self._music_prefix = music_prefix
        self._variants_prefix = variants_prefix

    def build(self, track_id: int, quality: Quality) -> StreamTarget:
        track = self._tracks.get(track_id)
        if track is None:
            raise NotFoundError(f"track {track_id} は存在しません")
        rel_path = track.rel_path

        if quality is not Quality.ORIGIN:
            variant_rel = self._variants.resolved_rel(rel_path, quality)
            if variant_rel is not None:
                return StreamTarget(
                    accel_location=self._variants_prefix,
                    rel_path=variant_rel,
                    content_type="audio/mpeg",
                    codec="mp3",
                    title=track.title,
                )
        # origin、または variant 未生成 FLAC・MP3 原本 → 原音にフォールバック。
        content_type = _content_type_for(rel_path)
        return StreamTarget(
            accel_location=self._music_prefix,
            rel_path=rel_path,
            content_type=content_type,
            codec=_codec_for(content_type),
            title=track.title,
        )
