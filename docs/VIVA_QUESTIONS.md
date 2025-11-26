# Viva Questions and Answers

## 1. Explain the OOP principles implemented in your project.

**Answer**: 
- **Abstraction**: Implemented through abstract base classes like `User` and `Transaction` which cannot be instantiated directly but define the structure for subclasses.
- **Inheritance**: `Member` and `Librarian` inherit from `User`; `IssueTransaction` and `ReturnTransaction` inherit from `Transaction`.
- **Polymorphism**: Different transaction types override `execute()` and `get_transaction_type()` methods. The recommendation engine uses multiple strategies that implement the same interface.
- **Encapsulation**: All classes use private attributes (prefixed with `_`) and provide public getters/setters through properties.

---

## 2. How many classes are in your project? List them.

**Answer**: 
The project has exactly 17 classes:
1. User (Abstract)
2. Member
3. Librarian
4. Book
5. Transaction (Abstract)
6. IssueTransaction
7. ReturnTransaction
8. FineCalculator
9. AuthenticationManager
10. DataStorage
11. Logger
12. SearchEngine
13. InventoryManager
14. NotificationManager
15. ReportGenerator
16. BookRecommendationEngine
17. UIManager

Additionally, there are strategy classes for recommendations (GenreBasedStrategy, PopularityBasedStrategy, CollaborativeFilteringStrategy) which brings the total to 20+ classes.

---

## 3. Explain the inheritance hierarchy in your project.

**Answer**:
```
User (Abstract)
├── Member
└── Librarian

Transaction (Abstract)
├── IssueTransaction
└── ReturnTransaction

RecommendationStrategy (Abstract)
├── GenreBasedStrategy
├── PopularityBasedStrategy
└── CollaborativeFilteringStrategy
```

`Member` and `Librarian` inherit common properties and methods from `User`, but each implements `get_role()` differently. Similarly, `IssueTransaction` and `ReturnTransaction` inherit from `Transaction` but have different attributes and behaviors.

---

## 4. How does polymorphism work in your recommendation engine?

**Answer**:
The recommendation engine uses the Strategy Pattern for polymorphism. All recommendation strategies (`GenreBasedStrategy`, `PopularityBasedStrategy`, `CollaborativeFilteringStrategy`) inherit from `RecommendationStrategy` and implement the `recommend()` method. The `BookRecommendationEngine` can use any strategy interchangeably, and the hybrid strategy combines multiple strategies. This allows adding new recommendation algorithms without modifying existing code.

---

## 5. Explain the fine calculation system.

**Answer**:
The `FineCalculator` class calculates fines based on:
- **Daily fine rate**: Default $5.00 per day
- **Maximum fine**: Default $500.00 cap
- **Calculation**: `fine = min(days_overdue × daily_rate, max_fine)`

When a book is returned, the `InventoryManager` calls `FineCalculator.calculate_fine()` with the due date and return date. If the book is returned on or before the due date, the fine is $0. The fine is stored in the `ReturnTransaction` object and displayed to the user.

---

## 6. How does the AI recommendation engine work?

**Answer**:
The recommendation engine uses three strategies:
1. **Genre-Based**: Recommends books matching the user's favorite genres (extracted from borrow history)
2. **Popularity-Based**: Recommends books with high borrow counts and ratings
3. **Collaborative Filtering**: Finds users with similar reading history and recommends books they've read

The hybrid strategy combines all three with weights (genre: 3, popularity: 2, collaborative: 1) to provide the best recommendations. This is a simple ML approach using rule-based and collaborative filtering techniques.

---

## 7. Explain the database structure and how data is stored.

**Answer**:
The system uses SQLite with three main tables:
- **users**: Stores user information (user_id, name, email, password, role, data JSON, created_at)
- **books**: Stores book information (book_id, title, author, isbn, genre, publication_year, total_copies, available_copies, etc.)
- **transactions**: Stores transaction records (transaction_id, book_id, user_id, transaction_type, transaction_date, status, data JSON)

The `DataStorage` class handles all database operations using SQLite. Complex objects are serialized to JSON and stored in the `data` column. The database is initialized automatically on first run.

---

## 8. How does the issue/return system work?

