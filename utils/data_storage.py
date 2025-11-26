"""
DataStorage module - Handles persistent data storage using SQLite
"""

import sqlite3
import json
from typing import Optional, List, Dict
from datetime import datetime
from models.book import Book
from models.user import User
from models.transaction import Transaction, IssueTransaction, ReturnTransaction


class DataStorage:
    """
    DataStorage class - manages database operations
    Implements encapsulation and handles all data persistence
    """
    
    def __init__(self, db_path: str = "smartlms.db"):
        """
        Initialize DataStorage
        
        Args:
            db_path: Path to SQLite database file
        """
        self._db_path = db_path
        self._connection = None
        self._initialize_database()
    
    def _get_connection(self):
        """Get database connection (thread-safe)"""
        # For Flask/multi-threaded environments, create connection per thread
        # Use thread-local storage or check_same_thread=False
        import threading
        thread_id = threading.get_ident()
        
        # Store connections per thread
        if not hasattr(self, '_thread_connections'):
            self._thread_connections = {}
        
        if thread_id not in self._thread_connections:
            conn = sqlite3.connect(self._db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._thread_connections[thread_id] = conn
        
        return self._thread_connections[thread_id]
    
    def _initialize_database(self):
        """Initialize database tables"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL,
                data TEXT,
                created_at TEXT
            )
        ''')
        
        # Books table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                book_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT UNIQUE,
                genre TEXT,
                publication_year INTEGER,
                total_copies INTEGER DEFAULT 1,
                available_copies INTEGER DEFAULT 1,
                description TEXT,
                borrow_count INTEGER DEFAULT 0,
                rating REAL DEFAULT 0.0,
                created_at TEXT
            )
        ''')
        
        # Transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                transaction_date TEXT NOT NULL,
                status TEXT,
                data TEXT,
                FOREIGN KEY (book_id) REFERENCES books(book_id),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # Requests table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS requests (
                request_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                request_date TEXT NOT NULL,
                status TEXT NOT NULL,
                approval_date TEXT,
                approved_by TEXT,
                rejection_reason TEXT,
                transaction_id TEXT,
                data TEXT,
                FOREIGN KEY (book_id) REFERENCES books(book_id),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # Add PDF path column to books if it doesn't exist
        try:
            cursor.execute('ALTER TABLE books ADD COLUMN pdf_path TEXT')
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        conn.commit()
    
    # User operations
    def save_user(self, user: User) -> bool:
        """
        Save user to database
        
        Args:
            user: User object to save
            
        Returns:
            True if successful
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            user_dict = user.to_dict()
            data_json = json.dumps(user_dict)
            
            cursor.execute('''
                INSERT OR REPLACE INTO users 
                (user_id, name, email, password, role, data, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                user.user_id,
                user.name,
                user.email,
                user.password,
                user.get_role(),
                data_json,
                user.created_at.isoformat()
            ))
            
            conn.commit()
            return True
        except Exception as e:
            print(f"Error saving user: {e}")
            return False
    
    def get_user(self, user_id: str) -> Optional[Dict]:
        """
        Get user from database
        
        Args:
            user_id: User ID
            
        Returns:
            User dictionary or None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
            row = cursor.fetchone()
            
            if row:
                return json.loads(row['data'])
            return None
        except Exception as e:
            print(f"Error getting user: {e}")
            return None
    
    def get_all_users(self, role: Optional[str] = None) -> List[Dict]:
        """
        Get all users, optionally filtered by role
        
        Args:
            role: Optional role filter
            
        Returns:
            List of user dictionaries
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if role:
                cursor.execute('SELECT * FROM users WHERE role = ?', (role,))
            else:
                cursor.execute('SELECT * FROM users')
            
            rows = cursor.fetchall()
            return [json.loads(row['data']) for row in rows]
        except Exception as e:
            print(f"Error getting users: {e}")
            return []
    
    # Book operations
    def save_book(self, book: Book) -> bool:
        """
        Save book to database
        
        Args:
            book: Book object to save
            
        Returns:
            True if successful
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # Check if pdf_path column exists
            cursor.execute("PRAGMA table_info(books)")
            columns = [col[1] for col in cursor.fetchall()]
            has_pdf = 'pdf_path' in columns
            
            if has_pdf:
                # Get existing PDF path if updating
                cursor.execute('SELECT pdf_path FROM books WHERE book_id = ?', (book.book_id,))
                existing = cursor.fetchone()
                pdf_path = existing['pdf_path'] if existing else None
                
                cursor.execute('''
                    INSERT OR REPLACE INTO books 
                    (book_id, title, author, isbn, genre, publication_year,
                     total_copies, available_copies, description, borrow_count,
                     rating, created_at, pdf_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    book.book_id,
                    book.title,
                    book.author,
                    book.isbn,
                    book.genre,
                    book.publication_year,
                    book.total_copies,
                    book.available_copies,
                    book.description,
                    book.borrow_count,
                    book.rating,
                    book.created_at.isoformat(),
                    pdf_path
                ))
            else:
                cursor.execute('''
                    INSERT OR REPLACE INTO books 
                    (book_id, title, author, isbn, genre, publication_year,
                     total_copies, available_copies, description, borrow_count,
                     rating, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    book.book_id,
                    book.title,
                    book.author,
                    book.isbn,
                    book.genre,
                    book.publication_year,
                    book.total_copies,
                    book.available_copies,
                    book.description,
                    book.borrow_count,
                    book.rating,
                    book.created_at.isoformat()
                ))
            
            conn.commit()
            print(f"Book saved successfully: {book.book_id} - {book.title}")
            return True
        except Exception as e:
            print(f"Error saving book: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_book(self, book_id: str) -> Optional[Book]:
        """
        Get book from database
        
        Args:
            book_id: Book ID
            
        Returns:
            Book object or None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM books WHERE book_id = ?', (book_id,))
            row = cursor.fetchone()
            
            if row:
                book_data = {
                    'book_id': row['book_id'],
                    'title': row['title'],
                    'author': row['author'],
                    'isbn': row['isbn'],
                    'genre': row['genre'],
                    'publication_year': row['publication_year'],
                    'total_copies': row['total_copies'],
                    'available_copies': row['available_copies'],
                    'description': row['description'] or '',
                    'borrow_count': row['borrow_count'],
                    'rating': row['rating'],
                    'created_at': row['created_at']
                }
                book = Book.from_dict(book_data)
                # Add PDF path as attribute if it exists
                if 'pdf_path' in row.keys() and row['pdf_path']:
                    book.pdf_path = row['pdf_path']
                return book
            return None
        except Exception as e:
            print(f"Error getting book: {e}")
            return None
    
    def get_all_books(self) -> List[Book]:
        """
        Get all books from database
        
        Returns:
            List of Book objects
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM books')
            rows = cursor.fetchall()
            
            print(f"Retrieved {len(rows)} books from database")
            
            books = []
            for row in rows:
                try:
                    book_data = {
                        'book_id': row['book_id'],
                        'title': row['title'],
                        'author': row['author'],
                        'isbn': row['isbn'],
                        'genre': row['genre'],
                        'publication_year': row['publication_year'],
                        'total_copies': row['total_copies'],
                        'available_copies': row['available_copies'],
                        'description': row['description'] or '',
                        'borrow_count': row['borrow_count'],
                        'rating': row['rating'],
                        'created_at': row['created_at']
                    }
                    book = Book.from_dict(book_data)
                    # Add PDF path as attribute if it exists
                    if 'pdf_path' in row.keys() and row['pdf_path']:
                        book.pdf_path = row['pdf_path']
                    books.append(book)
                except Exception as e:
                    print(f"Error creating book from row {row.get('book_id', 'unknown')}: {e}")
                    continue
            
            print(f"Successfully created {len(books)} Book objects")
            return books
        except Exception as e:
            print(f"Error getting books: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def delete_book(self, book_id: str) -> bool:
        """
        Delete book from database
        
        Args:
            book_id: Book ID
            
        Returns:
            True if successful
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('DELETE FROM books WHERE book_id = ?', (book_id,))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting book: {e}")
            return False
    
    # Transaction operations
    def save_transaction(self, transaction: Transaction) -> bool:
        """
        Save transaction to database
        
        Args:
            transaction: Transaction object to save
            
        Returns:
            True if successful
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            transaction_dict = transaction.to_dict()
            data_json = json.dumps(transaction_dict)
            
            cursor.execute('''
                INSERT OR REPLACE INTO transactions 
                (transaction_id, book_id, user_id, transaction_type,
                 transaction_date, status, data)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                transaction.transaction_id,
                transaction.book_id,
                transaction.user_id,
                transaction.get_transaction_type(),
                transaction.transaction_date.isoformat(),
                transaction.status,
                data_json
            ))
            
            conn.commit()
            return True
        except Exception as e:
            print(f"Error saving transaction: {e}")
            return False
    
    def get_transaction(self, transaction_id: str) -> Optional[Dict]:
        """
        Get transaction from database
        
        Args:
            transaction_id: Transaction ID
            
        Returns:
            Transaction dictionary or None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM transactions WHERE transaction_id = ?', (transaction_id,))
            row = cursor.fetchone()
            
            if row:
                return json.loads(row['data'])
            return None
        except Exception as e:
            print(f"Error getting transaction: {e}")
            return None
    
    def get_user_transactions(self, user_id: str, transaction_type: Optional[str] = None) -> List[Dict]:
        """
        Get all transactions for a user
        
        Args:
            user_id: User ID
            transaction_type: Optional transaction type filter
            
        Returns:
            List of transaction dictionaries
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if transaction_type:
                cursor.execute('''
                    SELECT * FROM transactions 
                    WHERE user_id = ? AND transaction_type = ?
                    ORDER BY transaction_date DESC
                ''', (user_id, transaction_type))
            else:
                cursor.execute('''
                    SELECT * FROM transactions 
                    WHERE user_id = ?
                    ORDER BY transaction_date DESC
                ''', (user_id,))
            
            rows = cursor.fetchall()
            return [json.loads(row['data']) for row in rows]
        except Exception as e:
            print(f"Error getting user transactions: {e}")
            return []
    
    def get_all_transactions(self, transaction_type: Optional[str] = None) -> List[Dict]:
        """
        Get all transactions
        
        Args:
            transaction_type: Optional transaction type filter
            
        Returns:
            List of transaction dictionaries
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if transaction_type:
                cursor.execute('''
                    SELECT * FROM transactions 
                    WHERE transaction_type = ?
                    ORDER BY transaction_date DESC
                ''', (transaction_type,))
            else:
                cursor.execute('SELECT * FROM transactions ORDER BY transaction_date DESC')
            
            rows = cursor.fetchall()
            return [json.loads(row['data']) for row in rows]
        except Exception as e:
            print(f"Error getting transactions: {e}")
            return []
    
    # Request operations
    def save_request(self, request) -> bool:
        """Save request to database"""
        try:
            from models.request import BookRequest
            conn = self._get_connection()
            cursor = conn.cursor()
            
            request_dict = request.to_dict()
            data_json = json.dumps(request_dict)
            
            cursor.execute('''
                INSERT OR REPLACE INTO requests 
                (request_id, book_id, user_id, request_date, status,
                 approval_date, approved_by, rejection_reason, transaction_id, data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                request.request_id,
                request.book_id,
                request.user_id,
                request.request_date.isoformat(),
                request.status,
                request.approval_date.isoformat() if request.approval_date else None,
                request.approved_by,
                request.rejection_reason,
                request.transaction_id,
                data_json
            ))
            
            conn.commit()
            return True
        except Exception as e:
            print(f"Error saving request: {e}")
            return False
    
    def get_request(self, request_id: str) -> Optional[Dict]:
        """Get request from database"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM requests WHERE request_id = ?', (request_id,))
            row = cursor.fetchone()
            
            if row:
                return json.loads(row['data'])
            return None
        except Exception as e:
            print(f"Error getting request: {e}")
            return None
    
    def get_all_requests(self, status: Optional[str] = None) -> List[Dict]:
        """Get all requests, optionally filtered by status"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if status:
                cursor.execute('''
                    SELECT * FROM requests 
                    WHERE status = ?
                    ORDER BY request_date DESC
                ''', (status,))
            else:
                cursor.execute('SELECT * FROM requests ORDER BY request_date DESC')
            
            rows = cursor.fetchall()
            return [json.loads(row['data']) for row in rows]
        except Exception as e:
            print(f"Error getting requests: {e}")
            return []
    
    def get_user_requests(self, user_id: str, status: Optional[str] = None) -> List[Dict]:
        """Get requests for a user"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if status:
                cursor.execute('''
                    SELECT * FROM requests 
                    WHERE user_id = ? AND status = ?
                    ORDER BY request_date DESC
                ''', (user_id, status))
            else:
                cursor.execute('''
                    SELECT * FROM requests 
                    WHERE user_id = ?
                    ORDER BY request_date DESC
                ''', (user_id,))
            
            rows = cursor.fetchall()
            return [json.loads(row['data']) for row in rows]
        except Exception as e:
            print(f"Error getting user requests: {e}")
            return []
    
    def update_book_pdf(self, book_id: str, pdf_path: str) -> bool:
        """Update book PDF path"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE books SET pdf_path = ? WHERE book_id = ?
            ''', (pdf_path, book_id))
            
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating book PDF: {e}")
            return False
    
    def get_book_pdf(self, book_id: str) -> Optional[str]:
        """Get book PDF path"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT pdf_path FROM books WHERE book_id = ?', (book_id,))
            row = cursor.fetchone()
            
            if row and row['pdf_path']:
                return row['pdf_path']
            return None
        except Exception as e:
            print(f"Error getting book PDF: {e}")
            return None
    
    def close(self):
        """Close database connection"""
        if hasattr(self, '_thread_connections'):
            for conn in self._thread_connections.values():
                if conn:
                    conn.close()
            self._thread_connections = {}
        if hasattr(self, '_connection') and self._connection:
            self._connection.close()
            self._connection = None
    
    def refresh_connection(self):
        """Refresh database connection (useful after external changes)"""
        import threading
        thread_id = threading.get_ident()
        
        if hasattr(self, '_thread_connections') and thread_id in self._thread_connections:
            self._thread_connections[thread_id].close()
            del self._thread_connections[thread_id]
        # Next call to _get_connection() will create a new connection

