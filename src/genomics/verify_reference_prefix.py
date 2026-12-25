"""Authentic hg38-prefix normalization; independent REF/haplotype/GT checks.

This is a 20-record local acceptance test, not full genome or clinical validation.
"""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen
import pysam
from .pipeline import sha256
from .prepare_sample_vcf import prepare


def verify(root):
    root = Path(root)
    manifest = json.loads((Path(__file__).parent / 'sources/reference_prefix_manifest.json').read_text())
    fasta = root / 'chr1-prefix.fa'
    if not fasta.exists():
        with urlopen(manifest['url'], timeout=60) as response:
            data = json.load(response)
        seq = data['dna'].upper()
        if len(seq) != manifest['end']:
            raise ValueError('Reference interval mismatch')
        fasta.write_text('>chr1\n' + seq + '\n')
    if sha256(fasta) != manifest['fasta_sha256']:
        raise ValueError('Reference hash mismatch')
    pysam.faidx(str(fasta))
    subset = root / 'HG002-real20.vcf'
    if not subset.exists():
        with pysam.VariantFile(str(root / 'HG002.vcf.gz')) as f:
            rows = []
            for row in f:
                if (
                    row.contig == 'chr1'
                    and len(row.alts or []) == 1
                    and all(c in 'ACGT' for c in row.ref + row.alts[0])
                ):
                    rows.append(str(row))
                if len(rows) == 20:
                    break
            subset.write_text(str(f.header) + ''.join(rows))
    if sha256(subset) != manifest['vcf_sha256']:
        raise ValueError('Derived unchanged subset hash mismatch')
    source = json.loads((Path(__file__).parent / 'sources/giab_manifest.json').read_text())
    source.update(
        sha256=sha256(subset),
        source_accession=source['source_accession'] + '-first20-biallelic',
        size_bytes=subset.stat().st_size,
    )
    result = prepare(subset, source, sample='HG002', reference=fasta, allow_unfiltered=True)
    # Independent string parsing avoids using HTSlib to verify its own output.
    original = [l.split('\t') for l in subset.read_text().splitlines() if not l.startswith('#')]
    seq = ''.join(fasta.read_text().splitlines()[1:])
    counts = {
        'compared': 0,
        'input_ref_agree': 0,
        'normalized_ref_agree': 0,
        'haplotype_equivalent': 0,
        'genotype_agree': 0,
    }
    for raw, v in zip(original, result['genomics']['variants'], strict=True):
        pos = int(raw[1]) - 1
        ref = raw[3]
        alt = raw[4]
        p = v['position'] - 1
        counts['compared'] += 1
        counts['input_ref_agree'] += seq[pos : pos + len(ref)] == ref
        counts['normalized_ref_agree'] += seq[p : p + len(v['ref'])] == v['ref']
        counts['haplotype_equivalent'] += (seq[:pos] + alt + seq[pos + len(ref) :]) == (
            seq[:p] + v['alt'] + seq[p + len(v['ref']) :]
        )
        counts['genotype_agree'] += raw[9].split(':')[0] == v['sample_call']['genotype']
    if any(v != 20 for v in counts.values()):
        raise ValueError('Reference-backed acceptance disagreement')
    (root / 'HG002-real20.processing.json').write_text(json.dumps(result, indent=2) + '\n')
    return {
        'reference': manifest,
        'counts': counts,
        'normalization': result['normalization'],
        'scope': '20 biallelic records against authentic chr1 prefix only; REF/haplotype/GT independently checked using Python strings; bcftools remains HTSlib-backed',
        'limitations': [
            'No clinical labels',
            'Not complete GRCh38',
            'No independent multiallelic AD/PL benchmark',
            'No subtype confirmation',
        ],
    }


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', required=True)
    a = ap.parse_args()
    print(json.dumps(verify(a.data_dir), indent=2))
