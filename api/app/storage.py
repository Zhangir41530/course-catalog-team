"""Video files on the server disk (VID-03, SEC-14).

* the format comes from the first bytes of the file, never from Content-Type;
* the name on disk is <random UUID>.mp4 or .webm; the client's file name is ignored;
* the body is read in chunks and counted; over the limit or on a dropped
  connection the partial file is deleted;
* the file is written under a temporary name and renamed only after the checks;
* VIDEO_DIR is never served as static files: only GET /lessons/{id}/video reads it.
"""

import logging
import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

from app.config import settings

log = logging.getLogger("catalog")

HEADER_BYTES = 12


class VideoTooLarge(Exception):
    pass


class UnsupportedVideo(Exception):
    pass


class UploadInterrupted(Exception):
    pass


@dataclass(frozen=True)
class StoredVideo:
    key: str
    type: str
    size: int


def sniff(header: bytes) -> str | None:
    """MP4: 'ftyp' in bytes 4-7; WebM (EBML): 1A 45 DF A3 at the start."""
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "mp4"
    if header[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    return None


def video_dir() -> Path:
    path = settings.video_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def path_for(key: str) -> Path:
    # keys are our own UUID names, but refuse anything that is not a plain file name
    if "/" in key or "\\" in key or key.startswith("."):
        raise ValueError("bad video key")
    return video_dir() / key


def delete_file(key: str | None) -> None:
    if not key:
        return
    try:
        path_for(key).unlink(missing_ok=True)
    except OSError:
        log.error("could not delete a video file (lesson cleanup)")


async def save_stream(chunks: AsyncIterator[bytes], max_bytes: int) -> StoredVideo:
    """Writes the body to <uuid>.part, checks it, renames it. Raises on refusal."""
    directory = video_dir()
    file_id = uuid.uuid4().hex
    temp = directory / f".{file_id}.part"
    size = 0
    header = b""
    kind: str | None = None
    try:
        with temp.open("wb") as out:
            async for chunk in chunks:
                if not chunk:
                    continue
                size += len(chunk)
                if size > max_bytes:
                    raise VideoTooLarge
                if kind is None:
                    header += chunk[: HEADER_BYTES - len(header)]
                    if len(header) >= HEADER_BYTES:
                        kind = sniff(header)
                        if kind is None:
                            raise UnsupportedVideo
                out.write(chunk)
        if kind is None:
            # the whole file is shorter than the header we need
            kind = sniff(header)
            if kind is None or size == 0:
                raise UnsupportedVideo
        key = f"{file_id}.{kind}"
        os.replace(temp, directory / key)
        return StoredVideo(key=key, type=kind, size=size)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
