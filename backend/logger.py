"""
日志配置 — 控制台实时输出 + 定时写盘（按天轮转）

用法：
    import logging
    logger = logging.getLogger("main")
    logger.info("...")
"""
import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).parent / "logs"


def setup():
    LOG_DIR.mkdir(exist_ok=True)

    root = logging.getLogger()
    # 防止 --reload 时重复添加 handler
    if root.handlers:
        return
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s [%(name)s] %(levelname)-8s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # ── 控制台：实时输出 ──────────────────────────────
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    # ── 文件：按天轮转，保留 30 天（定时写盘）──────────────────────────────
    fh = TimedRotatingFileHandler(
        LOG_DIR / "app.log",
        when="midnight",
        backupCount=30,
        encoding="utf-8",
    )
    fh.setLevel(logging.INFO)
    fh.setFormatter(fmt)
    root.addHandler(fh)


# 模块导入时自动完成配置
setup()
