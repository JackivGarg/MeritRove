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

        expect(page.get_by_role("heading", name="Build the proof that you are ready.")).to_be_visible()
        expect(page.get_by_role("button", name="Login")).to_have_count(0)
        page.get_by_role("link", name="Start your journey").click()
        nav = page.get_by_role("navigation", name="Main navigation")
        expect(nav.get_by_role("link")).to_have_text(["Home", "Community", "Readiness", "Tasks", "Career", "Hiring"])
        expect(page.get_by_role("heading", name="Your career home")).to_be_visible()
        nav.get_by_role("link", name="Community").click()
        page.get_by_role("button", name="Join API Builders").click()
        page.reload(wait_until="networkidle")
        expect(page.get_by_role("button", name="Leave API Builders")).to_be_visible()
        nav.get_by_role("link", name="Career").click()
        page.get_by_role("button", name="Save goal").click()
        expect(page.get_by_label("Target role")).to_be_focused()
        page.get_by_label("Target role").select_option("backend")
        page.get_by_role("button", name="Save goal").click()
        page.get_by_label("HTTP routes", exact=True).check()
        page.get_by_role("button", name="Build roadmap").click()
        expect(page.get_by_role("heading", name="Week 1 · Practise data modelling")).to_be_visible()
        page.get_by_label("Mark week 1 complete").check()
        page.reload(wait_until="networkidle")
        expect(page.get_by_label("Mark week 1 complete")).to_be_checked()
        nav.get_by_role("link", name="Readiness").click()
        expect(page.get_by_text("1 / 4", exact=True)).to_be_visible()

        nav.get_by_role("link", name="Tasks").click()
        page.get_by_role("button", name="Start task").click()
        page.get_by_role("button", name="Submit project").click()
        expect(page.get_by_label("Project link")).to_be_focused()
        page.get_by_role("button", name="Use sample project details").click()
        page.get_by_role("button", name="Save draft").click()

        page.reload(wait_until="networkidle")
        expect(page.get_by_label("Project link")).to_have_value("https://example.org/campus-events-demo")
        page.get_by_role("button", name="Submit project").click()
        expect(page.get_by_role("heading", name="Project submitted")).to_be_focused()

        page.get_by_role("link", name="View your Career Card").click()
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
        page.emulate_media(media="screen")

        nav.get_by_role("link", name="Hiring").click()
        page.get_by_role("button", name="Preview application for Frontend intern").click()
        expect(page.get_by_text("Complete the matching role’s project", exact=False)).to_be_visible()
        page.get_by_role("button", name="Preview application for Backend intern").click()
        expect(page.get_by_role("link", name="Build a campus events API")).to_be_visible()
        page.get_by_role("button", name="Save demo application").click()
        page.reload(wait_until="networkidle")
        page.get_by_role("button", name="Preview application for Backend intern").click()
        expect(page.get_by_text("Demo application saved on this device.")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth"), "The mobile page overflows."
        browser.close()
    print("Passed: landing, six campus tabs, local Circles, roadmap check-ins, task submission, Career Card, PDF export, and demo hiring.")


if __name__ == "__main__":
    main()
