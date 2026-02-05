import sys
from loguru import logger

def setup_logger():
    """Настройка логгера: вывод в консоль и файл"""
    logger.remove()
    
    # Логи в консоль
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Логи в файл (ротация каждый день)
    logger.add("logs/bot.log", rotation="1 day", level="DEBUG", compression="zip")

# Инициализируем при импорте
setup_logger()
