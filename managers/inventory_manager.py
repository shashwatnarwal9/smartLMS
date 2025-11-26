"""
InventoryManager module - Manages book inventory and transactions
"""

from datetime import datetime, timedelta
from typing import Optional, List
from models.book import Book
from models.user import Member
from models.transaction import IssueTransaction, ReturnTransaction
from utils.fine_calculator import FineCalculator
from utils.data_storage import DataStorage
from utils.logger import Logger


class InventoryManager:
    """
    InventoryManager class - manages book inventory and transactions
    Implements encapsulation and business logic
    """
    
    def __init__(self, data_storage: DataStorage, logger: Logger,
                 fine_calculator: FineCalculator):
        """
        Initialize InventoryManager
        
        Args:
            data_storage: DataStorage instance
            logger: Logger instance
            fine_calculator: FineCalculator instance
        """
        self._data_storage = data_storage
        self._logger = logger
        self._fine_calculator = fine_calculator
    
    def issue_book(self, book_id: str, user_id: str, 
                   due_days: int = 14) -> Optional[IssueTransaction]:
        """
        Issue a book to a member
        
        Args:
            book_id: Book ID to issue
            user_id: Member ID
            due_days: Number of days until due date
            
        Returns:
            IssueTransaction if successful, None otherwise
        """
        try:
            # Get book
            book = self._data_storage.get_book(book_id)
            if not book:
                self._logger.warning(f"Book {book_id} not found")
                return None
            
            # Check availability
            if not book.is_available():
                self._logger.warning(f"Book {book_id} is not available")
                return None
            
            # Get user
            user_data = self._data_storage.get_user(user_id)
            if not user_data or user_data['role'] != 'Member':
                self._logger.warning(f"Invalid member {user_id}")
                return None
            
            # Check if member already has this book
            if book_id in user_data.get('borrowed_books', []):
                self._logger.warning(f"Member {user_id} already has book {book_id}")
                return None
            
            # Create transaction
            transaction_id = f"ISS_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
            due_date = datetime.now() + timedelta(days=due_days)
            
            transaction = IssueTransaction(
                transaction_id=transaction_id,
                book_id=book_id,
                user_id=user_id,
                due_date=due_date
            )
            
            # Update book
            book.borrow()
            self._data_storage.save_book(book)
            
            # Update member
            user_data['borrowed_books'].append(book_id)
            if book_id not in user_data.get('borrow_history', []):
                user_data['borrow_history'].append(book_id)
            
            # Update favorite genres
            if book.genre and book.genre not in user_data.get('favorite_genres', []):
                user_data['favorite_genres'].append(book.genre)
            
            # Save updated user
            from models.user import Member
            member = Member(
                user_data['user_id'],
                user_data['name'],
                user_data['email'],
                user_data['password'],
                user_data.get('membership_type', 'Standard')
            )
            member._borrowed_books = user_data.get('borrowed_books', [])
            member._borrow_history = user_data.get('borrow_history', [])
            member._favorite_genres = user_data.get('favorite_genres', [])
            member._theme_preference = user_data.get('theme_preference')  # Preserve theme preference
            self._data_storage.save_user(member)
            
            # Save transaction
            transaction.execute()
            self._data_storage.save_transaction(transaction)
            
            self._logger.log_transaction("Issue", user_id, book_id, "Completed")
            return transaction
            
        except Exception as e:
            self._logger.log_error("issue_book", e)
            return None
    
    def return_book(self, book_id: str, user_id: str,
                   issue_transaction_id: Optional[str] = None) -> Optional[ReturnTransaction]:
        """
        Return a book from a member
        
        Args:
            book_id: Book ID to return
            user_id: Member ID
            issue_transaction_id: Original issue transaction ID (optional)
            
        Returns:
            ReturnTransaction if successful, None otherwise
        """
        try:
            # Get book
            book = self._data_storage.get_book(book_id)
            if not book:
                self._logger.warning(f"Book {book_id} not found")
                return None
            
            # Get user
            user_data = self._data_storage.get_user(user_id)
            if not user_data or user_data['role'] != 'Member':
                self._logger.warning(f"Invalid member {user_id}")
                return None
            
            # Check if member has this book
            if book_id not in user_data.get('borrowed_books', []):
                self._logger.warning(f"Member {user_id} does not have book {book_id}")
                return None
            
            # Find issue transaction if not provided
            if not issue_transaction_id:
                transactions = self._data_storage.get_user_transactions(user_id, "Issue")
                for trans in transactions:
                    if trans['book_id'] == book_id and trans['status'] == 'Completed':
                        # Check if not returned yet
                        issue_trans = self._data_storage.get_transaction(trans['transaction_id'])
                        if issue_trans and not issue_trans.get('return_date'):
                            issue_transaction_id = trans['transaction_id']
                            break
            
            if not issue_transaction_id:
                self._logger.warning(f"Issue transaction not found for book {book_id}")
                return None
            
            # Get issue transaction
            issue_trans_data = self._data_storage.get_transaction(issue_transaction_id)
            if not issue_trans_data:
                self._logger.warning(f"Issue transaction {issue_transaction_id} not found")
                return None
            
            # Calculate fine
            due_date = datetime.fromisoformat(issue_trans_data['due_date'])
            fine_amount = self._fine_calculator.calculate_fine(due_date)
            
            # Create return transaction
            transaction_id = f"RET_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id}"
            
            transaction = ReturnTransaction(
                transaction_id=transaction_id,
                book_id=book_id,
                user_id=user_id,
                issue_transaction_id=issue_transaction_id
            )
            transaction.fine_amount = fine_amount
            
            # Update book
            book.return_copy()
            self._data_storage.save_book(book)
            
            # Update member
            user_data['borrowed_books'].remove(book_id)
            
            # Save updated user
            from models.user import Member
            member = Member(
                user_data['user_id'],
                user_data['name'],
                user_data['email'],
                user_data['password'],
                user_data.get('membership_type', 'Standard')
            )
            member._borrowed_books = user_data.get('borrowed_books', [])
            member._borrow_history = user_data.get('borrow_history', [])
            member._favorite_genres = user_data.get('favorite_genres', [])
            member._theme_preference = user_data.get('theme_preference')  # Preserve theme preference
            self._data_storage.save_user(member)
            
            # Update issue transaction
            issue_trans_data['return_date'] = transaction.return_date.isoformat()
            issue_trans_data['fine_amount'] = fine_amount
            from models.transaction import IssueTransaction
            issue_trans = IssueTransaction(
                issue_trans_data['transaction_id'],
                issue_trans_data['book_id'],
                issue_trans_data['user_id'],
                datetime.fromisoformat(issue_trans_data['due_date'])
            )
            issue_trans.return_date = transaction.return_date
            issue_trans.fine_amount = fine_amount
            self._data_storage.save_transaction(issue_trans)
            
            # Save return transaction
            transaction.execute()
            self._data_storage.save_transaction(transaction)
            
            self._logger.log_transaction("Return", user_id, book_id, "Completed", 
                                       f"Fine: {fine_amount}")
            return transaction
            
        except Exception as e:
            self._logger.log_error("return_book", e)
            return None
    
    def add_book(self, book: Book) -> bool:
        """
        Add a new book to inventory
        
        Args:
            book: Book object to add
            
        Returns:
            True if successful
        """
        try:
            success = self._data_storage.save_book(book)
            if success:
                self._logger.info(f"Book added: {book.book_id} - {book.title}")
            return success
        except Exception as e:
            self._logger.log_error("add_book", e)
            return False
    
    def update_book(self, book: Book) -> bool:
        """
        Update an existing book
        
        Args:
            book: Book object with updated information
            
        Returns:
            True if successful
        """
        try:
            success = self._data_storage.save_book(book)
            if success:
                self._logger.info(f"Book updated: {book.book_id} - {book.title}")
            return success
        except Exception as e:
            self._logger.log_error("update_book", e)
            return False
    
    def delete_book(self, book_id: str) -> bool:
        """
        Delete a book from inventory
        
        Args:
            book_id: Book ID to delete
            
        Returns:
            True if successful
        """
        try:
            success = self._data_storage.delete_book(book_id)
            if success:
                self._logger.info(f"Book deleted: {book_id}")
            return success
        except Exception as e:
            self._logger.log_error("delete_book", e)
            return False
    
    def get_overdue_books(self, user_id: Optional[str] = None) -> List[dict]:
        """
        Get list of overdue books
        
        Args:
            user_id: Optional user ID to filter by
            
        Returns:
            List of overdue transaction dictionaries
        """
        try:
            transactions = self._data_storage.get_all_transactions("Issue")
            overdue = []
            
            for trans_data in transactions:
                if trans_data['status'] != 'Completed':
                    continue
                
                if user_id and trans_data['user_id'] != user_id:
                    continue
                
                # Check if returned
                if trans_data.get('return_date'):
                    continue
                
                # Check if overdue
                due_date = datetime.fromisoformat(trans_data['due_date'])
                if datetime.now() > due_date:
                    days_overdue = self._fine_calculator.get_days_overdue(due_date)
                    fine = self._fine_calculator.calculate_fine(due_date)
                    
                    overdue.append({
                        'transaction': trans_data,
                        'days_overdue': days_overdue,
                        'fine': fine
                    })
            
            return overdue
        except Exception as e:
            self._logger.log_error("get_overdue_books", e)
            return []

