import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from config import LOG_LEVEL, LOG_FILE_PATH

def setup_logging(default_level=logging.INFO):
    """
    配置全局日志系统，包含控制台输出和滚动文件日志输出
    """
    # 确保日志文件所在的目录存在
    if LOG_FILE_PATH:
        log_dir = os.path.dirname(LOG_FILE_PATH)
        if log_dir:
            try:
                os.makedirs(log_dir, exist_ok=True)
            except Exception as e:
                print(f"⚠️  创建日志目录失败: {e}", file=sys.stderr)

    root_logger = logging.getLogger()
    if root_logger.handlers:
        return root_logger

    # 解析 LOG_LEVEL 环境变量
    level_name = LOG_LEVEL.upper() if LOG_LEVEL else "INFO"
    level = getattr(logging, level_name, default_level)
    root_logger.setLevel(level)

    # 统一的日志格式: [时间] - [级别] - [名称:行号] - [内容]
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(levelname)s - [%(name)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. 命令行输出 StreamHandler
    # 确保控制台支持 UTF-8 编码
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
                
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(level)
    root_logger.addHandler(stream_handler)

    # 2. 滚动文件输出 Handler (最大 10MB，保留 5 个历史副本)
    if LOG_FILE_PATH:
        try:
            file_handler = RotatingFileHandler(
                LOG_FILE_PATH,
                maxBytes=10 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8"
            )
            file_handler.setFormatter(formatter)
            file_handler.setLevel(level)
            root_logger.addHandler(file_handler)
        except Exception as e:
            print(f"⚠️  初始化 RotatingFileHandler 失败: {e}", file=sys.stderr)

    return root_logger
