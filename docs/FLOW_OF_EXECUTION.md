# Flow of Execution

## Application Startup

1. **main.py** is executed
2. `initialize_sample_data()` is called:
   - Creates DataStorage instance
   - Creates AuthenticationManager instance
   - Registers default librarian and members
   - Adds sample books to database
3. **UIManager** is instantiated:
   - Initializes all core components (DataStorage, Logger, FineCalculator, etc.)
   - Initializes all managers (InventoryManager, NotificationManager, etc.)
   - Sets up Tkinter root window
   - Calls `_show_login_screen()`
4. Application enters main loop with `app.run()`

---

## Login Flow

1. User enters User ID and Password
2. **UIManager** calls `AuthenticationManager.authenticate()`
3. **AuthenticationManager**:
   - Retrieves user data from **DataStorage**
   - Creates appropriate User object (Member or Librarian)
   - Verifies password hash
   - Returns (User, role) tuple or None
4. If successful:
   - **UIManager** stores current user
   - **Logger** logs the login
   - Redirects to appropriate dashboard (Member or Librarian)
5. If failed:
   - Shows error message
   - **Logger** logs failed attempt

---

## Member Dashboard Flow

1. **UIManager** displays member dashboard with navigation buttons
2. Member can:
   - **Browse Books**: Calls `_show_member_book_browse()`
   - **My Books**: Calls `_show_member_my_books()`
   - **Recommendations**: Calls `_show_member_recommendations()`
   - **Notifications**: Calls `_show_member_notifications()`

---

## Book Issue Flow (Member)

1. Member selects a book from browse screen
2. Clicks "Issue Selected Book"
3. **UIManager** calls `InventoryManager.issue_book()`
4. **InventoryManager**:
   - Retrieves book from **DataStorage**
   - Checks availability
   - Retrieves member data
   - Checks if member already has the book
   - Creates **IssueTransaction** object
   - Updates book (decrements available copies)
   - Updates member (adds to borrowed_books, history, favorite_genres)
   - Saves transaction to **DataStorage**
   - **Logger** logs the transaction
5. Returns transaction object
6. **UIManager** shows success message
7. Refreshes book list

---

## Book Return Flow (Member)

1. Member selects a borrowed book from "My Books"
2. Clicks "Return Selected Book"
3. **UIManager** calls `InventoryManager.return_book()`
4. **InventoryManager**:
   - Retrieves book from **DataStorage**
   - Retrieves member data
   - Verifies member has the book
   - Finds original issue transaction
   - Calculates fine using **FineCalculator**
   - Creates **ReturnTransaction** object
   - Updates book (increments available copies)
   - Updates member (removes from borrowed_books)
   - Updates issue transaction (sets return_date, fine_amount)
   - Saves return transaction to **DataStorage**
   - **Logger** logs the transaction
5. Returns transaction object
6. **UIManager** shows success message with fine (if any)
7. Refreshes "My Books" list

---

## Book Recommendation Flow

1. Member clicks "Recommendations"
2. **UIManager** calls `_show_member_recommendations()`
3. Retrieves all books from **DataStorage**
4. Calls `BookRecommendationEngine.recommend()`:
   - Uses hybrid strategy (combines multiple strategies)
   - **GenreBasedStrategy**: Filters by favorite genres
   - **PopularityBasedStrategy**: Sorts by popularity
   - **CollaborativeFilteringStrategy**: Finds similar users
   - Combines results with weights
   - Returns top N recommendations
5. **UIManager** displays recommendations with explanations
6. Member can issue recommended books

---

## Librarian Book Management Flow

1. Librarian clicks "Book Management"
2. **UIManager** shows book management form
3. Librarian fills book details and clicks "Add Book"
4. **UIManager** creates **Book** object
5. Calls `InventoryManager.add_book()`
6. **InventoryManager**:
   - Calls `DataStorage.save_book()`
   - **Logger** logs the addition
7. Success message shown, form cleared

---

## Issue/Return Flow (Librarian)

1. Librarian clicks "Issue/Return"
2. **UIManager** shows issue/return form
3. For Issue:
   - Librarian enters Book ID and Member ID
   - Calls `InventoryManager.issue_book()`
   - Same flow as member issue
4. For Return:
   - Librarian enters Book ID and Member ID
   - Calls `InventoryManager.return_book()`
   - Same flow as member return

---

## Report Generation Flow

1. Librarian clicks "Reports"
2. **UIManager** shows report options
3. Librarian selects report type
4. **UIManager** calls appropriate method in **ReportGenerator**:
   - `generate_daily_issue_report()`: Queries transactions from **DataStorage**
   - `generate_daily_return_report()`: Queries return transactions
   - `generate_fine_report()`: Uses **InventoryManager.get_overdue_books()**
   - `generate_inventory_report()`: Queries all books
5. **ReportGenerator**:
   - Retrieves data from **DataStorage**
   - Processes and formats data
   - Returns report dictionary
6. **UIManager** displays report in new window
7. Option to export to text file

---

## Search Flow

1. User enters search query
2. **UIManager** creates **SearchEngine** instance with all books
3. Calls `SearchEngine.search_all()`:
   - Searches by title
   - Searches by author
   - Searches by genre
   - Combines results (removes duplicates)
4. Displays results in treeview

---

## Fine Calculation Flow

1. When book is returned, **InventoryManager** calls **FineCalculator**
2. **FineCalculator.calculate_fine()**:
   - Compares due_date with return_date (or current date)
   - Calculates days overdue
   - Multiplies by daily_fine_rate
   - Applies max_fine limit
   - Returns fine amount
3. Fine is stored in return transaction
4. Fine is displayed to user

---

## Notification Flow

1. Various events trigger notifications:
   - Book becomes available
   - Due date approaching
   - Book overdue
2. **NotificationManager.create_notification()` is called
3. Notification stored in memory (can be extended to database)
4. When user views notifications:
   - **UIManager** calls `NotificationManager.get_user_notifications()`
   - Displays in notifications screen
   - User can mark as read

---

## Database Operations Flow

1. All database operations go through **DataStorage**
2. **DataStorage** uses SQLite:
   - `_get_connection()`: Gets or creates database connection
   - `_initialize_database()`: Creates tables on first run
3. Operations:
   - **Save**: Converts objects to dictionaries, stores in database
   - **Retrieve**: Fetches from database, converts back to objects
   - **Query**: Executes SQL queries, returns results
4. Connection is managed as singleton pattern

---

## Error Handling Flow

1. Try-catch blocks in all methods
2. Errors are logged using **Logger**
3. User-friendly error messages displayed
4. Application continues running (doesn't crash)
5. Detailed error information in log file

---

## Logout Flow

1. User clicks "Logout" button
2. **UIManager**:
   - Clears current user
   - Calls `_show_login_screen()`
3. User can login again or close application

---

## Application Shutdown

1. User closes main window
2. **UIManager.run()` exits main loop
3. **DataStorage.close()` closes database connection
4. Application terminates

