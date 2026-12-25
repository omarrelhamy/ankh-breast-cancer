"""Reproduce public technical benchmark; no benign/malignant patient label."""

import json
from pathlib import Path
from urllib.request import urlopen
import pysam
from .pipeline import sha256, ClinVarCatalog
from .prepare_sample_vcf import prepare


def verify(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    source = json.loads((Path(__file__).parent / 'sources/giab_manifest.json').read_text())
    path = root / 'HG002.vcf.gz'
    if not path.exists():
        with urlopen(source['download_url'], timeout=60) as r:
            path.write_bytes(r.read(20_000_001))
    if sha256(path) != source['sha256']:
        raise ValueError('GIAB hash mismatch')
    with pysam.VariantFile(str(path)) as f:
        if len(f.header.samples) != 1:
            raise ValueError('Expected one sample')
        sample = list(f.header.samples)[0]
    public = Path(__file__).parent / 'sources/public_demo_manifest.json'
    m = json.loads(public.read_text())
    cv = root / m['clinvar_subset']['file_name']
    catalog = ClinVarCatalog(cv, m['clinvar_subset']) if cv.exists() else None
    report = prepare(path, source, sample=sample, catalog=catalog, allow_unfiltered=True, max_records=1000)
    # Compare original biallelic calls to evidence GT; no correctness claim for
    # complex calls based on the same underlying HTSlib implementation.
    with pysam.VariantFile(str(path)) as f:
        expected = [
            (r.contig.removeprefix('chr'), r.pos, r.ref, r.alts[0], tuple(r.samples[sample]['GT']))
            for r in f
            if len(r.alts or []) == 1
        ][:1000]
    actual = report['genomics']['variants']
    checks = []
    by_original = {
        (
            v['original_variant']['chromosome'].removeprefix('chr'),
            v['original_variant']['position'],
            v['original_variant']['ref'],
            v['original_variant']['alt'],
        ): v
        for v in actual
    }
    for chrom, pos, ref, alt, gt in expected:
        v = by_original.get((chrom, pos, ref, alt))
        if v:
            checks.append(tuple(int(x) for x in v['sample_call']['genotype'].replace('|', '/').split('/')) == gt)
    report['original_biallelic_gt_comparison'] = {
        'compared': len(checks),
        'agree': sum(checks),
        'disagree': len(checks) - sum(checks),
        'scope': 'pysam original calls versus ANKH output; shared HTSlib, not independent biological validation',
    }
    (root / 'HG002.processing.json').write_text(json.dumps(report, indent=2) + '\n')
    summary = {k: v for k, v in report.items() if k != 'genomics'}
    summary['evidence_counts'] = report['genomics']['counts']
    summary['classification_counts'] = {}
    for v in actual:
        k = v['clinical_significance']
        summary['classification_counts'][k] = summary['classification_counts'].get(k, 0) + 1
    return summary


if __name__ == '__main__':
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument('--data-dir', required=True)
    a = p.parse_args()
    print(json.dumps(verify(a.data_dir), indent=2))
