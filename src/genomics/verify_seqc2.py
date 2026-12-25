"""Acquire/audit authentic SEQC2 cell-line VCF; preserve nonstandard FILTER errors."""

import json
from pathlib import Path
from urllib.request import urlopen
import pysam
from .pipeline import sha256, process_variants


def verify(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    source = json.loads((Path(__file__).parent / 'sources/seqc2_manifest.json').read_text())
    path = root / 'SEQC2-indel.vcf.gz'
    if not path.exists():
        with urlopen(source['download_url'], timeout=60) as response:
            path.write_bytes(response.read(2_000_001))
    if sha256(path) != source['sha256']:
        raise ValueError('SEQC2 source hash mismatch')
    with pysam.VariantFile(str(path)) as f:
        count = sum(1 for _ in f)
    try:
        process_variants(path, source, file_format='VCF')
    except ValueError as exc:
        result = {
            'source': source,
            'pysam_parsed_records': count,
            'ankh_successful_records': 0,
            'ankh_status': 'whole_file_rejected',
            'error_type': type(exc).__name__,
            'error': str(exc),
        }
    else:
        raise ValueError('Expected unsupported input policy changed: review acceptance criteria')
    (root / 'SEQC2.processing-error.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', required=True)
    a = ap.parse_args()
    print(json.dumps(verify(a.data_dir), indent=2))
