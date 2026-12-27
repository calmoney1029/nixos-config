"""Offline smoke test for the isolated Playwright browser shell."""
from playwright.sync_api import sync_playwright


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
        try:
            page = browser.new_page()
            page.set_content("<h1>Workstation browser ready</h1>")
            assert page.get_by_role("heading").inner_text() == "Workstation browser ready"
            print("Chromium sandboxed headless smoke test passed")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
