"""Open the Printer Bridge page in a headless browser and exercise the setup form.

Signs in to LuCI (root, empty password, as on a fresh image), then:
- selects a USB-only model with a network connection and expects a validation error;
- switches to USB and expects the device field instead of the IP address field;
- saves screenshots to OUTDIR.
With --label STATE it only checks that the Printer status label shows STATE
(connected, printing, unreachable, disconnected or unknown) and saves a screenshot.

Usage: python3 tools/luci_check.py http://127.0.0.1:18080 OUTDIR [--label STATE]
Needs Playwright with a Chromium-based browser.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, outdir = sys.argv[1].rstrip("/"), Path(sys.argv[2])
label = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--label" else None
outdir.mkdir(parents=True, exist_ok=True)
failures = []

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 1100})
    errors = []
    page.goto(f"{base}/cgi-bin/luci/")
    page.fill("input[name=luci_username]", "root")
    page.fill("input[name=luci_password]", "")
    page.click("button.btn.cbi-button-positive, input[type=submit], button[type=submit]")
    page.wait_for_load_state("networkidle")
    # Only count errors raised on the bridge's own page.
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/cgi-bin/luci/admin/services/iprint")
    page.wait_for_selector("text=Printer model", timeout=30000)
    page.wait_for_selector("text=IPP server", timeout=30000)
    page.screenshot(path=outdir / "1-loaded.png", full_page=True)
    if label:
        badge = page.locator(f".iprint-device-{label}")
        try:
            badge.wait_for(timeout=15000)
        except Exception:
            failures.append(f"Printer label is not {label}")
        page.locator("table").first.screenshot(path=outdir / f"label-{label}.png")
        text = "" if failures else badge.first.inner_text()
        browser.close()
        if failures:
            print("FAIL:", "; ".join(failures))
            sys.exit(1)
        print(f"PASS: Printer label shows {label} ({text})")
        sys.exit(0)

    def widget(option):
        return page.locator(f"[data-name='{option}'] select, [data-name='{option}'] input").first

    widget("enabled").check()
    widget("model").select_option("HL-L2300D")
    widget("connection").select_option("network")
    widget("connection").dispatch_event("change")
    page.wait_for_timeout(500)
    # LuCI marks an invalid field and shows the message as its tooltip.
    invalid = page.locator("[data-name='connection'] .cbi-input-invalid, [data-name='connection'].cbi-value-error")
    if invalid.count() == 0:
        failures.append("no validation error for a USB-only model on the network")
    page.screenshot(path=outdir / "2-usb-only-on-network.png", full_page=True)

    widget("connection").select_option("usb")
    page.wait_for_timeout(500)
    if not page.locator("[data-name='device']").is_visible():
        failures.append("device field hidden for USB")
    if page.locator("[data-name='printer_ip']").is_visible():
        failures.append("printer IP field shown for USB")
    page.screenshot(path=outdir / "3-usb.png", full_page=True)

    widget("model").select_option("HL-2270DW")
    widget("connection").select_option("network")
    page.wait_for_timeout(500)
    if not page.locator("[data-name='printer_ip']").is_visible():
        failures.append("printer IP field hidden for a network connection")
    if page.locator("[data-name='device']").is_visible():
        failures.append("device field shown for a network connection")
    page.screenshot(path=outdir / "4-network.png", full_page=True)
    failures += [f"page error: {e}" for e in errors]
    browser.close()

if failures:
    print("FAIL:", "; ".join(failures))
    sys.exit(1)
print("PASS: model list, connection check, device and IP fields")
