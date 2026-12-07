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
    call: dict | None = None
    original_alternates: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class VCFError(ValueError):
    """Malformed or unsupported MVP VCF input."""


def validate_filter(value):
    if value in ('.', 'PASS'):
        return
    tokens = value.split(';')
    if len(set(tokens)) != len(tokens) or any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]*', t)
                                             or t == 'PASS' for t in tokens):
        raise VCFError('Invalid FILTER value')


def sample_call(keys_text, values_text, *, allele_count=2, selected_alt=1):
    """Validate biallelic calls without exporting sample identifiers.

    Haploid/diploid GT and common quality fields only. No inference of origin,
    copy number, or phase relationships between records.
    """
    keys, values = keys_text.split(':'), values_text.split(':')
    if keys[0] != 'GT' or len(keys) != len(set(keys)) or len(values) > len(keys):
        raise VCFError('Invalid FORMAT: GT must be first; duplicate/extra fields')
    if set(keys) - {'GT', 'DP', 'GQ', 'AD', 'PL', 'PS', 'FT'}:
        raise VCFError('Unsupported FORMAT field')
    values += ['.'] * (len(keys) - len(values))
    raw = dict(zip(keys, values))
    gt = raw['GT']
    if not re.fullmatch(r'(?:[0-9]+|[.])(?:[/|](?:[0-9]+|[.]))?', gt):
        raise VCFError('Unsupported/invalid biallelic haploid/diploid genotype')
    alleles = re.split(r'[/|]', gt)
    if any(a != '.' and int(a) >= allele_count for a in alleles):
        raise VCFError('Genotype allele index out of range')
    call = {'genotype': gt, 'phased': '|' in gt, 'ploidy': len(alleles),
            'state': ('no_call' if '.' in alleles else
                      'alternate_present' if str(selected_alt) in alleles else 'reference_only')}
    if allele_count != 2:
        call.update(selected_alt_index=selected_alt, original_allele_count=allele_count)
    for key in keys[1:]:
        value = raw[key]
        if not value:
            raise VCFError('Empty FORMAT value')
        if key == 'FT':
            validate_filter(value)
            call[key] = value
            continue
        if value == '.':
            call[key] = None
            continue
        numbers = value.split(',')
        expected = allele_count if key == 'AD' else (allele_count if len(alleles) == 1 else allele_count * (allele_count + 1) // 2) if key == 'PL' else 1
        if len(numbers) != expected or any(n != '.' and not re.fullmatch(r'\d+', n) for n in numbers):
            raise VCFError('Invalid FORMAT type/cardinality: ' + key)
        parsed = [None if n == '.' else int(n) for n in numbers]
        call[key] = parsed if key in ('AD', 'PL') else parsed[0]
    return call


def read_vcf(path: str | Path, *, max_records: int = 10000, allow_samples=False, allow_complex=False) -> tuple[list[Variant], dict]:
    """Read sites or explicitly enabled single-sample biallelic small variants."""
    if isinstance(max_records, bool) or max_records < 1:
        raise VCFError("Invalid record limit")
    records = []
    metadata = {}
    saw_header = False
    sample_columns = False
    format_definitions = {}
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
                    if key == 'FORMAT':
                        if not value.startswith('<') or not value.endswith('>'):
                            raise VCFError('Malformed FORMAT declaration')
                        parts = re.split(r',(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)', value[1:-1])
                        definition = dict(part.split('=', 1) for part in parts if '=' in part)
                        fid = definition.get('ID')
                        if not fid or fid in format_definitions:
                            raise VCFError('Duplicate/missing FORMAT ID')
                        format_definitions[fid] = definition
                    if key in ("fileformat", "reference", "source", "fileDate"):
                        if not sep or key in metadata:
                            raise VCFError("Duplicate or malformed VCF metadata")
                        metadata[key] = value
                    continue
                if line.startswith("#"):
                    expected = ["#CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO"]
                    fields = line.split("\t")
                    sample_columns = (allow_samples and len(fields) == 10 and fields[:8] == expected
                                      and fields[8] == 'FORMAT' and bool(fields[9])
                                      and not any(c.isspace() for c in fields[9]))
                    if fields != expected and not sample_columns:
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
                if len(columns) != (10 if sample_columns else 8):
                    raise VCFError("Column count does not match VCF header")
                chrom, pos, rid, ref, alt, qual, filt, info_text = columns[:8]
                if sample_columns:
                    signatures = {'GT': ('1', 'String'), 'DP': ('1', 'Integer'),
                                  'GQ': ('1', 'Integer'), 'AD': ('R', 'Integer'),
                                  'PL': ('G', 'Integer'), 'PS': ('1', 'Integer'),
                                  'FT': ('1', 'String')}
                    for field in columns[8].split(':'):
                        definition = format_definitions.get(field, {})
                        if field not in signatures or (definition.get('Number'), definition.get('Type')) != signatures[field]:
                            raise VCFError('Unsupported/missing FORMAT declaration: ' + field)
                if not chrom or any(c.isspace() for c in chrom) or chrom == ".":
                    raise VCFError("Invalid chromosome")
                if not ref or not alt or alt == "." or ("," in alt and not allow_complex):
                    raise VCFError("unsupported or missing allele")
                if not re.fullmatch("[ACGTNacgtn]+", ref) or (not allow_complex and not re.fullmatch("[ACGTNacgtn]+", alt)):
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
                validate_filter(filt)
                if not info_text:
                    raise VCFError('Empty INFO field')
                info = {}
                if info_text != ".":
                    for item in info_text.split(";"):
                        key, sep, value = item.partition("=")
                        if not key or key in info or (sep and not value):
                            raise VCFError("Duplicate/empty INFO field")
                        info[key] = value if sep else True
                alternates = alt.split(',')
                if len(set(alternates)) != len(alternates) or len(alternates) > 16:
                    raise VCFError('Duplicate or excessive ALT alleles')
                for index, alternate in enumerate(alternates, 1):
                    sequence = bool(re.fullmatch('[ACGTNacgtn]+', alternate))
                    symbolic = bool(re.fullmatch(r'<(?:DEL|DUP|INV|INS|CNV)>', alternate))
                    bnd = bool(re.fullmatch(r'(?:[ACGTNacgtn]+)?([\[\]])(?:chr)?(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT):[1-9][0-9]*\1(?:[ACGTNacgtn]+)?', alternate))
                    if not sequence and not (allow_complex and (symbolic or bnd)):
                        raise VCFError('Unsupported allele; gVCF/spanning deletions require preprocessing')
                    if ref.upper() == alternate.upper():
                        raise VCFError('REF equals ALT')
                    if symbolic:
                        end = info.get('END')
                        if alternate != '<INS>' and (not isinstance(end, str) or not end.isdigit() or int(end) < position):
                            raise VCFError('Structural interval requires END >= POS')
                        if 'SVTYPE' in info and info['SVTYPE'] != alternate[1:-1]:
                            raise VCFError('Symbolic ALT/SVTYPE mismatch')
                    records.append(Variant(chrom, position, None if rid == '.' else rid,
                                           ref.upper(), alternate.upper() if sequence else alternate, quality, filt, info,
                                           sample_call(columns[8], columns[9], allele_count=len(alternates)+1, selected_alt=index) if sample_columns else None,
                                           alt if len(alternates) > 1 else None))
                    if len(records) > max_records:
                        raise VCFError('VCF allele record limit exceeded')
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


