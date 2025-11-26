# Quick Start Guide

## Installation

1. **Ensure Python 3.7+ is installed**
   ```bash
   python --version
   ```

2. **Clone or download the project**
   ```bash
   cd smartLMS
   ```

3. **Run the application**
   ```bash
   python main.py
   ```

## First Run

On first run, the application will automatically:
- Create the SQLite database (`smartlms.db`)
- Initialize sample data
- Create default users

## Default Login Credentials

### Librarian Account
- **User ID**: `admin`
- **Password**: `admin123`

### Member Accounts
- **User ID**: `member1`, `member2`, or `member3`
- **Password**: `pass123`

## Quick Test Flow

1. **Login as Member**:
   - Use `member1` / `pass123`
   - Browse books
   - Issue a book
   - View recommendations
   - Return the book

2. **Login as Librarian**:
   - Use `admin` / `admin123`
   - Add a new book
   - Issue a book for a member
   - Generate reports
   - View all books

## Troubleshooting

### Tkinter not found
- **Windows**: Usually included with Python
- **Linux**: Install with `sudo apt-get install python3-tk`
- **macOS**: Usually included with Python

### Database errors
- Delete `smartlms.db` and restart the application
- The database will be recreated automatically

### Import errors
- Ensure you're running from the project root directory
- Check that all files are present in the correct folders

## Project Structure

```
smartLMS/
├── models/          # Data models
├── utils/           # Utilities
├── managers/         # Business logic
├── ui/              # User interface
├── docs/            # Documentation
├── main.py          # Entry point
└── README.md        # Full documentation
```

## Features to Try

1. **Search Books**: Use the search bar to find books
2. **Issue/Return**: Test the complete transaction flow
3. **Recommendations**: See AI-based book recommendations
4. **Reports**: Generate various reports as librarian
5. **Notifications**: Check notification system

## Need Help?

Refer to:
- `README.md` for full documentation
- `docs/CLASS_DESCRIPTIONS.md` for class details
- `docs/FLOW_OF_EXECUTION.md` for process flows
- `docs/VIVA_QUESTIONS.md` for common questions

