#!/usr/bin/env python3
"""从 persistent profile 导出 storageState，供 CI / 并行上下文使用。"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from settings import load_settings  # noqa: E402
from core.browser import BrowserSession  # noqa: E402
from pages.ai_tutor_page import AiTutorPage  # noqa: E402


def main() -> int:
    base_settings = load_settings()
    settings = replace(base_settings, headless=True)
    with sync_playwright() as pw:
        session = BrowserSession(pw, settings, auth_mode="profile").start()
        try:
            with session.page() as pg:
                tutor = AiTutorPage(pg, settings)
                tutor.goto(settings.base_url)
                try:
                    pg.wait_for_selector(
                        f"{AiTutorPage.ROOT}, {AiTutorPage.PC_LOGIN_CARD}",
                        state="visible",
                        timeout=20_000,
                    )
                except Exception:
                    print("页面加载超时，无法导出登录态。", file=sys.stderr)
                    return 2
                if not tutor.wait_for_logged_in(timeout_ms=8_000):
                    print(
                        "当前 profile 未登录或登录态已失效，请先运行：python scripts/login_bootstrap.py",
                        file=sys.stderr,
                    )
                    return 1
                settings.storage_state_path.parent.mkdir(parents=True, exist_ok=True)
                pg.context.storage_state(path=str(settings.storage_state_path))
                print(f"已从 persistent profile 导出 storageState：{settings.storage_state_path}")
                return 0
        finally:
            session.close()


if __name__ == "__main__":
    sys.exit(main())
