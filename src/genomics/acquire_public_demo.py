"""Reproduce pinned public examples outside Git. Downloads ~193 MiB ClinVar once."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen
from urllib.error import HTTPError
from urllib.parse import urlparse
from .pipeline import sha256, ClinVarCatalog, process_variants, research_summary
from .report_builder import build_report

MANIFEST = Path(__file__).parent / 'sources/public_demo_manifest.json'
RETRY_WAITS = (15, 45, 90)  # seconds between attempts when NCBI drops the connection


def open_url(url, timeout=90, sleep=None):
    """urlopen with retries: NCBI's FTP-over-HTTPS often closes a connection without a reply.
    HTTP status errors (for example 404) are not retried: the caller handles them."""
    import time
    from http.client import RemoteDisconnected
    from urllib.error import URLError
    sleep = sleep or time.sleep
    for wait in (*RETRY_WAITS, None):
        try:
            return urlopen(url, timeout=timeout)
        except HTTPError:
            raise
        except (RemoteDisconnected, URLError, ConnectionError, TimeoutError):
            if wait is None:
                raise
            sleep(wait)


def download(source, directory):
    directory = Path(directory)
    url = source['download_url']
    if urlparse(url).hostname not in ('ftp.ncbi.nlm.nih.gov', 'api.gdc.cancer.gov'):
        raise ValueError('Only pinned official public source hosts are supported')
    name = source['file_name']
    if Path(name).name != name:
        raise ValueError('Unsafe manifest path')
    target = directory / name
    if target.exists():
        if sha256(target) != source['sha256']:
            raise ValueError('Existing download hash mismatch')
        return target
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
        temp = Path(f.name)
        try:
            try:
                response = open_url(url)
            except HTTPError as exc:
                # NCBI moves dated releases into its official archive. Retain
                # the exact release and all original checksum requirements.
                prefix = 'https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/'
                if exc.code != 404 or not url.startswith(prefix) or source.get('provider') != 'ClinVar':
                    raise
                name_in_url = url.removeprefix(prefix)
                import re
                if not re.fullmatch(r'clinvar_[0-9]{8}\.vcf\.gz', name_in_url):
                    raise
                year = name_in_url[8:12]
                response = open_url(prefix + 'archive_2.0/' + year + '/' + name_in_url)
            with response:
                total = 0
                while block := response.read(1024 * 1024):
                    total += len(block)
                    if total > 300_000_000:
                        raise ValueError('Download size limit exceeded')
                    f.write(block)
            f.close()
            if sha256(temp) != source['sha256']:
                raise ValueError('Downloaded SHA256 mismatch; source may have changed')
            if hashlib.md5(temp.read_bytes()).hexdigest() != source['md5']:
                raise ValueError('Publisher MD5 mismatch')
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    return target


def acquire(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text())
    full = download(manifest['clinvar'], directory)
    wanted = {r['variation_id'] for r in manifest['selection']}
    uncertainty_ids = set(manifest.get('uncertainty_selection', []))
    wanted |= uncertainty_ids
    headers, lines, found = [], [], set()
    with gzip.open(full, 'rt', encoding='utf-8') as f:
        for line in f:
            if line.startswith('#'):
                headers.append(line)
            else:
                rid = line.split('\t', 3)[2]
                if rid in wanted:
                    if rid in found:
                        raise ValueError('Duplicate selected ClinVar ID')
                    lines.append(line)
                    found.add(rid)
                if found == wanted:
                    break
    if found != wanted:
        raise ValueError('Pinned ClinVar IDs missing')
    # newline="" preserves exact pinned subset bytes on Windows too.
    subset = directory / manifest['clinvar_subset']['file_name']
    content = ''.join(headers + [line for line in lines if line.split('\t')[2] not in uncertainty_ids]).encode('utf-8')
    if hashlib.sha256(content).hexdigest() != manifest['clinvar_subset']['sha256']:
        raise ValueError('Extracted ClinVar subset SHA256 mismatch')
    if subset.exists() and subset.read_bytes() != content:
        raise ValueError('Refusing to replace differing subset')
    subset.write_bytes(content)
    catalog = ClinVarCatalog(subset, manifest['clinvar_subset'])
    for extra in manifest.get('additional_catalogs', []):
        extra_content = ''.join(headers + [line for line in lines if line.split('\t')[2] in uncertainty_ids]).encode('utf-8')
        if hashlib.sha256(extra_content).hexdigest() != extra['sha256']:
            raise ValueError('Uncertainty subset SHA256 mismatch')
        extra_path = directory / extra['file_name']
        if extra_path.exists() and extra_path.read_bytes() != extra_content:
            raise ValueError('Refusing to replace differing uncertainty subset')
        extra_path.write_bytes(extra_content)
    reports = []
    for source, path in [(manifest['clinvar_subset'], subset)] + [(s, download(s, directory)) for s in manifest['gdc_mafs']]:
        current_source = dict(source, retrieved_at=datetime.now(timezone.utc).isoformat())
        genomic = process_variants(path, current_source, file_format=source['file_format'], catalog=catalog, allow_unfiltered=True)
        report = build_report(None, genomic, case_id='unpaired-public-variant-demo')
        name = 'clinvar_demo' if source['file_format'] == 'VCF' else source['source_accession']
        (directory / (name + '.provenance.json')).write_text(json.dumps(current_source, indent=2) + '\n')
        (directory / (name + '.genomics.json')).write_text(json.dumps(genomic, indent=2, allow_nan=False) + '\n')
        (directory / (name + '.report.json')).write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
        (directory / (name + '.summary.txt')).write_text(research_summary(genomic))
        reports.append({'source_accession': source['source_accession'], 'counts': genomic['counts']})
    for extra in manifest.get('additional_catalogs', []):
        extra_path = directory / extra['file_name']
        extra_catalog = ClinVarCatalog(extra_path, extra)
        genomic = process_variants(extra_path, extra, file_format='VCF', catalog=extra_catalog, allow_unfiltered=True)
        (directory / 'uncertainty.genomics.json').write_text(json.dumps(genomic, indent=2) + '\n')
        reports.append({'source_accession': extra['source_accession'], 'counts': genomic['counts']})
    verification = {'verified_at': datetime.now(timezone.utc).isoformat(), 'sources': reports,
                    'manifest_sha256': sha256(MANIFEST), 'patient_specific_confirmation': False}
    (directory / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n')
    return verification


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out-dir', type=Path, required=True, help='Ignored data directory, or path outside repository')
    a = p.parse_args()
    try:
        print(json.dumps(acquire(a.out_dir), indent=2))
    except (OSError, ValueError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()

