"""Real browser check of the dashboard with verified public ClinVar/TCGA data. No imaging models:
the main "Analyze case" flow is checked with sample and uploaded VCFs (real ClinVar matching), and a
mammogram upload must show the plain "models are not set up" message. Advanced tools are checked too."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from PIL import Image
from playwright.sync_api import expect, sync_playwright

from dashboard.demo import imaging_fixture


def run(url, data_dir, screenshots=None):
    root = Path(data_dir).resolve()
    with (
        tempfile.TemporaryDirectory(prefix="ankh-browser-fixtures-") as tmp,
        sync_playwright() as p,
    ):
        executable = os.environ.get("CHROMIUM_PATH") or shutil.which("chromium")
        browser = p.chromium.launch(
            executable_path=executable, headless=True, args=["--no-sandbox"]
        )
        try:
            page = browser.new_page(
                viewport={"width": 1440, "height": 1100}, accept_downloads=True
            )
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(url)
            expect(
                page.get_by_role("heading", name="An AI second opinion for breast cancer screening")
            ).to_be_visible()
            expect(page.locator("#download-html")).to_be_disabled()
            expect(page.locator("#catalog-text")).to_have_text("Genetics ready")
            # Main flow 1: sample VCF (one real ClinVar pathogenic variant), no mammogram.
            page.locator("#image-choice").select_option("")
            page.locator("#vcf-choice").select_option("sample:pathogenic_profile_01.vcf")
            page.locator("#analyze").click()
            expect(page.locator("#variant-rows tr")).to_have_count(1)
            expect(page.locator("#pathogenic-count")).to_have_text("1")
            expect(page.locator("#genome-verdict")).to_contain_text("raise breast cancer risk")
            expect(page.locator("#download-html")).to_be_enabled()
            if screenshots:
                Path(screenshots).mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(Path(screenshots) / "main-sample-vcf.png"), full_page=True)
            # Main flow 2: the user's own VCF without any provenance JSON (real ClinVar subset).
            page.locator("#vcf-choice").select_option("__upload__")
            page.locator("#vcf-upload").set_input_files(str(root / "clinvar_demo.vcf"))
            page.locator(".options summary").click()
            page.locator("#keep-unfiltered").check()
            page.locator("#analyze").click()
            expect(page.locator("#variant-rows tr")).to_have_count(10)
            expect(page.locator("#pathogenic-count")).to_have_text("5")
            expect(page.locator("#benign-count")).to_have_text("5")
            expect(page.locator("#genome-kind")).to_have_text("Your VCF")
            if screenshots:
                page.screenshot(path=str(Path(screenshots) / "main-own-vcf.png"), full_page=True)
            # Main flow 3: a sample mammogram shows its saved real AI result instantly.
            page.locator("#vcf-choice").select_option("")
            page.locator("#image-choice").select_option("sample:malignant_mass.jpg")
            page.locator("#analyze").click()
            expect(page.locator("#image-kind")).to_have_text("Saved AI result")
            expect(page.locator("#lesion-count")).to_have_text("4")
            # Main flow 4: a live run without configured models gives a plain message.
            page.locator("#live-samples").check()
            page.locator("#analyze").click()
            expect(page.locator("#error")).to_contain_text("Imaging models are not set up")
            page.locator("#reset").click()
            expect(page.locator("#error")).to_be_hidden()
            # Advanced tools keep the earlier behaviour.
            page.locator("#advanced > summary").click()
            page.locator("#load-demo").click()
            expect(page.locator("#variant-rows tr")).to_have_count(10)
            expect(page.locator("#pathogenic-count")).to_have_text("5")
            expect(page.locator("#benign-count")).to_have_text("5")
            expect(page.locator("#lesion-count")).to_have_text("1")
            expect(page.locator("#image-kind")).to_have_text("Synthetic demo (no AI run)")
            expect(page.locator("#image-view")).to_be_visible()
            expect(page.locator("#image-view rect.box")).to_be_visible()
            expect(page.locator("#image-view rect.box")).to_have_attribute("x", "265")
            expect(page.locator("#status")).to_contain_text("not patient diagnoses")
            for format in ["html", "json"]:
                with page.expect_download() as captured:
                    page.locator("#download-" + format).click()
                download = captured.value
                path = Path(tmp) / download.suggested_filename
                download.save_as(path)
                content = path.read_text()
                assert "unpaired_demo" in content
                if format == "json":
                    report = json.loads(content)
                    assert (
                        report["conclusion"]["patient_specific_confirmation"] is False
                    )
                    assert len(report["genomics"]["variants"]) == 10
                else:
                    assert (
                        "Separate somatic oncogenicity: Uncertain_significance"
                        in content
                    )
            if screenshots:
                target = Path(screenshots)
                target.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(target / "desktop.png"), full_page=True)
            page.locator("#demo-source").select_option("maf-2")
            page.locator("#load-demo").click()
            expect(page.locator("#variant-rows tr")).to_have_count(2)
            expect(page.locator("#uncertain-count")).to_have_text("2")
            page.locator("#reset").click()
            expect(page.locator("#download-html")).to_be_disabled()
            expect(page.locator("#image-empty")).to_be_visible()
            # Exercise actual upload forms rather than only loading demo JSON.
            page.locator("#genomic-file").set_input_files(
                str(root / "clinvar_demo.vcf")
            )
            page.locator("#genomic-provenance-file").set_input_files(
                str(root / "clinvar_demo.provenance.json")
            )
            page.get_by_role("button", name="Parse genomic evidence").click()
            expect(page.locator("#genomic-footnote")).to_contain_text(
                "0 of 10 records retained"
            )
            page.locator("#allow-unfiltered").check()
            page.get_by_role("button", name="Parse genomic evidence").click()
            expect(page.locator("#variant-rows tr")).to_have_count(10)
            original, prov = imaging_fixture()
            fixture = Path(tmp) / "synthetic.json"
            fixture.write_text(json.dumps(original))
            image = Path(tmp) / "synthetic.png"
            Image.new("L", (800, 1000), 80).save(image)
            page.locator("#imaging-json").set_input_files(str(fixture))
            page.locator("#image-file").set_input_files(str(image))
            page.locator("#model-name").fill(prov["model"])
            page.locator("#model-version").fill(prov["model_version"])
            page.locator("#imaging-accession").fill(prov["source_accession"])
            page.locator("#data-kind").select_option("synthetic_fixture")
            page.get_by_role("button", name="Load imaging evidence").click()
            expect(page.locator("#lesion-count")).to_have_text("1")
            expect(page.locator("#variant-rows tr")).to_have_count(10)
            expect(page.locator("#error")).to_be_hidden()
            expect(page.locator("#download-html")).to_be_enabled()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            expect(page.locator("#analyze")).to_be_visible()
            if screenshots:
                page.screenshot(
                    path=str(Path(screenshots) / "mobile.png"), full_page=True
                )
            # Invalid input invalidates prior exports, shows error, leaves no fabricated score.
            fixture.write_text("{invalid")
            page.locator("#imaging-json").set_input_files(str(fixture))
            page.get_by_role("button", name="Load imaging evidence").click()
            expect(page.locator("#error")).to_be_visible()
            expect(page.locator("#download-html")).to_be_disabled()
            assert not errors, errors
            assert page.evaluate("localStorage.length + sessionStorage.length") == 0
            return {
                "browser": "Chromium",
                "desktop": "1440×1100",
                "mobile": "390×844",
                "real_clinvar_variants": 10,
                "real_somatic_records": 2,
                "synthetic_imaging": True,
                "main_flow_sample_vcf": "passed",
                "main_flow_vcf_without_provenance": "passed",
                "mammogram_without_models_message": "passed",
                "upload_forms": "passed",
                "filter_toggle": "passed",
                "html_json_downloads": "passed",
                "invalid_upload": "passed",
                "horizontal_overflow": False,
                "page_errors": errors,
            }
        except Exception:
            print(
                json.dumps(
                    {
                        "browser_status": page.locator("#status").inner_text(),
                        "browser_error": page.locator("#error").inner_text(),
                    }
                )
            )
            if screenshots:
                Path(screenshots).mkdir(parents=True, exist_ok=True)
                page.screenshot(
                    path=str(Path(screenshots) / "failure.png"), full_page=True
                )
            raise
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--url")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    process = None
    try:
        url = args.url
        if not url:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            url = f"http://127.0.0.1:{port}"
            samples = Path(tempfile.mkdtemp(prefix="ankh-samples-"))
            from genomics.demo_profiles import build

            build(args.data_dir.resolve() / "clinvar_demo.vcf", samples / "vcf")
            (samples / "mammograms").mkdir()
            for image in (Path(__file__).resolve().parents[2] / "docs/demo").glob("*.jpg"):
                shutil.copyfile(image, samples / "mammograms" / image.name)
            (samples / "results").mkdir()
            for result in (Path(__file__).resolve().parents[2] / "docs/demo/results").glob("*.json"):
                shutil.copyfile(result, samples / "results" / result.name)
            env = {**os.environ, "ANKH_PUBLIC_DEMO_DIR": str(args.data_dir.resolve()),
                   "ANKH_SAMPLES_DIR": str(samples)}
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "dashboard.app:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--no-access-log",
                ],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Demo server failed to start")
                try:
                    with urlopen(url + "/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Demo server startup timed out")
        print(json.dumps(run(url, args.data_dir, args.screenshots), indent=2))
    finally:
        if process:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
