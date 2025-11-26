# UML Diagrams

## Class Diagram

```mermaid
classDiagram
    class User {
        <<abstract>>
        -String user_id
        -String name
        -String email
        -String password
        -DateTime created_at
        +get_role()* String
        +verify_password() Boolean
        +to_dict() Dict
    }
    
    class Member {
        -String membership_type
        -List borrowed_books
        -List borrow_history
        -List favorite_genres
        +add_borrowed_book()
        +remove_borrowed_book()
        +add_to_history()
        +get_role() String
    }
    
    class Librarian {
        -String employee_id
        -String department
        +get_role() String
    }
    
    class Book {
        -String book_id
        -String title
        -String author
        -String isbn
        -String genre
        -int publication_year
        -int total_copies
        -int available_copies
        -int borrow_count
        -float rating
        +is_available() Boolean
        +borrow() Boolean
        +return_copy() Boolean
        +to_dict() Dict
    }
    
    class Transaction {
        <<abstract>>
        -String transaction_id
        -String book_id
        -String user_id
        -DateTime transaction_date
        -String status
        +get_transaction_type()* String
        +execute()* Boolean
        +to_dict() Dict
    }
    
    class IssueTransaction {
        -DateTime due_date
        -DateTime return_date
        -float fine_amount
        +get_transaction_type() String
        +execute() Boolean
        +is_overdue() Boolean
    }
    
    class ReturnTransaction {
        -String issue_transaction_id
        -DateTime return_date
        -float fine_amount
        +get_transaction_type() String
        +execute() Boolean
    }
    
    class FineCalculator {
        -float daily_fine_rate
        -float max_fine
        +calculate_fine() float
        +get_days_overdue() int
    }
    
    class AuthenticationManager {
        +authenticate() Tuple
        +register_member() Boolean
        +register_librarian() Boolean
        +hash_password() String
    }
    
    class DataStorage {
        -String db_path
        -Connection connection
        +save_user() Boolean
        +get_user() Dict
        +save_book() Boolean
        +get_book() Book
        +save_transaction() Boolean
        +close() void
    }
    
    class Logger {
        -String log_file
        -Logger logger
        +info() void
        +warning() void
        +error() void
        +log_transaction() void
    }
    
    class SearchEngine {
        -List books
        +search_by_title() List
        +search_by_author() List
        +search_by_genre() List
        +search_all() List
    }
    
    class InventoryManager {
        +issue_book() IssueTransaction
        +return_book() ReturnTransaction
        +add_book() Boolean
        +update_book() Boolean
        +delete_book() Boolean
        +get_overdue_books() List
    }
    
    class NotificationManager {
        -List notifications
        +create_notification() Boolean
        +get_user_notifications() List
        +mark_as_read() Boolean
    }
    
    class ReportGenerator {
        +generate_daily_issue_report() Dict
        +generate_daily_return_report() Dict
        +generate_fine_report() Dict
        +generate_member_activity_report() Dict
        +generate_inventory_report() Dict
    }
    
    class RecommendationStrategy {
        <<abstract>>
        +recommend()* List
    }
    
    class GenreBasedStrategy {
        +recommend() List
    }
    
    class PopularityBasedStrategy {
        +recommend() List
    }
    
    class CollaborativeFilteringStrategy {
        +recommend() List
    }
    
    class BookRecommendationEngine {
        -Dict strategies
        +recommend() List
        +get_recommendation_explanation() String
    }
    
    class UIManager {
        -User current_user
        -DataStorage data_storage
        -InventoryManager inventory_manager
        -BookRecommendationEngine recommendation_engine
        +run() void
        -show_login_screen() void
        -show_member_dashboard() void
        -show_librarian_dashboard() void
    }
    
    User <|-- Member
    User <|-- Librarian
    Transaction <|-- IssueTransaction
    Transaction <|-- ReturnTransaction
    RecommendationStrategy <|-- GenreBasedStrategy
    RecommendationStrategy <|-- PopularityBasedStrategy
    RecommendationStrategy <|-- CollaborativeFilteringStrategy
    
    UIManager --> DataStorage
    UIManager --> AuthenticationManager
    UIManager --> InventoryManager
    UIManager --> BookRecommendationEngine
    UIManager --> ReportGenerator
    
    InventoryManager --> DataStorage
    InventoryManager --> Logger
    InventoryManager --> FineCalculator
    InventoryManager --> Book
    InventoryManager --> IssueTransaction
    InventoryManager --> ReturnTransaction
    
    BookRecommendationEngine --> RecommendationStrategy
    BookRecommendationEngine --> DataStorage
    BookRecommendationEngine --> Member
    BookRecommendationEngine --> Book
    
    AuthenticationManager --> DataStorage
    AuthenticationManager --> User
    
    ReportGenerator --> DataStorage
    ReportGenerator --> InventoryManager
    
    NotificationManager --> DataStorage
    
    SearchEngine --> Book
```

## Use Case Diagram

```mermaid
graph TB
    Member[Member]
    Librarian[Librarian]
    System[SmartLMS System]
    
    Member -->|Login| System
    Member -->|Browse Books| System
    Member -->|Search Books| System
    Member -->|Issue Books| System
    Member -->|Return Books| System
    Member -->|View My Books| System
    Member -->|View Recommendations| System
    Member -->|View Notifications| System
    
    Librarian -->|Login| System
    Librarian -->|Add Books| System
    Librarian -->|Update Books| System
    Librarian -->|Delete Books| System
    Librarian -->|Issue Books| System
    Librarian -->|Return Books| System
    Librarian -->|Generate Reports| System
    Librarian -->|View All Books| System
    Librarian -->|Manage Members| System
```

