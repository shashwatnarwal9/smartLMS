"""
ThemeManager module - Handles UI themes (light and dark mode)
"""

from typing import Dict
from utils.data_storage import DataStorage
from utils.logger import Logger


class ThemeManager:
    """
    ThemeManager class - manages UI themes
    Implements encapsulation
    """
    
    # Theme definitions
    LIGHT_THEME = {
        'name': 'Light',
        'bg_primary': '#f5f5dc',  # Beige
        'bg_secondary': '#ffffff',
        'bg_card': '#ffffff',
        'fg_primary': '#2c3e50',
        'fg_secondary': '#34495e',
        'accent': '#3498db',
        'accent_hover': '#2980b9',
        'success': '#27ae60',
        'warning': '#f39c12',
        'error': '#e74c3c',
        'border': '#bdc3c7',
        'header_bg': '#34495e',
        'header_fg': '#ffffff',
        'button_bg': '#3498db',
        'button_fg': '#ffffff',
        'button_hover': '#2980b9',
        'input_bg': '#ffffff',
        'input_fg': '#2c3e50',
        'input_border': '#bdc3c7'
    }
    
    DARK_THEME = {
        'name': 'Dark',
        'bg_primary': '#1a1a1a',
        'bg_secondary': '#2d2d2d',
        'bg_card': '#3d3d3d',
        'fg_primary': '#ecf0f1',
        'fg_secondary': '#bdc3c7',
        'accent': '#3498db',
        'accent_hover': '#5dade2',
        'success': '#2ecc71',
        'warning': '#f39c12',
        'error': '#e74c3c',
        'border': '#555555',
        'header_bg': '#2c3e50',
        'header_fg': '#ecf0f1',
        'button_bg': '#3498db',
        'button_fg': '#ffffff',
        'button_hover': '#5dade2',
        'input_bg': '#2d2d2d',
        'input_fg': '#ecf0f1',
        'input_border': '#555555'
    }
    
    def __init__(self, data_storage: DataStorage, logger: Logger):
        """
        Initialize ThemeManager
        
        Args:
            data_storage: DataStorage instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._logger = logger
        self._current_theme = 'light'
        self._themes = {
            'light': self.LIGHT_THEME,
            'dark': self.DARK_THEME
        }
    
    def get_theme(self, theme_name: str = None) -> Dict:
        """
        Get theme configuration
        
        Args:
            theme_name: Theme name ('light' or 'dark'), None for current theme
            
        Returns:
            Theme dictionary
        """
        if theme_name is None:
            theme_name = self._current_theme
        
        return self._themes.get(theme_name, self.LIGHT_THEME)
    
    def get_current_theme(self) -> str:
        """Get current theme name"""
        return self._current_theme
    
    def set_theme(self, theme_name: str, user_id: str = None) -> bool:
        """
        Set theme
        
        Args:
            theme_name: Theme name ('light' or 'dark')
            user_id: Optional user ID to save preference
            
        Returns:
            True if successful
        """
        if theme_name not in self._themes:
            self._logger.warning(f"Unknown theme: {theme_name}")
            return False
        
        self._current_theme = theme_name
        
        # Save user preference if user_id provided
        if user_id:
            self.save_user_theme_preference(user_id, theme_name)
        
        return True
    
    def get_user_theme_preference(self, user_id: str) -> str:
        """
        Get user's theme preference
        
        Args:
            user_id: User ID
            
        Returns:
            Theme name or 'light' as default
        """
        try:
            user_data = self._data_storage.get_user(user_id)
            if user_data:
                # Check if theme preference is stored in user data
                theme_pref = user_data.get('theme_preference', 'light')
                if theme_pref in self._themes:
                    return theme_pref
        except Exception as e:
            self._logger.log_error("get_user_theme_preference", e)
        
        return 'light'
    
    def save_user_theme_preference(self, user_id: str, theme_name: str) -> bool:
        """
        Save user's theme preference
        
        Args:
            user_id: User ID
            theme_name: Theme name
            
        Returns:
            True if successful
        """
        try:
            user_data = self._data_storage.get_user(user_id)
            if not user_data:
                return False
            
            # Update theme preference in user data
            user_data['theme_preference'] = theme_name
            
            # Save updated user
            from models.user import Member, Librarian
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
                member._theme_preference = theme_name  # Set theme preference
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
                librarian._theme_preference = theme_name  # Set theme preference
                return self._data_storage.save_user(librarian)
        except Exception as e:
            self._logger.log_error("save_user_theme_preference", e)
            return False
    
    def apply_theme_to_widget(self, widget, theme: Dict = None):
        """
        Apply theme colors to a widget (helper method)
        
        Args:
            widget: Tkinter widget
            theme: Theme dictionary (uses current if None)
        """
        if theme is None:
            theme = self.get_theme()
        
        # This is a helper - actual application done in UI
        pass

