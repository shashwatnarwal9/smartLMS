"""
Smart Library Management System (SmartLMS)
Main entry point for the application
"""

from ui.ui_manager import UIManager
from utils.data_storage import DataStorage
from utils.authentication_manager import AuthenticationManager
from models.book import Book
from models.user import Member, Librarian


def get_sample_books():
    """Get list of 20 sample books"""
    return [
        Book("B001", "Python Programming", "John Smith", "978-0123456789", "Programming", 2023, 5, 5,
             "Comprehensive guide to Python programming"),
        Book("B002", "Data Structures", "Alice Brown", "978-0123456790", "Computer Science", 2022, 3, 3,
             "Introduction to data structures and algorithms"),
        Book("B003", "Machine Learning", "David Lee", "978-0123456791", "AI/ML", 2024, 4, 4,
             "Fundamentals of machine learning"),
        Book("B004", "Web Development", "Sarah Wilson", "978-0123456792", "Web Development", 2023, 6, 6,
             "Modern web development practices"),
        Book("B005", "Database Systems", "Michael Chen", "978-0123456793", "Database", 2022, 4, 4,
             "Database design and management"),
        Book("B006", "The Great Gatsby", "F. Scott Fitzgerald", "978-0123456794", "Fiction", 1925, 2, 2,
             "Classic American novel"),
        Book("B007", "1984", "George Orwell", "978-0123456795", "Fiction", 1949, 3, 3,
             "Dystopian novel"),
        Book("B008", "To Kill a Mockingbird", "Harper Lee", "978-0123456796", "Fiction", 1960, 2, 2,
             "American classic"),
        Book("B009", "Clean Code", "Robert Martin", "978-0123456797", "Programming", 2008, 5, 5,
             "A Handbook of Agile Software Craftsmanship"),
        Book("B010", "Design Patterns", "Gang of Four", "978-0123456798", "Programming", 1994, 4, 4,
             "Elements of Reusable Object-Oriented Software"),
        Book("B011", "The Art of Computer Programming", "Donald Knuth", "978-0123456799", "Computer Science", 1968, 3, 3,
             "Fundamental algorithms and data structures"),
        Book("B012", "Introduction to Algorithms", "Thomas Cormen", "978-0123456800", "Computer Science", 2009, 4, 4,
             "Comprehensive guide to algorithms and their analysis"),
        Book("B013", "JavaScript: The Good Parts", "Douglas Crockford", "978-0123456801", "Programming", 2008, 5, 5,
             "Essential JavaScript programming techniques"),
        Book("B014", "Pride and Prejudice", "Jane Austen", "978-0123456802", "Fiction", 1813, 3, 3,
             "Classic English romantic novel"),
        Book("B015", "The Catcher in the Rye", "J.D. Salinger", "978-0123456803", "Fiction", 1951, 2, 2,
             "Coming-of-age novel"),
        Book("B016", "Deep Learning", "Ian Goodfellow", "978-0123456804", "AI/ML", 2016, 4, 4,
             "Comprehensive introduction to deep learning"),
        Book("B017", "The Pragmatic Programmer", "Andrew Hunt", "978-0123456805", "Programming", 1999, 5, 5,
             "A journey to mastery in software development"),
        Book("B018", "Lord of the Rings", "J.R.R. Tolkien", "978-0123456806", "Fantasy", 1954, 3, 3,
             "Epic fantasy trilogy"),
        Book("B019", "Harry Potter and the Philosopher's Stone", "J.K. Rowling", "978-0123456807", "Fantasy", 1997, 6, 6,
             "First book in the Harry Potter series"),
        Book("B020", "System Design Interview", "Alex Xu", "978-0123456808", "Computer Science", 2020, 4, 4,
             "Guide to system design interview questions"),
        # Energy Infrastructure Recovery and Stability Books
        Book("B021", "Assessing Energy Infrastructure Damage", "Energy Infrastructure Team", "978-0123456809", "Energy Infrastructure", 2024, 3, 3,
             "Comprehensive guide to evaluating structural integrity, identifying damaged components, and estimating repair costs"),
        Book("B022", "Securing Alternative Energy Supplies", "Energy Infrastructure Team", "978-0123456810", "Energy Infrastructure", 2024, 3, 3,
             "Strategies for identifying critical energy needs and evaluating renewable energy options for uninterrupted supply"),
        Book("B023", "Emergency Repairs and Infrastructure Restoration", "Energy Infrastructure Team", "978-0123456811", "Energy Infrastructure", 2024, 3, 3,
             "Guide to prioritizing critical stations, implementing safety measures, and conducting post-repair inspections"),
        Book("B024", "Ensuring Stable Energy Flow to Critical Sectors", "Energy Infrastructure Team", "978-0123456812", "Energy Infrastructure", 2024, 4, 4,
             "Strategies for prioritizing healthcare facilities, securing transportation networks, and supporting communication infrastructure"),
        Book("B025", "Budget Proposal for Energy Service Restoration", "Energy Infrastructure Team", "978-0123456813", "Energy Infrastructure", 2024, 2, 2,
             "Comprehensive budget planning for emergency repairs, energy sourcing, and infrastructure restoration"),
        Book("B026", "Compensation for Affected Communities and Industries", "Energy Infrastructure Team", "978-0123456814", "Energy Infrastructure", 2024, 2, 2,
             "Framework for community engagement, feedback mechanisms, and compensation strategies"),
        Book("B027", "Sourcing Energy for Healthcare and Transportation", "Energy Infrastructure Team", "978-0123456815", "Energy Infrastructure", 2024, 4, 4,
             "Guide to identifying critical energy needs, evaluating alternative sources, and developing prioritized plans for healthcare and transportation"),
        Book("B028", "Strategies for Repairing Damaged Pipelines", "Energy Infrastructure Team", "978-0123456816", "Energy Infrastructure", 2024, 3, 3,
             "Technical guide for pipeline assessment, safety protocols, and restoration procedures"),
        Book("B029", "Restoring Power Stations for Energy Stability", "Energy Infrastructure Team", "978-0123456817", "Energy Infrastructure", 2024, 4, 4,
             "Complete guide to assessing damage, prioritizing critical stations, implementing safety measures, securing resources, and conducting inspections")
    ]


