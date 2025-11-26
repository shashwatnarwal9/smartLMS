"""
MemberAnalytics module - Provides analytics and statistics for members
"""

from typing import Dict, Optional
from datetime import datetime
from utils.data_storage import DataStorage
from utils.logger import Logger
from managers.inventory_manager import InventoryManager


class MemberAnalytics:
    """
    MemberAnalytics class - calculates member statistics and analytics
    Implements encapsulation and provides reusable analytics functions
    """
    
    def __init__(self, data_storage: DataStorage, inventory_manager: InventoryManager,
                 logger: Logger):
        """
        Initialize MemberAnalytics
        
        Args:
            data_storage: DataStorage instance
            inventory_manager: InventoryManager instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._inventory_manager = inventory_manager
        self._logger = logger
    
    def get_member_statistics(self, user_id: str) -> Dict:
        """
        Get comprehensive statistics for a member
        
        Args:
            user_id: Member user ID
            
        Returns:
            Dictionary containing all member statistics
        """
        try:
            # Get user data
            user_data = self._data_storage.get_user(user_id)
            if not user_data or user_data.get('role') != 'Member':
                return {}
            
            # Get all transactions for this member
            all_transactions = self._data_storage.get_user_transactions(user_id)
            issue_transactions = [t for t in all_transactions if t.get('transaction_type') == 'Issue']
            return_transactions = [t for t in all_transactions if t.get('transaction_type') == 'Return']
            
            # Calculate statistics
            total_books_issued = len(issue_transactions)
            
            # Current active issues (issued but not returned)
            current_active_issues = len([t for t in issue_transactions 
                                       if not t.get('return_date') and 
                                       t.get('book_id') in user_data.get('borrowed_books', [])])
            
            # Most read genre
            most_read_genre = self._calculate_most_read_genre(user_id, issue_transactions)
            
            # Total fines paid
            total_fines_paid = sum(t.get('fine_amount', 0.0) for t in return_transactions)
            
            # Number of on-time returns (returned before or on due date)
            on_time_returns = self._calculate_on_time_returns(return_transactions, issue_transactions)
            
            # Additional statistics
            total_returns = len(return_transactions)
            overdue_count = len([t for t in issue_transactions 
                                if not t.get('return_date') and 
                                self._is_overdue(t.get('due_date'))])
            
            # Favorite genres (top 3)
            favorite_genres = self._get_favorite_genres(user_id, issue_transactions)
            
            # Books currently borrowed
            currently_borrowed = user_data.get('borrowed_books', [])
            currently_borrowed_count = len(currently_borrowed)
            
            # Get book details for currently borrowed
            currently_borrowed_books = []
            for book_id in currently_borrowed:
                book = self._data_storage.get_book(book_id)
                if book:
                    # Get issue transaction for this book
                    issue_trans = next((t for t in issue_transactions 
                                       if t['book_id'] == book_id and not t.get('return_date')), None)
                    if issue_trans:
                        due_date = datetime.fromisoformat(issue_trans['due_date']) if isinstance(issue_trans.get('due_date'), str) else issue_trans.get('due_date')
                        is_overdue = self._is_overdue(issue_trans.get('due_date'))
                        currently_borrowed_books.append({
                            'book': book,
                            'due_date': due_date,
                            'is_overdue': is_overdue,
                            'days_remaining': (due_date - datetime.now()).days if due_date and not is_overdue else None,
                            'days_overdue': (datetime.now() - due_date).days if due_date and is_overdue else None
                        })
            
            return {
                'total_books_issued': total_books_issued,
                'current_active_issues': current_active_issues,
                'currently_borrowed_count': currently_borrowed_count,
                'currently_borrowed_books': currently_borrowed_books,
                'most_read_genre': most_read_genre,
                'favorite_genres': favorite_genres,
                'total_fines_paid': total_fines_paid,
                'on_time_returns': on_time_returns,
                'total_returns': total_returns,
                'overdue_count': overdue_count,
                'member_name': user_data.get('name', ''),
                'membership_type': user_data.get('membership_type', 'Standard'),
                'member_since': user_data.get('created_at', '')
            }
        except Exception as e:
            self._logger.log_error("get_member_statistics", e)
            return {}
    
    def _calculate_most_read_genre(self, user_id: str, issue_transactions: list) -> Optional[str]:
        """
        Calculate the most read genre for a member
        
        Args:
            user_id: Member user ID
            issue_transactions: List of issue transactions
            
        Returns:
            Most read genre or None
        """
        try:
            genre_count = {}
            
            for trans in issue_transactions:
                book_id = trans.get('book_id')
                book = self._data_storage.get_book(book_id)
                if book and book.genre:
                    genre_count[book.genre] = genre_count.get(book.genre, 0) + 1
            
            if genre_count:
                return max(genre_count.items(), key=lambda x: x[1])[0]
            return None
        except Exception as e:
            self._logger.log_error("_calculate_most_read_genre", e)
            return None
    
    def _get_favorite_genres(self, user_id: str, issue_transactions: list) -> list:
        """
        Get top favorite genres for a member
        
        Args:
            user_id: Member user ID
            issue_transactions: List of issue transactions
            
        Returns:
            List of top genres (up to 3)
        """
        try:
            genre_count = {}
            
            for trans in issue_transactions:
                book_id = trans.get('book_id')
                book = self._data_storage.get_book(book_id)
                if book and book.genre:
                    genre_count[book.genre] = genre_count.get(book.genre, 0) + 1
            
            # Sort by count and return top 3
            sorted_genres = sorted(genre_count.items(), key=lambda x: x[1], reverse=True)
            return [genre for genre, count in sorted_genres[:3]]
        except Exception as e:
            self._logger.log_error("_get_favorite_genres", e)
            return []
    
    def _calculate_on_time_returns(self, return_transactions: list, issue_transactions: list) -> int:
        """
        Calculate number of on-time returns
        
        Args:
            return_transactions: List of return transactions
            issue_transactions: List of issue transactions
            
        Returns:
            Number of on-time returns
        """
        try:
            on_time_count = 0
            
            # Create a map of issue transactions by transaction_id
            issue_map = {t.get('transaction_id'): t for t in issue_transactions}
            
            for return_trans in return_transactions:
                issue_trans_id = return_trans.get('issue_transaction_id')
                if issue_trans_id and issue_trans_id in issue_map:
                    issue_trans = issue_map[issue_trans_id]
                    due_date_str = issue_trans.get('due_date')
                    return_date_str = return_trans.get('return_date')
                    
                    if due_date_str and return_date_str:
                        try:
                            due_date = datetime.fromisoformat(due_date_str) if isinstance(due_date_str, str) else due_date_str
                            return_date = datetime.fromisoformat(return_date_str) if isinstance(return_date_str, str) else return_date_str
                            
                            # On-time if returned on or before due date
                            if return_date <= due_date:
                                on_time_count += 1
                        except (ValueError, TypeError):
                            continue
            
            return on_time_count
        except Exception as e:
            self._logger.log_error("_calculate_on_time_returns", e)
            return 0
    
    def _is_overdue(self, due_date) -> bool:
        """
        Check if a due date is overdue
        
        Args:
            due_date: Due date (string or datetime)
            
        Returns:
            True if overdue, False otherwise
        """
        try:
            if not due_date:
                return False
            
            if isinstance(due_date, str):
                due_date = datetime.fromisoformat(due_date)
            
            return datetime.now() > due_date
        except Exception:
            return False

