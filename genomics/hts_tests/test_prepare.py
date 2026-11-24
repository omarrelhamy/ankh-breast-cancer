import tempfile
import unittest
from pathlib import Path
import pysam
from genomics.prepare_sample_vcf import prepare
from genomics.pipeline import sha256

class PrepareTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/'test.vcf'
  self.path.write_text('##fileformat=VCFv4.2\n##contig=<ID=1,length=10>\n##FORMAT=<ID=GT,Number=1,Type=String,Description="GT">\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tA\tB\n1\t2\t.\tA\tG,T\t30\tPASS\t.\tGT\t1/2\t0/0\n')
 def run_input(self,sample='A',**kw):
  p={'source_accession':'synthetic','provider':'synthetic','download_url':'synthetic://test','version':'1','format_version':'VCFv4.2','reference_build':'GRCh38','sha256':sha256(self.path),'retrieved_at':'2026-11-24','access':'synthetic','file_format':'VCF','sample_type':'synthetic'}
  return prepare(self.path,p,sample=sample,**kw)
 def test_decomposition(self):
  r=self.run_input();self.assertEqual(r['decomposed_records'],2);self.assertEqual(r['genomics']['counts']['retained'],2)
 def test_explicit_selection(self):
  self.assertEqual(self.run_input('B')['genomics']['counts']['excluded'],{'reference_only':2})
 def test_missing_sample(self):
  with self.assertRaises(ValueError):self.run_input('C')
 def test_reference_mismatch(self):
  f=Path(self.tmp.name)/'ref.fa';f.write_text('>1\nCCCCCCCCCC\n');pysam.faidx(str(f))
  with self.assertRaises(Exception):self.run_input(reference=f)
 def test_reference_validated(self):
  f=Path(self.tmp.name)/'ref.fa';f.write_text('>1\nAAAAAAAAAA\n');pysam.faidx(str(f))
  self.assertEqual(self.run_input(reference=f)['normalization'],'reference_checked_left_aligned')
 def test_budget_disclosed(self):
  self.assertEqual(self.run_input(max_records=1)['rejected_records'],{'processing_budget_exceeded':1})

class RealBenchmarkTests(unittest.TestCase):
 @unittest.skipUnless(__import__('os').environ.get('ANKH_HTS_DATA'), 'GIAB source not acquired')
 def test_real_benchmark_and_schema(self):
  import os,json,jsonschema
  from genomics.verify_giab import verify
  root=Path(os.environ['ANKH_HTS_DATA']);r=verify(root)
  self.assertEqual(r['input_records'],27939)
  self.assertEqual(r['original_biallelic_gt_comparison']['agree'],958)
  self.assertEqual(r['original_biallelic_gt_comparison']['disagree'],0)
  report=json.loads((root/'HG002.processing.json').read_text())
  schema=json.loads((Path(__file__).resolve().parents[1]/'schemas/preprocessing.v1.schema.json').read_text())
  jsonschema.validate(report,schema)

class ArchiveDownloadTests(unittest.TestCase):
 def test_archive_fallback_preserves_hash_checks(self):
  import hashlib,io
  from unittest.mock import patch
  from urllib.error import HTTPError
  from genomics.acquire_public_demo import download
  content=b'pinned-byte-fixture'
  url='https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar_20261115.vcf.gz'
  source={'provider':'ClinVar','download_url':url,'file_name':'test.gz','sha256':hashlib.sha256(content).hexdigest(),'md5':hashlib.md5(content).hexdigest()}
  with tempfile.TemporaryDirectory() as tmp, patch('genomics.acquire_public_demo.urlopen',side_effect=[HTTPError(url,404,'gone',None,None),io.BytesIO(content)]) as request:
   self.assertEqual(download(source,tmp).read_bytes(),content)
   self.assertEqual(request.call_args.args[0],'https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/archive_2.0/2026/clinvar_20261115.vcf.gz')
