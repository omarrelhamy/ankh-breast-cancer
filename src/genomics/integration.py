"""Frozen genomic integration envelope for the existing FastAPI developer."""

import argparse
import copy
import json
from pathlib import Path
from .report_builder import build_report, adapt_imaging_v1


def freeze(payload, *, imaging=None, model=None):
    version = payload.get('schema_version')
    if version == 'ankh.genomics.v1':
        genomic = payload
        source = payload['source']
        processing = None
    elif version in ('ankh.genomics.preprocessing.v1', 'ankh.seqc2-policy.v1'):
        genomic = payload['genomics']
        source = payload['input_source']
        processing = {k: copy.deepcopy(v) for k, v in payload.items() if k != 'genomics'}
    else:
        raise ValueError('Unsupported genomic payload version')
    if source['reference_build'] != genomic['reference_build']:
        raise ValueError('Original/derived assembly mismatch')
    adapted = adapt_imaging_v1(imaging, model=model) if imaging is not None else None
    report = build_report(adapted, genomic)
    evidence = copy.deepcopy(genomic)
    for variant in evidence['variants']:
        variant['normalized_variant_id'] = '{reference_build}:{chromosome}:{position}:{ref}:{alt}'.format(**variant)
    result = {
        'schema_version': 'ankh.genomics.integration.v1',
        'input_source': copy.deepcopy(source),
        'reference_build': genomic['reference_build'],
        'sample_context': {
            'material_type': genomic['sample_type'],
            'selection': 'explicit_sample_call'
            if any(v.get('sample_call') for v in genomic['variants'])
            else 'no_retained_sample_call',
            'identifiers_disclosed': False,
        },
        'processing': processing,
        'genomics': evidence,
        'linkage_status': report['linkage_status'],
        'subtype_validation': report['subtype_validation'],
        'patient_specific_confirmation': False,
        'imaging': adapted,
        'warnings': [
            'No combined malignancy probability computed',
            'Inherited susceptibility, somatic evidence, diagnosed malignancy and molecular subtype are separate concepts',
        ],
    }
    # Enforce frozen schema at the integration boundary.
    import jsonschema

    schema = json.loads((Path(__file__).parent / 'schemas/integration.v1.schema.json').read_text())
    jsonschema.validate(result, schema)
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--genomics', required=True, type=Path)
    ap.add_argument('--imaging', type=Path)
    ap.add_argument('--model')
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    if a.out.exists():
        ap.error('Output exists')
    result = freeze(
        json.loads(a.genomics.read_text()),
        imaging=json.loads(a.imaging.read_text()) if a.imaging else None,
        model=a.model,
    )
    a.out.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
