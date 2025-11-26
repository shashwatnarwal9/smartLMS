"""
ReportGenerator module - Generates various reports
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
from utils.data_storage import DataStorage
from utils.logger import Logger
from managers.inventory_manager import InventoryManager


class ReportGenerator:
    """
    ReportGenerator class - generates reports for the library
    Implements encapsulation
    """
    
    def __init__(self, data_storage: DataStorage, inventory_manager: InventoryManager,
                 logger: Logger):
        """
        Initialize ReportGenerator
        
        Args:
            data_storage: DataStorage instance
            inventory_manager: InventoryManager instance
            logger: Logger instance
        """
        self._data_storage = data_storage
        self._inventory_manager = inventory_manager
        self._logger = logger
    
    def generate_daily_issue_report(self, date: Optional[datetime] = None) -> Dict:
        """
        Generate daily issue report
        
        Args:
            date: Date for report (defaults to today)
            
        Returns:
            Dictionary containing report data
        """
        if date is None:
            date = datetime.now()
        
        date_str = date.strftime('%Y-%m-%d')
        
        try:
            all_transactions = self._data_storage.get_all_transactions("Issue")
            
            daily_issues = []
            for trans in all_transactions:
                trans_date = datetime.fromisoformat(trans['transaction_date']).date()
                if trans_date == date.date():
                    daily_issues.append(trans)
            
            report = {
                'date': date_str,
                'total_issues': len(daily_issues),
                'transactions': daily_issues,
                'generated_at': datetime.now().isoformat()
            }
            
            self._logger.info(f"Daily issue report generated for {date_str}")
            return report
            
        except Exception as e:
            self._logger.log_error("generate_daily_issue_report", e)
            return {'error': str(e)}
    
    def generate_daily_return_report(self, date: Optional[datetime] = None) -> Dict:
        """
        Generate daily return report
        
        Args:
            date: Date for report (defaults to today)
            
        Returns:
            Dictionary containing report data
        """
        if date is None:
            date = datetime.now()
        
        date_str = date.strftime('%Y-%m-%d')
        
        try:
            all_transactions = self._data_storage.get_all_transactions("Return")
            
            daily_returns = []
            total_fines = 0.0
            
            for trans in all_transactions:
                trans_date = datetime.fromisoformat(trans['return_date']).date()
                if trans_date == date.date():
                    daily_returns.append(trans)
                    total_fines += trans.get('fine_amount', 0.0)
            
            report = {
                'date': date_str,
                'total_returns': len(daily_returns),
                'total_fines_collected': total_fines,
                'transactions': daily_returns,
                'generated_at': datetime.now().isoformat()
            }
            
            self._logger.info(f"Daily return report generated for {date_str}")
            return report
            
        except Exception as e:
            self._logger.log_error("generate_daily_return_report", e)
            return {'error': str(e)}
    
    def generate_fine_report(self, user_id: Optional[str] = None,
                           start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> Dict:
        """
        Generate fine report
        
        Args:
            user_id: Optional user ID to filter by
            start_date: Start date for report
            end_date: End date for report
            
        Returns:
            Dictionary containing report data
        """
        try:
            overdue_books = self._inventory_manager.get_overdue_books(user_id)
            
            total_fine = sum(item['fine'] for item in overdue_books)
            
            # Filter by date range if provided
            if start_date or end_date:
                filtered = []
                for item in overdue_books:
                    trans_date = datetime.fromisoformat(item['transaction']['transaction_date'])
                    if start_date and trans_date < start_date:
                        continue
                    if end_date and trans_date > end_date:
                        continue
                    filtered.append(item)
                overdue_books = filtered
            
            report = {
                'user_id': user_id or 'All Users',
                'total_overdue': len(overdue_books),
                'total_fine': total_fine,
                'overdue_items': overdue_books,
                'generated_at': datetime.now().isoformat()
            }
            
            self._logger.info(f"Fine report generated for {user_id or 'All Users'}")
            return report
            
        except Exception as e:
            self._logger.log_error("generate_fine_report", e)
            return {'error': str(e)}
    
    def generate_member_activity_report(self, user_id: str,
                                       start_date: Optional[datetime] = None,
                                       end_date: Optional[datetime] = None) -> Dict:
        """
        Generate member activity report
        
        Args:
            user_id: Member ID
            start_date: Start date for report
            end_date: End date for report
            
        Returns:
            Dictionary containing report data
        """
        try:
            user_data = self._data_storage.get_user(user_id)
            if not user_data:
                return {'error': 'User not found'}
            
            # Get all transactions
            all_transactions = self._data_storage.get_user_transactions(user_id)
            
            # Filter by date range if provided
            if start_date or end_date:
                filtered = []
                for trans in all_transactions:
                    trans_date = datetime.fromisoformat(trans['transaction_date'])
                    if start_date and trans_date < start_date:
                        continue
                    if end_date and trans_date > end_date:
                        continue
                    filtered.append(trans)
                all_transactions = filtered
            
            # Separate by type
            issues = [t for t in all_transactions if t['transaction_type'] == 'Issue']
            returns = [t for t in all_transactions if t['transaction_type'] == 'Return']
            
            # Calculate total fines
            total_fines = sum(t.get('fine_amount', 0.0) for t in returns)
            
            report = {
                'user_id': user_id,
                'user_name': user_data['name'],
                'total_issues': len(issues),
                'total_returns': len(returns),
                'current_borrowed': len(user_data.get('borrowed_books', [])),
                'total_fines_paid': total_fines,
                'borrow_history_count': len(user_data.get('borrow_history', [])),
                'transactions': all_transactions,
                'generated_at': datetime.now().isoformat()
            }
            
            self._logger.info(f"Member activity report generated for {user_id}")
            return report
            
        except Exception as e:
            self._logger.log_error("generate_member_activity_report", e)
            return {'error': str(e)}
    
    def generate_inventory_report(self) -> Dict:
        """
        Generate inventory report
        
        Returns:
            Dictionary containing report data
        """
        try:
            books = self._data_storage.get_all_books()
            
            total_books = len(books)
            total_copies = sum(book.total_copies for book in books)
            available_copies = sum(book.available_copies for book in books)
            borrowed_copies = total_copies - available_copies
            
            # Count books (not copies) - unique titles
            available_books = len([b for b in books if b.available_copies > 0])
            borrowed_books = len([b for b in books if b.available_copies < b.total_copies])
            out_of_stock = len([b for b in books if b.available_copies == 0])
            
            # Group by genre
            genre_counts = {}
            for book in books:
                genre = book.genre or 'Unknown'
                genre_counts[genre] = genre_counts.get(genre, 0) + 1
            
            # Most popular books
            popular_books = sorted(books, key=lambda x: x.borrow_count, reverse=True)[:10]
            
            # All books for detailed view
            all_books = [book.to_dict() for book in books]
            
            report = {
                'total_books': total_books,
                'total_copies': total_copies,
                'available_copies': available_copies,
                'borrowed_copies': borrowed_copies,
                'available_books': available_books,  # Books with available copies
                'borrowed_books': borrowed_books,  # Books currently borrowed
                'out_of_stock': out_of_stock,  # Books with 0 available copies
                'genre_distribution': genre_counts,
                'popular_books': [book.to_dict() for book in popular_books],
                'books': all_books,  # Complete list of all books
                'generated_at': datetime.now().isoformat()
            }
            
            self._logger.info("Inventory report generated")
            return report
            
        except Exception as e:
            self._logger.log_error("generate_inventory_report", e)
            return {'error': str(e)}
    
    def export_report_to_text(self, report: Dict, filename: str) -> bool:
        """
        Export report to text file
        
        Args:
            report: Report dictionary
            filename: Output filename
            
        Returns:
            True if successful
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 60 + "\n")
                f.write("LIBRARY MANAGEMENT SYSTEM - REPORT\n")
                f.write("=" * 60 + "\n\n")
                
                for key, value in report.items():
                    if key == 'transactions' or key == 'overdue_items':
                        f.write(f"{key.upper()}:\n")
                        for item in value:
                            f.write(f"  {item}\n")
                    elif key == 'error':
                        f.write(f"ERROR: {value}\n")
                    else:
                        f.write(f"{key.replace('_', ' ').title()}: {value}\n")
                
                f.write("\n" + "=" * 60 + "\n")
                f.write(f"Generated at: {report.get('generated_at', datetime.now().isoformat())}\n")
                f.write("=" * 60 + "\n")
            
            self._logger.info(f"Report exported to {filename}")
            return True
            
        except Exception as e:
            self._logger.log_error("export_report_to_text", e)
            return False

