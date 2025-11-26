"""
User module - Contains User base class and derived classes (Member, Librarian)
Implements abstraction and inheritance
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional


class User(ABC):
    """
    Abstract base class for all users in the system
    Implements abstraction - cannot be instantiated directly
    """
    
    def __init__(self, user_id: str, name: str, email: str, password: str):
        """
        Initialize a User
        
        Args:
            user_id: Unique identifier for the user
            name: Full name of the user
            email: Email address
            password: Hashed password
        """
        self._user_id = user_id  # Encapsulation: private attribute
        self._name = name
        self._email = email
        self._password = password
        self._created_at = datetime.now()
        self._theme_preference = None  # Theme preference (light/dark)
    
    # Getters and Setters (Encapsulation)
    @property
    def user_id(self) -> str:
        """Get user ID"""
        return self._user_id
    
    @property
    def name(self) -> str:
        """Get user name"""
        return self._name
    
    @name.setter
    def name(self, value: str):
        """Set user name"""
        self._name = value
    
    @property
    def email(self) -> str:
        """Get user email"""
        return self._email
    
    @email.setter
    def email(self, value: str):
        """Set user email"""
        self._email = value
    
    @property
    def password(self) -> str:
        """Get password (hashed)"""
        return self._password
    
    @password.setter
    def password(self, value: str):
        """Set password"""
        self._password = value
    
    @property
    def created_at(self) -> datetime:
        """Get creation timestamp"""
        return self._created_at
    
    @abstractmethod
    def get_role(self) -> str:
        """
        Abstract method - must be implemented by subclasses
        Returns the role of the user
        """
        pass
    
    def verify_password(self, password: str) -> bool:
        """
        Verify if provided password matches user's password
        
        Args:
            password: Password to verify
            
        Returns:
            True if password matches, False otherwise
        """
        return self._password == password
    
    def to_dict(self) -> dict:
        """
        Convert user object to dictionary for storage
        
        Returns:
            Dictionary representation of user
        """
        data = {
            'user_id': self._user_id,
            'name': self._name,
            'email': self._email,
            'password': self._password,
            'role': self.get_role(),
            'created_at': self._created_at.isoformat()
        }
        # Include theme_preference if it exists
        if hasattr(self, '_theme_preference') and self._theme_preference:
            data['theme_preference'] = self._theme_preference
        return data
    
    def __str__(self) -> str:
        return f"{self.get_role()}: {self._name} ({self._user_id})"


class Member(User):
    """
    Member class - represents library members
    Inherits from User (inheritance)
    """
    
    def __init__(self, user_id: str, name: str, email: str, password: str, 
                 membership_type: str = "Standard"):
        """
        Initialize a Member
        
        Args:
            user_id: Unique identifier
            name: Full name
            email: Email address
            password: Hashed password
            membership_type: Type of membership (Standard, Premium, etc.)
        """
        super().__init__(user_id, name, email, password)
        self._membership_type = membership_type
        self._borrowed_books = []  # List of book IDs currently borrowed
        self._borrow_history = []  # List of all books ever borrowed
        self._favorite_genres = []  # For recommendation engine
    
    @property
    def membership_type(self) -> str:
        """Get membership type"""
        return self._membership_type
    
    @membership_type.setter
    def membership_type(self, value: str):
        """Set membership type"""
        self._membership_type = value
    
    @property
    def borrowed_books(self) -> list:
        """Get list of currently borrowed book IDs"""
        return self._borrowed_books.copy()  # Return copy for encapsulation
    
    @property
    def borrow_history(self) -> list:
        """Get borrow history"""
        return self._borrow_history.copy()
    
    @property
    def favorite_genres(self) -> list:
        """Get favorite genres"""
        return self._favorite_genres.copy()
    
    def get_role(self) -> str:
        """Returns the role as 'Member'"""
        return "Member"
    
    def add_borrowed_book(self, book_id: str):
        """Add a book to borrowed list"""
        if book_id not in self._borrowed_books:
            self._borrowed_books.append(book_id)
    
    def remove_borrowed_book(self, book_id: str):
        """Remove a book from borrowed list"""
        if book_id in self._borrowed_books:
            self._borrowed_books.remove(book_id)
    
    def add_to_history(self, book_id: str):
        """Add book to borrow history"""
        if book_id not in self._borrow_history:
            self._borrow_history.append(book_id)
    
    def add_favorite_genre(self, genre: str):
        """Add a favorite genre"""
        if genre not in self._favorite_genres:
            self._favorite_genres.append(genre)
    
    def to_dict(self) -> dict:
        """Convert member to dictionary"""
        data = super().to_dict()
        data.update({
            'membership_type': self._membership_type,
            'borrowed_books': self._borrowed_books,
            'borrow_history': self._borrow_history,
            'favorite_genres': self._favorite_genres
        })
        # Include theme_preference if it exists
        if hasattr(self, '_theme_preference') and self._theme_preference:
            data['theme_preference'] = self._theme_preference
        return data


class Librarian(User):
    """
    Librarian class - represents library staff
    Inherits from User (inheritance)
    """
    
    def __init__(self, user_id: str, name: str, email: str, password: str,
                 employee_id: str = None, department: str = "General"):
        """
        Initialize a Librarian
        
        Args:
            user_id: Unique identifier
            name: Full name
            email: Email address
            password: Hashed password
            employee_id: Employee ID
            department: Department name
        """
        super().__init__(user_id, name, email, password)
        self._employee_id = employee_id or user_id
        self._department = department
    
    @property
    def employee_id(self) -> str:
        """Get employee ID"""
        return self._employee_id
    
    @property
    def department(self) -> str:
        """Get department"""
        return self._department
    
    @department.setter
    def department(self, value: str):
        """Set department"""
        self._department = value
    
    def get_role(self) -> str:
        """Returns the role as 'Librarian'"""
        return "Librarian"
    
    def to_dict(self) -> dict:
        """Convert librarian to dictionary"""
        data = super().to_dict()
        data.update({
            'employee_id': self._employee_id,
            'department': self._department
        })
        # Include theme_preference if it exists
        if hasattr(self, '_theme_preference') and self._theme_preference:
            data['theme_preference'] = self._theme_preference
        return data

