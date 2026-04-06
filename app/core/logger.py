import logging
import sys
import json
from pathlib import Path
from datetime import datetime

class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record):
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
            
        return json.dumps(log_entry, ensure_ascii=False)

def setup_logger(name: str = "ludo_backend") -> logging.Logger:
    logger = logging.getLogger(name)
    
    if logger.handlers:
        return logger
    
    logger.setLevel(logging.INFO)
    
    # JSON Formatter
    json_formatter = JSONFormatter()
    
    # Console handler with JSON
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(json_formatter)
    
    # File handler with JSON
    log_file = Path("logs") / "ludo_backend.jsonl"
    log_file.parent.mkdir(exist_ok=True)
    file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
    file_handler.setLevel(logging.INFO)  # Changed from WARNING to INFO to log more
    file_handler.setFormatter(json_formatter)
    
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger

def log_with_extra(logger: logging.Logger, level: int, message: str, **extra_fields):
    """Log a message with extra fields that will be included in JSON output"""
    logger.log(level, message, extra={"extra_fields": extra_fields})

logger = setup_logger()