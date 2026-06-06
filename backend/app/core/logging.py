import logging
from logging.handlers import RotatingFileHandler


LOGGER_NAME = "beo"


def setup_logging(settings) -> logging.Logger:
    """初始化应用级日志。

    日志同时写入控制台和 data/logs/app.log；通过 handler 标记避免测试或热重载时重复添加。
    """
    log_dir = settings.log_folder
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    if not any(getattr(handler, "_beo_file", False) for handler in logger.handlers):
        file_handler = RotatingFileHandler(log_dir / "app.log", maxBytes=10 * 1024 * 1024, backupCount=10, encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler._beo_file = True
        logger.addHandler(file_handler)
    if not any(getattr(handler, "_beo_console", False) for handler in logger.handlers):
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler._beo_console = True
        logger.addHandler(console_handler)
    return logger


def get_app_logger(name: str | None = None) -> logging.Logger:
    """获取应用日志对象。

    业务服务使用子 logger，方便后续按模块筛选问题。
    """
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)
