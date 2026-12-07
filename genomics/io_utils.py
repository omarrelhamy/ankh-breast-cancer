"""Bounded UTF-8 input, including gzip/BGZF; no archive extraction."""
from pathlib import Path
import gzip
import zlib

MAX_BYTES = 20_000_000


def text_lines(path, *, max_bytes=MAX_BYTES):
    path = Path(path)
    if path.stat().st_size > max_bytes:
        raise ValueError('Input exceeds compressed/plain byte limit')
    with path.open('rb') as raw:
        magic = raw.read(2)
    opener = gzip.open if magic == b'\x1f\x8b' else open
    consumed = 0
    try:
        with opener(path, 'rb') as handle:
            while True:
                line = handle.readline(min(max_bytes - consumed + 1, 1_000_001))
                if not line:
                    break
                consumed += len(line)
                if consumed > max_bytes or len(line) > 1_000_000:
                    raise ValueError('Decompressed byte/line limit exceeded')
                yield line.decode('utf-8-sig' if consumed == len(line) else 'utf-8')
    except (UnicodeError, EOFError, gzip.BadGzipFile, zlib.error) as exc:
        raise ValueError('Expected intact UTF-8 text or gzip input') from exc
