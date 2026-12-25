"""HTSlib/bcftools preprocessing into the existing bounded ANKH evidence engine.

No diagnosis labels or sample identity are inferred. All rejected records counted.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
import pysam
import pysam.bcftools
from .pipeline import process_variants, sha256, validate_provenance


def prepare(path, provenance, *, sample, catalog=None, reference=None, max_records=1000, allow_unfiltered=False):
    validate_provenance(path, provenance, 'VCF')
    if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= 10000:
        raise ValueError('Prepared record budget must be 1..10000')
    from .io_utils import text_lines

    for _ in text_lines(path):
        pass  # Enforce existing decompressed byte and line budgets before HTSlib.

    with pysam.VariantFile(str(path)) as stream:
        if sample not in stream.header.samples:
            raise ValueError('Explicit sample not found')
        version = stream.header.version
        if provenance['format_version'] != version:
            raise ValueError('Input VCF version/provenance mismatch')
        for line in str(stream.header).splitlines():
            if line.startswith(('##reference=', '##contig=')):
                other = 'GRCh37' if provenance['reference_build'] == 'GRCh38' else 'GRCh38'
                if other in line:
                    raise ValueError('Header assembly contradicts provenance')
        sample_count = len(stream.header.samples)
        original_count = sum(1 for _ in stream)
    args = ['-m', '-any', '-Ov']
    if reference:
        args += ['-f', str(reference), '--check-ref', 'e']
    # HTSlib owns allele-index and Number A/R/G remapping. Its default overlap
    # policy maps non-selected ALT genotypes to REF; preserve this limitation.
    text = pysam.bcftools.norm(*args, str(path))
    rejected = Counter()
    supported = []
    with tempfile.TemporaryDirectory() as tmp:
        norm = Path(tmp) / 'normalized.vcf'
        norm.write_text(text)
        with pysam.VariantFile(str(norm)) as stream:
            for row in stream:
                if (
                    not row.alts
                    or len(row.alts) != 1
                    or any(any(c not in 'ACGTNacgtn' for c in a) for a in (row.ref, *row.alts))
                ):
                    rejected['structural_symbolic_or_missing_allele'] += 1
                    continue
                if len(supported) >= max_records:
                    rejected['processing_budget_exceeded'] += 1
                    continue
                call = row.samples[sample]
                gt = call.get('GT')
                if not gt or len(gt) not in (1, 2):
                    rejected['unsupported_or_missing_genotype'] += 1
                    continue
                # Keep only fields whose semantics the existing pipeline validates.
                # Every omitted FORMAT field is disclosed, not silently ignored.
                keys = ['GT'] + [k for k in ('DP', 'GQ', 'AD', 'PL', 'PS', 'FT') if k in row.format]
                extra = sorted(set(row.format) - set(keys))
                if extra:
                    rejected['unsupported_format:' + ','.join(extra)] += 1
                    continue
                vals = [('|' if call.phased else '/').join('.' if a is None else str(a) for a in gt)]
                for key in keys[1:]:
                    value = call.get(key)
                    vals.append(
                        '.'
                        if value is None
                        else ','.join('.' if v is None else str(v) for v in value)
                        if isinstance(value, tuple)
                        else str(value)
                    )
                filt = ';'.join(row.filter) or '.'
                supported.append(
                    '\t'.join(
                        [
                            row.contig,
                            str(row.pos),
                            '.',
                            row.ref,
                            row.alts[0],
                            '.' if row.qual is None else str(row.qual),
                            filt,
                            '.',
                            ':'.join(keys),
                            ':'.join(vals),
                        ]
                    )
                )
        signatures = {
            'GT': ('1', 'String'),
            'DP': ('1', 'Integer'),
            'GQ': ('1', 'Integer'),
            'AD': ('R', 'Integer'),
            'PL': ('G', 'Integer'),
            'PS': ('1', 'Integer'),
            'FT': ('1', 'String'),
        }
        headers = ['##fileformat=VCFv4.2', '##reference=' + provenance['reference_build']]
        headers += [
            f'##FORMAT=<ID={k},Number={n},Type={t},Description="Validated field">' for k, (n, t) in signatures.items()
        ]
        headers += ['#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSELECTED']
        selected = Path(tmp) / 'selected.vcf'
        selected.write_text('\n'.join(headers + supported) + '\n')
        derived = dict(
            provenance,
            sha256=sha256(selected),
            format_version='VCFv4.2',
            source_accession=provenance['source_accession'] + '-selected-normalized',
        )
        evidence = process_variants(
            selected, derived, file_format='VCF', catalog=catalog, allow_unfiltered=allow_unfiltered
        )
    return {
        'schema_version': 'ankh.genomics.preprocessing.v1',
        'input_source': provenance,
        'input_vcf_version': version,
        'input_sample_count': sample_count,
        'input_records': original_count,
        'decomposed_records': len(supported) + sum(rejected.values()),
        'prepared_records': len(supported),
        'rejected_records': dict(rejected),
        'reference_sha256': sha256(reference) if reference else None,
        'normalization': 'reference_checked_left_aligned'
        if reference
        else 'multiallelic_split_no_reference_validation',
        'tool_versions': {'pysam': pysam.__version__, 'samtools': pysam.__samtools_version__},
        'warnings': [
            'No clinical diagnosis/subtype inferred',
            'Non-selected ALT GT maps to REF under bcftools default split policy; inspect original record for compound genotypes',
            'Input INFO is omitted from derived file; trusted classification comes only from reviewed catalog',
            'Sample identifier omitted from report',
        ],
        'genomics': evidence,
    }


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input', type=Path)
    ap.add_argument('--provenance', type=Path, required=True)
    ap.add_argument('--sample', required=True)
    ap.add_argument('--reference', type=Path)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--allow-unfiltered', action='store_true')
    a = ap.parse_args()
    if a.out.exists():
        ap.error('Output exists')
    result = prepare(
        a.input,
        json.loads(a.provenance.read_text()),
        sample=a.sample,
        reference=a.reference,
        allow_unfiltered=a.allow_unfiltered,
    )
    a.out.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
