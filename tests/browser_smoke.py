"""Run the campus app first, then run this smoke test with Python Playwright."""

import sys

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5174"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(url, wait_until="networkidle")
        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Skip to content")).to_be_focused()

        page.get_by_role("button", name="Save goal").click()
        expect(page.get_by_label("Target role")).to_be_focused()
        page.get_by_label("Target role").select_option("backend")
        page.get_by_role("button", name="Save goal").click()
        page.get_by_role("button", name="Start task").click()
        page.get_by_role("button", name="Submit project").click()
        expect(page.get_by_label("Project link")).to_be_focused()
        page.get_by_role("button", name="Use sample project details").click()
        page.get_by_role("button", name="Save draft").click()

        page.reload(wait_until="networkidle")
        expect(page.get_by_label("Project link")).to_have_value("https://example.org/campus-events-demo")
        page.get_by_role("button", name="Submit project").click()
        expect(page.get_by_role("heading", name="Project submitted")).to_be_focused()

        card = page.locator("#career-card")
        expect(card.get_by_role("heading", name="Build a campus events API")).to_be_visible()
        expect(card.get_by_role("link", name="View project")).to_have_attribute("href", "https://example.org/campus-events-demo")
        page.reload(wait_until="networkidle")
        expect(card.get_by_text("Sample project for the demo.", exact=False)).to_be_visible()

        page.emulate_media(media="print")
        expect(page.get_by_role("navigation")).to_be_hidden()
        expect(card).to_be_visible()
        expect(card.get_by_role("button", name="Print / save as PDF")).to_be_hidden()
        assert page.pdf().startswith(b"%PDF"), "The browser did not produce a PDF."
        browser.close()
    print("Passed: student journey, draft reload, Career Card, and PDF export.")


if __name__ == "__main__":
    main()
