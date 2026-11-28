"""Provenance-gated, offline research variant evidence. No diagnostic inference."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.parse import unquote

from .maf_reader import parse_maf
from .io_utils import text_lines
from .report_builder import build_report
from .vcf_reader import read_vcf

SCHEMA = 'ankh.genomics.v1'
WARNING = ('Variant pathogenicity is not a benign/malignant patient diagnosis. '
           'Germline susceptibility and somatic tumor findings differ; gene presence alone is not cancer evidence.')


class GenomicsError(ValueError):
    """Invalid, unsupported or untraceable input."""


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def validate_provenance(path, provenance, file_format):
    required = ('source_accession', 'provider', 'download_url', 'version', 'format_version',
                'reference_build', 'sha256', 'retrieved_at', 'access', 'file_format', 'sample_type')
    if Path(path).stat().st_size > 20_000_000:
        raise GenomicsError('Input exceeds 20 MB parser limit')
    if not isinstance(provenance, dict) or any(not isinstance(provenance.get(k), str) or not provenance[k].strip() for k in required):
        raise GenomicsError('Missing provenance fields')
    if provenance['file_format'] != file_format:
        raise GenomicsError('Provenance format mismatch')
    if provenance['reference_build'] not in ('GRCh37', 'GRCh38'):
        raise GenomicsError('Unsupported assembly')
    if provenance['access'] not in ('open', 'synthetic', 'user_authorized'):
        raise GenomicsError('Unsupported access category')
    if provenance['sample_type'] not in ('unknown', 'germline', 'somatic', 'reference_catalog', 'synthetic'):
        raise GenomicsError('Unsupported sample type')
    if not re.fullmatch('[0-9a-f]{64}', provenance['sha256']) or sha256(path) != provenance['sha256']:
        raise GenomicsError('Input SHA256 mismatch')
    try:
        datetime.fromisoformat(provenance['retrieved_at'].replace('Z', '+00:00'))
    except ValueError as exc:
        raise GenomicsError('Invalid retrieval timestamp') from exc
    url = urlparse(provenance['download_url'])
    if provenance['access'] != 'synthetic' and (url.scheme != 'https' or not url.netloc):
        raise GenomicsError('Real evidence requires a source HTTPS URL')
    return dict(provenance)


def chromosome(value):
    value = value.removeprefix('chr')
    value = 'MT' if value in ('M', 'MT') else value
    if value not in [str(n) for n in range(1, 23)] + ['X', 'Y', 'MT']:
        raise GenomicsError('Unsupported chromosome/contig; no implicit liftover')
    return value


def normalize(chrom, pos, ref, alt):
    """Minimal allele representation only; NOT reference validation or left alignment."""
    ref, alt = ref.upper(), alt.upper()
    if not re.fullmatch('[ACGTN]+', ref) or not re.fullmatch('[ACGTN]+', alt):
        raise GenomicsError('Alleles require sequence bases for normalization')
    while len(ref) > 1 and len(alt) > 1 and ref[-1] == alt[-1]:
        ref, alt = ref[:-1], alt[:-1]
    while len(ref) > 1 and len(alt) > 1 and ref[0] == alt[0]:
        ref, alt, pos = ref[1:], alt[1:], pos + 1
    return chromosome(chrom), pos, ref, alt


def significance(raw):
    value = raw.lower().replace(' ', '_')
    if 'conflict' in value:
        return 'conflicting'
    if value in ('benign', 'likely_benign', 'pathogenic', 'likely_pathogenic', 'uncertain_significance'):
        return value
    # Preserve mixed categories as unresolved; never silently choose one assertion.
    return 'unavailable' if not value else 'uncertain_significance'


class ClinVarCatalog:
    def __init__(self, path, provenance):
        self.source = validate_provenance(path, provenance, 'VCF')
        host = urlparse(self.source['download_url']).hostname
        if self.source['provider'] != 'ClinVar' or host != 'ftp.ncbi.nlm.nih.gov' or self.source['access'] != 'open':
            raise GenomicsError('Catalog must identify official open ClinVar provenance')
        manifest = json.loads((Path(__file__).parent / 'sources/public_demo_manifest.json').read_text(encoding='utf-8'))
        trusted_catalogs = [manifest['clinvar_subset']] + manifest.get('additional_catalogs', [])
        fields = ('source_accession', 'provider', 'download_url', 'version', 'format_version', 'reference_build', 'sha256', 'access', 'sample_type')
        if not any(all(self.source.get(key) == trusted.get(key) for key in fields) for trusted in trusted_catalogs):
            raise GenomicsError('ClinVar catalog is not registered in the reviewed source manifest')
        records, metadata = read_vcf(path)
        if metadata.get('source') != 'ClinVar' or metadata.get('reference') != self.source['reference_build']:
            raise GenomicsError('ClinVar header/source assembly mismatch')
        if metadata.get('fileformat') != self.source['format_version']:
            raise GenomicsError('ClinVar format version mismatch')
        self.index = {}
        for v in records:
            key = (self.source['reference_build'],) + normalize(v.chromosome, v.position, v.reference, v.alternate)
            if key in self.index:
                raise GenomicsError('Ambiguous duplicate ClinVar allele')
            info = v.info
            for name in ('CLNSIG', 'CLNDN', 'CLNREVSTAT'):
                if not isinstance(info.get(name), str):
                    raise GenomicsError('ClinVar classification/condition/review metadata missing')
            if not v.record_id or not v.record_id.isdigit():
                raise GenomicsError('Missing ClinVar Variation ID')
            self.index[key] = {
                'gene': info.get('GENEINFO'),
                'clinical_significance': 'conflicting' if info.get('CLNSIGCONF') else significance(info['CLNSIG']),
                'clinical_significance_raw': info['CLNSIG'],
                'condition': unquote(info['CLNDN']),
                'condition_ids': info.get('CLNDISDB'),
                'review_status': info['CLNREVSTAT'],
                'evidence_source': f'https://www.ncbi.nlm.nih.gov/clinvar/variation/{v.record_id}/',
                'evidence_accession': 'VariationID:' + v.record_id,
                'allele_id': info.get('ALLELEID'),
                'reported_origins': info.get('ORIGIN'),
                'germline_submission_accessions': info.get('CLNSIGSCV'),
                'conflicting_assertions_raw': info.get('CLNSIGCONF'),
                'somatic_oncogenicity': {
                    'classification_raw': info.get('ONC'), 'condition': info.get('ONCDN'),
                    'review_status': info.get('ONCREVSTAT'), 'conflicts_raw': info.get('ONCCONF')},
                'somatic_clinical_impact': {
                    'classification_raw': info.get('SCI'), 'condition': info.get('SCIDN'),
                    'review_status': info.get('SCIREVSTAT')},
                'evidence_context': 'germline_classification_not_somatic_oncogenicity',
                'evidence_provenance': dict(self.source),
            }

    def lookup(self, build, chrom, pos, ref, alt):
        if build != self.source['reference_build']:
            raise GenomicsError('Input and ClinVar assembly mismatch; liftover unsupported')
        return self.index.get((build,) + normalize(chrom, pos, ref, alt))


def process_variants(path, provenance, *, file_format, catalog=None, genes=None, allow_unfiltered=False,
                     min_qual=None, min_dp=None, min_gq=None, allow_complex=False):
    """Dashboard-ready independent evidence. No online annotation at inference time."""
    if not isinstance(allow_unfiltered, bool):
        raise GenomicsError('allow_unfiltered must be boolean')
    for value in (min_qual, min_dp, min_gq):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            raise GenomicsError('Quality thresholds must be nonnegative integers or None')
    if file_format not in ('VCF', 'MAF'):
        raise GenomicsError('Unsupported format: VCF and MAF only')
    source = validate_provenance(path, provenance, file_format)
    build = source['reference_build']
    if catalog and catalog.source['reference_build'] != build:
        raise GenomicsError('Input and ClinVar assembly mismatch; liftover unsupported')
    if file_format == 'VCF':
        rows, metadata = read_vcf(path, allow_samples=True, allow_complex=allow_complex)
        if metadata.get('reference') != build:
            raise GenomicsError('VCF header assembly missing or mismatched')
        if metadata.get('fileformat') != source['format_version']:
            raise GenomicsError('VCF format version mismatch')
    else:
        header_version = None
        for line in text_lines(path):
            if line.startswith('#version '):
                header_version = line.strip().split(' ', 1)[1]
            if line.strip() and not line.startswith('#'):
                break
        if header_version != source['format_version']:
            raise GenomicsError('MAF format version missing or mismatched')
        rows = parse_maf(path)
        if source['sample_type'] != 'somatic':
            raise GenomicsError('MAF adapter requires explicit somatic source context')
        if any(r.reference_build != build for r in rows):
            raise GenomicsError('MAF row assembly missing or mismatched')
        if any(v is not None for v in (min_qual, min_dp, min_gq)):
            raise GenomicsError('VCF quality thresholds are unsupported for MAF')
    retained, excluded = [], Counter()
    for row in rows:
        filt = row.filters
        unfiltered = filt in (None, '', '.')
        if filt != 'PASS' and not (unfiltered and allow_unfiltered):
            excluded['unfiltered' if unfiltered else 'failed_filter'] += 1
            continue
        call = row.call if file_format == 'VCF' else None
        if file_format == 'VCF':
            if min_qual is not None and (row.quality is None or row.quality < min_qual):
                excluded['missing_or_low_qual'] += 1
                continue
            if call:
                if call['state'] != 'alternate_present':
                    excluded[call['state']] += 1
                    continue
                if call.get('FT') not in (None, 'PASS'):
                    excluded['sample_filter_not_pass'] += 1
                    continue
            failed = next((name for name, threshold in [('DP', min_dp), ('GQ', min_gq)]
                           if threshold is not None and (not call or call.get(name) is None or call[name] < threshold)), None)
            if failed:
                excluded['missing_or_low_' + failed.lower()] += 1
                continue
        pos = row.position if file_format == 'VCF' else row.start
        ref = row.reference
        alt = row.alternate if file_format == 'VCF' else row.tumor_allele
        original = {'chromosome': row.chromosome, 'position': pos, 'ref': ref, 'alt': alt}
        warnings = []
        if file_format == 'VCF' and row.quality is None:
            warnings.append('Site QUAL unavailable; no call quality established by catalog annotation')
        if file_format == 'VCF' and not call:
            warnings.append('Site-only VCF; no sample genotype or carrier status established')
        if unfiltered:
            warnings.append('Caller FILTER unavailable/not applied; explicitly retained by policy')
        structural = file_format == 'VCF' and not re.fullmatch('[ACGTN]+', alt)
        if structural:
            chrom = chromosome(row.chromosome)
            normalization = 'structural_coordinates_preserved_not_sequence_normalized'
            evidence = None
            warnings.append('Structural allele parsed only; no CNV dosage, breakpoint validation, clinical classification or subtype inferred')
        elif file_format == 'MAF' and '-' in (ref, alt):
            chrom = chromosome(row.chromosome)
            normalization = 'maf_indel_preserved_no_vcf_anchor'
            evidence = None
            warnings.append('MAF indel kept in original coordinates; no VCF conversion/ClinVar match without reference FASTA')
        else:
            chrom, pos, ref, alt = normalize(row.chromosome, pos, ref, alt)
            normalization = 'minimal_trim_no_left_alignment_or_reference_validation'
            evidence = catalog.lookup(build, chrom, pos, ref, alt) if catalog and 'N' not in ref + alt else None
        if file_format == 'MAF':
            gene = row.gene
        else:
            gene = evidence.get('gene') if evidence else None
        gene_names = [part.split(':')[0] for part in (gene or '').split('|')]
        if genes and not set(genes).intersection(gene_names):
            excluded['gene_not_selected_or_unknown'] += 1
            continue
        item = {'chromosome': chrom, 'position': pos, 'ref': ref, 'alt': alt,
                'reference_build': build, 'gene': gene,
                'clinical_significance': 'unavailable', 'condition': None,
                'review_status': None, 'evidence_source': None,
                'original_variant': original, 'normalization': normalization,
                'filter': filt, 'warnings': warnings}
        if file_format == 'VCF':
            item['quality'] = row.quality
            item['sample_call'] = call
            if row.original_alternates:
                item['original_variant']['alternates'] = row.original_alternates
                warnings.append('Multiallelic ALT expanded; original GT, AD and PL use original allele indices; counts are allele records')
            if structural:
                item['variant_type'] = 'structural'
                item['end_position'] = int(row.info['END']) if isinstance(row.info.get('END'), str) and row.info['END'].isdigit() else None
        if evidence:
            item.update(evidence)
        else:
            warnings.append('No allele-exact local ClinVar evidence; not evidence of benignity')
        if file_format == 'MAF':
            item.update({'somatic_consequence': row.consequence, 'variant_type': row.variant_type,
                         'end_position': row.end})
            warnings.append('Tumor mutation consequence is not clinical pathogenicity or a germline diagnosis')
        state = item['clinical_significance']
        item['interpretation_status'] = 'unresolved' if state in ('unavailable', 'uncertain_significance', 'conflicting') else 'source_reported_variant_classification'
        retained.append(item)
    return {'schema_version': SCHEMA, 'file_format': file_format,
            'reference_build': build, 'source_accession': source['source_accession'],
            'sample_type': source['sample_type'], 'source': source,
            'variants': retained, 'counts': {'input': len(rows), 'retained': len(retained), 'excluded': dict(excluded)},
            'filter_policy': {'allow_unfiltered': allow_unfiltered, 'genes': sorted(genes) if genes else None,
                              'min_qual': min_qual, 'min_dp': min_dp, 'min_gq': min_gq},
            'warnings': [WARNING, 'No matched patient validation; public sample identifiers omitted from dashboard output']}


def research_summary(genomic):
    lines = ['ANKH — independent genomic research evidence', WARNING,
             'Source: ' + genomic['source_accession'], 'Assembly: ' + genomic['reference_build'],
             'Input/retained: {input}/{retained}'.format(**genomic['counts'])]
    for v in genomic['variants']:
        lines.append(f"{v['chromosome']}:{v['position']} {v['ref']}>{v['alt']} | {v['gene'] or 'unknown gene'} | "
                     f"{v['clinical_significance']} ({v['interpretation_status']}) | {v['evidence_source'] or 'no local evidence'}")
        lines.append('  Condition: ' + (v['condition'] or 'unavailable') + ' | Review: ' + (v['review_status'] or 'unavailable'))
        if v.get('somatic_oncogenicity', {}).get('classification_raw'):
            lines.append('  Separate somatic oncogenicity assertion: ' + v['somatic_oncogenicity']['classification_raw'])
        lines.extend('  ' + w for w in v['warnings'])
    lines.extend(genomic['warnings'])
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input', type=Path)
    ap.add_argument('--format', choices=['VCF', 'MAF'], required=True)
    ap.add_argument('--provenance', type=Path, required=True)
    ap.add_argument('--catalog', type=Path)
    ap.add_argument('--catalog-provenance', type=Path)
    ap.add_argument('--allow-unfiltered', action='store_true')
    ap.add_argument('--allow-complex', action='store_true', help='Expand ALT alleles and preserve unresolved structural calls')
    ap.add_argument('--genes', nargs='+')
    ap.add_argument('--min-qual', type=int)
    ap.add_argument('--min-dp', type=int)
    ap.add_argument('--min-gq', type=int)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--summary', type=Path)
    args = ap.parse_args(argv)
    try:
        if bool(args.catalog) != bool(args.catalog_provenance):
            raise GenomicsError('Catalog and its provenance must be supplied together')
        for target in (args.out, args.summary):
            if target and target.exists():
                raise GenomicsError('Output exists; refusing to overwrite')
        catalog = ClinVarCatalog(args.catalog, json.loads(args.catalog_provenance.read_text())) if args.catalog else None
        result = process_variants(args.input, json.loads(args.provenance.read_text()), file_format=args.format,
                                  catalog=catalog, genes=args.genes, allow_unfiltered=args.allow_unfiltered,
                                  min_qual=args.min_qual, min_dp=args.min_dp, min_gq=args.min_gq, allow_complex=args.allow_complex)
        build_report(None, result)  # exercise contract validation before emitting JSON
        args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
        if args.summary:
            args.summary.write_text(research_summary(result))
    except (OSError, ValueError, TypeError) as exc:
        ap.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


