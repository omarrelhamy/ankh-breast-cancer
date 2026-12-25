"""Opt-in, hash-pinned SEQC2 confidence adapter; strict default remains unchanged."""

from collections import Counter
import json
from pathlib import Path
import tempfile
import pysam
from .pipeline import process_variants, sha256, normalize, validate_provenance


def process(path, *, policy, catalog=None):
    if policy not in ('high_only', 'high_and_medium'):
        raise ValueError('Explicit reviewed confidence policy required')
    source = json.loads((Path(__file__).parent / 'sources/seqc2_manifest.json').read_text())
    validate_provenance(path, source, 'VCF')
    if sha256(path) != source['sha256']:
        raise ValueError('Unregistered SEQC2 bytes')
    allowed = {'PASS;HighConf'}
    if policy == 'high_and_medium':
        allowed.add('PASS;MedConf')
    kept = []
    original = []
    excluded = Counter()
    filters = Counter()
    with pysam.VariantFile(str(path)) as stream:
        if stream.header.version != source['format_version'] or len(stream.header.samples) != 0:
            raise ValueError('Unexpected SEQC2 format/sample shape')
        if 'GRCh38' not in str(stream.header):
            raise ValueError('Missing SEQC2 assembly assertion')
        for row in stream:
            filt = ';'.join(row.filter)
            filters[filt] += 1
            if filt not in allowed:
                excluded['confidence_not_selected'] += 1
                continue
            if not row.alts or len(row.alts) != 1 or any(c not in 'ACGTN' for c in row.ref + row.alts[0]):
                excluded['unsupported_allele'] += 1
                continue
            kept.append(
                '\t'.join(
                    [
                        row.contig,
                        str(row.pos),
                        '.',
                        row.ref,
                        row.alts[0],
                        '.' if row.qual is None else str(row.qual),
                        'PASS',
                        '.',
                    ]
                )
            )
            original.append(filt)
            if len(kept) > 10000:
                raise ValueError('SEQC2 record budget exceeded')
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'selected.vcf'
        p.write_text(
            '##fileformat=VCFv4.2\n##reference=GRCh38\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n'
            + '\n'.join(kept)
            + '\n'
        )
        derived = dict(
            source,
            format_version='VCFv4.2',
            sha256=sha256(p),
            source_accession=source['source_accession'] + '-' + policy,
        )
        genomic = process_variants(p, derived, file_format='VCF', catalog=catalog)
    for v, filt in zip(genomic['variants'], original, strict=True):
        v['source_filter'] = filt
        v['warnings'].append('SEQC2 confidence policy acceptance is not clinical pathogenicity or a patient diagnosis')
    return {
        'schema_version': 'ankh.seqc2-policy.v1',
        'input_source': source,
        'policy': policy,
        'input_filter_counts': dict(filters),
        'input_records': sum(filters.values()),
        'excluded': dict(excluded),
        'genomics': genomic,
        'warnings': [
            'No sample genotype columns; no carrier inference',
            'Original FILTER retained; canonical PASS reflects only this explicitly selected source policy',
            'Source INFO omitted from derivative; catalog-only clinical annotation',
            'No reference FASTA validation performed',
        ],
    }


if __name__ == '__main__':
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument('input', type=Path)
    ap.add_argument('--policy', required=True, choices=['high_only', 'high_and_medium'])
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    if a.out.exists():
        ap.error('Output exists')
    a.out.write_text(json.dumps(process(a.input, policy=a.policy), indent=2) + '\n')
