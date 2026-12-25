#!/usr/bin/env python3
"""打开真实移动端 H5 页面预览（iPhone 竖屏模拟），并保存首页截图。

用法：
    python scripts/open_h5.py
    python scripts/open_h5.py --screenshot artifacts/h5-home.png
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import Error as PlaywrightError, sync_playwright  # noqa: E402

from settings import load_settings  # noqa: E402
from core.browser import BrowserSession  # noqa: E402
from pages.ai_tutor_page import AiTutorPage  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="打开移动端 H5 页面预览")
    parser.add_argument("--screenshot", default="", help="首页截图保存路径（默认 artifacts/h5-home.png）")
    parser.add_argument("--headless", action="store_true", help="无界面运行（只截图后退出）")
    args = parser.parse_args()

    settings = replace(load_settings(), headless=bool(args.headless))
    shot_path = Path(args.screenshot).expanduser() if args.screenshot else settings.artifacts_dir / "h5-home.png"
    if not shot_path.is_absolute():
        shot_path = PROJECT_ROOT / shot_path

    with sync_playwright() as pw:
        session = BrowserSession(pw, settings, auth_mode="profile", emulation="mobile").start()
        try:
            with session.page() as pg:
                tutor = AiTutorPage(pg, settings)
                tutor.open(settings.base_url, require_login=False)
                # 页面会先渲染再异步拉取用户信息：已登录时稍后出现「大屏」入口并去掉「试看中」
                logged_in = tutor.wait_for_logged_in(timeout_ms=8_000)
                pg.wait_for_timeout(500)
                shot_path.parent.mkdir(parents=True, exist_ok=True)
                pg.screenshot(path=str(shot_path))

                print(f"页面地址：{pg.url}")
                print(f"页面类型：{'已登录移动端 H5' if logged_in else '未登录试看模式 H5'}")
                metrics = pg.evaluate(
                    """() => ({
                        width: window.innerWidth,
                        height: window.innerHeight,
                        outerWidth: window.outerWidth,
                        dpr: window.devicePixelRatio,
                    })"""
                )
                mode = "窗口填充模式（自适应真实浏览器窗口）" if session.fill_window else "固定视口模式"
                print(f"当前视口：{metrics['width']}x{metrics['height']} @{metrics['dpr']}x（{mode}）")
                print(f"首页截图：{shot_path}")
                if args.headless:
                    return 0
                print("浏览器窗口已打开，关闭窗口或按 Ctrl+C 结束预览。")
                try:
                    while True:
                        pg.wait_for_timeout(1000)
                except (KeyboardInterrupt, PlaywrightError):
                    return 0
        finally:
            session.close()


if __name__ == "__main__":
    sys.exit(main())
