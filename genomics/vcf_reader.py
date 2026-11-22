"""Conservative educational VCF v4.x reader for ANKH research.

Parses single-ALT SNV/short-indel records; it never infers patient disease,
variant pathogenicity, or genomic confirmation of a mammogram.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys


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


def parse_vcf(path: str | Path, *, max_records: int = 10000) -> list[Variant]:
    """Parse a small local plain-text VCF without adding clinical assertions."""
    path = Path(path)
    if path.stat().st_size > 20_000_000:
        raise VCFError("File exceeds the 20 MB educational MVP limit")
    records: list[Variant] = []
    saw_version = saw_header = False
    try:
        with path.open("r", encoding="utf-8-sig") as handle:
            for line_number, raw in enumerate(handle, 1):
                line = raw.rstrip("\r\n")
                if not line:
                    continue
                if line.startswith("##"):
                    if line.startswith("##fileformat=VCFv4."):
                        saw_version = True
                    continue
                if line.startswith("#"):
                    fields = line.split("\t")
                    if fields[:8] != ["#CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO"]:
                        raise VCFError(f"Line {line_number}: unsupported VCF header")
                    if saw_header:
                        raise VCFError("Duplicate VCF header")
                    saw_header = True
                    continue
                if not saw_version or not saw_header:
                    raise VCFError(f"Line {line_number}: VCF version/header missing")
                columns = line.split("\t")
                if len(columns) < 8:
                    raise VCFError(f"Line {line_number}: expected at least eight columns")
                chrom, pos, rid, ref, alt, qual, filt, metadata = columns[:8]
                if not chrom or not ref or not alt or alt == "." or "," in alt:
                    raise VCFError(f"Line {line_number}: unsupported or missing allele")
                if not all(c.upper() in "ACGTN" for c in ref + alt):
                    raise VCFError(f"Line {line_number}: structural/symbolic alleles not supported")
                try:
                    position = int(pos)
                    quality = None if qual == "." else float(qual)
                except ValueError as exc:
                    raise VCFError(f"Line {line_number}: invalid position or quality") from exc
                if position < 1 or not filt:
                    raise VCFError(f"Line {line_number}: invalid position or FILTER")
                info: dict[str, str | bool] = {}
                if metadata not in (".", ""):
                    for field in metadata.split(";"):
                        if not field:
                            raise VCFError(f"Line {line_number}: empty INFO field")
                        key, separator, val = field.partition("=")
                        if not key or key in info:
                            raise VCFError(f"Line {line_number}: duplicate/empty INFO key")
                        info[key] = val if separator else True
                records.append(Variant(chrom, position, None if rid == "." else rid, ref, alt, quality, filt, info))
                if len(records) > max_records:
                    raise VCFError("VCF exceeds the configured record limit")
    except UnicodeError as exc:
        raise VCFError("Expected a UTF-8 plain-text VCF") from exc
    if not saw_version or not saw_header:
        raise VCFError("Missing VCFv4.x metadata or column header")
    return records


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
