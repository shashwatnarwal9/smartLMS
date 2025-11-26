"""
GamificationHelper module - Handles badges and gamification features
"""

from typing import List, Dict, Optional
from datetime import datetime
from utils.data_storage import DataStorage
from utils.logger import Logger


class GamificationHelper:
    """
    GamificationHelper class - manages badges and achievements
    Implements encapsulation
    """
    
    def __init__(self, data_storage: DataStorage, logger: Logger):
        """
        Initialize GamificationHelper
        
        Args:
            data_storage: DataStorage instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._logger = logger
    
    def get_badges_for_member(self, member_id: str) -> List[Dict]:
        """
        Get all badges earned by a member
        
        Args:
            member_id: Member ID
            
        Returns:
            List of badge dictionaries
        """
        badges = []
        
        try:
            # Get user data
            user_data = self._data_storage.get_user(member_id)
            if not user_data:
                return badges
            
            # Get all transactions
            transactions = self._data_storage.get_user_transactions(member_id)
            issue_transactions = [t for t in transactions if t.get('transaction_type') == 'Issue']
            return_transactions = [t for t in transactions if t.get('transaction_type') == 'Return']
            
            # Check for Weekend Reader badge
            weekend_reader = self._check_weekend_reader(issue_transactions)
            if weekend_reader:
                badges.append(weekend_reader)
            
            # Check for Genre Lover badges
            genre_badges = self._check_genre_lover(member_id, issue_transactions)
            badges.extend(genre_badges)
            
            # Check for On-Time Legend badge
            on_time_legend = self._check_on_time_legend(return_transactions, issue_transactions)
            if on_time_legend:
                badges.append(on_time_legend)
            
        except Exception as e:
            self._logger.log_error("get_badges_for_member", e)
        
        return badges
    
    def _check_weekend_reader(self, issue_transactions: List[Dict]) -> Optional[Dict]:
        """
        Check if member qualifies for Weekend Reader badge
        
        Args:
            issue_transactions: List of issue transactions
            
        Returns:
            Badge dictionary if earned, None otherwise
        """
        try:
            weekend_issues = 0
            
            for trans in issue_transactions:
                trans_date_str = trans.get('transaction_date')
                if trans_date_str:
                    try:
                        trans_date = datetime.fromisoformat(trans_date_str) if isinstance(trans_date_str, str) else trans_date_str
                        # Check if Saturday (5) or Sunday (6)
                        if trans_date.weekday() in [5, 6]:
                            weekend_issues += 1
                    except (ValueError, TypeError):
                        continue
            
            if weekend_issues >= 3:
                return {
                    'name': 'Weekend Reader',
                    'description': 'Issued at least 3 books on weekends',
                    'icon': '📚',
                    'earned_date': datetime.now().isoformat()
                }
        
        except Exception as e:
            self._logger.log_error("_check_weekend_reader", e)
        
        return None
    
    def _check_genre_lover(self, member_id: str, issue_transactions: List[Dict]) -> List[Dict]:
        """
        Check if member qualifies for Genre Lover badges
        
        Args:
            member_id: Member ID
            issue_transactions: List of issue transactions
            
        Returns:
            List of genre lover badges
        """
        badges = []
        
        try:
            genre_count = {}
            
            for trans in issue_transactions:
                book_id = trans.get('book_id')
                book = self._data_storage.get_book(book_id)
                if book and book.genre:
                    genre_count[book.genre] = genre_count.get(book.genre, 0) + 1
            
            # Check each genre
            for genre, count in genre_count.items():
                if count >= 5:
                    badges.append({
                        'name': f'Genre Lover – {genre}',
                        'description': f'Issued at least 5 books in {genre} genre',
                        'icon': '🎯',
                        'genre': genre,
                        'count': count,
                        'earned_date': datetime.now().isoformat()
                    })
        
        except Exception as e:
            self._logger.log_error("_check_genre_lover", e)
        
        return badges
    
    def _check_on_time_legend(self, return_transactions: List[Dict], 
                              issue_transactions: List[Dict]) -> Optional[Dict]:
        """
        Check if member qualifies for On-Time Legend badge
        
        Args:
            return_transactions: List of return transactions
            issue_transactions: List of issue transactions
            
        Returns:
            Badge dictionary if earned, None otherwise
        """
        try:
            on_time_count = 0
            
            # Create a map of issue transactions
            issue_map = {t.get('transaction_id'): t for t in issue_transactions}
            
            for return_trans in return_transactions:
                # Check if fine amount is zero (on-time return)
                fine_amount = return_trans.get('fine_amount', 0.0)
                if fine_amount == 0.0:
                    on_time_count += 1
            
            if on_time_count >= 10:
                return {
                    'name': 'On-Time Legend',
                    'description': 'Returned at least 10 books with zero fine',
                    'icon': '⭐',
                    'on_time_returns': on_time_count,
                    'earned_date': datetime.now().isoformat()
                }
        
        except Exception as e:
            self._logger.log_error("_check_on_time_legend", e)
        
        return None

