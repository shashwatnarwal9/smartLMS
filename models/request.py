"""
Request module - Contains BookRequest class for book issue requests
"""

from datetime import datetime
from typing import Optional


class BookRequest:
    """
    BookRequest class - represents a book issue request from a member
    """
    
    def __init__(self, request_id: str, book_id: str, user_id: str,
                 request_date: Optional[datetime] = None,
                 status: str = "Pending"):
        """
        Initialize a Book Request
        
        Args:
            request_id: Unique request identifier
            book_id: ID of the requested book
            user_id: ID of the member making the request
            request_date: Date of request (defaults to now)
            status: Request status (Pending, Approved, Rejected, Completed, Cancelled)
        """
        self._request_id = request_id
        self._book_id = book_id
        self._user_id = user_id
        self._request_date = request_date or datetime.now()
        self._status = status
        self._approval_date = None
        self._approved_by = None
        self._rejection_reason = None
        self._transaction_id = None  # Link to actual transaction if approved
    
    @property
    def request_id(self) -> str:
        """Get request ID"""
        return self._request_id
    
    @property
    def book_id(self) -> str:
        """Get book ID"""
        return self._book_id
    
    @property
    def user_id(self) -> str:
        """Get user ID"""
        return self._user_id
    
    @property
    def request_date(self) -> datetime:
        """Get request date"""
        return self._request_date
    
    @property
    def status(self) -> str:
        """Get status"""
        return self._status
    
    @status.setter
    def status(self, value: str):
        """Set status"""
        valid_statuses = ["Pending", "Approved", "Rejected", "Completed", "Cancelled"]
        if value not in valid_statuses:
            raise ValueError(f"Status must be one of {valid_statuses}")
        self._status = value
    
    @property
    def approval_date(self) -> Optional[datetime]:
        """Get approval date"""
        return self._approval_date
    
    @approval_date.setter
    def approval_date(self, value: Optional[datetime]):
        """Set approval date"""
        self._approval_date = value
    
    @property
    def approved_by(self) -> Optional[str]:
        """Get approver ID"""
        return self._approved_by
    
    @approved_by.setter
    def approved_by(self, value: Optional[str]):
        """Set approver ID"""
        self._approved_by = value
    
    @property
    def rejection_reason(self) -> Optional[str]:
        """Get rejection reason"""
        return self._rejection_reason
    
    @rejection_reason.setter
    def rejection_reason(self, value: Optional[str]):
        """Set rejection reason"""
        self._rejection_reason = value
    
    @property
    def transaction_id(self) -> Optional[str]:
        """Get transaction ID"""
        return self._transaction_id
    
    @transaction_id.setter
    def transaction_id(self, value: Optional[str]):
        """Set transaction ID"""
        self._transaction_id = value
    
    def approve(self, approver_id: str):
        """Approve the request"""
        self._status = "Approved"
        self._approval_date = datetime.now()
        self._approved_by = approver_id
    
    def reject(self, reason: str = None):
        """Reject the request"""
        self._status = "Rejected"
        self._rejection_reason = reason
    
    def to_dict(self) -> dict:
        """Convert request to dictionary"""
        return {
            'request_id': self._request_id,
            'book_id': self._book_id,
            'user_id': self._user_id,
            'request_date': self._request_date.isoformat(),
            'status': self._status,
            'approval_date': self._approval_date.isoformat() if self._approval_date else None,
            'approved_by': self._approved_by,
            'rejection_reason': self._rejection_reason,
            'transaction_id': self._transaction_id
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'BookRequest':
        """Create BookRequest from dictionary"""
        request = cls(
            request_id=data['request_id'],
            book_id=data['book_id'],
            user_id=data['user_id'],
            request_date=datetime.fromisoformat(data['request_date']) if isinstance(data['request_date'], str) else data['request_date'],
            status=data.get('status', 'Pending')
        )
        if data.get('approval_date'):
            request.approval_date = datetime.fromisoformat(data['approval_date'])
        request.approved_by = data.get('approved_by')
        request.rejection_reason = data.get('rejection_reason')
        request.transaction_id = data.get('transaction_id')
        return request
    
    def __str__(self) -> str:
        return f"Request {self._request_id}: {self._status} - Book: {self._book_id}, User: {self._user_id}"

