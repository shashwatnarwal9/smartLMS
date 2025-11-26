# Class Descriptions

## Models Package

### 1. User (Abstract Base Class)
**Purpose**: Base class for all users in the system  
**Inheritance**: Abstract class, cannot be instantiated directly  
**Key Methods**:
- `get_role()`: Abstract method, must be implemented by subclasses
- `verify_password()`: Verifies user password
- `to_dict()`: Converts user to dictionary for storage

**Attributes**:
- `_user_id`: Unique user identifier (private)
- `_name`: User's full name
- `_email`: Email address
- `_password`: Hashed password
- `_created_at`: Account creation timestamp

**OOP Principle**: Abstraction

---

### 2. Member (Inherits from User)
**Purpose**: Represents library members who can borrow books  
**Inheritance**: Inherits from `User`  
**Key Methods**:
- `add_borrowed_book()`: Adds book to borrowed list
- `remove_borrowed_book()`: Removes book from borrowed list
- `add_to_history()`: Adds book to borrow history
- `add_favorite_genre()`: Adds genre to favorites for recommendations

**Additional Attributes**:
- `_membership_type`: Type of membership (Standard, Premium, VIP)
- `_borrowed_books`: List of currently borrowed book IDs
- `_borrow_history`: Complete history of borrowed books
- `_favorite_genres`: List of favorite genres

**OOP Principle**: Inheritance

---

### 3. Librarian (Inherits from User)
**Purpose**: Represents library staff who manage the system  
**Inheritance**: Inherits from `User`  
**Key Methods**:
- Inherits all methods from `User`
- `get_role()`: Returns "Librarian"

**Additional Attributes**:
- `_employee_id`: Employee identification number
- `_department`: Department name

**OOP Principle**: Inheritance

---

### 4. Book
**Purpose**: Represents a book in the library catalog  
**Key Methods**:
- `is_available()`: Checks if book is available
- `borrow()`: Marks a copy as borrowed
- `return_copy()`: Marks a copy as returned
- `to_dict()`: Converts to dictionary
- `from_dict()`: Creates Book from dictionary (class method)

**Attributes**:
- `_book_id`: Unique book identifier
- `_title`: Book title
- `_author`: Author name
- `_isbn`: ISBN number
- `_genre`: Book genre
- `_publication_year`: Year of publication
- `_total_copies`: Total number of copies
- `_available_copies`: Number of available copies
- `_description`: Book description
- `_borrow_count`: Popularity metric
- `_rating`: Average rating

**OOP Principle**: Encapsulation

---

### 5. Transaction (Abstract Base Class)
**Purpose**: Base class for all transactions  
**Inheritance**: Abstract class  
**Key Methods**:
- `get_transaction_type()`: Abstract method
- `execute()`: Abstract method for transaction execution
- `to_dict()`: Converts to dictionary

**Attributes**:
- `_transaction_id`: Unique transaction ID
- `_book_id`: Book involved
- `_user_id`: User involved
- `_transaction_date`: Transaction timestamp
- `_status`: Transaction status

**OOP Principle**: Abstraction

---

### 6. IssueTransaction (Inherits from Transaction)
**Purpose**: Represents a book issue transaction  
**Inheritance**: Inherits from `Transaction`  
**Key Methods**:
- `get_transaction_type()`: Returns "Issue" (polymorphism)
- `execute()`: Executes issue transaction (polymorphism)
- `is_overdue()`: Checks if book is overdue

**Additional Attributes**:
- `_due_date`: Due date for return
- `_return_date`: Actual return date (if returned)
- `_fine_amount`: Calculated fine amount

**OOP Principle**: Polymorphism, Inheritance

---

### 7. ReturnTransaction (Inherits from Transaction)
**Purpose**: Represents a book return transaction  
**Inheritance**: Inherits from `Transaction`  
**Key Methods**:
- `get_transaction_type()`: Returns "Return" (polymorphism)
- `execute()`: Executes return transaction (polymorphism)

**Additional Attributes**:
- `_issue_transaction_id`: Reference to original issue transaction
- `_return_date`: Return date
- `_fine_amount`: Fine amount (if overdue)

**OOP Principle**: Polymorphism, Inheritance

---

## Utils Package

### 8. FineCalculator
**Purpose**: Calculates fines for overdue books  
**Key Methods**:
- `calculate_fine()`: Calculates fine based on due date and return date
- `calculate_fine_for_days()`: Calculates fine for specific days overdue
- `get_days_overdue()`: Gets number of days overdue

**Attributes**:
- `_daily_fine_rate`: Fine per day (default: $5.00)
- `_max_fine`: Maximum fine amount (default: $500.00)

**OOP Principle**: Encapsulation

---

