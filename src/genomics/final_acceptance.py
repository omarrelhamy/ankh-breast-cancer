"""Finalize frozen integration examples using already verified local sources."""

import json
from pathlib import Path
from .integration import freeze
from .seqc2_policy import process
from .pipeline import ClinVarCatalog, process_variants


def run(root):
    root = Path(root)
    if not (root / 'HG002.processing.json').exists():
        from .verify_giab import verify

        verify(root)
    if not (root / 'HG002-real20.processing.json').exists():
        from .verify_reference_prefix import verify

        verify(root)
    if not (root / 'SEQC2-indel.vcf.gz').exists():
        from .verify_seqc2 import verify

        verify(root)
    manifest = json.loads((Path(__file__).parent / 'sources/public_demo_manifest.json').read_text())
    catalog = ClinVarCatalog(root / 'clinvar_demo.vcf', manifest['clinvar_subset'])
    reports = []
    for policy in ['high_only', 'high_and_medium']:
        payload = process(root / 'SEQC2-indel.vcf.gz', policy=policy, catalog=catalog)
        (root / ('SEQC2-' + policy + '.processing.json')).write_text(json.dumps(payload, indent=2) + '\n')
        name = 'SEQC2-' + policy
        (root / (name + '.integration.json')).write_text(json.dumps(freeze(payload), indent=2) + '\n')
        reports.append(
            {
                'name': name,
                'input': payload['input_records'],
                'retained': payload['genomics']['counts']['retained'],
                'excluded': payload['excluded'],
                'source_filters': payload['input_filter_counts'],
            }
        )
    for name, path in [
        ('GIAB', 'HG002.processing.json'),
        ('GIAB-reference20', 'HG002-real20.processing.json'),
        ('ClinVar', 'clinvar_demo.genomics.json'),
        ('ClinVar-uncertainty', 'uncertainty.genomics.json'),
    ] + [(s['source_accession'], s['source_accession'] + '.genomics.json') for s in manifest['gdc_mafs']]:
        payload = json.loads((root / path).read_text())
        result = freeze(payload)
        (root / (name + '.integration.json')).write_text(json.dumps(result, indent=2) + '\n')
        reports.append(
            {
                'name': name,
                'counts': result['genomics']['counts'],
                'linkage_status': result['linkage_status'],
                'subtype_status': result['subtype_validation']['status'],
            }
        )
    return {
        'integration_schema': 'ankh.genomics.integration.v1',
        'results': reports,
        'clinical_case_vcf_requirement': {'benign': 0, 'malignant': 0, 'status': 'outstanding'},
        'clinical_validation': False,
    }


if __name__ == '__main__':
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', required=True)
    a = ap.parse_args()
    print(json.dumps(run(a.data_dir), indent=2))
