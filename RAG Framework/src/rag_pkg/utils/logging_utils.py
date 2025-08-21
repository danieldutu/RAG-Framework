"""Logging utilities for the RAG package."""

import logging
import sys
from typing import Optional

def configure_logging(
    level: int = logging.INFO,
    format_str: Optional[str] = None,
    log_file: Optional[str] = None
) -> logging.Logger:
    """Configure logging for the RAG package.
    
    Args:
        level: Logging level (default: INFO)
        format_str: Custom format string for logs
        log_file: Optional file path to write logs to
        
    Returns:
        Logger instance
    """
    if format_str is None:
        format_str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Configure root logger
    logger = logging.getLogger()
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplication
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(logging.Formatter(format_str))
    logger.addHandler(console_handler)
    
    # Create file handler if log_file is specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(logging.Formatter(format_str))
        logger.addHandler(file_handler)
    
    return logger


if __name__ == "__main__":
    # Test the logging configuration
    logger = configure_logging(level=logging.DEBUG)
    
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    
    # Test with file
    import tempfile
    with tempfile.NamedTemporaryFile(suffix='.log') as tmp:
        file_logger = configure_logging(log_file=tmp.name)
        file_logger.info("Log to file test")
        
        # Read the log file
        tmp.seek(0)
        content = tmp.read().decode('utf-8')
        print(f"Log file content: {content}") 