"""Audit pinned TCIA public imaging/PAM50 metadata; emit aggregate counts only.

No imaging inference or clinical validation. Raw workbooks remain outside Git.
"""
from collections import Counter
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import zipfile

BASE = 'https://www.cancerimagingarchive.net/wp-content/uploads/'
SOURCES = {
    'labels': ('Perou-TCGA-BRCA-MRIsPAM50GHI21NKI70-MAILED.xlsx',
               'ca9746b5241269d6d495a64c798098e682e361f312fbea21edb1e1c14501aafe'),
    'images': ('doiJNLP-I50pw3G-nbia-digest.xlsx',
               'cf82e9fa5bbb2774d3449043d8c3881570c259024018f61f9caf729ca3db6304'),
}
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def workbook_rows(path):
    with zipfile.ZipFile(path) as z:
        strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            strings = [''.join(t.text or '' for t in si.findall('.//m:t', NS))
                       for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS)]
        rows = []
        for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('m:sheetData/m:row', NS):
            values = {}
            for cell in row.findall('m:c', NS):
                col = ''.join(c for c in cell.attrib['r'] if c.isalpha())
                value = cell.find('m:v', NS)
                value = value.text if value is not None else ''
                if cell.get('t') == 's':
                    value = strings[int(value)]
                elif cell.get('t') == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.findall('.//m:t', NS))
                values[col] = value
            rows.append(values)
    header = rows[0]
    return [{header[col]: value for col, value in row.items() if col in header} for row in rows[1:]]


def audit(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    data, sources = {}, {}
    for role, (name, digest) in SOURCES.items():
        path = directory / name
        if not path.exists():
            with urlopen(BASE + name, timeout=30) as response:
                content = response.read(2_000_001)
            if len(content) > 2_000_000 or hashlib.sha256(content).hexdigest() != digest:
                raise ValueError('Source size/hash mismatch')
            path.write_bytes(content)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Local workbook hash mismatch')
        data[role] = workbook_rows(path)
        sources[role] = {'url': BASE + name, 'sha256': digest}
    labels = {r['CLID']: r['Pam50.Call'] for r in data['labels'] if r.get('CLID') and r.get('Pam50.Call')}
    if len(labels) != len(data['labels']):
        raise ValueError('Missing/duplicate PAM50 labels')
    modalities = {}
    for row in data['images']:
        patient, modality = row['Patient ID'], row['Modality']
        modalities.setdefault(modality, set()).add(patient)
    maf_cases = set()
    manifest = json.loads((Path(__file__).parent / 'sources/public_demo_manifest.json').read_text())
    for source in manifest['gdc_mafs']:
        path = directory / source['file_name']
        if not path.exists():
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('GDC MAF hash mismatch')
        with gzip.open(path, 'rt') as stream:
            for row in csv.DictReader((l for l in stream if not l.startswith('#')), delimiter='\t'):
                # TCGA case submitter ID = first 12 characters of sample barcode.
                maf_cases.add(row['Tumor_Sample_Barcode'][:12])
    return {'sources': sources, 'label_rows': len(labels),
            'pam50_counts': dict(Counter(labels.values())),
            'image_series': len(data['images']),
            'imaged_patients': len(set().union(*modalities.values())),
            'patients_by_modality': {k: len(v) for k, v in modalities.items()},
            'labelled_patients_by_modality': {k: len(v & labels.keys()) for k, v in modalities.items()},
            'pinned_maf_cases_available': len(maf_cases),
            'pinned_maf_cases_with_images_and_labels': {
                k: len(v & labels.keys() & maf_cases) for k, v in modalities.items()},
            'scope': 'Metadata overlap only; no VCF acquisition, image acquisition, clinical validation or model evaluation'}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data-dir', type=Path, required=True)
    args = ap.parse_args()
    print(json.dumps(audit(args.data_dir), indent=2))
