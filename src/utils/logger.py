import logging
from pathlib import Path


class TestLogger:
    """Small file/console logger with one logger per test run."""

    def __init__(self, test_name: str, log_directory: str = "results/logs"):
        self._test_name = test_name
        self._log_directory = Path(log_directory)
        self.logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        self._log_directory.mkdir(parents=True, exist_ok=True)
        log_file = self._log_directory / f"{self._test_name}.log"

        logger = logging.getLogger(f"ammeter_test.{self._test_name}")
        logger.setLevel(logging.DEBUG)
        logger.propagate = False

        if logger.handlers:
            return logger

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        return logger

    def info(self, message: str) -> None:
        self.logger.info(message)

    def error(self, message: str) -> None:
        self.logger.error(message)

    def debug(self, message: str) -> None:
        self.logger.debug(message)

    def warning(self, message: str) -> None:
        self.logger.warning(message)
