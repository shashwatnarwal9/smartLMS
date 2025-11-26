"""
NotificationManager module - Handles notifications and alerts
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta
from utils.data_storage import DataStorage
from utils.logger import Logger
from managers.inventory_manager import InventoryManager
from utils.fine_calculator import FineCalculator


class NotificationManager:
    """
    NotificationManager class - manages notifications for users
    Implements encapsulation
    """
    
    def __init__(self, data_storage: DataStorage, logger: Logger,
                 inventory_manager: Optional[InventoryManager] = None,
                 fine_calculator: Optional[FineCalculator] = None):
        """
        Initialize NotificationManager
        
        Args:
            data_storage: DataStorage instance
            logger: Logger instance
            inventory_manager: InventoryManager instance (optional)
            fine_calculator: FineCalculator instance (optional)
        """
        self._data_storage = data_storage
        self._logger = logger
        self._inventory_manager = inventory_manager
        self._fine_calculator = fine_calculator
        self._notifications = []  # In-memory notifications
    
    def set_inventory_manager(self, inventory_manager: InventoryManager):
        """Set inventory manager"""
        self._inventory_manager = inventory_manager
    
    def set_fine_calculator(self, fine_calculator: FineCalculator):
        """Set fine calculator"""
        self._fine_calculator = fine_calculator
    
    def create_notification(self, user_id: str, message: str, 
                           notification_type: str = "Info") -> bool:
        """
        Create a notification
        
        Args:
            user_id: User ID to notify
            message: Notification message
            notification_type: Type of notification (Info, Warning, Error)
            
        Returns:
            True if successful
        """
        try:
            notification = {
                'user_id': user_id,
                'message': message,
                'type': notification_type,
                'timestamp': datetime.now().isoformat(),
                'read': False
            }
            self._notifications.append(notification)
            self._logger.info(f"Notification created for {user_id}: {message}")
            return True
        except Exception as e:
            self._logger.log_error("create_notification", e)
            return False
    
    def get_user_notifications(self, user_id: str, unread_only: bool = False) -> List[Dict]:
        """
        Get notifications for a user
        
        Args:
            user_id: User ID
            unread_only: Whether to return only unread notifications
            
        Returns:
            List of notification dictionaries
        """
        notifications = [n for n in self._notifications if n['user_id'] == user_id]
        
        if unread_only:
            notifications = [n for n in notifications if not n['read']]
        
        # Sort by timestamp (newest first)
        notifications.sort(key=lambda x: x['timestamp'], reverse=True)
        return notifications
    
    def mark_as_read(self, user_id: str, notification_index: int = None) -> bool:
        """
        Mark notification(s) as read
        
        Args:
            user_id: User ID
            notification_index: Specific notification index, or None for all
            
        Returns:
            True if successful
        """
        try:
            user_notifications = [n for n in self._notifications if n['user_id'] == user_id]
            
            if notification_index is not None:
                if 0 <= notification_index < len(user_notifications):
                    user_notifications[notification_index]['read'] = True
            else:
                for notification in user_notifications:
                    notification['read'] = True
            
            return True
        except Exception as e:
            self._logger.log_error("mark_as_read", e)
            return False
    
    def notify_overdue_books(self, user_id: str, overdue_count: int, total_fine: float):
        """
        Notify user about overdue books
        
        Args:
            user_id: User ID
            overdue_count: Number of overdue books
            total_fine: Total fine amount
        """
        message = f"You have {overdue_count} overdue book(s). Total fine: ${total_fine:.2f}"
        self.create_notification(user_id, message, "Warning")
    
    def notify_book_available(self, user_id: str, book_title: str):
        """
        Notify user that a book is now available
        
        Args:
            user_id: User ID
            book_title: Title of the book
        """
        message = f"Book '{book_title}' is now available for borrowing."
        self.create_notification(user_id, message, "Info")
    
    def notify_due_date_reminder(self, user_id: str, book_title: str, days_remaining: int):
        """
        Notify user about upcoming due date
        
        Args:
            user_id: User ID
            book_title: Title of the book
            days_remaining: Days until due date
        """
        message = f"Book '{book_title}' is due in {days_remaining} day(s)."
        self.create_notification(user_id, message, "Info")
    
    def clear_notifications(self, user_id: str):
        """
        Clear all notifications for a user
        
        Args:
            user_id: User ID
        """
        self._notifications = [n for n in self._notifications if n['user_id'] != user_id]
    
    def get_notifications_for_member(self, member_id: str) -> List[Dict]:
        """
        Get all notifications for a member, including auto-generated ones
        
        Args:
            member_id: Member ID
            
        Returns:
            List of notification dictionaries
        """
        notifications = []
        
        # Get stored notifications
        stored_notifications = self.get_user_notifications(member_id, unread_only=True)
        notifications.extend(stored_notifications)
        
        # Generate automatic notifications
        auto_notifications = self._generate_automatic_notifications(member_id)
        notifications.extend(auto_notifications)
        
        # Sort by timestamp (newest first)
        notifications.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        
        return notifications
    
    def _generate_automatic_notifications(self, member_id: str) -> List[Dict]:
        """
        Generate automatic notifications based on member's books and fines
        
        Args:
            member_id: Member ID
            
        Returns:
            List of auto-generated notifications
        """
        notifications = []
        
        if not self._inventory_manager or not self._fine_calculator:
            return notifications
        
        try:
            # Get user data
            user_data = self._data_storage.get_user(member_id)
            if not user_data:
                return notifications
            
            borrowed_books = user_data.get('borrowed_books', [])
            if not borrowed_books:
                return notifications
            
            # Get issue transactions
            transactions = self._data_storage.get_user_transactions(member_id, "Issue")
            current_date = datetime.now()
            
            for trans in transactions:
                book_id = trans.get('book_id')
                if book_id not in borrowed_books or trans.get('return_date'):
                    continue
                
                due_date_str = trans.get('due_date')
                if not due_date_str:
                    continue
                
                try:
                    due_date = datetime.fromisoformat(due_date_str) if isinstance(due_date_str, str) else due_date_str
                    days_until_due = (due_date - current_date).days
                    
                    # Overdue notification
                    if current_date > due_date:
                        days_overdue = (current_date - due_date).days
                        fine = self._fine_calculator.calculate_fine(due_date) if self._fine_calculator else 0
                        book = self._data_storage.get_book(book_id)
                        book_title = book.title if book else book_id
                        
                        notifications.append({
                            'user_id': member_id,
                            'message': f"⚠️ Book '{book_title}' is {days_overdue} day(s) overdue. Fine: ${fine:.2f}",
                            'type': 'Error',
                            'timestamp': current_date.isoformat(),
                            'read': False,
                            'category': 'overdue',
                            'book_id': book_id
                        })
                    
                    # Upcoming due notification (2 days before)
                    elif 0 <= days_until_due <= 2:
                        book = self._data_storage.get_book(book_id)
                        book_title = book.title if book else book_id
                        
                        notifications.append({
                            'user_id': member_id,
                            'message': f"📅 Book '{book_title}' is due in {days_until_due} day(s). Please return it soon!",
                            'type': 'Warning',
                            'timestamp': current_date.isoformat(),
                            'read': False,
                            'category': 'upcoming_due',
                            'book_id': book_id
                        })
                
                except (ValueError, TypeError):
                    continue
            
            # Fine due notifications
            overdue_books = self._inventory_manager.get_overdue_books(member_id) if self._inventory_manager else []
            if overdue_books:
                total_fine = sum(item['fine'] for item in overdue_books)
                if total_fine > 0:
                    notifications.append({
                        'user_id': member_id,
                        'message': f"💰 You have ${total_fine:.2f} in unpaid fines. Please pay at the library counter.",
                        'type': 'Warning',
                        'timestamp': current_date.isoformat(),
                        'read': False,
                        'category': 'fine_due',
                        'fine_amount': total_fine
                    })
        
        except Exception as e:
            self._logger.log_error("_generate_automatic_notifications", e)
        
        return notifications
    
    def get_overdue_members_for_librarian(self) -> List[Dict]:
        """
        Get list of members with overdue books for librarian view
        
        Returns:
            List of dictionaries with member info and overdue details
        """
        overdue_members = []
        
        if not self._inventory_manager:
            return overdue_members
        
        try:
            # Get all overdue books
            all_overdue = self._inventory_manager.get_overdue_books()
            
            # Group by user_id
            member_overdue = {}
            for item in all_overdue:
                user_id = item['transaction']['user_id']
                if user_id not in member_overdue:
                    member_overdue[user_id] = {
                        'user_id': user_id,
                        'overdue_books': [],
                        'total_fine': 0.0
                    }
                
                book = self._data_storage.get_book(item['transaction']['book_id'])
                member_overdue[user_id]['overdue_books'].append({
                    'book': book,
                    'transaction': item['transaction'],
                    'days_overdue': item['days_overdue'],
                    'fine': item['fine']
                })
                member_overdue[user_id]['total_fine'] += item['fine']
            
            # Get user details
            for user_id, data in member_overdue.items():
                user_data = self._data_storage.get_user(user_id)
                if user_data:
                    overdue_members.append({
                        'user_id': user_id,
                        'user_name': user_data.get('name', 'Unknown'),
                        'user_email': user_data.get('email', ''),
                        'overdue_count': len(data['overdue_books']),
                        'total_fine': data['total_fine'],
                        'overdue_books': data['overdue_books']
                    })
        
        except Exception as e:
            self._logger.log_error("get_overdue_members_for_librarian", e)
        
        return overdue_members

