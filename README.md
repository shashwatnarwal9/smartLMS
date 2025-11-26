# Smart Library Management System (SmartLMS)

A comprehensive Intelligent Library Management System built with Python and Tkinter, implementing Object-Oriented Programming principles with 17+ classes.

## Features

- **User Authentication**: Separate login systems for Members and Librarians
- **Book Management**: Add, update, delete, and search books
- **Issue/Return System**: Complete transaction management with automatic fine calculation
- **AI-Based Recommendations**: Intelligent book recommendation engine using multiple strategies
- **Report Generation**: Daily reports, fine reports, member activity, and inventory reports
- **Modern GUI**: Clean and user-friendly interface using Tkinter
- **Persistent Storage**: SQLite database for data persistence
- **Notification System**: User notifications for overdue books and reminders

## Architecture

### OOP Principles Implemented

1. **Abstraction**: Abstract base classes (`User`, `Transaction`, `RecommendationStrategy`)
2. **Inheritance**: `Member` and `Librarian` inherit from `User`; `IssueTransaction` and `ReturnTransaction` inherit from `Transaction`
3. **Polymorphism**: Multiple recommendation strategies, different transaction types, various search methods
4. **Encapsulation**: Private attributes with getters/setters in all classes

### Class Structure (17 Classes)

#### Models Package
1. **User** (Abstract) - Base class for all users
2. **Member** - Library member class
3. **Librarian** - Library staff class
4. **Book** - Book entity class
5. **Transaction** (Abstract) - Base transaction class
6. **IssueTransaction** - Book issue transaction
7. **ReturnTransaction** - Book return transaction

#### Utils Package
8. **FineCalculator** - Calculates fines for overdue books
9. **AuthenticationManager** - Handles user authentication
10. **DataStorage** - Database operations (SQLite)
11. **Logger** - Application logging
12. **SearchEngine** - Book search functionality

#### Managers Package
13. **InventoryManager** - Manages book inventory and transactions
14. **NotificationManager** - Handles user notifications
15. **ReportGenerator** - Generates various reports
16. **BookRecommendationEngine** - AI-based recommendation system

#### UI Package
17. **UIManager** - Main UI controller

## Installation

### Requirements

- Python 3.7 or higher
- Tkinter (usually included with Python) - for desktop app
- Flask - for web application

### Setup

#### Desktop Application (Tkinter)

1. Clone or download the project
2. Navigate to the project directory
3. Run the application:

```bash
python main.py
# or
py main.py
```

The application will automatically initialize sample data on first run.

#### Web Application (Flask)

1. Install Flask:

```bash
pip install Flask
# or
pip install -r requirements_web.txt
```

2. Run the web application:

```bash
python web_app.py
# or
py web_app.py
```

3. Open your browser and navigate to:
   ```
   http://127.0.0.1:5000
   ```

The web application will automatically initialize sample data on first run.

## Default Login Credentials

### Librarian
- **User ID**: `admin`
- **Password**: `admin123`

### Members
- **User ID**: `member1`, `member2`, or `member3`
- **Password**: `pass123`

## Project Structure

```
smartLMS/
├── models/              # Data model classes
│   ├── __init__.py
│   ├── user.py         # User, Member, Librarian
│   ├── book.py         # Book class
│   └── transaction.py  # Transaction classes
├── utils/              # Utility classes
│   ├── __init__.py
│   ├── fine_calculator.py
│   ├── authentication_manager.py
│   ├── data_storage.py
│   ├── logger.py
│   └── search_engine.py
├── managers/           # Business logic managers
│   ├── __init__.py
│   ├── inventory_manager.py
│   ├── notification_manager.py
│   ├── report_generator.py
│   └── book_recommendation_engine.py
├── ui/                 # UI components
│   ├── __init__.py
│   └── ui_manager.py
├── main.py             # Application entry point
├── smartlms.db         # SQLite database (created automatically)
├── smartlms.log        # Application log file
└── README.md           # This file
```

## Usage Guide

### For Members

1. **Login**: Use your member credentials
2. **Browse Books**: Search and browse available books
3. **Issue Books**: Select and issue books from the catalog
4. **View My Books**: See your borrowed books and return them
5. **Recommendations**: Get personalized book recommendations
6. **Notifications**: View notifications about due dates and fines

### For Librarians

1. **Login**: Use librarian credentials
2. **Book Management**: Add, update, or delete books
3. **Issue/Return**: Manually issue or return books for members
4. **Reports**: Generate various reports (daily issues, returns, fines, inventory)
5. **View All Books**: Browse and manage the entire book catalog

## Key Features Explained

### AI-Based Recommendation Engine

The recommendation engine uses three strategies:
- **Genre-Based**: Recommends books based on user's favorite genres
- **Popularity-Based**: Suggests most popular books
- **Collaborative Filtering**: Recommends based on similar users' preferences
- **Hybrid**: Combines all strategies for best results

### Fine Calculation

- Default fine rate: $5.00 per day
- Maximum fine: $500.00
- Automatically calculated on book return
- Fine reports available for librarians

### Search Engine

Multiple search capabilities:
- Search by title
- Search by author
- Search by genre
- Search by ISBN
- Universal search (searches all fields)

## Database Schema

The application uses SQLite with three main tables:
- **users**: Stores user information (members and librarians)
- **books**: Stores book information
- **transactions**: Stores all issue/return transactions

## Design Patterns Used

1. **Strategy Pattern**: Recommendation strategies
2. **Factory Pattern**: Transaction creation
3. **Singleton Pattern**: Database connection management
4. **Observer Pattern**: Notification system

## SOLID Principles

- **Single Responsibility**: Each class has one clear purpose
- **Open/Closed**: Open for extension (new recommendation strategies), closed for modification
- **Liskov Substitution**: Subclasses can replace base classes
- **Interface Segregation**: Focused interfaces (abstract methods)
- **Dependency Inversion**: Depend on abstractions, not concretions

## Error Handling

- Comprehensive try-catch blocks
- User-friendly error messages
- Detailed logging for debugging
- Input validation throughout

## Future Enhancements

- Email notifications
- Book reservations
- Multi-library support
- Advanced analytics
- Mobile app integration
- Online book reading

## License

This project is created for educational purposes.

## Author

SmartLMS Development Team

## Support

For issues or questions, please refer to the documentation or contact the development team.