def add_books_to_database(data_storage, books):
    """Add books to database if they don't already exist"""
    added_count = 0
    for book in books:
        existing_book = data_storage.get_book(book.book_id)
        if not existing_book:
            if data_storage.save_book(book):
                added_count += 1
    return added_count


def initialize_sample_data():
    """Initialize sample data for testing"""
    data_storage = DataStorage()
    auth_manager = AuthenticationManager(data_storage)
    
    # Check if data already exists
    admin_exists = data_storage.get_user("admin")
    
    if not admin_exists:
        print("Initializing sample data...")
        
        # Create default librarian
        auth_manager.register_librarian(
            "admin",
            "Admin Librarian",
            "admin@library.com",
            "admin123",
            "EMP001",
            "General"
        )
        
        # Create sample members
        auth_manager.register_member("member1", "John Doe", "john@example.com", "pass123", "Standard")
        auth_manager.register_member("member2", "Jane Smith", "jane@example.com", "pass123", "Premium")
        auth_manager.register_member("member3", "Bob Johnson", "bob@example.com", "pass123", "VIP")
    else:
        print("Users already exist. Adding books if needed...")
    
    # Get sample books
    books = get_sample_books()
    
    # Add books to database
    added_count = add_books_to_database(data_storage, books)
    
    if added_count > 0:
        print(f"Added {added_count} new books to the database.")
    else:
        print("All books already exist in the database.")
    
    print(f"\nTotal books in database: {len(data_storage.get_all_books())}")
    print("\nDefault Login Credentials:")
    print("Librarian: admin / admin123")
    print("Member: member1 / pass123")
    print("Member: member2 / pass123")
    print("Member: member3 / pass123")
    
    data_storage.close()


if __name__ == "__main__":
    # Initialize sample data
    initialize_sample_data()
    
    # Start the application
    app = UIManager()
    app.run()

