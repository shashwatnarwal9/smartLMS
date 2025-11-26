"""
FineCalculator module - Calculates fines for overdue books
"""

from datetime import datetime, timedelta
from typing import Optional


class FineCalculator:
    """
    FineCalculator class - calculates fines for overdue books
    Implements encapsulation
    """
    
    def __init__(self, daily_fine_rate: float = 5.0, max_fine: float = 500.0):
        """
        Initialize FineCalculator
        
        Args:
            daily_fine_rate: Fine per day (default: 5.0)
            max_fine: Maximum fine amount (default: 500.0)
        """
        self._daily_fine_rate = daily_fine_rate
        self._max_fine = max_fine
    
    @property
    def daily_fine_rate(self) -> float:
        """Get daily fine rate"""
        return self._daily_fine_rate
    
    @daily_fine_rate.setter
    def daily_fine_rate(self, value: float):
        """Set daily fine rate"""
        if value < 0:
            raise ValueError("Daily fine rate cannot be negative")
        self._daily_fine_rate = value
    
    @property
    def max_fine(self) -> float:
        """Get maximum fine"""
        return self._max_fine
    
    @max_fine.setter
    def max_fine(self, value: float):
        """Set maximum fine"""
        if value < 0:
            raise ValueError("Maximum fine cannot be negative")
        self._max_fine = value
    
    def calculate_fine(self, due_date: datetime, return_date: Optional[datetime] = None) -> float:
        """
        Calculate fine for overdue book
        
        Args:
            due_date: Due date of the book
            return_date: Return date (defaults to current date if not provided)
            
        Returns:
            Fine amount (0 if not overdue)
        """
        if return_date is None:
            return_date = datetime.now()
        
        # If returned before or on due date, no fine
        if return_date <= due_date:
            return 0.0
        
        # Calculate days overdue
        days_overdue = (return_date - due_date).days
        
        # Calculate fine
        fine = days_overdue * self._daily_fine_rate
        
        # Apply maximum fine limit
        return min(fine, self._max_fine)
    
    def calculate_fine_for_days(self, days_overdue: int) -> float:
        """
        Calculate fine for given number of days overdue
        
        Args:
            days_overdue: Number of days overdue
            
        Returns:
            Fine amount
        """
        if days_overdue <= 0:
            return 0.0
        
        fine = days_overdue * self._daily_fine_rate
        return min(fine, self._max_fine)
    
    def get_days_overdue(self, due_date: datetime, return_date: Optional[datetime] = None) -> int:
        """
        Get number of days overdue
        
        Args:
            due_date: Due date
            return_date: Return date (defaults to current date)
            
        Returns:
            Number of days overdue (0 if not overdue)
        """
        if return_date is None:
            return_date = datetime.now()
        
        if return_date <= due_date:
            return 0
        
        return (return_date - due_date).days

