"""Ten simulated single-sample VCF profiles for the client demonstration (5 benign, 5 pathogenic).

Requested by Ankh Bio: "5 benign and 5 malignant genetic files" from any public source.
Each profile is ONE real ClinVar GRCh38 variant (from the verified 10-variant subset) placed
as a heterozygous call (GT 0/1) in a synthetic sample. They are simulated profiles, not
patients: no person carries this exact file, nothing is paired with a mammogram, and a
pathogenic germline variant means inherited susceptibility, not a current cancer.

  benign_profile_01..05     carry one ClinVar Benign variant
  pathogenic_profile_01..05 carry one ClinVar Pathogenic / Likely pathogenic variant

Writes <name>.vcf, its provenance as <name>.provenance.json (the file the dashboard asks
for next to the VCF) and profiles.json (all ten together; access/sample_type "synthetic"). Usage:
  python -m genomics.demo_profiles --clinvar-subset local/genomics-public/clinvar_demo.vcf --out local/demo-profiles
"""
import argparse
import hashlib
import json
from pathlib import Path

from .pipeline import significance

GROUPS = {"benign": ("benign", "likely_benign"), "pathogenic": ("pathogenic", "likely_pathogenic")}
CLINVAR_URL = "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar_20261115.vcf.gz"


def read_subset(path):
    header, records = [], []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("##"):
            if line.startswith(("##fileformat", "##contig", "##reference")):
                header.append(line)
        elif line.startswith("#"):
            continue
        elif line.strip():
            fields = line.split("\t")
            info = dict(kv.split("=", 1) for kv in fields[7].split(";") if "=" in kv)
            records.append({"fields": fields[:8], "variation_id": fields[2],
                            "significance": significance(info.get("CLNSIG", "")),
                            "gene": info.get("GENEINFO", "").split(":")[0]})
    return header, records


def build(subset, out, retrieved_at="2026-11-22"):
    header, records = read_subset(subset)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    profiles = []
    for group, accepted in GROUPS.items():
        chosen = [r for r in records if r["significance"] in accepted]
        if len(chosen) != 5:
            raise ValueError(f"Expected 5 {group} variants in the ClinVar subset, found {len(chosen)}")
        for n, record in enumerate(chosen, start=1):
            name = f"{group}_profile_{n:02d}"
            chrom, pos, _, ref, alt, qual, flt, _ = record["fields"]
            lines = (["##fileformat=VCFv4.2"] + [h for h in header if not h.startswith("##fileformat")] +
                     ["##ANKH_profile=simulated single-sample demonstration profile; not a patient",
                      f"##ANKH_source=ClinVar GRCh38 2026-11-15 Variation ID {record['variation_id']}",
                      '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
                      f"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{name.upper()}",
                      f"{chrom}\t{pos}\t{record['variation_id']}\t{ref}\t{alt}\t.\tPASS\t.\tGT\t0/1"])
            path = out / f"{name}.vcf"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            provenance = {"source_accession": f"ANKH-demo-{name}", "provider": "ANKH simulated profile from ClinVar",
                          "download_url": CLINVAR_URL, "version": "2026-11-15", "format_version": "VCFv4.2",
                          "reference_build": "GRCh38", "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "retrieved_at": retrieved_at, "access": "synthetic", "file_format": "VCF",
                          "sample_type": "synthetic"}
            (out / f"{name}.provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
            profiles.append({
                "file": path.name, "group": group, "gene": record["gene"],
                "clinvar_variation_id": record["variation_id"], "clinvar_significance": record["significance"],
                "provenance": provenance})
    (out / "profiles.json").write_text(json.dumps({
        "description": "Simulated demonstration profiles; not patients; not paired with any mammogram",
        "profiles": profiles}, indent=2) + "\n", encoding="utf-8")
    return profiles


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clinvar-subset", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    for p in build(a.clinvar_subset, a.out):
        print(p["file"], p["gene"], p["clinvar_significance"])


if __name__ == "__main__":
    main()
