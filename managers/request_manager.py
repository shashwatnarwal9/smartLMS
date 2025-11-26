"""
RequestManager module - Manages book issue requests
"""

from datetime import datetime
from typing import List, Optional
from models.request import BookRequest
from utils.data_storage import DataStorage
from utils.logger import Logger
from managers.inventory_manager import InventoryManager


class RequestManager:
    """
    RequestManager class - manages book issue requests
    """
    
    def __init__(self, data_storage: DataStorage, inventory_manager: InventoryManager,
                 logger: Logger):
        """
        Initialize RequestManager
        
        Args:
            data_storage: DataStorage instance
            inventory_manager: InventoryManager instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._inventory_manager = inventory_manager
        self._logger = logger
    
    def create_request(self, book_id: str, user_id: str) -> Optional[BookRequest]:
        """
        Create a new book issue request
        
        Args:
            book_id: Book ID to request
            user_id: Member ID making the request
            
        Returns:
            BookRequest if successful, None otherwise
        """
        try:
            # Check if book exists
            book = self._data_storage.get_book(book_id)
            if not book:
                self._logger.warning(f"Book {book_id} not found for request")
                return None
            
            # Check if user already has a pending request for this book
            existing_requests = self._data_storage.get_user_requests(user_id, "Pending")
            for req in existing_requests:
                if req['book_id'] == book_id:
                    self._logger.warning(f"User {user_id} already has pending request for book {book_id}")
                    return None
            
            # Check if user already has this book
            user_data = self._data_storage.get_user(user_id)
            if user_data and book_id in user_data.get('borrowed_books', []):
                self._logger.warning(f"User {user_id} already has book {book_id}")
                return None
            
            # Create request
            request_id = f"REQ_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
            request = BookRequest(request_id, book_id, user_id)
            
            # Save request
            if self._data_storage.save_request(request):
                self._logger.info(f"Request created: {request_id} for book {book_id} by user {user_id}")
                return request
            
            return None
        except Exception as e:
            self._logger.log_error("create_request", e)
            return None
    
    def approve_request(self, request_id: str, approver_id: str) -> bool:
        """
        Approve a book request
        
        Args:
            request_id: Request ID to approve
            approver_id: ID of the librarian approving
            
        Returns:
            True if successful
        """
        try:
            request_data = self._data_storage.get_request(request_id)
            if not request_data:
                self._logger.warning(f"Request {request_id} not found")
                return False
            
            request = BookRequest.from_dict(request_data)
            
            if request.status != "Pending":
                self._logger.warning(f"Request {request_id} is not pending (status: {request.status})")
                return False
            
            # Issue the book
            transaction = self._inventory_manager.issue_book(request.book_id, request.user_id)
            if transaction:
                request.approve(approver_id)
                request.transaction_id = transaction.transaction_id
                request.status = "Completed"
                
                if self._data_storage.save_request(request):
                    self._logger.info(f"Request {request_id} approved and book issued")
                    return True
            
            return False
        except Exception as e:
            self._logger.log_error("approve_request", e)
            return False
    
    def reject_request(self, request_id: str, reason: str = None) -> bool:
        """
        Reject a book request
        
        Args:
            request_id: Request ID to reject
            reason: Optional rejection reason
            
        Returns:
            True if successful
        """
        try:
            request_data = self._data_storage.get_request(request_id)
            if not request_data:
                return False
            
            request = BookRequest.from_dict(request_data)
            
            if request.status != "Pending":
                return False
            
            request.reject(reason)
            
            if self._data_storage.save_request(request):
                self._logger.info(f"Request {request_id} rejected")
                return True
            
            return False
        except Exception as e:
            self._logger.log_error("reject_request", e)
            return False
    
    def get_pending_requests(self) -> List[dict]:
        """Get all pending requests"""
        return self._data_storage.get_all_requests("Pending")
    
    def get_all_requests(self, status: Optional[str] = None) -> List[dict]:
        """
        Get all requests, optionally filtered by status
        
        Args:
            status: Optional status filter (Pending, Approved, Rejected, Completed)
            
        Returns:
            List of request dictionaries
        """
        return self._data_storage.get_all_requests(status)
    
    def get_user_requests(self, user_id: str, status: Optional[str] = None) -> List[dict]:
        """Get requests for a user"""
        return self._data_storage.get_user_requests(user_id, status)

