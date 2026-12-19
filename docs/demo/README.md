# Demo mammograms

Four full-field mammograms from the **CBIS-DDSM test split** (the frozen split in
[configs/splits/](../../configs/splits/)), one lesion each, for live dashboard demos.
They are public data: CBIS-DDSM, The Cancer Imaging Archive, CC BY 3.0. Copies taken
from the Kaggle JPEG version `awsaf49/cbis-ddsm-breast-cancer-image-dataset`.

> Sawyer-Lee R, Gimenez F, Hoogi A, Rubin D. *Curated Breast Imaging Subset of Digital
> Database for Screening Mammography (CBIS-DDSM)* [Data set]. The Cancer Imaging Archive,
> 2016. https://doi.org/10.7937/K9/TCIA.2016.7O02S9CY

| File | Patient | Series UID (`jpeg/` folder) | Truth | Size (px) | Lesion box (x1, y1, x2, y2) |
| --- | --- | --- | --- | --- | --- |
| `malignant_mass.jpg` | P_00016 | 1.3.6.1.4.1.9590.100.1.2.85952214611170506017891429690540035518 | malignant mass | 2011 × 5491 | 1624, 3659, 1912, 3988 |
| `malignant_calc.jpg` | P_01534 | 1.3.6.1.4.1.9590.100.1.2.168768908113283153907760093620901628238 | malignant calcification | 3601 × 6661 | 2778, 2080, 3123, 2513 |
| `not-shown/malignant_calc_P_00127.jpg` | P_00127 | 1.3.6.1.4.1.9590.100.1.2.61347581410432668240174563181885281950 | malignant calcification | 3796 × 6706 | 1500, 4263, 1757, 4536 |
| `benign_mass.jpg` | P_00032 | 1.3.6.1.4.1.9590.100.1.2.215081818713600536113960661873725083371 | benign mass | 2641 × 5116 | 1868, 1786, 2204, 2151 |
| `malignant_mass_2.jpg` | P_01294 | 1.3.6.1.4.1.9590.100.1.2.100632214012866120117337678502539182046 | malignant mass | 2568 × 4648 | 1817, 2117, 2236, 2601 |

## Which samples the dashboard shows (changed 15 Dec 2026)

**The dashboard samples are now chosen by outcome.** They show how a result looks when the
system works, not how often it works. Accuracy is on the dashboard's Performance page and
in the main README (test set: F1 0.629, recall 0.734, specificity 0.571). The dashboard says
this beside the samples.

- `malignant_mass.jpg` (P_00016) and `malignant_mass_2.jpg` (P_01294): cancers the system
  flagged, with its top box on the biopsy-confirmed lesion. P_01294 was picked from the
  Phase 5 test output (`boxes.csv`, notebook ankh-phase5-test): a single-lesion malignant
  mass with score ≥ 0.1976 and IoU 0.89 between the top box and the lesion. It was then
  re-run on CPU (score 0.883, the same as the test run).
- `malignant_calc.jpg` (P_01534, added 16 Dec 2026): a calcification cancer the system
  flagged. Single lesion in the split manifest (test). Run on CPU with the frozen
  imaging-v1.0 system: 3 calcification spots, top score 0.650 with malignant as the top
  class ("Likely cancer"), top box IoU 0.63 with the biopsy-confirmed lesion. File sha256
  2331ae89356bfd8d7b87ac8cc27b1f566acca587316782b3d858f9c6a8cffeb2.
- `benign_mass.jpg` (P_00032): kept as the "Unsure: doctor must check" example. The spot
  passes the alert line, but benign is the AI's top class, so it is sent to a doctor. Its
  biopsy was benign, so in the test metrics it counts as a false alarm.
- Removed from the dashboard: `malignant_calc.jpg` (P_00127, a missed cancer, score 0.128).
  It is kept in [not-shown/](not-shown/) with its saved output. The deploy workflow still
  uses it as its live-run check.

Selection by outcome is for the demo only. No threshold, model or metric was changed, and
the test set was not used to tune anything.

The first three images were chosen by rule (first test patient with a single lesion of each
kind), not by model output.

## How to use the dashboard demo

1. Start it: `powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1` (Windows), the
   steps in the main README, or open the public demo at https://ankh-demo.vercel.app.
2. On **Analyze**, choose a mammogram and a VCF file, then press **Analyze Case**. With no
   files, pick one of the sample cases under **Try a sample case**.
3. **Report** shows the mammogram verdict (Likely cancer / Unsure: doctor must check /
   No suspicious area found), every spot the AI checked with its cancer chance, the
   mass outlines, the genes panel, and the next step. **Download Report** saves it.

The image and the VCF are always **unpaired**: the sample VCFs are simulated profiles, not
patients, and a pathogenic germline variant means inherited risk, not a current cancer.

## What the final system says on these files (imaging-v1.0, threshold 0.1976, CPU)

| File | Highest score | Dashboard verdict | Biopsy | Box on the true lesion? |
| --- | --- | --- | --- | --- |
| `malignant_mass.jpg` (P_00016) | 0.751 | Likely cancer | malignant | yes |
| `malignant_mass_2.jpg` (P_01294) | 0.883 | Likely cancer | malignant | yes (IoU 0.89) |
| `malignant_calc.jpg` (P_01534) | 0.650 | Likely cancer | malignant | yes (IoU 0.63) |
| `benign_mass.jpg` (P_00032) | 0.279 | Unsure: doctor must check | benign (false alarm) | yes |
| `not-shown/malignant_calc_P_00127.jpg` | 0.128 | No suspicious area found | malignant (missed) | yes, scored below threshold |

Four or five images say nothing about accuracy; the test-set numbers are in the main README.

## Saved sample results

`results/*.json` are the real outputs of the frozen imaging-v1.0 system for the four
samples (computed 14 and 16 Dec 2026 on CPU; mass outlines added 16 Dec by the U-Net
without changing any box or score). The dashboard shows them instantly; uploads always
run the models live. Each file also holds a `case` block with the CBIS-DDSM pathology and
lesion box, shown as "Real diagnosis" and a dashed circle.

Check that your checkout reproduces them (needs the weights from
`python -m vision.download_weights`):

```bash
PYTHONPATH=src python scripts/verify_demo_results.py
```

On 19 Dec 2026 a fresh clone gave identical boxes and probabilities for all four samples.

## Dashboard screenshots (16 Dec 2026, V2 design)

`screenshots/` shows the final dashboard with the imaging-v1.0 weights on CPU: the Analyze
screen (01), P_00016 reported as Likely cancer (02), the calcification case P_01534 (03),
P_00032 as Unsure in Arabic with the dark theme (04), the Performance screen (05) and the
phone layout (06). They were taken before mass outlines were added. The ClinVar catalog
could not be downloaded in that environment, so the genes panel shows "Not in ClinVar"; the
CI job genomics-public checks the genetics flow with the real ClinVar subset.
