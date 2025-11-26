"""
BookRecommendationEngine module - AI-based book recommendation system
Implements polymorphism through multiple recommendation strategies
"""

from typing import List, Dict, Optional
from models.book import Book
from models.user import Member
from utils.data_storage import DataStorage
from utils.logger import Logger
from abc import ABC, abstractmethod


class RecommendationStrategy(ABC):
    """
    Abstract base class for recommendation strategies
    Implements strategy pattern for polymorphism
    """
    
    @abstractmethod
    def recommend(self, user: Member, books: List[Book], limit: int = 5) -> List[Book]:
        """
        Generate recommendations
        
        Args:
            user: Member to recommend for
            books: List of all books
            limit: Maximum number of recommendations
            
        Returns:
            List of recommended books
        """
        pass


class GenreBasedStrategy(RecommendationStrategy):
    """
    Genre-based recommendation strategy
    Recommends books based on user's favorite genres
    """
    
    def recommend(self, user: Member, books: List[Book], limit: int = 5) -> List[Book]:
        """Recommend based on favorite genres"""
        favorite_genres = user.favorite_genres
        
        if not favorite_genres:
            return []
        
        # Filter books by favorite genres
        recommended = []
        for book in books:
            if book.genre in favorite_genres and book.is_available():
                recommended.append(book)
        
        # Sort by popularity (borrow_count) and rating
        recommended.sort(key=lambda x: (x.borrow_count, x.rating), reverse=True)
        
        return recommended[:limit]


class PopularityBasedStrategy(RecommendationStrategy):
    """
    Popularity-based recommendation strategy
    Recommends most popular books (most frequently issued in last 30 days)
    """
    
    def __init__(self, data_storage: DataStorage):
        """Initialize with data storage for transaction analysis"""
        self._data_storage = data_storage
    
    def recommend(self, user: Member, books: List[Book], limit: int = 5) -> List[Book]:
        """Recommend based on popularity (last 30 days)"""
        try:
            from datetime import datetime, timedelta
            
            # Get transactions from last 30 days
            thirty_days_ago = datetime.now() - timedelta(days=30)
            all_transactions = self._data_storage.get_all_transactions("Issue")
            
            # Count recent issues per book
            book_issue_count = {}
            for trans in all_transactions:
                trans_date_str = trans.get('transaction_date')
                if trans_date_str:
                    try:
                        trans_date = datetime.fromisoformat(trans_date_str) if isinstance(trans_date_str, str) else trans_date_str
                        if trans_date >= thirty_days_ago:
                            book_id = trans.get('book_id')
                            book_issue_count[book_id] = book_issue_count.get(book_id, 0) + 1
                    except (ValueError, TypeError):
                        continue
            
            # Filter available books
            available = [b for b in books if b.is_available() and b.book_id not in user.borrowed_books]
            
            # Sort by recent issue count, then by overall borrow count and rating
            available.sort(key=lambda x: (
                book_issue_count.get(x.book_id, 0),
                x.borrow_count,
                x.rating
            ), reverse=True)
            
            return available[:limit]
        except Exception as e:
            # Fallback to simple popularity
            available = [b for b in books if b.is_available() and b.book_id not in user.borrowed_books]
            available.sort(key=lambda x: (x.borrow_count, x.rating), reverse=True)
            return available[:limit]


class RecentAdditionsStrategy(RecommendationStrategy):
    """
    Recent additions strategy
    Recommends recently added books in user's preferred genres
    """
    
    def __init__(self, data_storage: DataStorage):
        """Initialize with data storage"""
        self._data_storage = data_storage
    
    def recommend(self, user: Member, books: List[Book], limit: int = 5) -> List[Book]:
        """Recommend recently added books in preferred genres"""
        favorite_genres = user.favorite_genres
        
        if not favorite_genres:
            # If no favorite genres, just get recent books
            available = [b for b in books if b.is_available() and b.book_id not in user.borrowed_books]
            available.sort(key=lambda x: x.created_at, reverse=True)
            return available[:limit]
        
        # Filter by favorite genres and availability
        recommended = []
        for book in books:
            if book.genre in favorite_genres and book.is_available() and book.book_id not in user.borrowed_books:
                recommended.append(book)
        
        # Sort by creation date (most recent first)
        recommended.sort(key=lambda x: x.created_at, reverse=True)
        
        return recommended[:limit]


