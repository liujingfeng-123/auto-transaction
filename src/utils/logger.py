"""
Logger module for A-share quantitative trading system.
Provides centralized logging configuration with console and file output.
"""

import logging
import os
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler
from typing import Optional


# Log format
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Default log directory
DEFAULT_LOG_DIR = "logs"

# Log file name prefix
LOG_FILE_PREFIX = "quant"

# Default log level (INFO for production)
DEFAULT_LOG_LEVEL = logging.INFO

# Keep logs for 30 days
BACKUP_COUNT = 30

# Cache for loggers to avoid duplicate handlers
_logger_cache: dict = {}


def _ensure_log_dir(log_dir: str) -> str:
    """
    Ensure log directory exists, create if necessary.
    
    Args:
        log_dir: Path to log directory
        
    Returns:
        Absolute path to log directory
    """
    abs_log_dir = os.path.abspath(log_dir)
    if not os.path.exists(abs_log_dir):
        os.makedirs(abs_log_dir, exist_ok=True)
    return abs_log_dir


def _get_log_file_path(log_dir: str) -> str:
    """
    Get log file path with current date.
    
    Args:
        log_dir: Directory for log files
        
    Returns:
        Full path to log file
    """
    today = datetime.now().strftime("%Y%m%d")
    return os.path.join(log_dir, f"{LOG_FILE_PREFIX}_{today}.log")


def _create_console_handler(level: int) -> logging.StreamHandler:
    """
    Create console handler with formatting.
    
    Args:
        level: Log level for the handler
        
    Returns:
        Configured console handler
    """
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    console_handler.setFormatter(console_formatter)
    return console_handler


def _create_file_handler(log_dir: str, level: int) -> TimedRotatingFileHandler:
    """
    Create file handler with daily rotation.
    
    Args:
        log_dir: Directory for log files
        level: Log level for the handler
        
    Returns:
        Configured file handler with daily rotation
    """
    abs_log_dir = _ensure_log_dir(log_dir)
    log_file = os.path.join(abs_log_dir, f"{LOG_FILE_PREFIX}.log")
    
    # TimedRotatingFileHandler rotates at midnight
    file_handler = TimedRotatingFileHandler(
        filename=log_file,
        when="midnight",
        interval=1,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.suffix = "%Y%m%d.log"  # File name suffix for rotated files
    
    file_formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    file_handler.setFormatter(file_formatter)
    
    return file_handler


def get_logger(
    name: str,
    level: int = DEFAULT_LOG_LEVEL,
    log_dir: str = DEFAULT_LOG_DIR,
    console: bool = True,
    file: bool = True,
) -> logging.Logger:
    """
    Get a configured logger instance.
    
    Creates a logger with console and/or file handlers.
    Logs are written to both console and file by default.
    File logs rotate daily and are kept for 30 days.
    
    Args:
        name: Logger name (usually __name__ of the calling module)
        level: Log level (default: INFO). Use logging.DEBUG, logging.INFO, etc.
        log_dir: Directory for log files (default: "logs")
        console: Whether to output to console (default: True)
        file: Whether to output to file (default: True)
        
    Returns:
        Configured logger instance
        
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Strategy initialized successfully")
        >>> logger.error("Failed to fetch data", exc_info=True)
    """
    # Return cached logger if exists with same configuration
    cache_key = f"{name}_{level}_{log_dir}_{console}_{file}"
    if cache_key in _logger_cache:
        return _logger_cache[cache_key]
    
    # Create or get logger
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Add console handler
    if console:
        console_handler = _create_console_handler(level)
        logger.addHandler(console_handler)
    
    # Add file handler
    if file:
        file_handler = _create_file_handler(log_dir, level)
        logger.addHandler(file_handler)
    
    # Prevent propagation to root logger
    logger.propagate = False
    
    # Cache the logger
    _logger_cache[cache_key] = logger
    
    return logger


def set_global_log_level(level: int) -> None:
    """
    Set log level for all cached loggers.
    
    Args:
        level: Log level (e.g., logging.DEBUG, logging.INFO)
    """
    for logger in _logger_cache.values():
        logger.setLevel(level)
        for handler in logger.handlers:
            handler.setLevel(level)


def clear_logger_cache() -> None:
    """
    Clear the logger cache.
    Useful for testing or reconfiguring logging.
    """
    global _logger_cache
    for logger in _logger_cache.values():
        for handler in logger.handlers:
            handler.close()
        logger.handlers.clear()
    _logger_cache = {}