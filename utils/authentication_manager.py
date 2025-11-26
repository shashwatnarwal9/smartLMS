"""
AuthenticationManager module - Handles user authentication
"""

import hashlib
from typing import Optional, Tuple
from models.user import User, Member, Librarian


class AuthenticationManager:
    """
    AuthenticationManager class - manages user authentication
    Implements encapsulation
    """
    
    def __init__(self, data_storage):
        """
        Initialize AuthenticationManager
        
        Args:
            data_storage: DataStorage instance for accessing user data
        """
        self._data_storage = data_storage
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash a password using SHA-256
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password
        """
        return hashlib.sha256(password.encode()).hexdigest()
    
    def authenticate(self, user_id: str, password: str) -> Optional[Tuple[User, str]]:
        """
        Authenticate a user
        
        Args:
            user_id: User ID
            password: Plain text password
            
        Returns:
            Tuple of (User object, role) if successful, None otherwise
        """
        # Get user from storage
        user_data = self._data_storage.get_user(user_id)
        
        if not user_data:
            return None
        
        # Create user object based on role
        if user_data['role'] == 'Member':
            user = Member(
                user_id=user_data['user_id'],
                name=user_data['name'],
                email=user_data['email'],
                password=user_data['password'],
                membership_type=user_data.get('membership_type', 'Standard')
            )
            # Restore member-specific data
            user._borrowed_books = user_data.get('borrowed_books', [])
            user._borrow_history = user_data.get('borrow_history', [])
            user._favorite_genres = user_data.get('favorite_genres', [])
            user._theme_preference = user_data.get('theme_preference')  # Restore theme preference
        elif user_data['role'] == 'Librarian':
            user = Librarian(
                user_id=user_data['user_id'],
                name=user_data['name'],
                email=user_data['email'],
                password=user_data['password'],
                employee_id=user_data.get('employee_id'),
                department=user_data.get('department', 'General')
            )
            user._theme_preference = user_data.get('theme_preference')  # Restore theme preference
        else:
            return None
        
        # Verify password
        # The stored password is already hashed, so we need to hash the input password
        hashed_password = self.hash_password(password)
        if user.password == hashed_password:
            return (user, user.get_role())
        
        return None
    
    def register_member(self, user_id: str, name: str, email: str, 
                       password: str, membership_type: str = "Standard") -> bool:
        """
        Register a new member
        
        Args:
            user_id: User ID
            name: Full name
            email: Email address
            password: Plain text password
            membership_type: Membership type
            
        Returns:
            True if successful, False if user already exists
        """
        # Check if user already exists
        if self._data_storage.get_user(user_id):
            return False
        
        # Hash password
        hashed_password = self.hash_password(password)
        
        # Create member
        member = Member(user_id, name, email, hashed_password, membership_type)
        
        # Save to storage
        return self._data_storage.save_user(member)
    
    def register_librarian(self, user_id: str, name: str, email: str,
                           password: str, employee_id: str = None,
                           department: str = "General") -> bool:
        """
        Register a new librarian
        
        Args:
            user_id: User ID
            name: Full name
            email: Email address
            password: Plain text password
            employee_id: Employee ID
            department: Department
            
        Returns:
            True if successful, False if user already exists
        """
        # Check if user already exists
        if self._data_storage.get_user(user_id):
            return False
        
        # Hash password
        hashed_password = self.hash_password(password)
        
        # Create librarian
        librarian = Librarian(user_id, name, email, hashed_password, employee_id, department)
        
        # Save to storage
        return self._data_storage.save_user(librarian)
    
    def change_password(self, user_id: str, old_password: str, new_password: str) -> bool:
        """
        Change user password
        
        Args:
            user_id: User ID
            old_password: Current password
            new_password: New password
            
        Returns:
            True if successful, False otherwise
        """
        # Authenticate first
        result = self.authenticate(user_id, old_password)
        if not result:
            return False
        
        # Hash new password
        hashed_new_password = self.hash_password(new_password)
        
        # Update password
        user_data = self._data_storage.get_user(user_id)
        user_data['password'] = hashed_new_password
        
        # Save updated user
        if user_data['role'] == 'Member':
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
            return self._data_storage.save_user(member)
        else:
            librarian = Librarian(
                user_data['user_id'],
                user_data['name'],
                user_data['email'],
                user_data['password'],
                user_data.get('employee_id'),
                user_data.get('department', 'General')
            )
            return self._data_storage.save_user(librarian)