class CollaborativeFilteringStrategy(RecommendationStrategy):
    """
    Collaborative filtering strategy
    Recommends books based on what similar users have borrowed
    """
    
    def __init__(self, data_storage: DataStorage):
        """Initialize with data storage for user data"""
        self._data_storage = data_storage
    
    def recommend(self, user: Member, books: List[Book], limit: int = 5) -> List[Book]:
        """Recommend based on collaborative filtering"""
        # Get all users
        all_users = self._data_storage.get_all_users("Member")
        
        # Find users with similar reading history
        user_history = set(user.borrow_history)
        similar_users = []
        
        for other_user_data in all_users:
            if other_user_data['user_id'] == user.user_id:
                continue
            
            other_history = set(other_user_data.get('borrow_history', []))
            # Calculate similarity (Jaccard similarity)
            if len(user_history | other_history) > 0:
                similarity = len(user_history & other_history) / len(user_history | other_history)
                if similarity > 0.1:  # Threshold for similarity
                    similar_users.append((similarity, other_history))
        
        # Get books that similar users borrowed but current user hasn't
        recommended_book_ids = {}
        for similarity, history in similar_users:
            for book_id in history:
                if book_id not in user_history and book_id not in user.borrowed_books:
                    recommended_book_ids[book_id] = recommended_book_ids.get(book_id, 0) + similarity
        
        # Sort by similarity score
        sorted_book_ids = sorted(recommended_book_ids.items(), key=lambda x: x[1], reverse=True)
        
        # Get book objects
        recommended = []
        for book_id, _ in sorted_book_ids[:limit]:
            book = next((b for b in books if b.book_id == book_id and b.is_available()), None)
            if book:
                recommended.append(book)
        
        return recommended


class BookRecommendationEngine:
    """
    BookRecommendationEngine class - AI-based recommendation system
    Implements polymorphism through multiple recommendation strategies
    """
    
    def __init__(self, data_storage: DataStorage, logger: Logger):
        """
        Initialize BookRecommendationEngine
        
        Args:
            data_storage: DataStorage instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._logger = logger
        self._strategies = {
            'genre': GenreBasedStrategy(),
            'popularity': PopularityBasedStrategy(data_storage),
            'collaborative': CollaborativeFilteringStrategy(data_storage),
            'recent': RecentAdditionsStrategy(data_storage)
        }
    
    def recommend(self, user: Member, books: List[Book], 
                 strategy: str = 'hybrid', limit: int = 10) -> List[Book]:
        """
        Generate book recommendations
        
        Args:
            user: Member to recommend for
            books: List of all books
            strategy: Recommendation strategy ('genre', 'popularity', 'collaborative', 'recent', 'hybrid')
            limit: Maximum number of recommendations
            
        Returns:
            List of recommended books
        """
        try:
            if strategy == 'hybrid':
                # Combine multiple strategies
                recommendations = {}
                
                # Get recommendations from each strategy
                genre_recs = self._strategies['genre'].recommend(user, books, limit // 4)
                popularity_recs = self._strategies['popularity'].recommend(user, books, limit // 4)
                recent_recs = self._strategies['recent'].recommend(user, books, limit // 4)
                collaborative_recs = self._strategies['collaborative'].recommend(user, books, limit // 4)
                
                # Combine with weights
                for book in genre_recs:
                    recommendations[book.book_id] = recommendations.get(book.book_id, 0) + 4
                
                for book in popularity_recs:
                    recommendations[book.book_id] = recommendations.get(book.book_id, 0) + 3
                
                for book in recent_recs:
                    recommendations[book.book_id] = recommendations.get(book.book_id, 0) + 2
                
                for book in collaborative_recs:
                    recommendations[book.book_id] = recommendations.get(book.book_id, 0) + 1
                
                # Sort by score
                sorted_ids = sorted(recommendations.items(), key=lambda x: x[1], reverse=True)
                
                # Get book objects
                result = []
                for book_id, _ in sorted_ids[:limit]:
                    book = next((b for b in books if b.book_id == book_id), None)
                    if book:
                        result.append(book)
                
                return result
            
            elif strategy in self._strategies:
                return self._strategies[strategy].recommend(user, books, limit)
            else:
                self._logger.warning(f"Unknown strategy: {strategy}, using popularity")
                return self._strategies['popularity'].recommend(user, books, limit)
                
        except Exception as e:
            self._logger.log_error("recommend", e)
            # Fallback to popularity-based
            return self._strategies['popularity'].recommend(user, books, limit)
    
    def recommend_for_member(self, member_id: str, strategy: str = 'hybrid', limit: int = 10) -> List[Book]:
        """
        Recommend books for a member by ID
        
        Args:
            member_id: Member user ID
            strategy: Recommendation strategy
            limit: Maximum number of recommendations
            
        Returns:
            List of recommended books
        """
        try:
            # Get member
            user_data = self._data_storage.get_user(member_id)
            if not user_data or user_data.get('role') != 'Member':
                return []
            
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
            member._theme_preference = user_data.get('theme_preference')  # Restore theme preference
            
            # Get all books
            books = self._data_storage.get_all_books()
            
            # Get recommendations
            return self.recommend(member, books, strategy, limit)
        except Exception as e:
            self._logger.log_error("recommend_for_member", e)
            return []
    
    def get_recommendation_explanation(self, user: Member, book: Book, 
                                     strategy: str = 'hybrid') -> str:
        """
        Get explanation for why a book was recommended
        
        Args:
            user: Member
            book: Recommended book
            strategy: Strategy used
            
        Returns:
            Explanation string
        """
        explanations = []
        
        if book.genre in user.favorite_genres:
            explanations.append(f"You like {book.genre} genre")
        
        if book.borrow_count > 10:
            explanations.append("Popular among other members")
        
        if book.rating >= 4.0:
            explanations.append("Highly rated")
        
        if not explanations:
            explanations.append("Based on your reading preferences")
        
        return " | ".join(explanations)

