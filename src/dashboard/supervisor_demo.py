"""Prepare and demonstrate existing verified evidence. No training or holdout access."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

SRC = Path(__file__).resolve().parents[1]
REPO = SRC.parent
RELEASE = REPO / 'configs/imaging-release.json'  # final merged system (imaging-v1.0)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def prepare(genomics_dir, out, models_dir=None, archive_dir=None):
    from genomics.pipeline import ClinVarCatalog, sha256
    from PIL import Image, ImageDraw

    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose an empty output directory; existing evidence is not overwritten')
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SRC / 'genomics/sources/public_demo_manifest.json').read_text())
    primary = manifest['clinvar_subset']
    # Genomics is optional: if the public ClinVar download failed (no internet, NCBI down),
    # the dashboard still starts with imaging and says that the catalog is unavailable.
    genomics_ready = (Path(genomics_dir) / primary['file_name']).exists()
    if genomics_ready:
        ClinVarCatalog(Path(genomics_dir) / primary['file_name'], primary)
        for source in [primary] + manifest.get('additional_catalogs', []) + manifest['gdc_mafs']:
            source_path = Path(genomics_dir) / source['file_name']
            if not source_path.exists() and source != primary:
                continue
            if sha256(source_path) != source['sha256']:
                raise ValueError('Public genomic input hash mismatch')
            shutil.copyfile(source_path, out / source['file_name'])
        write_json(out / 'genomic-provenance.json', primary)
    else:
        print(f'WARNING: {primary["file_name"]} not found in {genomics_dir}; genomics samples skipped')
    # A clearly labelled software fixture, never an imitation clinical measurement.
    image = Image.new('RGB', (800, 1000), '#13252c')
    draw = ImageDraw.Draw(image)
    draw.ellipse((140, 150, 620, 880), fill='#38545e')
    draw.ellipse((300, 420, 410, 530), fill='#a3b8bd')
    draw.text((30, 30), 'SYNTHETIC SOFTWARE TEST IMAGE', fill='white', font_size=26)
    draw.text((30, 930), 'Not a patient mammogram. No accuracy claim.', fill='white', font_size=22)
    image.save(out / 'synthetic-test.png')
    # Ready-to-pick samples for the dashboard: the 3 CBIS-DDSM demo mammograms and the
    # 10 simulated VCF profiles (each with its provenance JSON).
    samples = out / 'samples'
    (samples / 'mammograms').mkdir(parents=True)
    for image_path in sorted((REPO / 'docs/demo').glob('*.jpg')):
        shutil.copyfile(image_path, samples / 'mammograms' / image_path.name)
    (samples / 'results').mkdir()
    for result in sorted((REPO / 'docs/demo/results').glob('*.json')):
        shutil.copyfile(result, samples / 'results' / result.name)
    if genomics_ready:
        from genomics.demo_profiles import build

        build(Path(genomics_dir) / primary['file_name'], samples / 'vcf')
    config = None
    if models_dir:
        config = json.loads(RELEASE.read_text())
        for key in [k for k, v in config.items() if isinstance(v, dict) and 'path' in v]:
            config[key]['path'] = str((Path(models_dir) / Path(config[key]['path']).name).resolve())
        write_json(out / 'imaging.json', config)
        from dashboard.inference import release_config

        release_config(out / 'imaging.json')
    if archive_dir:
        archive = Path(archive_dir)
        from dashboard.integration import adapt_imaging

        adapt_imaging(
            json.loads((archive / 'imaging.json').read_text()),
            json.loads((archive / 'imaging-provenance.json').read_text()),
        )
        destination = out / 'archived-imaging'
        destination.mkdir()
        for name in ('imaging.json', 'imaging-provenance.json', 'preview.jpg', 'lineage.json'):
            shutil.copyfile(archive / name, destination / name)
    receipt = {
        'archived_imaging': bool(archive_dir),
        'genomics_ready': genomics_ready,
        'schema_version': 'ankh.demo-setup.v1',
        'genomics_dir': str(out),
        'imaging_config': str(out / 'imaging.json') if config else None,
        'image_kind': 'synthetic_fixture',
        'patient_pairing_verified': False,
        'genomic_source': primary['source_accession'],
        'genomic_sha256': primary['sha256'],
    }
    write_json(out / 'setup.json', receipt)
    return {
        'status': 'prepared',
        'output': str(out),
        'genomics_ready': genomics_ready,
        'checkpoints_hash_verified': bool(config),
        'source_kind': 'authentic_ClinVar_catalog_not_diagnosed_patient',
        'image_kind': 'synthetic_fixture',
    }


def serve(out, port):
    out = Path(out).resolve()
    setup = json.loads((out / 'setup.json').read_text())
    if setup.get('genomics_ready', True):
        os.environ['ANKH_PUBLIC_DEMO_DIR'] = str(out)
    os.environ['ANKH_SAMPLES_DIR'] = str(out / 'samples')
    if setup['imaging_config']:
        os.environ['ANKH_IMAGING_CONFIG'] = setup['imaging_config']
        os.environ.setdefault('ANKH_WARMUP', '1')  # load the models now, not on the first upload
    print(f'Dashboard: http://127.0.0.1:{port}  (Ctrl+C to stop)', flush=True)
    import uvicorn

    uvicorn.run('dashboard.app:app', host='127.0.0.1', port=port, access_log=False, limit_concurrency=8)


def check(out, url, research_image=None):
    import httpx
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost'):
        raise ValueError('Demonstration checks are restricted to the local server')
    out = Path(out).resolve()
    setup = json.loads((out / 'setup.json').read_text())
    source = json.loads((out / 'genomic-provenance.json').read_text())
    if research_image and not setup['imaging_config']:
        raise ValueError('Real mammogram check requires configured checkpoints')
    input_kind = 'research_image' if research_image else 'synthetic_fixture'
    prefix = 'real-mammogram-' if research_image else ''
    headers = {'Authorization': 'Bearer ' + os.environ['ANKH_ACCESS_TOKEN']} if os.getenv('ANKH_ACCESS_TOKEN') else {}
    with httpx.Client(base_url=url, timeout=180, headers=headers, trust_env=False) as client:
        health = client.get('/health')
        health.raise_for_status()
        with (out / source['file_name']).open('rb') as genomic:
            files = {'file': (source['file_name'], genomic, 'text/plain')}
            image_path = Path(research_image) if research_image else out / 'synthetic-test.png'
            image = image_path.open('rb') if setup['imaging_config'] else None
            try:
                if image:
                    files['mammogram'] = (
                        'research-mammogram.jpg' if research_image else 'synthetic-test.png',
                        image,
                        'image/jpeg' if research_image else 'image/png',
                    )
                response = client.post(
                    '/api/analyze',
                    files=files,
                    data={'provenance': json.dumps(source), 'allow_unfiltered': 'true', 'input_kind': input_kind},
                )
            finally:
                if image:
                    image.close()
        response.raise_for_status()
        value = response.json()
        report = value['report']
        classes = report['integration']['evidence_comparison']['genomic_classifications']
        assert classes.get('benign') == 5 and sum(classes.get(k, 0) for k in ('pathogenic', 'likely_pathogenic')) == 5
        assert report['linkage_status'] == 'unpaired_demo'
        assert report['subtype_validation']['status'] == 'not_evaluable'
        assert report['integration']['evidence_comparison']['combined_probability'] is None
        if image:
            assert report['imaging']['provenance']['input_kind'] == input_kind
        write_json(out / (prefix + 'demonstration-response.json'), value)
        for format in ('html', 'json'):
            response = client.post('/api/report/download?format=' + format, json=value['request'])
            response.raise_for_status()
            if image and format == 'html':
                assert input_kind in response.text
            (out / (prefix + 'unpaired-demonstration.' + format)).write_bytes(response.content)
        archived_ok = False
        if setup.get('archived_imaging') and not research_image:
            archived = client.get('/api/demo?source=archived-clinvar')
            archived.raise_for_status()
            archived = archived.json()
            assert archived['report']['linkage_status'] == 'unpaired_demo'
            assert archived['report']['imaging']['provenance']['input_kind'] == 'research_image'
            for format in ('html', 'json'):
                exported = client.post('/api/report/download?format=' + format, json=archived['request'])
                exported.raise_for_status()
                (out / ('archived-unpaired-report.' + format)).write_bytes(exported.content)
            archived_ok = True
        receipt = {
            'archived_mammogram_demo': archived_ok,
            'status': 'passed',
            'endpoint': '/api/analyze',
            'real_checkpoint_inference': bool(image),
            'synthetic_image': bool(image) and not bool(research_image),
            'real_mammogram_input': bool(image) and bool(research_image),
            'genomic_classifications': classes,
            'patient_pairing_verified': False,
            'clinical_validation': False,
            'export_formats': ['html', 'json'],
            'model_scores_are_not_accuracy_metrics': True,
        }
        if image:
            with image_path.open('rb') as original:
                receipt['input_sha256'] = hashlib.file_digest(original, 'sha256').hexdigest()
        write_json(out / (prefix + 'demo-receipt.json'), receipt)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--genomics-dir', type=Path, required=True)
    p.add_argument('--models-dir', type=Path)
    p.add_argument('--archive-dir', type=Path)
    p.add_argument('--out', type=Path, default=Path('local/demo'))
    p = sub.add_parser('serve')
    p.add_argument('--out', type=Path, default=Path('local/demo'))
    p.add_argument('--port', type=int, default=8000)
    p = sub.add_parser('check')
    p.add_argument('--out', type=Path, default=Path('local/demo'))
    p.add_argument('--url', default='http://127.0.0.1:8000')
    p.add_argument('--research-image', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        print(json.dumps(prepare(args.genomics_dir, args.out, args.models_dir, args.archive_dir), indent=2))
    elif args.command == 'serve':
        serve(args.out, args.port)
    else:
        print(json.dumps(check(args.out, args.url, args.research_image), indent=2))


if __name__ == '__main__':
    main()
