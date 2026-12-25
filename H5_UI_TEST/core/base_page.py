from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page


class BasePage:
    def __init__(self, page: Page):
        self.page = page

    def goto(self, url: str) -> None:
        self.page.goto(url, wait_until="domcontentloaded")

    def screenshot(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(target))
        return target

    def body_text(self) -> str:
        return self.page.locator("body").inner_text()

    def collect_page_errors(self) -> list[str]:
        errors: list[str] = []
        self.page.on("pageerror", lambda exc: errors.append(str(exc)))
        return errors
