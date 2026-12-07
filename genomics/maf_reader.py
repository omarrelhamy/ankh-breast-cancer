"""Strict research-only reader of tab-separated MAF mutation records, not cancer diagnoses."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
import csv
from contextlib import closing
import json
import sys
import re
from .io_utils import text_lines

REQUIRED = ("Hugo_Symbol", "Chromosome", "Start_Position", "End_Position",
            "Reference_Allele", "Tumor_Seq_Allele2", "Variant_Classification",
            "Variant_Type", "Tumor_Sample_Barcode")


class MAFError(ValueError):
    """Malformed or unsupported MAF."""


@dataclass(frozen=True)
class SomaticVariant:
    gene: str
    chromosome: str
    start: int
    end: int
    reference: str
    tumor_allele: str
    consequence: str
    variant_type: str
    sample_id: str
    reference_build: str | None
    filters: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def parse_maf(path: str | Path, *, max_records: int = 10000) -> list[SomaticVariant]:
    """Read a bounded plain-text MAF, keeping source coordinates and metadata."""
    path = Path(path)
    if isinstance(max_records, bool) or max_records < 1:
        raise MAFError("Invalid record limit")
    try:
        with closing(text_lines(path)) as lines:
            return _parse_lines(lines, max_records)
    except ValueError as exc:
        if isinstance(exc, MAFError):
            raise
        raise MAFError(str(exc)) from exc


def _parse_lines(handle, max_records):
    result = []
    lines = (line for line in handle if line.strip() and not line.startswith("#"))
    reader = csv.DictReader(lines, delimiter="\t")
    if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise MAFError("Missing or duplicated MAF column headers")
    missing = [field for field in REQUIRED if field not in reader.fieldnames]
    if missing:
        raise MAFError("Missing MAF columns: " + ", ".join(missing))
    for number, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            raise MAFError(f"Record {number}: malformed column count")
        if any(not row[field] or row[field] in (".", "NA") for field in REQUIRED):
            raise MAFError(f"Record {number}: empty required field")
        try:
            start, end = int(row["Start_Position"]), int(row["End_Position"])
        except ValueError as exc:
            raise MAFError(f"Record {number}: invalid coordinate") from exc
        if start < 1 or end < start:
            raise MAFError(f"Record {number}: invalid coordinate range")
        ref, alt = row["Reference_Allele"].upper(), row["Tumor_Seq_Allele2"].upper()
        kind = row["Variant_Type"]
        if kind not in ("SNP", "DNP", "TNP", "ONP", "INS", "DEL"):
            raise MAFError("Unsupported MAF variant type")
        if not all(re.fullmatch(r"[ACGTN]+|-", a) for a in (ref, alt)) or ref == alt:
            raise MAFError("Unsupported MAF allele")
        if kind in ("SNP", "DNP", "TNP", "ONP"):
            if "-" in (ref, alt) or len(ref) != len(alt) or end - start + 1 != len(ref):
                raise MAFError("Inconsistent MAF substitution coordinates/alleles")
            expected = {"SNP": 1, "DNP": 2, "TNP": 3}.get(kind)
            if (expected and len(ref) != expected) or (kind == "ONP" and len(ref) < 4):
                raise MAFError("Inconsistent MAF variant type")
        elif kind == "INS" and (ref != "-" or alt == "-" or end != start + 1):
            raise MAFError("Unsupported MAF insertion coordinates/alleles")
        elif kind == "DEL" and (alt != "-" or ref == "-" or end - start + 1 != len(ref)):
            raise MAFError("Unsupported MAF deletion coordinates/alleles")
        result.append(SomaticVariant(
            row["Hugo_Symbol"], row["Chromosome"], start, end,
            ref, alt,
            row["Variant_Classification"], row["Variant_Type"],
            row["Tumor_Sample_Barcode"], row.get("NCBI_Build") or None, row.get("FILTER")))
        if len(result) > max_records:
            raise MAFError("MAF record limit exceeded")
    return result


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python -m genomics.maf_reader PATH.maf", file=sys.stderr)
        return 2
    try:
        records = parse_maf(args[0])
    except (OSError, UnicodeError, MAFError) as exc:
        print(f"MAF rejected: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"format": "MAF", "status": "parsed_not_clinically_interpreted",
                      "records": [item.to_dict() for item in records]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
