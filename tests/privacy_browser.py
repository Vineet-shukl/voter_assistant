"""Read-only browser fixture; no Firebase initialization or live user requests."""

import mimetypes
from pathlib import Path

from playwright.sync_api import sync_playwright

STATIC = Path(__file__).resolve().parents[1] / "static"
ARTIFACTS = Path("privacy-artifacts")
ORIGIN = "http://voterwise.test"


def main():
    ARTIFACTS.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for width, height in [(360, 640), (390, 844), (1440, 900)]:
                context = browser.new_context(viewport={"width": width, "height": height})
                be = []

                def route_fixture(route, attempted=be):
                    request = route.request
                    if request.method != "GET":
                        attempted.append(request.method + " " + request.url)
                        route.abort()
                        return
                    if request.url.startswith(ORIGIN + "/"):
                        path = request.url.removeprefix(ORIGIN + "/").split("?")[0]
                        if path.startswith("__/firebase/") or path == "firebase-init.js":
                            route.fulfill(body="export {};", content_type="application/javascript")
                            return
                        file = STATIC / (path or "index.html")
                        if file.is_file() and file.resolve().is_relative_to(STATIC.resolve()):
                            route.fulfill(
                                body=file.read_bytes(),
                                content_type=mimetypes.guess_type(file.name)[0] or "text/plain",
                            )
                        else:
                            route.fulfill(status=404, body="Not found", content_type="text/plain")
                        return
                    # The existing app includes a markdown/rendering CDN and web
                    # fonts; supply the minimal fixture instead of using live services.
                    if request.url.startswith("https://cdn.jsdelivr.net/npm/marked/"):
                        route.fulfill(
                            body="window.marked={parse: t=>String(t)};",
                            content_type="application/javascript",
                        )
                    else:
                        route.abort()

                context.route("**/*", route_fixture)
                page = context.new_page()
                page.goto(ORIGIN + "/", wait_until="networkidle")
                warning = page.locator("#chat-privacy")
                field = page.locator("#user-input")
                send = page.locator("#send-btn")
                assert warning.is_visible() and field.is_visible() and send.is_visible()
                assert field.get_attribute("aria-describedby") == "chat-privacy"
                assert warning.bounding_box()["y"] < field.bounding_box()["y"]
                assert send.bounding_box()["y"] + send.bounding_box()["height"] <= height
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=ARTIFACTS / f"notice-{width}.png")
                warning.get_by_text("How data is used").click()
                assert page.url == ORIGIN + "/privacy.html"
                assert page.get_by_role("heading", name="Privacy and safe use").is_visible()
                assert page.get_by_text("That window controls reuse, not a promise").count() == 1
                assert page.locator("#hindi").is_visible()
                assert page.locator("script").count() == 0
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=ARTIFACTS / f"disclosure-{width}.png", full_page=True)
                assert not be, be
                context.close()
        finally:
            browser.close()
    print("Bilingual warning, input access and static disclosure passed at three viewport sizes.")


if __name__ == "__main__":
    main()
