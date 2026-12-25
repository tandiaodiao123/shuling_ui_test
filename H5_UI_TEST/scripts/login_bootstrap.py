#!/usr/bin/env python3
"""扫码登录并把登录态写入 persistent profile 与 storageState。

移动端 H5 没有独立的登录页：未登录时以「试看中」模式展示。扫码登录入口在 PC 版登录页
（同一链接在桌面 UA/宽屏下会跳转到 platform=pc），因此本脚本用 desktop 模拟完成扫码，
再把同一份 Cookie 登录态用于移动端 H5 测试。
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright  # noqa: E402

from settings import load_settings  # noqa: E402
from core.browser import BrowserSession  # noqa: E402
from pages.ai_tutor_page import AiTutorPage  # noqa: E402
from pages.login_page import LoginPage  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="扫码登录并更新本地登录态")
    parser.add_argument("--timeout", type=int, default=300, help="等待扫码秒数，默认 300")
    parser.add_argument("--profile", default="", help="覆盖 profile 目录（默认 .auth/profile）")
    parser.add_argument("--headless", action="store_true", help="无界面模式，二维码保存到 artifacts/login/login-qr.png")
    args = parser.parse_args()

    base_settings = load_settings()
    profile_dir = Path(args.profile).expanduser().resolve() if args.profile else base_settings.profile_dir
    settings = replace(base_settings, profile_dir=profile_dir, headless=bool(args.headless))
    login_dir = settings.artifacts_dir / "login"
    login_dir.mkdir(parents=True, exist_ok=True)
    qr_path = login_dir / "login-qr.png"

    with sync_playwright() as pw:
        # 1) PC 登录页（desktop 模拟）展示微信扫码二维码
        session = BrowserSession(pw, settings, auth_mode="profile", emulation="desktop").start()
        try:
            with session.page() as pg:
                login = LoginPage(pg, settings)
                login.open(settings.base_url)
                try:
                    pg.wait_for_selector(
                        f"{LoginPage.LOGIN_CARD}, {LoginPage.WORKSPACE}",
                        state="visible",
                        timeout=20_000,
                    )
                except PlaywrightTimeoutError:
                    print("页面加载超时，当前 URL：", pg.url)
                    return 2

                if login.is_logged_in():
                    print("当前 profile 已是登录状态，无需扫码。")
                else:
                    login.wait_for_qr(timeout_ms=20_000)
                    login.save_qr(qr_path)
                    print(f"登录二维码已保存：{qr_path}")
                    if not settings.headless:
                        print("浏览器窗口已打开，请使用手机微信扫描页面二维码并确认登录。")
                    print(f"等待扫码中（最长 {args.timeout} 秒）...")
                    if not login.wait_for_login_success(timeout_ms=args.timeout * 1000):
                        print("等待扫码超时，登录态未更新。")
                        return 3
                    print("扫码登录成功。")

                pg.wait_for_timeout(1500)
                settings.storage_state_path.parent.mkdir(parents=True, exist_ok=True)
                pg.context.storage_state(path=str(settings.storage_state_path))
                print(f"已保存 persistent profile：{settings.profile_dir}")
                print(f"已导出 storageState：{settings.storage_state_path}")
        finally:
            session.close()

        # 2) 用刚导出的登录态打开移动端 H5，确认登录态对真实 H5 生效
        verify_settings = replace(settings, headless=True)
        verify_session = BrowserSession(pw, verify_settings, auth_mode="storage", emulation="mobile").start()
        try:
            with verify_session.page() as pg:
                tutor = AiTutorPage(pg, verify_settings)
                try:
                    tutor.open(verify_settings.base_url)
                except Exception as exc:
                    print(f"登录态已保存，但移动端 H5 校验未通过：{exc}")
                    return 4
                print("移动端 H5 校验通过：已登录（显示「大屏」入口，无「试看中」标记）。")
        finally:
            verify_session.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
