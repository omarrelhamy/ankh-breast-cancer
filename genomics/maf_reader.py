"""Strict research-only reader of tab-separated MAF mutation records, not cancer diagnoses."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
import csv
import json
import sys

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

    def to_dict(self) -> dict:
        return asdict(self)


def parse_maf(path: str | Path, *, max_records: int = 10000) -> list[SomaticVariant]:
    """Read a bounded plain-text MAF, keeping source coordinates and metadata."""
    path = Path(path)
    if path.stat().st_size > 20_000_000:
        raise MAFError("MAF exceeds 20 MB research-MVP limit")
    result: list[SomaticVariant] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        lines = (line for line in handle if line.strip() and not line.startswith("#"))
        reader = csv.DictReader(lines, delimiter="\t")
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise MAFError("Missing or duplicated MAF column headers")
        missing = [field for field in REQUIRED if field not in reader.fieldnames]
        if missing:
            raise MAFError("Missing MAF columns: " + ", ".join(missing))
        for number, row in enumerate(reader, 2):
            if None in row or any(row.get(field) is None for field in REQUIRED):
                raise MAFError(f"Record {number}: malformed column count")
            if any(not row[field] or row[field] in (".", "NA") for field in REQUIRED):
                raise MAFError(f"Record {number}: empty required field")
            try:
                start, end = int(row["Start_Position"]), int(row["End_Position"])
            except ValueError as exc:
                raise MAFError(f"Record {number}: invalid coordinate") from exc
            if start < 1 or end < start:
                raise MAFError(f"Record {number}: invalid coordinate range")
            result.append(SomaticVariant(
                row["Hugo_Symbol"], row["Chromosome"], start, end,
                row["Reference_Allele"], row["Tumor_Seq_Allele2"],
                row["Variant_Classification"], row["Variant_Type"],
                row["Tumor_Sample_Barcode"], row.get("NCBI_Build") or None))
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
