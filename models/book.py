"""
Book module - Contains Book class
Represents a book in the library system
"""

from datetime import datetime
from typing import Optional, List


class Book:
    """
    Book class - represents a book in the library
    Implements encapsulation with private attributes
    """
    
    def __init__(self, book_id: str, title: str, author: str, isbn: str,
                 genre: str, publication_year: int, total_copies: int = 1,
                 available_copies: int = None, description: str = ""):
        """
        Initialize a Book
        
        Args:
            book_id: Unique identifier for the book
            title: Title of the book
            author: Author name
            isbn: ISBN number
            genre: Genre/category
            publication_year: Year of publication
            total_copies: Total number of copies
            available_copies: Number of available copies (defaults to total_copies)
            description: Book description
        """
        self._book_id = book_id
        self._title = title
        self._author = author
        self._isbn = isbn
        self._genre = genre
        self._publication_year = publication_year
        self._total_copies = total_copies
        self._available_copies = available_copies if available_copies is not None else total_copies
        self._description = description
        self._created_at = datetime.now()
        self._borrow_count = 0  # Track popularity for recommendations
        self._rating = 0.0  # Average rating
    
    # Getters and Setters (Encapsulation)
    @property
    def book_id(self) -> str:
        """Get book ID"""
        return self._book_id
    
    @property
    def title(self) -> str:
        """Get title"""
        return self._title
    
    @title.setter
    def title(self, value: str):
        """Set title"""
        self._title = value
    
    @property
    def author(self) -> str:
        """Get author"""
        return self._author
    
    @author.setter
    def author(self, value: str):
        """Set author"""
        self._author = value
    
    @property
    def isbn(self) -> str:
        """Get ISBN"""
        return self._isbn
    
    @property
    def genre(self) -> str:
        """Get genre"""
        return self._genre
    
    @genre.setter
    def genre(self, value: str):
        """Set genre"""
        self._genre = value
    
    @property
    def publication_year(self) -> int:
        """Get publication year"""
        return self._publication_year
    
    @property
    def total_copies(self) -> int:
        """Get total copies"""
        return self._total_copies
    
    @total_copies.setter
    def total_copies(self, value: int):
        """Set total copies"""
        if value < 0:
            raise ValueError("Total copies cannot be negative")
        self._total_copies = value
    
    @property
    def available_copies(self) -> int:
        """Get available copies"""
        return self._available_copies
    
    @available_copies.setter
    def available_copies(self, value: int):
        """Set available copies"""
        if value < 0:
            raise ValueError("Available copies cannot be negative")
        if value > self._total_copies:
            raise ValueError("Available copies cannot exceed total copies")
        self._available_copies = value
    
    @property
    def description(self) -> str:
        """Get description"""
        return self._description
    
    @description.setter
    def description(self, value: str):
        """Set description"""
        self._description = value
    
    @property
    def borrow_count(self) -> int:
        """Get borrow count (popularity metric)"""
        return self._borrow_count
    
    @property
    def rating(self) -> float:
        """Get average rating"""
        return self._rating
    
    @rating.setter
    def rating(self, value: float):
        """Set rating"""
        if value < 0 or value > 5:
            raise ValueError("Rating must be between 0 and 5")
        self._rating = value
    
    @property
    def created_at(self) -> datetime:
        """Get creation timestamp"""
        return self._created_at
    
    def is_available(self) -> bool:
        """
        Check if book is available for borrowing
        
        Returns:
            True if available copies > 0, False otherwise
        """
        return self._available_copies > 0
    
    def borrow(self) -> bool:
        """
        Mark a copy as borrowed
        
        Returns:
            True if successful, False if no copies available
        """
        if self._available_copies > 0:
            self._available_copies -= 1
            self._borrow_count += 1
            return True
        return False
    
    def return_copy(self) -> bool:
        """
        Mark a copy as returned
        
        Returns:
            True if successful, False if all copies already returned
        """
        if self._available_copies < self._total_copies:
            self._available_copies += 1
            return True
        return False
    
    def to_dict(self) -> dict:
        """
        Convert book to dictionary for storage
        
        Returns:
            Dictionary representation of book
        """
        return {
            'book_id': self._book_id,
            'title': self._title,
            'author': self._author,
            'isbn': self._isbn,
            'genre': self._genre,
            'publication_year': self._publication_year,
            'total_copies': self._total_copies,
            'available_copies': self._available_copies,
            'description': self._description,
            'borrow_count': self._borrow_count,
            'rating': self._rating,
            'created_at': self._created_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Book':
        """
        Create Book instance from dictionary
        
        Args:
            data: Dictionary containing book data
            
        Returns:
            Book instance
        """
        book = cls(
            book_id=data['book_id'],
            title=data['title'],
            author=data['author'],
            isbn=data['isbn'],
            genre=data['genre'],
            publication_year=data['publication_year'],
            total_copies=data.get('total_copies', 1),
            available_copies=data.get('available_copies', data.get('total_copies', 1)),
            description=data.get('description', '')
        )
        book._borrow_count = data.get('borrow_count', 0)
        book._rating = data.get('rating', 0.0)
        if 'created_at' in data:
            book._created_at = datetime.fromisoformat(data['created_at'])
        return book
    
    def __str__(self) -> str:
        return f"{self._title} by {self._author} ({self._book_id})"
    
    def __repr__(self) -> str:
        return f"Book(book_id='{self._book_id}', title='{self._title}', available={self.is_available()})"