## Activity Diagram - Issue Book

```mermaid
flowchart TD
    Start([Start]) --> Login[User Logs In]
    Login --> SelectBook[Select Book]
    SelectBook --> CheckAvailability{Book Available?}
    CheckAvailability -->|No| ShowError[Show Error Message]
    CheckAvailability -->|Yes| CheckMember{Member Already Has Book?}
    CheckMember -->|Yes| ShowError
    CheckMember -->|No| CreateTransaction[Create IssueTransaction]
    CreateTransaction --> UpdateBook[Update Book: Decrement Available Copies]
    UpdateBook --> UpdateMember[Update Member: Add to Borrowed List]
    UpdateMember --> SaveTransaction[Save Transaction to Database]
    SaveTransaction --> LogTransaction[Log Transaction]
    LogTransaction --> ShowSuccess[Show Success Message]
    ShowError --> End([End])
    ShowSuccess --> End
```

## Activity Diagram - Return Book

```mermaid
flowchart TD
    Start([Start]) --> SelectBook[Select Borrowed Book]
    SelectBook --> VerifyOwnership{Member Has Book?}
    VerifyOwnership -->|No| ShowError[Show Error Message]
    VerifyOwnership -->|Yes| FindIssueTransaction[Find Issue Transaction]
    FindIssueTransaction --> CalculateFine[Calculate Fine Using FineCalculator]
    CalculateFine --> CreateReturnTransaction[Create ReturnTransaction]
    CreateReturnTransaction --> UpdateBook[Update Book: Increment Available Copies]
    UpdateBook --> UpdateMember[Update Member: Remove from Borrowed List]
    UpdateMember --> UpdateIssueTransaction[Update Issue Transaction: Set Return Date]
    UpdateIssueTransaction --> SaveReturnTransaction[Save Return Transaction]
    SaveReturnTransaction --> LogTransaction[Log Transaction]
    LogTransaction --> ShowSuccess{Has Fine?}
    ShowSuccess -->|Yes| ShowSuccessWithFine[Show Success with Fine Amount]
    ShowSuccess -->|No| ShowSuccessNoFine[Show Success Message]
    ShowError --> End([End])
    ShowSuccessWithFine --> End
    ShowSuccessNoFine --> End
```

## Sequence Diagram - Book Recommendation

```mermaid
sequenceDiagram
    participant M as Member
    participant UI as UIManager
    participant RE as BookRecommendationEngine
    participant DS as DataStorage
    participant GS as GenreBasedStrategy
    participant PS as PopularityBasedStrategy
    participant CS as CollaborativeFilteringStrategy
    
    M->>UI: Click Recommendations
    UI->>DS: Get All Books
    DS-->>UI: List of Books
    UI->>RE: recommend(Member, Books, 'hybrid')
    RE->>GS: recommend(Member, Books)
    GS-->>RE: Genre-based recommendations
    RE->>PS: recommend(Member, Books)
    PS-->>RE: Popularity-based recommendations
    RE->>CS: recommend(Member, Books)
    CS->>DS: Get All Users
    DS-->>CS: List of Users
    CS-->>RE: Collaborative recommendations
    RE->>RE: Combine strategies with weights
    RE-->>UI: Final recommendations
    UI->>UI: Display recommendations
    UI-->>M: Show recommended books
```

## Sequence Diagram - Issue Book Transaction

```mermaid
sequenceDiagram
    participant M as Member
    participant UI as UIManager
    participant IM as InventoryManager
    participant DS as DataStorage
    participant B as Book
    participant U as Member Object
    participant T as IssueTransaction
    participant L as Logger
    
    M->>UI: Select Book and Click Issue
    UI->>IM: issue_book(book_id, user_id)
    IM->>DS: get_book(book_id)
    DS-->>IM: Book object
    IM->>B: is_available()
    B-->>IM: True/False
    IM->>DS: get_user(user_id)
    DS-->>IM: User data
    IM->>IM: Create Member object
    IM->>IM: Check if already borrowed
    IM->>IM: Create IssueTransaction
    IM->>B: borrow()
    B-->>IM: Success
    IM->>DS: save_book(book)
    IM->>U: add_borrowed_book()
    IM->>DS: save_user(member)
    IM->>DS: save_transaction(transaction)
    IM->>L: log_transaction()
    IM-->>UI: Transaction object
    UI-->>M: Show Success Message
```

## Component Diagram

```mermaid
graph TB
    subgraph "Presentation Layer"
        UI[UIManager]
    end
    
    subgraph "Business Logic Layer"
        IM[InventoryManager]
        RE[BookRecommendationEngine]
        RG[ReportGenerator]
        NM[NotificationManager]
    end
    
    subgraph "Data Access Layer"
        DS[DataStorage]
        AM[AuthenticationManager]
    end
    
    subgraph "Utility Layer"
        FC[FineCalculator]
        SE[SearchEngine]
        LG[Logger]
    end
    
    subgraph "Data Models"
        U[User/Member/Librarian]
        B[Book]
        T[Transaction]
    end
    
    subgraph "Storage"
        DB[(SQLite Database)]
        LOG[Log File]
    end
    
    UI --> IM
    UI --> RE
    UI --> RG
    UI --> AM
    
    IM --> DS
    IM --> FC
    IM --> LG
    IM --> B
    IM --> T
    
    RE --> DS
    RE --> U
    RE --> B
    
    RG --> DS
    RG --> IM
    
    AM --> DS
    AM --> U
    
    SE --> B
    
    DS --> DB
    LG --> LOG
```

