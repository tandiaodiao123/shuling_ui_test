from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

# H5 目录（H5_UI_TEST/）与其上层仓库根目录（共享 config.py / .env）
PROJECT_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_ROOT.parent
for _path in (REPO_ROOT, PROJECT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

# 复用仓库最外层共享配置：加载根目录 .env 与环境变量解析工具
from config import (  # noqa: E402
    env_bool,
    env_float,
    env_int,
    env_optional_bool,
    env_path,
    env_str,
)

DEFAULT_H5_URL = (
    "https://mp.bookln.cn/web/aiTutor/home.htm"
    "?id=1114272&idSign=1114272_1797322845000_927E5E"
    "&pageId=4797502&pageIdSign=1797239475000"
)

# 移动端 UA：站点会根据 UA / 视口判断端类型，桌面 UA + 宽屏会被重定向到 PC 版（platform=pc）。
DEFAULT_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.5 Mobile/15E148 Safari/604.1"
)

# 桌面端 UA：仅用于扫码登录页（PC 版才有微信二维码登录）。
DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
DESKTOP_VIEWPORT = {"width": 1280, "height": 800}

AUTH_MODES = {"profile", "storage", "none"}


@dataclass(frozen=True)
class Settings:
    base_url: str
    user_agent: str
    viewport_width: int
    viewport_height: int
    device_scale_factor: float
    is_mobile: bool
    has_touch: bool
    headless: bool
    auth_mode: str
    profile_dir: Path
    storage_state_path: Path
    artifacts_dir: Path
    browser_channel: str
    chrome_executable: str | None
    timeout_ms: int
    login_timeout_ms: int
    fill_window: bool = False

    @property
    def viewport(self) -> dict[str, int]:
        return {"width": self.viewport_width, "height": self.viewport_height}

    @property
    def use_fill_window(self) -> bool:
        """有界面运行移动端 H5 时是否让页面自适应并撑满真实浏览器窗口。"""
        return self.fill_window and not self.headless

    def require_storage_state(self) -> Path:
        if not self.storage_state_path.exists():
            raise FileNotFoundError(
                f"storageState 不存在：{self.storage_state_path}。"
                "请先运行 python scripts/login_bootstrap.py 扫码更新登录态。"
            )
        return self.storage_state_path


def load_settings() -> Settings:
    auth_mode = env_str("H5_AUTH_MODE", "profile").lower()
    if auth_mode not in AUTH_MODES:
        raise ValueError(f"H5_AUTH_MODE 只支持 {sorted(AUTH_MODES)}，当前值：{auth_mode!r}")
    chrome_executable = os.environ.get("H5_CHROME_PATH", "").strip() or None
    headless = env_bool("H5_HEADLESS", True)
    # 有界面预览默认开启「窗口填充」：不固定模拟视口，让 H5 自适应真实窗口大小；
    # 无界面（截图/CI）默认保持 390x844 固定模拟视口，保证结果稳定。
    fill_window_override = env_optional_bool("H5_FILL_WINDOW")
    fill_window = (not headless) if fill_window_override is None else fill_window_override
    return Settings(
        base_url=env_str("H5_BASE_URL", DEFAULT_H5_URL),
        user_agent=env_str("H5_USER_AGENT", DEFAULT_MOBILE_UA),
        # 默认为 iPhone 竖屏尺寸，保证站点渲染移动端 H5 页面
        viewport_width=env_int("H5_VIEWPORT_WIDTH", 390),
        viewport_height=env_int("H5_VIEWPORT_HEIGHT", 844),
        device_scale_factor=env_float("H5_DEVICE_SCALE_FACTOR", 3),
        is_mobile=env_bool("H5_IS_MOBILE", True),
        has_touch=env_bool("H5_HAS_TOUCH", True),
        headless=headless,
        auth_mode=auth_mode,
        profile_dir=env_path(
            "H5_PROFILE_DIR", PROJECT_ROOT / ".auth" / "profile", base_dir=PROJECT_ROOT
        ),
        storage_state_path=env_path(
            "H5_STORAGE_STATE",
            PROJECT_ROOT / ".auth" / "storageState.json",
            base_dir=PROJECT_ROOT,
        ),
        artifacts_dir=env_path(
            "H5_ARTIFACTS_DIR", PROJECT_ROOT / "artifacts", base_dir=PROJECT_ROOT
        ),
        browser_channel=env_str("H5_BROWSER_CHANNEL", "chrome"),
        chrome_executable=chrome_executable,
        timeout_ms=env_int("H5_TIMEOUT_MS", 30_000),
        login_timeout_ms=env_int("H5_LOGIN_TIMEOUT_MS", 300_000),
        fill_window=fill_window,
    )