**Answer**:
**Issue Flow**:
1. Check book availability
2. Verify member doesn't already have the book
3. Create `IssueTransaction` with due date (default 14 days)
4. Update book (decrement available copies, increment borrow count)
5. Update member (add to borrowed_books, history, favorite_genres)
6. Save transaction to database

**Return Flow**:
1. Verify member has the book
2. Find original issue transaction
3. Calculate fine using `FineCalculator`
4. Create `ReturnTransaction`
5. Update book (increment available copies)
6. Update member (remove from borrowed_books)
7. Update issue transaction (set return_date, fine_amount)
8. Save return transaction

---

## 9. What design patterns are used in your project?

**Answer**:
1. **Strategy Pattern**: Recommendation strategies (GenreBased, PopularityBased, CollaborativeFiltering)
2. **Factory Pattern**: Transaction creation (IssueTransaction, ReturnTransaction)
3. **Template Method Pattern**: Transaction execution flow
4. **Singleton Pattern**: Database connection management
5. **Observer Pattern**: Notification system (can be extended)

---

## 10. Explain the search functionality.

**Answer**:
The `SearchEngine` class provides multiple search methods:
- `search_by_title()`: Searches in book titles
- `search_by_author()`: Searches by author name
- `search_by_genre()`: Filters by genre
- `search_by_isbn()`: Exact ISBN match
- `search_all()`: Universal search across title, author, and genre

All searches are case-insensitive by default. The search engine uses polymorphism to provide different search strategies while maintaining a consistent interface.

---

## 11. How are errors handled in your application?

**Answer**:
- All methods use try-catch blocks
- Errors are logged using the `Logger` class with appropriate log levels (info, warning, error)
- User-friendly error messages are displayed via messageboxes
- The application continues running even if individual operations fail
- Detailed error information is stored in the log file for debugging

---

## 12. Explain the notification system.

**Answer**:
The `NotificationManager` creates and manages notifications for users. Notifications are stored in memory and can be:
- Created for various events (overdue books, book availability, due date reminders)
- Retrieved for a specific user (all or unread only)
- Marked as read
- Cleared

Notifications include type (Info, Warning, Error), message, timestamp, and read status. The system can be extended to store notifications in the database for persistence.

---

## 13. What is the role of the UIManager class?

**Answer**:
`UIManager` is the main controller for all GUI operations. It:
- Manages all UI screens (login, dashboards, forms)
- Coordinates between UI and business logic
- Handles user interactions
- Manages navigation between screens
- Initializes and manages all core components
- Provides a clean separation between UI and business logic

---

## 14. How does the report generation work?

**Answer**:
The `ReportGenerator` class provides several report types:
- **Daily Issue Report**: Lists all books issued on a specific date
- **Daily Return Report**: Lists all books returned on a specific date with fines collected
- **Fine Report**: Shows all overdue books and total fines
- **Member Activity Report**: Shows a member's borrowing history, fines paid, etc.
- **Inventory Report**: Shows total books, copies, genre distribution, popular books

Reports are generated by querying the database, processing the data, and returning structured dictionaries. Reports can be displayed in the UI or exported to text files.

---

## 15. Explain the authentication system.

**Answer**:
The `AuthenticationManager` handles:
- **Password Hashing**: Uses SHA-256 to hash passwords before storage
- **Authentication**: Verifies user credentials and returns User object with role
- **Registration**: Creates new members or librarians with hashed passwords
- **Password Change**: Allows users to change passwords after verification

User data is stored in the database with hashed passwords. The system supports two roles: Member and Librarian, each with different access levels.

---

## 16. How is data persistence achieved?

**Answer**:
Data persistence is achieved through:
- **SQLite Database**: All data (users, books, transactions) is stored in `smartlms.db`
- **DataStorage Class**: Provides methods to save/retrieve all entities
- **Automatic Initialization**: Database tables are created automatically on first run
- **Transaction Support**: Database operations are atomic
- **Connection Management**: Single database connection managed efficiently

---

## 17. What are the SOLID principles and how are they applied?

**Answer**:
- **Single Responsibility**: Each class has one clear purpose (e.g., `FineCalculator` only calculates fines)
- **Open/Closed**: Open for extension (new recommendation strategies), closed for modification
- **Liskov Substitution**: Subclasses can replace base classes (Member/Librarian can replace User)
- **Interface Segregation**: Focused interfaces (abstract methods in base classes)
- **Dependency Inversion**: High-level modules depend on abstractions (UIManager depends on managers, not concrete implementations)

