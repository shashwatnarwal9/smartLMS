"""
SearchEngine module - Handles book search with multiple strategies
Implements polymorphism for different search types
"""

from typing import List, Optional
from models.book import Book


class SearchEngine:
    """
    SearchEngine class - provides multiple search strategies
    Implements polymorphism through different search methods
    """
    
    def __init__(self, books: List[Book]):
        """
        Initialize SearchEngine
        
        Args:
            books: List of books to search through
        """
        self._books = books
    
    def update_books(self, books: List[Book]):
        """Update the book list"""
        self._books = books
    
    def search_by_title(self, query: str, case_sensitive: bool = False) -> List[Book]:
        """
        Search books by title
        
        Args:
            query: Search query
            case_sensitive: Whether search is case sensitive
            
        Returns:
            List of matching books
        """
        results = []
        if not case_sensitive:
            query = query.lower()
        
        for book in self._books:
            title = book.title if case_sensitive else book.title.lower()
            if query in title:
                results.append(book)
        
        return results
    
    def search_by_author(self, query: str, case_sensitive: bool = False) -> List[Book]:
        """
        Search books by author
        
        Args:
            query: Search query
            case_sensitive: Whether search is case sensitive
            
        Returns:
            List of matching books
        """
        results = []
        if not case_sensitive:
            query = query.lower()
        
        for book in self._books:
            author = book.author if case_sensitive else book.author.lower()
            if query in author:
                results.append(book)
        
        return results
    
    def search_by_genre(self, genre: str, case_sensitive: bool = False) -> List[Book]:
        """
        Search books by genre
        
        Args:
            genre: Genre to search for
            case_sensitive: Whether search is case sensitive
            
        Returns:
            List of matching books
        """
        results = []
        if not case_sensitive:
            genre = genre.lower()
        
        for book in self._books:
            book_genre = book.genre if case_sensitive else book.genre.lower()
            if book_genre == genre:
                results.append(book)
        
        return results
    
    def search_by_isbn(self, isbn: str) -> Optional[Book]:
        """
        Search book by ISBN
        
        Args:
            isbn: ISBN number
            
        Returns:
            Book if found, None otherwise
        """
        for book in self._books:
            if book.isbn == isbn:
                return book
        return None
    
    def search_by_id(self, book_id: str) -> Optional[Book]:
        """
        Search book by ID
        
        Args:
            book_id: Book ID
            
        Returns:
            Book if found, None otherwise
        """
        for book in self._books:
            if book.book_id == book_id:
                return book
        return None
    
    def search_available_books(self) -> List[Book]:
        """
        Get all available books
        
        Returns:
            List of available books
        """
        return [book for book in self._books if book.is_available()]
    
    def search_all(self, query: str, case_sensitive: bool = False) -> List[Book]:
        """
        Search across title, author, and genre
        
        Args:
            query: Search query
            case_sensitive: Whether search is case sensitive
            
        Returns:
            List of matching books
        """
        results = []
        seen_ids = set()
        
        # Search by title
        title_results = self.search_by_title(query, case_sensitive)
        for book in title_results:
            if book.book_id not in seen_ids:
                results.append(book)
                seen_ids.add(book.book_id)
        
        # Search by author
        author_results = self.search_by_author(query, case_sensitive)
        for book in author_results:
            if book.book_id not in seen_ids:
                results.append(book)
                seen_ids.add(book.book_id)
        
        # Search by genre
        genre_results = self.search_by_genre(query, case_sensitive)
        for book in genre_results:
            if book.book_id not in seen_ids:
                results.append(book)
                seen_ids.add(book.book_id)
        
        return results
    
    def get_popular_books(self, limit: int = 10) -> List[Book]:
        """
        Get most popular books (by borrow count)
        
        Args:
            limit: Maximum number of books to return
            
        Returns:
            List of popular books
        """
        sorted_books = sorted(self._books, key=lambda x: x.borrow_count, reverse=True)
        return sorted_books[:limit]
    
    def get_recent_books(self, limit: int = 10) -> List[Book]:
        """
        Get recently added books
        
        Args:
            limit: Maximum number of books to return
            
        Returns:
            List of recent books
        """
        sorted_books = sorted(self._books, key=lambda x: x.created_at, reverse=True)
        return sorted_books[:limit]

