"""Conservative educational VCF v4.x reader for ANKH research.

Parses single-ALT SNV/short-indel records; it never infers patient disease,
variant pathogenicity, or genomic confirmation of a mammogram.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
import math
from contextlib import closing
import re
from .io_utils import text_lines


@dataclass(frozen=True)
class Variant:
    chromosome: str
    position: int
    record_id: str | None
    reference: str
    alternate: str
    quality: float | None
    filters: str
    info: dict[str, str | bool]

    def to_dict(self) -> dict:
        return asdict(self)


class VCFError(ValueError):
    """Malformed or unsupported MVP VCF input."""


def read_vcf(path: str | Path, *, max_records: int = 10000) -> tuple[list[Variant], dict]:
    """Read biallelic small variants; reject sample columns rather than discard GT."""
    if isinstance(max_records, bool) or max_records < 1:
        raise VCFError("Invalid record limit")
    records = []
    metadata = {}
    saw_header = False
    try:
        with closing(text_lines(path)) as lines:
            for number, raw in enumerate(lines, 1):
                line = raw.rstrip("\r\n")
                if not line:
                    continue
                if line.startswith("##"):
                    if saw_header:
                        raise VCFError("Metadata after column header")
                    key, sep, value = line[2:].partition("=")
                    if key in ("fileformat", "reference", "source", "fileDate"):
                        if not sep or key in metadata:
                            raise VCFError("Duplicate or malformed VCF metadata")
                        metadata[key] = value
                    continue
                if line.startswith("#"):
                    expected = ["#CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO"]
                    fields = line.split("\t")
                    if fields != expected:
                        raise VCFError("Unsupported VCF header/sample genotype columns")
                    if saw_header:
                        raise VCFError("Duplicate VCF header")
                    if not re.fullmatch(r"VCFv4\.[0-3]", metadata.get("fileformat", "")):
                        raise VCFError("Missing/unsupported VCF version (4.0–4.3 only)")
                    saw_header = True
                    continue
                if not saw_header:
                    raise VCFError("VCF version/header missing")
                columns = line.split("\t")
                if len(columns) != 8:
                    raise VCFError("Expected exactly eight columns; sample genotypes unsupported")
                chrom, pos, rid, ref, alt, qual, filt, info_text = columns
                if not chrom or any(c.isspace() for c in chrom) or chrom == ".":
                    raise VCFError("Invalid chromosome")
                if not ref or not alt or alt == "." or "," in alt:
                    raise VCFError("unsupported or missing allele")
                if not re.fullmatch("[ACGTNacgtn]+", ref + alt):
                    raise VCFError("Unsupported structural/symbolic allele")
                if ref.upper() == alt.upper():
                    raise VCFError("REF equals ALT")
                try:
                    position = int(pos)
                    quality = None if qual == "." else float(qual)
                except ValueError as exc:
                    raise VCFError("invalid position or quality") from exc
                if position < 1 or not filt or (quality is not None and (not math.isfinite(quality) or quality < 0)):
                    raise VCFError("invalid position, quality or FILTER")
                info = {}
                if info_text != ".":
                    for item in info_text.split(";"):
                        key, sep, value = item.partition("=")
                        if not key or key in info or (sep and not value):
                            raise VCFError("Duplicate/empty INFO field")
                        info[key] = value if sep else True
                records.append(Variant(chrom, position, None if rid == "." else rid,
                                       ref.upper(), alt.upper(), quality, filt, info))
                if len(records) > max_records:
                    raise VCFError("VCF record limit exceeded")
    except ValueError as exc:
        if isinstance(exc, VCFError):
            raise
        raise VCFError(str(exc)) from exc
    if not saw_header:
        raise VCFError("Missing VCFv4.x metadata or column header")
    return records, metadata


def parse_vcf(path: str | Path, *, max_records: int = 10000) -> list[Variant]:
    return read_vcf(path, max_records=max_records)[0]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python -m genomics.vcf_reader PATH_TO_LOCAL.vcf", file=sys.stderr)
        return 2
    try:
        variants = parse_vcf(args[0])
    except (OSError, VCFError) as exc:
        print(f"VCF input rejected: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": "parsed_not_clinically_interpreted", "record_count": len(variants), "variants": [v.to_dict() for v in variants]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