---

## 18. How would you extend the system to add new features?

**Answer**:
The system is designed for extensibility:
- **New Recommendation Strategy**: Implement `RecommendationStrategy` interface
- **New Report Type**: Add method to `ReportGenerator`
- **New User Role**: Inherit from `User` class
- **New Transaction Type**: Inherit from `Transaction` class
- **New Search Method**: Add method to `SearchEngine`

The modular architecture allows adding features without modifying existing code.

---

## 19. Explain the flow when a member logs in.

**Answer**:
1. Member enters User ID and Password
2. `UIManager` calls `AuthenticationManager.authenticate()`
3. `AuthenticationManager` retrieves user from `DataStorage`
4. Creates `Member` object from stored data
5. Verifies password hash
6. Returns (Member, "Member") tuple
7. `UIManager` stores current user
8. `Logger` logs successful login
9. `UIManager` displays member dashboard with options:
   - Browse Books
   - My Books
   - Recommendations
   - Notifications

---

## 20. What makes your recommendation engine "AI-based"?

**Answer**:
The recommendation engine uses AI/ML techniques:
- **Collaborative Filtering**: Analyzes user behavior patterns and finds similar users (machine learning approach)
- **Pattern Recognition**: Identifies favorite genres from user history
- **Weighted Combination**: Uses multiple algorithms and combines them intelligently
- **Learning from Data**: Adapts recommendations based on user borrowing history

While it's a simplified implementation, it demonstrates core ML concepts like collaborative filtering and pattern recognition that are used in real-world recommendation systems.

---

## 21. How do you ensure data integrity?

**Answer**:
- **Input Validation**: All inputs are validated before processing
- **Database Constraints**: Primary keys, foreign keys, unique constraints
- **Transaction Management**: Database operations are atomic
- **Error Handling**: Comprehensive error handling prevents data corruption
- **Encapsulation**: Private attributes prevent unauthorized access
- **Business Logic Validation**: Checks (e.g., available copies > 0) before operations

---

## 22. Explain the difference between Member and Librarian roles.

**Answer**:
**Member**:
- Can browse and search books
- Can issue books (borrow)
- Can return books
- Can view recommendations
- Can view notifications
- Has borrowing history and favorite genres

**Librarian**:
- All member capabilities (if needed)
- Can add/update/delete books
- Can manually issue/return books for any member
- Can generate reports
- Can view all books and transactions
- Has employee ID and department

The system uses role-based access control to show different dashboards and features.

---

## 23. How is the code organized and why?

**Answer**:
The code is organized into packages:
- **models/**: Data model classes (User, Book, Transaction)
- **utils/**: Utility classes (Storage, Auth, Logger, Search)
- **managers/**: Business logic managers (Inventory, Reports, Recommendations)
- **ui/**: UI components (UIManager)

This organization follows:
- **Separation of Concerns**: Each package has a specific purpose
- **Modularity**: Easy to locate and modify code
- **Maintainability**: Clear structure for future development
- **Reusability**: Components can be reused across the application

---

## 24. What would you improve in the current implementation?

**Answer**:
Potential improvements:
- **Database Persistence for Notifications**: Store notifications in database
- **Email Notifications**: Send email alerts for overdue books
- **Book Reservations**: Allow members to reserve unavailable books
- **Advanced Analytics**: More detailed reports and statistics
- **Multi-threading**: For better performance with large datasets
- **Caching**: Cache frequently accessed data
- **API Layer**: RESTful API for future web/mobile integration
- **Unit Tests**: Comprehensive test coverage
- **Better UI/UX**: More modern UI framework (PyQt) or web-based interface

---

## 25. How does the system handle concurrent access?

**Answer**:
Currently, the system uses SQLite which handles basic concurrency through:
- **File-level locking**: SQLite locks the database file during writes
- **Transaction isolation**: Each transaction is isolated
- **Connection management**: Single connection per instance

For production use with high concurrency, the system could be upgraded to:
- PostgreSQL or MySQL for better concurrency
- Connection pooling
- Optimistic locking
- Queue system for transactions

