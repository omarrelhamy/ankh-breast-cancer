"""Real browser check of the dashboard with the verified public ClinVar demo data. No imaging
models: sample cases use their saved real outputs (with known diagnoses), sample and uploaded VCFs
are matched against real ClinVar, and a live mammogram run must show the plain "models are not
set up" message."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright



def to_analyze(page):
    """Return to the opening view, where the files are chosen."""
    page.locator('.nav-item[data-view="analyze"]').click()
    expect(page.locator("#view-analyze")).to_be_visible()


def analyze(page):
    """Press Analyze and wait until the run (and any error) has finished."""
    if not page.locator("#view-analyze").is_visible():
        to_analyze(page)
    page.locator("#analyze").click()
    expect(page.locator("body")).not_to_have_class("busy", timeout=120_000)


def gallery(page, url, folder):
    """Each screen in light and dark, English and Arabic, at 1440 and 390 px (real ClinVar)."""
    for width, height in ((1440, 980), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for theme in ("light", "dark"):
            for lang in ("en", "ar"):
                query = f"?theme={theme}" + ("&lang=ar" if lang == "ar" else "")
                page.goto(url + "/" + query)
                expect(page.locator(".case-item").first).to_be_visible()
                page.wait_for_timeout(800)
                tag = f"{theme}-{lang}-{width}"
                page.screenshot(path=str(folder / f"{tag}-analyze.png"), full_page=True)
                analyze(page)
                page.wait_for_timeout(600)
                page.screenshot(path=str(folder / f"{tag}-report.png"), full_page=True)
                for view in ("how", "performance", "about", "vcf"):
                    page.goto(url + "/" + query + "#" + view)
                    page.wait_for_timeout(500)
                    page.screenshot(path=str(folder / f"{tag}-{view}.png"), full_page=True)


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
                viewport={"width": 1440, "height": 900}, accept_downloads=True
            )
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(url)
            expect(page.locator(".hd .chip")).to_have_text("Not a diagnosis")
            expect(page.locator("#download-html")).to_be_disabled()
            expect(page.locator("#download-pdf")).to_be_disabled()
            expect(page.locator("#catalog-text")).to_have_text("Genetics ready")
            expect(page.locator(".case-item", has_text="P_00016")).to_be_visible()

            # The opening view marks the saved sample result with leader-line labels.
            page.locator(".case-item", has_text="P_00016").click()
            expect(page.locator("#image-stage .fl").first).to_be_visible()
            page.locator(".options summary").click()

            # 1. Sample case + the default sample VCF: the report screen opens.
            analyze(page)
            expect(page.locator("#view-report")).to_be_visible()
            expect(page.locator("#conclusion-text")).to_contain_text("Suspicious area on the mammogram")
            expect(page.locator("#assessment-word")).to_have_text("Likely cancer")
            expect(page.locator("#finding-list li")).to_have_count(4)
            expect(page.locator("#truth-outcome")).to_have_text("AI was right")
            expect(page.locator("#image-view .truth-mark")).to_have_count(1)
            expect(page.locator("#image-kind")).to_contain_text("Saved AI result")
            # Cancer cases open with a pathogenic sample VCF; the second mass case is also caught.
            expect(page.locator("#vcf-choice")).to_have_value(re.compile(r"sample:pathogenic_"))
            # Browser Back/Forward move between screens and return to the same scroll spot.
            page.go_back()
            expect(page.locator("#view-analyze")).to_be_visible()
            page.go_forward()
            expect(page.locator("#view-report")).to_be_visible()
            # The desktop Report screen fits one window, so scroll as far as it goes (at most 400 px).
            spot = page.evaluate("Math.min(400, document.documentElement.scrollHeight - innerHeight)")
            assert spot > 50, spot
            page.evaluate(f"scrollTo(0, {spot})")
            page.locator('.nav-item[data-view="how"]').dispatch_event("click")
            expect(page.locator("#view-how")).to_be_visible()
            page.go_back()
            expect(page.locator("#view-report")).to_be_visible()
            page.wait_for_timeout(300)
            assert abs(page.evaluate("scrollY") - spot) < 2, (page.evaluate("scrollY"), spot)
            to_analyze(page)
            page.locator(".case-item", has_text="P_01294").click()
            analyze(page)
            expect(page.locator("#assessment-word")).to_have_text("Likely cancer")
            expect(page.locator("#truth-outcome")).to_have_text("AI was right")
            to_analyze(page)
            page.locator(".case-item", has_text="P_00032").click()
            analyze(page)
            expect(page.locator("#assessment-word")).to_have_text("Unsure: doctor must check")
            expect(page.locator("#finding-list .why")).to_contain_text("looks more like a benign")
            if screenshots:
                Path(screenshots).mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(Path(screenshots) / "sample-case.png"))

            # 2. Sample VCF (one real ClinVar pathogenic variant) together with the case.
            to_analyze(page)
            page.locator("#vcf-choice").select_option("sample:pathogenic_profile_01.vcf")
            analyze(page)
            expect(page.locator("#variant-rows tr")).to_have_count(1)
            expect(page.locator("#pathogenic-count")).to_have_text("1")
            expect(page.locator("#genome-word")).to_have_text("Higher inherited risk")
            expect(page.locator("#genome-text")).to_contain_text("raise breast cancer risk")

            # 3. The user's own VCF without any provenance JSON (real ClinVar subset).
            to_analyze(page)
            with page.expect_file_chooser() as chooser:
                page.locator("#vcf-choice").select_option("__upload__")
            chooser.value.set_files(str(root / "clinvar_demo.vcf"))
            page.locator("#keep-unfiltered").check()
            analyze(page)
            expect(page.locator("#variant-rows tr")).to_have_count(10)
            expect(page.locator("#pathogenic-count")).to_have_text("5")
            expect(page.locator("#benign-count")).to_have_text("5")
            expect(page.locator("#genome-kind")).to_have_text("Your VCF file")
            to_analyze(page)
            page.locator("#keep-unfiltered").uncheck()
            analyze(page)
            page.locator("#panel-genetics details.more summary").click()
            expect(page.locator("#genomic-footnote")).to_contain_text("0 of 10 records kept")
            if screenshots:
                page.screenshot(path=str(Path(screenshots) / "genetics.png"))

            # 4. Report download carries the unpaired, non-diagnostic conclusion.
            to_analyze(page)
            page.locator("#keep-unfiltered").check()
            analyze(page)
            expect(page.locator("#download-html")).to_be_enabled()
            with page.expect_download() as captured:
                page.locator("#download-html").click()
            path = Path(tmp) / captured.value.suggested_filename
            captured.value.save_as(path)
            assert "unpaired_demo" in path.read_text()
            # The main button gives a real PDF file.
            with page.expect_download() as captured:
                page.locator("#download-pdf").click()
            assert captured.value.suggested_filename == "ankh-report.pdf"
            path = Path(tmp) / "ankh-report.pdf"
            captured.value.save_as(path)
            assert path.read_bytes().startswith(b"%PDF-")

            # 5. A live run without configured models gives a plain message.
            to_analyze(page)
            page.locator(".case-item", has_text="P_00016").click()
            page.locator("#live-samples").check()
            analyze(page)
            expect(page.locator("#error")).to_contain_text("Imaging models are not set up")

            # 6. A damaged upload is refused before any model runs.
            bad = Path(tmp) / "broken.png"
            bad.write_bytes(b"not an image")
            with page.expect_file_chooser() as chooser:
                page.locator(".upload-item").click()
            chooser.value.set_files(str(bad))
            analyze(page)
            expect(page.locator("#error")).to_be_visible()

            # 7. Sections (How to Use, About, Model Performance), Arabic switch, phone width.
            page.locator('.nav-item[data-view="how"]').click()
            expect(page.locator("#view-how")).to_contain_text("Watch a Guided Demo")
            page.locator('.nav-item[data-view="about"]').click()
            expect(page.locator("#view-about")).to_contain_text("4.4 MB")
            page.locator("#open-performance").click()
            expect(page.locator("#performance")).to_be_visible()
            expect(page.locator("#performance")).to_contain_text("0.629")
            expect(page.locator("#perf-chart text")).to_have_count(10)
            page.keyboard.press("Escape")
            expect(page.locator("#view-analyze")).to_be_visible()
            page.locator("#open-vcf").click()
            expect(page.locator("#view-vcf .vcf-table tbody tr").first).to_be_visible()
            expect(page.locator("#view-vcf .vcf-download")).to_have_attribute("href", re.compile(r"/api/samples/vcf/.+\.vcf\?download=1$"))
            page.keyboard.press("Escape")
            expect(page.locator("#view-vcf")).not_to_be_visible()
            page.locator("#lang").click()
            expect(page.locator("html")).to_have_attribute("dir", "rtl")
            page.locator("#lang").click()
            before = page.locator("html").get_attribute("data-theme")
            page.locator("#theme").click()
            expect(page.locator("html")).not_to_have_attribute("data-theme", before)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            # The wide VCF example table scrolls inside its card instead of widening the page.
            page.evaluate("location.hash = 'vcf'")
            expect(page.locator("#view-vcf")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.evaluate("location.hash = 'analyze'")
            expect(page.locator("#view-analyze")).to_be_visible()
            if screenshots:
                page.screenshot(path=str(Path(screenshots) / "mobile.png"), full_page=True)
                gallery(page, url, Path(screenshots))
            assert not errors, errors
            assert page.evaluate("localStorage.length + sessionStorage.length") == 0
            return {
                "browser": "Chromium",
                "real_clinvar_variants": 10,
                "sample_case_saved_result": "passed",
                "known_diagnosis": "passed",
                "main_flow_sample_vcf": "passed",
                "main_flow_vcf_without_provenance": "passed",
                "filter_toggle": "passed",
                "html_download": "passed",
                "mammogram_without_models_message": "passed",
                "invalid_upload": "passed",
                "arabic_rtl": "passed",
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
                page.screenshot(path=str(Path(screenshots) / "failure.png"), full_page=True)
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