### 9. AuthenticationManager
**Purpose**: Manages user authentication and registration  
**Key Methods**:
- `authenticate()`: Authenticates user login
- `register_member()`: Registers new member
- `register_librarian()`: Registers new librarian
- `change_password()`: Changes user password
- `hash_password()`: Static method to hash passwords

**OOP Principle**: Encapsulation

---

### 10. DataStorage
**Purpose**: Handles all database operations using SQLite  
**Key Methods**:
- `save_user()`: Saves user to database
- `get_user()`: Retrieves user from database
- `save_book()`: Saves book to database
- `get_book()`: Retrieves book from database
- `save_transaction()`: Saves transaction to database
- `get_all_transactions()`: Gets all transactions
- `_initialize_database()`: Initializes database schema

**OOP Principle**: Encapsulation

---

### 11. Logger
**Purpose**: Handles application logging  
**Key Methods**:
- `info()`: Logs info message
- `warning()`: Logs warning
- `error()`: Logs error
- `log_transaction()`: Logs transaction
- `log_login()`: Logs login attempt

**OOP Principle**: Encapsulation

---

### 12. SearchEngine
**Purpose**: Provides multiple search strategies for books  
**Key Methods**:
- `search_by_title()`: Search by book title
- `search_by_author()`: Search by author
- `search_by_genre()`: Search by genre
- `search_by_isbn()`: Search by ISBN
- `search_all()`: Universal search
- `get_popular_books()`: Get most popular books
- `get_recent_books()`: Get recently added books

**OOP Principle**: Polymorphism (multiple search methods)

---

## Managers Package

### 13. InventoryManager
**Purpose**: Manages book inventory and transaction operations  
**Key Methods**:
- `issue_book()`: Issues a book to a member
- `return_book()`: Returns a book from a member
- `add_book()`: Adds new book to inventory
- `update_book()`: Updates existing book
- `delete_book()`: Deletes book from inventory
- `get_overdue_books()`: Gets list of overdue books

**Dependencies**: DataStorage, Logger, FineCalculator

**OOP Principle**: Encapsulation

---

### 14. NotificationManager
**Purpose**: Manages user notifications  
**Key Methods**:
- `create_notification()`: Creates a new notification
- `get_user_notifications()`: Gets notifications for a user
- `mark_as_read()`: Marks notifications as read
- `notify_overdue_books()`: Notifies about overdue books
- `notify_book_available()`: Notifies when book becomes available
- `notify_due_date_reminder()`: Sends due date reminders

**OOP Principle**: Encapsulation

---

### 15. ReportGenerator
**Purpose**: Generates various reports for the library  
**Key Methods**:
- `generate_daily_issue_report()`: Daily issue report
- `generate_daily_return_report()`: Daily return report
- `generate_fine_report()`: Fine report
- `generate_member_activity_report()`: Member activity report
- `generate_inventory_report()`: Inventory report
- `export_report_to_text()`: Exports report to text file

**OOP Principle**: Encapsulation

---

### 16. BookRecommendationEngine
**Purpose**: AI-based book recommendation system  
**Key Methods**:
- `recommend()`: Generates recommendations using specified strategy
- `get_recommendation_explanation()`: Explains why book was recommended

**Strategies**:
- `GenreBasedStrategy`: Recommends based on favorite genres
- `PopularityBasedStrategy`: Recommends popular books
- `CollaborativeFilteringStrategy`: Recommends based on similar users

**OOP Principle**: Polymorphism (multiple recommendation strategies)

---

## UI Package

### 17. UIManager
**Purpose**: Main UI controller managing all GUI screens  
**Key Methods**:
- `_show_login_screen()`: Displays login screen
- `_show_member_dashboard()`: Member dashboard
- `_show_librarian_dashboard()`: Librarian dashboard
- `_show_book_management()`: Book management screen
- `_show_issue_return()`: Issue/return screen
- `_show_reports()`: Reports screen
- `run()`: Starts the application

**Dependencies**: All managers and utilities

**OOP Principle**: Encapsulation

---

## Design Patterns Used

1. **Strategy Pattern**: Recommendation strategies
2. **Factory Pattern**: Transaction creation
3. **Template Method Pattern**: Transaction execution
4. **Observer Pattern**: Notification system

## Relationships

- **User** ← **Member** (inheritance)
- **User** ← **Librarian** (inheritance)
- **Transaction** ← **IssueTransaction** (inheritance)
- **Transaction** ← **ReturnTransaction** (inheritance)
- **RecommendationStrategy** ← **GenreBasedStrategy** (inheritance)
- **RecommendationStrategy** ← **PopularityBasedStrategy** (inheritance)
- **RecommendationStrategy** ← **CollaborativeFilteringStrategy** (inheritance)
- **UIManager** uses all managers and utilities (composition)
- **InventoryManager** uses **DataStorage**, **Logger**, **FineCalculator** (composition)
- **BookRecommendationEngine** uses **DataStorage**, **Logger** (composition)

