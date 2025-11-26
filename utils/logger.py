"""
Logger module - Handles logging for the application
"""

import logging
from datetime import datetime
from typing import Optional
import os


class Logger:
    """
    Logger class - manages application logging
    Implements encapsulation
    """
    
    def __init__(self, log_file: str = "smartlms.log", log_level: int = logging.INFO):
        """
        Initialize Logger
        
        Args:
            log_file: Path to log file
            log_level: Logging level
        """
        self._log_file = log_file
        self._logger = logging.getLogger('SmartLMS')
        self._logger.setLevel(log_level)
        
        # Create logs directory if it doesn't exist
        log_dir = os.path.dirname(log_file) if os.path.dirname(log_file) else '.'
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # File handler
        if not self._logger.handlers:
            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(log_level)
            
            # Console handler
            console_handler = logging.StreamHandler()
            console_handler.setLevel(log_level)
            
            # Formatter
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            self._logger.addHandler(file_handler)
            self._logger.addHandler(console_handler)
    
    def info(self, message: str):
        """Log info message"""
        self._logger.info(message)
    
    def warning(self, message: str):
        """Log warning message"""
        self._logger.warning(message)
    
    def error(self, message: str):
        """Log error message"""
        self._logger.error(message)
    
    def debug(self, message: str):
        """Log debug message"""
        self._logger.debug(message)
    
    def log_transaction(self, transaction_type: str, user_id: str, book_id: str, 
                       status: str, details: Optional[str] = None):
        """
        Log a transaction
        
        Args:
            transaction_type: Type of transaction
            user_id: User ID
            book_id: Book ID
            status: Transaction status
            details: Additional details
        """
        message = f"Transaction: {transaction_type} | User: {user_id} | Book: {book_id} | Status: {status}"
        if details:
            message += f" | Details: {details}"
        self.info(message)
    
    def log_login(self, user_id: str, role: str, success: bool):
        """
        Log login attempt
        
        Args:
            user_id: User ID
            role: User role
            success: Whether login was successful
        """
        status = "SUCCESS" if success else "FAILED"
        self.info(f"Login: User {user_id} ({role}) - {status}")
    
    def log_error(self, operation: str, error: Exception):
        """
        Log an error
        
        Args:
            operation: Operation that failed
            error: Exception object
        """
        self.error(f"Error in {operation}: {str(error)}")

