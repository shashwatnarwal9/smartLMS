"""
Transaction module - Contains Transaction base class and derived classes
Implements abstraction and polymorphism
"""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional


class Transaction(ABC):
    """
    Abstract base class for all transactions
    Implements abstraction - cannot be instantiated directly
    """
    
    def __init__(self, transaction_id: str, book_id: str, user_id: str,
                 transaction_date: Optional[datetime] = None):
        """
        Initialize a Transaction
        
        Args:
            transaction_id: Unique transaction identifier
            book_id: ID of the book involved
            user_id: ID of the user involved
            transaction_date: Date of transaction (defaults to now)
        """
        self._transaction_id = transaction_id
        self._book_id = book_id
        self._user_id = user_id
        self._transaction_date = transaction_date or datetime.now()
        self._status = "Pending"  # Pending, Completed, Cancelled
    
    # Getters and Setters (Encapsulation)
    @property
    def transaction_id(self) -> str:
        """Get transaction ID"""
        return self._transaction_id
    
    @property
    def book_id(self) -> str:
        """Get book ID"""
        return self._book_id
    
    @property
    def user_id(self) -> str:
        """Get user ID"""
        return self._user_id
    
    @property
    def transaction_date(self) -> datetime:
        """Get transaction date"""
        return self._transaction_date
    
    @property
    def status(self) -> str:
        """Get transaction status"""
        return self._status
    
    @status.setter
    def status(self, value: str):
        """Set transaction status"""
        self._status = value
    
    @abstractmethod
    def get_transaction_type(self) -> str:
        """
        Abstract method - must be implemented by subclasses
        Returns the type of transaction
        """
        pass
    
    @abstractmethod
    def execute(self) -> bool:
        """
        Abstract method - must be implemented by subclasses
        Executes the transaction
        
        Returns:
            True if successful, False otherwise
        """
        pass
    
    def to_dict(self) -> dict:
        """
        Convert transaction to dictionary for storage
        
        Returns:
            Dictionary representation of transaction
        """
        return {
            'transaction_id': self._transaction_id,
            'book_id': self._book_id,
            'user_id': self._user_id,
            'transaction_type': self.get_transaction_type(),
            'transaction_date': self._transaction_date.isoformat(),
            'status': self._status
        }
    
    def __str__(self) -> str:
        return f"{self.get_transaction_type()}: {self._transaction_id} - Book: {self._book_id}, User: {self._user_id}"


class IssueTransaction(Transaction):
    """
    IssueTransaction class - represents a book issue transaction
    Inherits from Transaction (inheritance)
    Implements polymorphism by overriding execute() and get_transaction_type()
    """
    
    def __init__(self, transaction_id: str, book_id: str, user_id: str,
                 due_date: Optional[datetime] = None, 
                 transaction_date: Optional[datetime] = None):
        """
        Initialize an Issue Transaction
        
        Args:
            transaction_id: Unique transaction identifier
            book_id: ID of the book to issue
            user_id: ID of the member borrowing
            due_date: Due date for return (defaults to 14 days from now)
            transaction_date: Date of transaction
        """
        super().__init__(transaction_id, book_id, user_id, transaction_date)
        self._due_date = due_date or (datetime.now() + timedelta(days=14))
        self._return_date = None
        self._fine_amount = 0.0
    
    @property
    def due_date(self) -> datetime:
        """Get due date"""
        return self._due_date
    
    @due_date.setter
    def due_date(self, value: datetime):
        """Set due date"""
        self._due_date = value
    
    @property
    def return_date(self) -> Optional[datetime]:
        """Get return date"""
        return self._return_date
    
    @return_date.setter
    def return_date(self, value: Optional[datetime]):
        """Set return date"""
        self._return_date = value
    
    @property
    def fine_amount(self) -> float:
        """Get fine amount"""
        return self._fine_amount
    
    @fine_amount.setter
    def fine_amount(self, value: float):
        """Set fine amount"""
        self._fine_amount = value
    
    def get_transaction_type(self) -> str:
        """Returns 'Issue' - polymorphism"""
        return "Issue"
    
    def execute(self) -> bool:
        """
        Execute the issue transaction
        This is a placeholder - actual execution handled by InventoryManager
        
        Returns:
            True (polymorphism - actual logic in manager)
        """
        self._status = "Completed"
        return True
    
    def is_overdue(self) -> bool:
        """
        Check if the book is overdue
        
        Returns:
            True if due date has passed and not returned, False otherwise
        """
        if self._return_date:
            return False  # Already returned
        return datetime.now() > self._due_date
    
    def to_dict(self) -> dict:
        """Convert issue transaction to dictionary"""
        data = super().to_dict()
        data.update({
            'due_date': self._due_date.isoformat(),
            'return_date': self._return_date.isoformat() if self._return_date else None,
            'fine_amount': self._fine_amount
        })
        return data


class ReturnTransaction(Transaction):
    """
    ReturnTransaction class - represents a book return transaction
    Inherits from Transaction (inheritance)
    Implements polymorphism by overriding execute() and get_transaction_type()
    """
    
    def __init__(self, transaction_id: str, book_id: str, user_id: str,
                 issue_transaction_id: str,
                 return_date: Optional[datetime] = None,
                 transaction_date: Optional[datetime] = None):
        """
        Initialize a Return Transaction
        
        Args:
            transaction_id: Unique transaction identifier
            book_id: ID of the book being returned
            user_id: ID of the member returning
            issue_transaction_id: ID of the original issue transaction
            return_date: Date of return (defaults to now)
            transaction_date: Date of transaction
        """
        super().__init__(transaction_id, book_id, user_id, transaction_date)
        self._issue_transaction_id = issue_transaction_id
        self._return_date = return_date or datetime.now()
        self._fine_amount = 0.0
    
    @property
    def issue_transaction_id(self) -> str:
        """Get original issue transaction ID"""
        return self._issue_transaction_id
    
    @property
    def return_date(self) -> datetime:
        """Get return date"""
        return self._return_date
    
    @property
    def fine_amount(self) -> float:
        """Get fine amount"""
        return self._fine_amount
    
    @fine_amount.setter
    def fine_amount(self, value: float):
        """Set fine amount"""
        self._fine_amount = value
    
    def get_transaction_type(self) -> str:
        """Returns 'Return' - polymorphism"""
        return "Return"
    
    def execute(self) -> bool:
        """
        Execute the return transaction
        This is a placeholder - actual execution handled by InventoryManager
        
        Returns:
            True (polymorphism - actual logic in manager)
        """
        self._status = "Completed"
        return True
    
    def to_dict(self) -> dict:
        """Convert return transaction to dictionary"""
        data = super().to_dict()
        data.update({
            'issue_transaction_id': self._issue_transaction_id,
            'return_date': self._return_date.isoformat(),
            'fine_amount': self._fine_amount
        })
        return data

