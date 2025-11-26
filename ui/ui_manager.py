"""
UIManager module - Main UI controller for SmartLMS
Manages all GUI screens and navigation
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from typing import Optional, Dict
from models.user import User, Member, Librarian
from models.book import Book
from utils.data_storage import DataStorage
from utils.authentication_manager import AuthenticationManager
from utils.logger import Logger
from utils.fine_calculator import FineCalculator
from utils.search_engine import SearchEngine
from utils.theme_manager import ThemeManager
from managers.inventory_manager import InventoryManager
from managers.notification_manager import NotificationManager
from managers.report_generator import ReportGenerator
from managers.book_recommendation_engine import BookRecommendationEngine
from managers.member_analytics import MemberAnalytics
from managers.gamification_helper import GamificationHelper


class UIManager:
    """
    UIManager class - main UI controller
    Implements encapsulation and manages all GUI screens
    """
    
    def __init__(self):
        """Initialize UIManager and set up core components"""
        # Initialize core components
        self._data_storage = DataStorage()
        self._logger = Logger()
        self._fine_calculator = FineCalculator()
        self._auth_manager = AuthenticationManager(self._data_storage)
        
        # Initialize managers
        self._inventory_manager = InventoryManager(
            self._data_storage, self._logger, self._fine_calculator
        )
        self._notification_manager = NotificationManager(self._data_storage, self._logger)
        self._report_generator = ReportGenerator(
            self._data_storage, self._inventory_manager, self._logger
        )
        self._recommendation_engine = BookRecommendationEngine(
            self._data_storage, self._logger
        )
        self._member_analytics = MemberAnalytics(
            self._data_storage, self._inventory_manager, self._logger
        )
        self._gamification_helper = GamificationHelper(
            self._data_storage, self._logger
        )
        self._theme_manager = ThemeManager(
            self._data_storage, self._logger
        )
        
        # Set up notification manager with dependencies
        self._notification_manager.set_inventory_manager(self._inventory_manager)
        self._notification_manager.set_fine_calculator(self._fine_calculator)
        
        # Current user
        self._current_user: Optional[User] = None
        
        # Initialize UI
        self._root = tk.Tk()
        self._root.title("Smart Library Management System")
        self._root.geometry("1200x700")
        
        # Style configuration
        self._setup_styles()
        
        # Apply default theme
        self._apply_theme(self._theme_manager.get_theme('light'))
        
        # Show login screen
        self._show_login_screen()
    
    def _setup_styles(self):
        """Setup ttk styles"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure styles
        style.configure('Title.TLabel', font=('Arial', 16, 'bold'))
        style.configure('Heading.TLabel', font=('Arial', 12, 'bold'))
        style.configure('Custom.TButton', font=('Arial', 10))
    
    def _apply_theme(self, theme: Dict):
        """
        Apply theme to the application
        
        Args:
            theme: Theme dictionary
        """
        self._current_theme = theme
        self._root.configure(bg=theme['bg_primary'])
    
    def _toggle_theme(self):
        """Toggle between light and dark theme"""
        current = self._theme_manager.get_current_theme()
        new_theme = 'dark' if current == 'light' else 'light'
        
        if self._current_user:
            self._theme_manager.set_theme(new_theme, self._current_user.user_id)
        else:
            self._theme_manager.set_theme(new_theme)
        
        theme = self._theme_manager.get_theme(new_theme)
        self._apply_theme(theme)
        
        # Refresh current screen
        if isinstance(self._current_user, Member):
            self._show_member_dashboard()
        elif isinstance(self._current_user, Librarian):
            self._show_librarian_dashboard()
    
    def _clear_window(self):
        """Clear all widgets from window"""
        for widget in self._root.winfo_children():
            widget.destroy()
    
    def _show_login_screen(self):
        """Display login screen"""
        self._clear_window()
        
        # Main frame
        main_frame = tk.Frame(self._root, bg='#f0f0f0', padx=50, pady=50)
        main_frame.pack(expand=True, fill='both')
        
        # Title
        title_label = ttk.Label(
            main_frame, 
            text="Smart Library Management System",
            style='Title.TLabel'
        )
        title_label.pack(pady=20)
        
        # Login frame
        login_frame = tk.Frame(main_frame, bg='white', padx=30, pady=30, relief='raised', bd=2)
        login_frame.pack(expand=True)
        
        ttk.Label(login_frame, text="Login", font=('Arial', 14, 'bold')).pack(pady=10)
        
        # User ID
        ttk.Label(login_frame, text="User ID:").pack(anchor='w', pady=5)
        user_id_entry = ttk.Entry(login_frame, width=30)
        user_id_entry.pack(pady=5)
        user_id_entry.focus()
        
        # Password
        ttk.Label(login_frame, text="Password:").pack(anchor='w', pady=5)
        password_entry = ttk.Entry(login_frame, width=30, show='*')
        password_entry.pack(pady=5)
        
        # Login button
        def login():
            user_id = user_id_entry.get().strip()
            password = password_entry.get()
            
            if not user_id or not password:
                messagebox.showerror("Error", "Please enter both User ID and Password")
                return
            
            result = self._auth_manager.authenticate(user_id, password)
            if result:
                user, role = result
                self._current_user = user
                self._logger.log_login(user_id, role, True)
                if role == "Member":
                    self._show_member_dashboard()
                else:
                    self._show_librarian_dashboard()
            else:
                self._logger.log_login(user_id, "Unknown", False)
                messagebox.showerror("Error", "Invalid User ID or Password")
        
        login_btn = ttk.Button(login_frame, text="Login", command=login, style='Custom.TButton')
        login_btn.pack(pady=20)
        
        # Register button
        def register():
            self._show_register_screen()
        
        register_btn = ttk.Button(login_frame, text="Register New Member", command=register)
        register_btn.pack(pady=5)
        
        # Bind Enter key
        password_entry.bind('<Return>', lambda e: login())
    
    def _show_register_screen(self):
        """Display registration screen"""
        self._clear_window()
        
        main_frame = tk.Frame(self._root, bg='#f0f0f0', padx=50, pady=50)
        main_frame.pack(expand=True, fill='both')
        
        title_label = ttk.Label(main_frame, text="Register New Member", style='Title.TLabel')
        title_label.pack(pady=20)
        
        reg_frame = tk.Frame(main_frame, bg='white', padx=30, pady=30, relief='raised', bd=2)
        reg_frame.pack(expand=True)
        
        # Form fields
        fields = [
            ("User ID:", "user_id"),
            ("Name:", "name"),
            ("Email:", "email"),
            ("Password:", "password"),
            ("Membership Type:", "membership_type")
        ]
        
        entries = {}
        for label_text, field_name in fields:
            ttk.Label(reg_frame, text=label_text).pack(anchor='w', pady=5)
            if field_name == "password":
                entry = ttk.Entry(reg_frame, width=30, show='*')
            elif field_name == "membership_type":
                entry = ttk.Combobox(reg_frame, width=27, values=["Standard", "Premium", "VIP"])
                entry.set("Standard")
            else:
                entry = ttk.Entry(reg_frame, width=30)
            entry.pack(pady=5)
            entries[field_name] = entry
        
        def register():
            user_id = entries['user_id'].get().strip()
            name = entries['name'].get().strip()
            email = entries['email'].get().strip()
            password = entries['password'].get()
            membership_type = entries['membership_type'].get()
            
            if not all([user_id, name, email, password]):
                messagebox.showerror("Error", "Please fill all required fields")
                return
            
            success = self._auth_manager.register_member(
                user_id, name, email, password, membership_type
            )
            
            if success:
                messagebox.showinfo("Success", "Registration successful! Please login.")
                self._show_login_screen()
            else:
                messagebox.showerror("Error", "User ID already exists")
        
        ttk.Button(reg_frame, text="Register", command=register).pack(pady=20)
        ttk.Button(reg_frame, text="Back to Login", command=self._show_login_screen).pack(pady=5)
    
    def _show_member_dashboard(self, show_default=True):
        """Display member dashboard"""
        self._clear_window()
        
        if not isinstance(self._current_user, Member):
            return
        
        # Load user theme preference
        theme_name = self._theme_manager.get_user_theme_preference(self._current_user.user_id)
        theme = self._theme_manager.get_theme(theme_name)
        self._apply_theme(theme)
        
        # Header
        header_frame = tk.Frame(
            self._root, 
            bg=self._current_theme['header_bg'], 
            pady=10
        )
        header_frame.pack(fill='x')
        
        title_label = tk.Label(
            header_frame, 
            text=f"Welcome, {self._current_user.name}",
            fg=self._current_theme['header_fg'], 
            bg=self._current_theme['header_bg'], 
            font=('Arial', 14, 'bold')
        )
        title_label.pack(side='left', padx=20)
        
        logout_btn = tk.Button(
            header_frame, text="Logout", command=self._show_login_screen,
            bg=self._current_theme['error'], 
            fg='white', relief='flat', padx=10
        )
        logout_btn.pack(side='right', padx=20)
        
        # Main content
        content_frame = tk.Frame(
            self._root, 
            bg=self._current_theme['bg_primary']
        )
        content_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Navigation buttons
        nav_frame = tk.Frame(
            content_frame, 
            bg=self._current_theme['bg_primary']
        )
        nav_frame.pack(fill='x', pady=10)
        
        buttons = [
            ("Dashboard", self._show_member_personalized_dashboard),
            ("Browse Books", self._show_member_book_browse),
            ("My Books", self._show_member_my_books),
            ("My Requests", self._show_member_requests),
            ("Recommendations", self._show_member_recommendations),
            ("Notifications", self._show_member_notifications)
        ]
        
        # Theme toggle button
        theme_btn = tk.Button(
            nav_frame, 
            text="🌓 Theme",
            command=self._toggle_theme,
            bg='#95a5a6', fg='white', relief='flat', padx=15, pady=10,
            font=('Arial', 10)
        )
        theme_btn.pack(side='right', padx=5)
        
        for text, command in buttons:
            btn = tk.Button(
                nav_frame, text=text, command=command,
                bg=self._current_theme['button_bg'], 
                fg=self._current_theme['button_fg'], 
                relief='flat', padx=20, pady=10,
                font=('Arial', 10)
            )
            btn.pack(side='left', padx=5)
        
        # Store content_frame for use by other methods
        self._member_content_frame = content_frame
        
        # Default view - show personalized dashboard
        if show_default:
            self._show_member_personalized_dashboard()
    
    def _show_member_personalized_dashboard(self):
        """Show personalized member dashboard with statistics"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        # Get member statistics
        stats = self._member_analytics.get_member_statistics(self._current_user.user_id)
        
        # Get badges
        badges = self._gamification_helper.get_badges_for_member(self._current_user.user_id)
        
        # Get notifications
        notifications = self._notification_manager.get_notifications_for_member(self._current_user.user_id)
        
        if not stats:
            error_label = tk.Label(
                content_frame,
                text="Unable to load statistics. Please try again.",
                font=('Arial', 12),
                bg=self._current_theme['bg_primary'],
                fg=self._current_theme['error']
            )
            error_label.pack(pady=50)
            return
        
        # Title
        title_label = tk.Label(
            content_frame,
            text="My Dashboard",
            font=('Arial', 18, 'bold'),
            bg=self._current_theme['bg_primary'],
            fg=self._current_theme['fg_primary']
        )
        title_label.pack(pady=10)
        
        # Notifications panel
        if notifications:
            notifications_card = tk.Frame(
                content_frame, 
                bg=self._current_theme['warning'], 
                relief='raised', 
                bd=2, 
                padx=15, 
                pady=10
            )
            notifications_card.pack(fill='x', pady=5)
            
            notif_title = tk.Label(
                notifications_card,
                text=f"🔔 Notifications ({len(notifications)})",
                font=('Arial', 11, 'bold'),
                bg=self._current_theme['warning'],
                fg='#ffffff'
            )
            notif_title.pack(anchor='w')
            
            # Show top 3 notifications
            for notif in notifications[:3]:
                notif_label = tk.Label(
                    notifications_card,
                    text=f"• {notif.get('message', '')}",
                    font=('Arial', 9),
                    bg=self._current_theme['warning'],
                    fg='#ffffff',
                    anchor='w',
                    justify='left'
                )
                notif_label.pack(anchor='w', padx=10, pady=2)
            
            if len(notifications) > 3:
                more_label = tk.Label(
                    notifications_card,
                    text=f"... and {len(notifications) - 3} more",
                    font=('Arial', 9, 'italic'),
                    bg=self._current_theme['warning'],
                    fg='#ffffff'
                )
                more_label.pack(anchor='w', padx=10, pady=2)
        
        # Badges panel
        if badges:
            badges_card = tk.Frame(
                content_frame,
                bg=self._current_theme['bg_card'],
                relief='raised',
                bd=2,
                padx=20,
                pady=15
            )
            badges_card.pack(fill='x', pady=10)
            
            badges_title = tk.Label(
                badges_card,
                text="🏆 Your Badges",
                font=('Arial', 12, 'bold'),
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_primary']
            )
            badges_title.pack(anchor='w', pady=5)
            
            badges_frame = tk.Frame(badges_card, bg=self._current_theme['bg_card'])
            badges_frame.pack(fill='x')
            
            for badge in badges:
                badge_frame = tk.Frame(
                    badges_frame,
                    bg=self._current_theme['accent'],
                    relief='raised',
                    bd=1,
                    padx=10,
                    pady=5
                )
                badge_frame.pack(side='left', padx=5, pady=5)
                
                badge_label = tk.Label(
                    badge_frame,
                    text=f"{badge.get('icon', '🏅')} {badge.get('name', '')}",
                    font=('Arial', 9, 'bold'),
                    bg=self._current_theme['accent'],
                    fg='#ffffff'
                )
                badge_label.pack()
                
                desc_label = tk.Label(
                    badge_frame,
                    text=badge.get('description', ''),
                    font=('Arial', 8),
                    bg=self._current_theme['accent'],
                    fg='#ffffff'
                )
                desc_label.pack()
        
        # Member info card
        info_card = tk.Frame(
            content_frame, 
            bg=self._current_theme['bg_card'], 
            relief='raised', 
            bd=2, 
            padx=20, 
            pady=15
        )
        info_card.pack(fill='x', pady=10)
        
        info_title = tk.Label(
            info_card,
            text="Member Information",
            font=('Arial', 12, 'bold'),
            bg=self._current_theme['bg_card'],
            fg=self._current_theme['fg_primary']
        )
        info_title.pack(anchor='w')
        
        info_text = f"Name: {stats.get('member_name', 'N/A')} | " \
                   f"Membership: {stats.get('membership_type', 'N/A')} | " \
                   f"Member Since: {stats.get('member_since', 'N/A')[:10] if stats.get('member_since') else 'N/A'}"
        info_label = tk.Label(
            info_card, 
            text=info_text, 
            font=('Arial', 10), 
            bg=self._current_theme['bg_card'],
            fg=self._current_theme['fg_secondary']
        )
        info_label.pack(anchor='w', pady=5)
        
        # Statistics cards in grid
        stats_frame = tk.Frame(
            content_frame, 
            bg=self._current_theme['bg_primary']
        )
        stats_frame.pack(fill='both', expand=True, pady=10)
        
        # Create stat cards
        stat_cards = [
            {
                'title': 'Total Books Issued',
                'value': str(stats.get('total_books_issued', 0)),
                'color': '#3498db'
            },
            {
                'title': 'Currently Borrowed',
                'value': str(stats.get('currently_borrowed_count', 0)),
                'color': '#2ecc71'
            },
            {
                'title': 'Active Issues',
                'value': str(stats.get('current_active_issues', 0)),
                'color': '#9b59b6'
            },
            {
                'title': 'Total Returns',
                'value': str(stats.get('total_returns', 0)),
                'color': '#16a085'
            },
            {
                'title': 'On-Time Returns',
                'value': str(stats.get('on_time_returns', 0)),
                'color': '#27ae60'
            },
            {
                'title': 'Total Fines Paid',
                'value': f"${stats.get('total_fines_paid', 0.0):.2f}",
                'color': '#e67e22'
            },
            {
                'title': 'Overdue Books',
                'value': str(stats.get('overdue_count', 0)),
                'color': '#e74c3c' if stats.get('overdue_count', 0) > 0 else '#95a5a6'
            },
            {
                'title': 'Most Read Genre',
                'value': stats.get('most_read_genre', 'N/A') or 'N/A',
                'color': '#34495e'
            }
        ]
        
        # Display stat cards in grid (2 columns)
        for i, stat in enumerate(stat_cards):
            row = i // 2
            col = i % 2
            
            card = tk.Frame(
                stats_frame, 
                bg=self._current_theme['bg_card'], 
                relief='raised', 
                bd=2, 
                padx=15, 
                pady=15
            )
            card.grid(row=row, column=col, padx=10, pady=10, sticky='nsew')
            
            # Configure grid weights
            stats_frame.grid_columnconfigure(col, weight=1)
            stats_frame.grid_rowconfigure(row, weight=1)
            
            # Card title
            title_label = tk.Label(
                card,
                text=stat['title'],
                font=('Arial', 10),
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_secondary']
            )
            title_label.pack()
            
            # Card value
            value_label = tk.Label(
                card,
                text=stat['value'],
                font=('Arial', 20, 'bold'),
                bg=self._current_theme['bg_card'],
                fg=stat['color']
            )
            value_label.pack(pady=5)
        
        # Favorite Genres section
        favorite_genres = stats.get('favorite_genres', [])
        if favorite_genres:
            genres_card = tk.Frame(
                content_frame, 
                bg=self._current_theme['bg_card'], 
                relief='raised', 
                bd=2, 
                padx=20, 
                pady=15
            )
            genres_card.pack(fill='x', pady=10)
            
            genres_title = tk.Label(
                genres_card,
                text="Favorite Genres",
                font=('Arial', 12, 'bold'),
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_primary']
            )
            genres_title.pack(anchor='w')
            
            genres_text = " | ".join(favorite_genres) if favorite_genres else "None yet"
            genres_label = tk.Label(
                genres_card,
                text=genres_text,
                font=('Arial', 10),
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_secondary']
            )
            genres_label.pack(anchor='w', pady=5)
        
        # Currently Borrowed Books section
        currently_borrowed = stats.get('currently_borrowed_books', [])
        if currently_borrowed:
            borrowed_card = tk.Frame(
                content_frame, 
                bg=self._current_theme['bg_card'], 
                relief='raised', 
                bd=2, 
                padx=20, 
                pady=15
            )
            borrowed_card.pack(fill='both', expand=True, pady=10)
            
            borrowed_title = tk.Label(
                borrowed_card,
                text="Currently Borrowed Books",
                font=('Arial', 12, 'bold'),
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_primary']
            )
            borrowed_title.pack(anchor='w', pady=5)
            
            # Treeview for borrowed books
            borrowed_tree = ttk.Treeview(
                borrowed_card,
                columns=('Title', 'Author', 'Due Date', 'Status'),
                show='headings',
                height=min(len(currently_borrowed), 5)
            )
            
            borrowed_tree.heading('Title', text='Title')
            borrowed_tree.heading('Author', text='Author')
            borrowed_tree.heading('Due Date', text='Due Date')
            borrowed_tree.heading('Status', text='Status')
            
            borrowed_tree.column('Title', width=250)
            borrowed_tree.column('Author', width=200)
            borrowed_tree.column('Due Date', width=150)
            borrowed_tree.column('Status', width=150)
            
            scrollbar = ttk.Scrollbar(borrowed_card, orient='vertical', command=borrowed_tree.yview)
            borrowed_tree.configure(yscrollcommand=scrollbar.set)
            
            borrowed_tree.pack(side='left', fill='both', expand=True)
            scrollbar.pack(side='right', fill='y')
            
            # Populate tree
            for item in currently_borrowed:
                book = item['book']
                due_date = item['due_date']
                is_overdue = item['is_overdue']
                
                if is_overdue:
                    status = f"Overdue ({item['days_overdue']} days)"
                    tag = 'overdue'
                else:
                    days_remaining = item.get('days_remaining', 0)
                    status = f"Due in {days_remaining} days" if days_remaining > 0 else "Due today"
                    tag = 'normal'
                
                borrowed_tree.insert('', 'end', values=(
                    book.title,
                    book.author,
                    due_date.strftime('%Y-%m-%d') if due_date else 'N/A',
                    status
                ), tags=(tag,))
            
            # Configure tags
            borrowed_tree.tag_configure('overdue', foreground='red')
            borrowed_tree.tag_configure('normal', foreground='green')
        
        # Quick actions
        actions_frame = tk.Frame(
            content_frame, 
            bg=self._current_theme['bg_primary']
        )
        actions_frame.pack(fill='x', pady=10)
        
        ttk.Button(
            actions_frame,
            text="Browse More Books",
            command=self._show_member_book_browse
        ).pack(side='left', padx=5)
        
        ttk.Button(
            actions_frame,
            text="View My Books",
            command=self._show_member_my_books
        ).pack(side='left', padx=5)
        
        ttk.Button(
            actions_frame,
            text="Get Recommendations",
            command=self._show_member_recommendations
        ).pack(side='left', padx=5)
    
    def _show_member_book_browse(self):
        """Show book browsing for members"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        # Search frame
        search_frame = tk.Frame(content_frame, bg='white', padx=20, pady=10)
        search_frame.pack(fill='x', pady=10)
        
        ttk.Label(search_frame, text="Search Books:").pack(side='left', padx=5)
        search_entry = ttk.Entry(search_frame, width=40)
        search_entry.pack(side='left', padx=5)
        
        def search():
            query = search_entry.get().strip()
            books = self._data_storage.get_all_books()
            search_engine = SearchEngine(books)
            
            if query:
                results = search_engine.search_all(query)
            else:
                results = books
            
            display_books(results)
        
        ttk.Button(search_frame, text="Search", command=search).pack(side='left', padx=5)
        
        # Results frame
        results_frame = tk.Frame(content_frame, bg='white')
        results_frame.pack(fill='both', expand=True, pady=10)
        
        # Treeview for books
        tree = ttk.Treeview(
            results_frame,
            columns=('Title', 'Author', 'Genre', 'Available', 'Rating'),
            show='headings',
            height=15
        )
        
        tree.heading('Title', text='Title')
        tree.heading('Author', text='Author')
        tree.heading('Genre', text='Genre')
        tree.heading('Available', text='Available')
        tree.heading('Rating', text='Rating')
        
        tree.column('Title', width=300)
        tree.column('Author', width=200)
        tree.column('Genre', width=150)
        tree.column('Available', width=100)
        tree.column('Rating', width=100)
        
        scrollbar = ttk.Scrollbar(results_frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        def display_books(books_list):
            tree.delete(*tree.get_children())
            for book in books_list:
                tree.insert('', 'end', values=(
                    book.title,
                    book.author,
                    book.genre,
                    'Yes' if book.is_available() else 'No',
                    f"{book.rating:.1f}"
                ), tags=(book.book_id,))
        
        def issue_selected():
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select a book")
                return
            
            item = tree.item(selection[0])
            book_id = item['tags'][0]
            
            book = self._data_storage.get_book(book_id)
            if not book:
                messagebox.showerror("Error", "Book not found")
                return
            
            if not book.is_available():
                messagebox.showwarning("Warning", "Book is not available")
                return
            
            if messagebox.askyesno("Confirm", f"Issue '{book.title}'?"):
                transaction = self._inventory_manager.issue_book(book_id, self._current_user.user_id)
                if transaction:
                    messagebox.showinfo("Success", f"Book '{book.title}' issued successfully!")
                    search()
                else:
                    messagebox.showerror("Error", "Failed to issue book")
        
        ttk.Button(content_frame, text="Issue Selected Book", command=issue_selected).pack(pady=10)
        
        # Initial display
        search()
    
    def _show_member_my_books(self):
        """Show member's borrowed books"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        title_label = ttk.Label(content_frame, text="My Borrowed Books", style='Heading.TLabel')
        title_label.pack(pady=10)
        
        # Get borrowed books
        borrowed_ids = self._current_user.borrowed_books
        books = [self._data_storage.get_book(bid) for bid in borrowed_ids if self._data_storage.get_book(bid)]
        
        # Get transactions
        transactions = self._data_storage.get_user_transactions(self._current_user.user_id, "Issue")
        
        # Display frame
        display_frame = tk.Frame(content_frame, bg='white')
        display_frame.pack(fill='both', expand=True, pady=10)
        
        tree = ttk.Treeview(
            display_frame,
            columns=('Title', 'Author', 'Issue Date', 'Due Date', 'Status'),
            show='headings',
            height=15
        )
        
        for col in tree['columns']:
            tree.heading(col, text=col)
            tree.column(col, width=200)
        
        scrollbar = ttk.Scrollbar(display_frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Populate tree
        for trans in transactions:
            if trans['book_id'] in borrowed_ids and not trans.get('return_date'):
                book = self._data_storage.get_book(trans['book_id'])
                if book:
                    from datetime import datetime
                    issue_date = datetime.fromisoformat(trans['transaction_date']).strftime('%Y-%m-%d')
                    due_date = datetime.fromisoformat(trans['due_date']).strftime('%Y-%m-%d')
                    
                    # Check if overdue
                    due_dt = datetime.fromisoformat(trans['due_date'])
                    status = "Overdue" if datetime.now() > due_dt else "Active"
                    
                    tree.insert('', 'end', values=(
                        book.title,
                        book.author,
                        issue_date,
                        due_date,
                        status
                    ), tags=(trans['book_id'], trans['transaction_id']))
        
        def return_selected():
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select a book")
                return
            
            item = tree.item(selection[0])
            book_id = item['tags'][0]
            trans_id = item['tags'][1] if len(item['tags']) > 1 else None
            
            book = self._data_storage.get_book(book_id)
            if not book:
                messagebox.showerror("Error", "Book not found")
                return
            
            if messagebox.askyesno("Confirm", f"Return '{book.title}'?"):
                transaction = self._inventory_manager.return_book(book_id, self._current_user.user_id, trans_id)
                if transaction:
                    fine_msg = f" Fine: ${transaction.fine_amount:.2f}" if transaction.fine_amount > 0 else ""
                    messagebox.showinfo("Success", f"Book returned successfully!{fine_msg}")
                    self._show_member_my_books()
                else:
                    messagebox.showerror("Error", "Failed to return book")
        
        ttk.Button(content_frame, text="Return Selected Book", command=return_selected).pack(pady=10)
    
    def _show_member_requests(self):
        """Show member's book requests"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        from managers.request_manager import RequestManager
        request_mgr = RequestManager(
            self._data_storage, self._inventory_manager, self._logger
        )
        
        requests = request_mgr.get_user_requests(self._current_user.user_id)
        
        title_label = tk.Label(
            content_frame,
            text="My Book Requests",
            font=('Arial', 16, 'bold'),
            bg=self._current_theme['bg_primary'],
            fg=self._current_theme['fg_primary']
        )
        title_label.pack(pady=10)
        
        if requests:
            # Treeview for requests
            tree = ttk.Treeview(
                content_frame,
                columns=('Book ID', 'Request Date', 'Status', 'Details'),
                show='headings',
                height=15
            )
            
            tree.heading('Book ID', text='Book ID')
            tree.heading('Request Date', text='Request Date')
            tree.heading('Status', text='Status')
            tree.heading('Details', text='Details')
            
            for req in requests:
                book = self._data_storage.get_book(req['book_id'])
                book_title = book.title if book else req['book_id']
                status = req.get('status', 'Pending')
                details = ''
                if status == 'Rejected' and req.get('rejection_reason'):
                    details = req['rejection_reason']
                elif status in ['Approved', 'Completed']:
                    details = f"Approved on {req.get('approval_date', '')[:10] if req.get('approval_date') else 'N/A'}"
                
                tree.insert('', 'end', values=(
                    book_title,
                    req.get('request_date', '')[:10] if req.get('request_date') else 'N/A',
                    status,
                    details
                ))
            
            tree.pack(fill='both', expand=True, pady=10)
        else:
            no_req_label = tk.Label(
                content_frame,
                text="No requests yet",
                font=('Arial', 12),
                bg=self._current_theme['bg_primary'],
                fg=self._current_theme['fg_secondary']
            )
            no_req_label.pack(pady=50)
    
    def _show_member_recommendations(self):
        """Show book recommendations for member with strategy selection"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        # Title
        title_label = tk.Label(
            content_frame,
            text="Book Recommendations",
            font=('Arial', 16, 'bold'),
            bg=self._current_theme['bg_primary'],
            fg=self._current_theme['fg_primary']
        )
        title_label.pack(pady=10)
        
        # Strategy selection frame
        strategy_frame = tk.Frame(
            content_frame,
            bg=self._current_theme['bg_card'],
            relief='raised',
            bd=1,
            padx=15,
            pady=10
        )
        strategy_frame.pack(fill='x', pady=5)
        
        tk.Label(
            strategy_frame,
            text="Recommendation Strategy:",
            font=('Arial', 10, 'bold'),
            bg=self._current_theme['bg_card'],
            fg=self._current_theme['fg_primary']
        ).pack(side='left', padx=5)
        
        strategy_var = tk.StringVar(value='hybrid')
        strategies = [
            ('Hybrid', 'hybrid'),
            ('Popularity', 'popularity'),
            ('Genre-Based', 'genre'),
            ('Recent Additions', 'recent')
        ]
        
        for text, value in strategies:
            rb = tk.Radiobutton(
                strategy_frame,
                text=text,
                variable=strategy_var,
                value=value,
                bg=self._current_theme['bg_card'],
                fg=self._current_theme['fg_primary'],
                selectcolor=self._current_theme['bg_card'],
                activebackground=self._current_theme['bg_card']
            )
            rb.pack(side='left', padx=10)
        
        # Display frame
        display_frame = tk.Frame(
            content_frame,
            bg=self._current_theme['bg_card']
        )
        display_frame.pack(fill='both', expand=True, pady=10)
        
        tree = ttk.Treeview(
            display_frame,
            columns=('Title', 'Author', 'Genre', 'Available', 'Rating'),
            show='headings',
            height=15
        )
        
        tree.heading('Title', text='Title')
        tree.heading('Author', text='Author')
        tree.heading('Genre', text='Genre')
        tree.heading('Available', text='Available')
        tree.heading('Rating', text='Rating')
        
        tree.column('Title', width=300)
        tree.column('Author', width=200)
        tree.column('Genre', width=150)
        tree.column('Available', width=100)
        tree.column('Rating', width=100)
        
        scrollbar = ttk.Scrollbar(display_frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        def update_recommendations():
            """Update recommendations based on selected strategy"""
            tree.delete(*tree.get_children())
            strategy = strategy_var.get()
            
            books = self._data_storage.get_all_books()
            recommendations = self._recommendation_engine.recommend(
                self._current_user, books, strategy=strategy, limit=10
            )
            
            for book in recommendations:
                tree.insert('', 'end', values=(
                    book.title,
                    book.author,
                    book.genre or 'N/A',
                    'Yes' if book.is_available() else 'No',
                    f"{book.rating:.1f}"
                ), tags=(book.book_id,))
        
        # Initial load
        update_recommendations()
        
        # Update on strategy change
        strategy_var.trace('w', lambda *args: update_recommendations())
        
        # Action buttons
        actions_frame = tk.Frame(content_frame, bg=self._current_theme['bg_primary'])
        actions_frame.pack(fill='x', pady=10)
        
        def request_recommended():
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select a book")
                return
            
            item = tree.item(selection[0])
            book_id = item['tags'][0]
            
            book = self._data_storage.get_book(book_id)
            if not book or not book.is_available():
                messagebox.showwarning("Warning", "Book is not available")
                return
            
            if messagebox.askyesno("Confirm", f"Request '{book.title}'?"):
                # Use request system instead of direct issue
                from managers.request_manager import RequestManager
                request_mgr = RequestManager(
                    self._data_storage, self._inventory_manager, self._logger
                )
                request_obj = request_mgr.create_request(book_id, self._current_user.user_id)
                if request_obj:
                    messagebox.showinfo("Success", "Book request submitted! Admin will review it.")
                    update_recommendations()
                else:
                    messagebox.showerror("Error", "Failed to submit request")
        
        tk.Button(
            actions_frame,
            text="Request Selected Book",
            command=request_recommended,
            bg=self._current_theme['button_bg'],
            fg=self._current_theme['button_fg'],
            padx=20,
            pady=5
        ).pack(side='left', padx=5)
        
        tk.Button(
            actions_frame,
            text="Refresh",
            command=update_recommendations,
            bg=self._current_theme['button_bg'],
            fg=self._current_theme['button_fg'],
            padx=20,
            pady=5
        ).pack(side='left', padx=5)
    
    def _show_member_notifications(self):
        """Show member notifications panel"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        # Get notifications
        notifications = self._notification_manager.get_notifications_for_member(self._current_user.user_id)
        
        # Title
        title_label = tk.Label(
            content_frame,
            text="Notifications",
            font=('Arial', 16, 'bold'),
            bg=self._current_theme['bg_primary'],
            fg=self._current_theme['fg_primary']
        )
        title_label.pack(pady=10)
        
        if notifications:
            # Notifications list
            for notif in notifications:
                notif_frame = tk.Frame(
                    content_frame,
                    bg=self._current_theme['bg_card'],
                    relief='raised',
                    bd=1,
                    padx=15,
                    pady=10
                )
                notif_frame.pack(fill='x', padx=10, pady=5)
                
                # Notification type indicator
                notif_type = notif.get('type', 'Info')
                if notif_type == 'Error':
                    color = self._current_theme['error']
                elif notif_type == 'Warning':
                    color = self._current_theme['warning']
                else:
                    color = self._current_theme['accent']
                
                type_label = tk.Label(
                    notif_frame,
                    text=notif_type,
                    font=('Arial', 9, 'bold'),
                    bg=color,
                    fg='#ffffff',
                    padx=5
                )
                type_label.pack(side='left', padx=5)
                
                # Message
                msg_label = tk.Label(
                    notif_frame,
                    text=notif.get('message', ''),
                    font=('Arial', 10),
                    bg=self._current_theme['bg_card'],
                    fg=self._current_theme['fg_primary'],
                    anchor='w',
                    justify='left'
                )
                msg_label.pack(side='left', fill='x', expand=True, padx=10)
                
                # Timestamp
                timestamp = notif.get('timestamp', '')
                if timestamp:
                    try:
                        from datetime import datetime
                        dt = datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp
                        time_str = dt.strftime('%Y-%m-%d %H:%M')
                    except:
                        time_str = timestamp[:16] if len(timestamp) > 16 else timestamp
                    
                    time_label = tk.Label(
                        notif_frame,
                        text=time_str,
                        font=('Arial', 8),
                        bg=self._current_theme['bg_card'],
                        fg=self._current_theme['fg_secondary']
                    )
                    time_label.pack(side='right', padx=5)
        else:
            no_notif_label = tk.Label(
                content_frame,
                text="No notifications",
                font=('Arial', 12),
                bg=self._current_theme['bg_primary'],
                fg=self._current_theme['fg_secondary']
            )
            no_notif_label.pack(pady=50)
        """Show notifications for member"""
        # Clear existing content in content frame
        if hasattr(self, '_member_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._member_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._member_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._member_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_member_dashboard(show_default=False)
            content_frame = self._member_content_frame
        
        title_label = ttk.Label(content_frame, text="Notifications", style='Heading.TLabel')
        title_label.pack(pady=10)
        
        notifications = self._notification_manager.get_user_notifications(
            self._current_user.user_id, unread_only=False
        )
        
        # Display in text widget
        text_widget = scrolledtext.ScrolledText(content_frame, height=20, width=80)
        text_widget.pack(fill='both', expand=True, pady=10)
        
        if notifications:
            for i, notif in enumerate(notifications):
                status = "✓" if notif['read'] else "●"
                text_widget.insert('end', f"{status} [{notif['type']}] {notif['message']}\n")
        else:
            text_widget.insert('end', "No notifications\n")
        
        text_widget.config(state='disabled')
    
    def _show_librarian_dashboard(self, show_default=True):
        """Display librarian dashboard"""
        self._clear_window()
        
        # Load user theme preference
        theme_name = self._theme_manager.get_user_theme_preference(self._current_user.user_id)
        theme = self._theme_manager.get_theme(theme_name)
        self._apply_theme(theme)
        
        # Header
        header_frame = tk.Frame(
            self._root, 
            bg=self._current_theme['header_bg'], 
            pady=10
        )
        header_frame.pack(fill='x')
        
        title_label = tk.Label(
            header_frame,
            text=f"Librarian Dashboard - {self._current_user.name}",
            fg=self._current_theme['header_fg'], 
            bg=self._current_theme['header_bg'], 
            font=('Arial', 14, 'bold')
        )
        title_label.pack(side='left', padx=20)
        
        logout_btn = tk.Button(
            header_frame, text="Logout", command=self._show_login_screen,
            bg='#e74c3c', fg='white', relief='flat', padx=10
        )
        logout_btn.pack(side='right', padx=20)
        
        # Main content
        content_frame = tk.Frame(self._root, bg='#f0f0f0')
        content_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Navigation buttons
        nav_frame = tk.Frame(content_frame, bg='#f0f0f0')
        nav_frame.pack(fill='x', pady=10)
        
        buttons = [
            ("Book Management", self._show_book_management),
            ("Issue/Return", self._show_issue_return),
            ("Reports", self._show_reports),
            ("View All Books", self._show_all_books),
            ("Overdue Members", self._show_overdue_members)
        ]
        
        for text, command in buttons:
            btn = tk.Button(
                nav_frame, text=text, command=command,
                bg=self._current_theme['button_bg'], 
                fg=self._current_theme['button_fg'], 
                relief='flat', padx=20, pady=10,
                font=('Arial', 10)
            )
            btn.pack(side='left', padx=5)
        
        # Theme toggle button
        theme_btn = tk.Button(
            nav_frame, 
            text="🌓 Theme",
            command=self._toggle_theme,
            bg='#95a5a6', fg='white', relief='flat', padx=15, pady=10,
            font=('Arial', 10)
        )
        theme_btn.pack(side='right', padx=5)
        
        # Store content_frame for use by other methods
        self._librarian_content_frame = content_frame
        
        # Default view
        if show_default:
            self._show_book_management()
    
    def _show_book_management(self):
        """Show book management screen"""
        # Clear existing content in content frame
        if hasattr(self, '_librarian_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._librarian_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._librarian_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._librarian_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_librarian_dashboard(show_default=False)
            content_frame = self._librarian_content_frame
        
        # Book management frame
        mgmt_frame = tk.Frame(content_frame, bg='white', padx=20, pady=20)
        mgmt_frame.pack(fill='both', expand=True, pady=10)
        
        # Add book form
        form_frame = tk.LabelFrame(mgmt_frame, text="Add New Book", padx=10, pady=10)
        form_frame.pack(fill='x', pady=10)
        
        fields = [
            ("Book ID:", "book_id"),
            ("Title:", "title"),
            ("Author:", "author"),
            ("ISBN:", "isbn"),
            ("Genre:", "genre"),
            ("Year:", "year"),
            ("Copies:", "copies"),
            ("Description:", "description")
        ]
        
        entries = {}
        row = 0
        for label_text, field_name in fields:
            ttk.Label(form_frame, text=label_text).grid(row=row, column=0, sticky='w', pady=5, padx=5)
            if field_name == "description":
                entry = tk.Text(form_frame, width=40, height=3)
            else:
                entry = ttk.Entry(form_frame, width=40)
            entry.grid(row=row, column=1, pady=5, padx=5)
            entries[field_name] = entry
            row += 1
        
        def add_book():
            try:
                book_id = entries['book_id'].get().strip()
                title = entries['title'].get().strip()
                author = entries['author'].get().strip()
                isbn = entries['isbn'].get().strip()
                genre = entries['genre'].get().strip()
                year = int(entries['year'].get() or 2024)
                copies = int(entries['copies'].get() or 1)
                description = entries['description'].get('1.0', 'end').strip()
                
                if not all([book_id, title, author]):
                    messagebox.showerror("Error", "Please fill required fields (ID, Title, Author)")
                    return
                
                book = Book(book_id, title, author, isbn, genre, year, copies, copies, description)
                if self._inventory_manager.add_book(book):
                    messagebox.showinfo("Success", "Book added successfully!")
                    # Clear form
                    for entry in entries.values():
                        if isinstance(entry, tk.Text):
                            entry.delete('1.0', 'end')
                        else:
                            entry.delete(0, 'end')
                else:
                    messagebox.showerror("Error", "Failed to add book")
            except ValueError:
                messagebox.showerror("Error", "Invalid year or copies value")
            except Exception as e:
                messagebox.showerror("Error", f"Error: {str(e)}")
        
        ttk.Button(form_frame, text="Add Book", command=add_book).grid(row=row, column=1, pady=10)
    
    def _show_issue_return(self):
        """Show issue/return screen"""
        # Clear existing content in content frame
        if hasattr(self, '_librarian_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._librarian_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._librarian_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._librarian_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_librarian_dashboard(show_default=False)
            content_frame = self._librarian_content_frame
        
        # Issue/Return frame
        ir_frame = tk.Frame(content_frame, bg='white', padx=20, pady=20)
        ir_frame.pack(fill='both', expand=True, pady=10)
        
        # Issue section
        issue_frame = tk.LabelFrame(ir_frame, text="Issue Book", padx=10, pady=10)
        issue_frame.pack(fill='x', pady=10)
        
        ttk.Label(issue_frame, text="Book ID:").grid(row=0, column=0, sticky='w', pady=5)
        book_id_entry = ttk.Entry(issue_frame, width=30)
        book_id_entry.grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(issue_frame, text="Member ID:").grid(row=1, column=0, sticky='w', pady=5)
        member_id_entry = ttk.Entry(issue_frame, width=30)
        member_id_entry.grid(row=1, column=1, pady=5, padx=5)
        
        def issue():
            book_id = book_id_entry.get().strip()
            member_id = member_id_entry.get().strip()
            
            if not book_id or not member_id:
                messagebox.showerror("Error", "Please enter both Book ID and Member ID")
                return
            
            transaction = self._inventory_manager.issue_book(book_id, member_id)
            if transaction:
                messagebox.showinfo("Success", "Book issued successfully!")
                book_id_entry.delete(0, 'end')
                member_id_entry.delete(0, 'end')
            else:
                messagebox.showerror("Error", "Failed to issue book")
        
        ttk.Button(issue_frame, text="Issue Book", command=issue).grid(row=2, column=1, pady=10)
        
        # Return section
        return_frame = tk.LabelFrame(ir_frame, text="Return Book", padx=10, pady=10)
        return_frame.pack(fill='x', pady=10)
        
        ttk.Label(return_frame, text="Book ID:").grid(row=0, column=0, sticky='w', pady=5)
        return_book_id_entry = ttk.Entry(return_frame, width=30)
        return_book_id_entry.grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(return_frame, text="Member ID:").grid(row=1, column=0, sticky='w', pady=5)
        return_member_id_entry = ttk.Entry(return_frame, width=30)
        return_member_id_entry.grid(row=1, column=1, pady=5, padx=5)
        
        def return_book():
            book_id = return_book_id_entry.get().strip()
            member_id = return_member_id_entry.get().strip()
            
            if not book_id or not member_id:
                messagebox.showerror("Error", "Please enter both Book ID and Member ID")
                return
            
            transaction = self._inventory_manager.return_book(book_id, member_id)
            if transaction:
                fine_msg = f" Fine: ${transaction.fine_amount:.2f}" if transaction.fine_amount > 0 else ""
                messagebox.showinfo("Success", f"Book returned successfully!{fine_msg}")
                return_book_id_entry.delete(0, 'end')
                return_member_id_entry.delete(0, 'end')
            else:
                messagebox.showerror("Error", "Failed to return book")
        
        ttk.Button(return_frame, text="Return Book", command=return_book).grid(row=2, column=1, pady=10)
    
    def _show_reports(self):
        """Show reports screen"""
        # Clear existing content in content frame
        if hasattr(self, '_librarian_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._librarian_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._librarian_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._librarian_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_librarian_dashboard(show_default=False)
            content_frame = self._librarian_content_frame
        
        reports_frame = tk.Frame(content_frame, bg='white', padx=20, pady=20)
        reports_frame.pack(fill='both', expand=True, pady=10)
        
        ttk.Label(reports_frame, text="Generate Reports", style='Heading.TLabel').pack(pady=10)
        
        def show_report(report_type):
            if report_type == "daily_issue":
                report = self._report_generator.generate_daily_issue_report()
            elif report_type == "daily_return":
                report = self._report_generator.generate_daily_return_report()
            elif report_type == "fine":
                report = self._report_generator.generate_fine_report()
            elif report_type == "inventory":
                report = self._report_generator.generate_inventory_report()
            else:
                return
            
            # Display report in new window
            report_window = tk.Toplevel(self._root)
            report_window.title(f"Report - {report_type}")
            report_window.geometry("800x600")
            
            text_widget = scrolledtext.ScrolledText(report_window, wrap=tk.WORD)
            text_widget.pack(fill='both', expand=True, padx=10, pady=10)
            
            import json
            text_widget.insert('1.0', json.dumps(report, indent=2, default=str))
            text_widget.config(state='disabled')
        
        buttons = [
            ("Daily Issue Report", lambda: show_report("daily_issue")),
            ("Daily Return Report", lambda: show_report("daily_return")),
            ("Fine Report", lambda: show_report("fine")),
            ("Inventory Report", lambda: show_report("inventory"))
        ]
        
        for text, command in buttons:
            ttk.Button(reports_frame, text=text, command=command, width=30).pack(pady=5)
    
    def _show_all_books(self):
        """Show all books for librarian"""
        # Clear existing content in content frame
        if hasattr(self, '_librarian_content_frame'):
            # Get nav frame (first child) to preserve it
            children = self._librarian_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            # Destroy all widgets except nav frame
            for widget in list(self._librarian_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._librarian_content_frame
        else:
            # If dashboard not initialized, initialize it
            self._show_librarian_dashboard(show_default=False)
            content_frame = self._librarian_content_frame
        
        # Similar to member book browse but with edit/delete options
        books = self._data_storage.get_all_books()
        
        # Debug: Check if books are retrieved
        if not books:
            # Show message if no books found
            no_books_label = tk.Label(
                content_frame, 
                text="No books found in database.\nPlease add books using 'Book Management'.",
                font=('Arial', 12),
                bg='#f0f0f0',
                fg='red'
            )
            no_books_label.pack(pady=50)
            return
        
        display_frame = tk.Frame(content_frame, bg='white')
        display_frame.pack(fill='both', expand=True, pady=10)
        
        # Add title
        title_label = ttk.Label(content_frame, text=f"All Books ({len(books)} total)", style='Heading.TLabel')
        title_label.pack(pady=5)
        
        tree = ttk.Treeview(
            display_frame,
            columns=('ID', 'Title', 'Author', 'Genre', 'Available', 'Total'),
            show='headings',
            height=20
        )
        
        for col in tree['columns']:
            tree.heading(col, text=col)
            tree.column(col, width=150)
        
        scrollbar = ttk.Scrollbar(display_frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Insert books into tree
        for book in books:
            try:
                tree.insert('', 'end', values=(
                    book.book_id,
                    book.title,
                    book.author,
                    book.genre,
                    book.available_copies,
                    book.total_copies
                ), tags=(book.book_id,))
            except Exception as e:
                print(f"Error inserting book {book.book_id}: {e}")
                continue
        
        def delete_selected():
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select a book")
                return
            
            item = tree.item(selection[0])
            book_id = item['values'][0]
            
            if messagebox.askyesno("Confirm", f"Delete book '{item['values'][1]}'?"):
                if self._inventory_manager.delete_book(book_id):
                    messagebox.showinfo("Success", "Book deleted")
                    self._show_all_books()
        
        # Buttons frame
        buttons_frame = tk.Frame(content_frame, bg='#f0f0f0')
        buttons_frame.pack(pady=10)
        
        def refresh_books():
            """Refresh the book list"""
            # Clear tree
            for item in tree.get_children():
                tree.delete(item)
            
            # Reload books
            books = self._data_storage.get_all_books()
            
            # Re-insert books
            for book in books:
                try:
                    tree.insert('', 'end', values=(
                        book.book_id,
                        book.title,
                        book.author,
                        book.genre,
                        book.available_copies,
                        book.total_copies
                    ), tags=(book.book_id,))
                except Exception as e:
                    print(f"Error inserting book {book.book_id}: {e}")
                    continue
            
            # Update title if it exists
            if 'title_label' in locals():
                title_label.config(text=f"All Books ({len(books)} total)")
        
        ttk.Button(buttons_frame, text="Refresh List", command=refresh_books).pack(side='left', padx=5)
        ttk.Button(buttons_frame, text="Delete Selected Book", command=delete_selected).pack(side='left', padx=5)
    
    def _show_overdue_members(self):
        """Show list of members with overdue books"""
        # Clear existing content in content frame
        if hasattr(self, '_librarian_content_frame'):
            children = self._librarian_content_frame.winfo_children()
            nav_frame = children[0] if children else None
            for widget in list(self._librarian_content_frame.winfo_children()):
                if widget != nav_frame:
                    widget.destroy()
            content_frame = self._librarian_content_frame
        else:
            self._show_librarian_dashboard(show_default=False)
            content_frame = self._librarian_content_frame
        
        # Get overdue members
        overdue_members = self._notification_manager.get_overdue_members_for_librarian()
        
        # Title
        title_label = tk.Label(
            content_frame,
            text="Members with Overdue Books",
            font=('Arial', 16, 'bold'),
            bg=self._current_theme['bg_primary'],
            fg=self._current_theme['fg_primary']
        )
        title_label.pack(pady=10)
        
        if overdue_members:
            # Treeview for overdue members
            tree = ttk.Treeview(
                content_frame,
                columns=('Member Name', 'Member ID', 'Overdue Count', 'Total Fine'),
                show='headings',
                height=15
            )
            
            tree.heading('Member Name', text='Member Name')
            tree.heading('Member ID', text='Member ID')
            tree.heading('Overdue Count', text='Overdue Books')
            tree.heading('Total Fine', text='Total Fine')
            
            tree.column('Member Name', width=200)
            tree.column('Member ID', width=150)
            tree.column('Overdue Count', width=150)
            tree.column('Total Fine', width=150)
            
            scrollbar = ttk.Scrollbar(content_frame, orient='vertical', command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)
            
            tree.pack(side='left', fill='both', expand=True, pady=10)
            scrollbar.pack(side='right', fill='y', pady=10)
            
            # Populate tree
            for member_data in overdue_members:
                tree.insert('', 'end', values=(
                    member_data['user_name'],
                    member_data['user_id'],
                    member_data['overdue_count'],
                    f"${member_data['total_fine']:.2f}"
                ), tags=(member_data['user_id'],))
            
            # Double-click to see details
            def show_member_details(event):
                selection = tree.selection()
                if selection:
                    item = tree.item(selection[0])
                    user_id = item['tags'][0]
                    member_data = next((m for m in overdue_members if m['user_id'] == user_id), None)
                    if member_data:
                        details_window = tk.Toplevel(self._root)
                        details_window.title(f"Overdue Details - {member_data['user_name']}")
                        details_window.geometry("600x400")
                        
                        details_text = f"Member: {member_data['user_name']}\n"
                        details_text += f"ID: {member_data['user_id']}\n"
                        details_text += f"Email: {member_data['user_email']}\n"
                        details_text += f"Total Overdue Books: {member_data['overdue_count']}\n"
                        details_text += f"Total Fine: ${member_data['total_fine']:.2f}\n\n"
                        details_text += "Overdue Books:\n"
                        details_text += "-" * 50 + "\n"
                        
                        for book_item in member_data['overdue_books']:
                            book = book_item['book']
                            days = book_item['days_overdue']
                            fine = book_item['fine']
                            details_text += f"\n• {book.title} by {book.author}\n"
                            details_text += f"  Days Overdue: {days}\n"
                            details_text += f"  Fine: ${fine:.2f}\n"
                        
                        text_widget = scrolledtext.ScrolledText(
                            details_window,
                            wrap=tk.WORD,
                            width=70,
                            height=20
                        )
                        text_widget.pack(fill='both', expand=True, padx=10, pady=10)
                        text_widget.insert('1.0', details_text)
                        text_widget.config(state='disabled')
            
            tree.bind('<Double-1>', show_member_details)
            
            info_label = tk.Label(
                content_frame,
                text="Double-click a member to see detailed overdue information",
                font=('Arial', 9, 'italic'),
                bg=self._current_theme['bg_primary'],
                fg=self._current_theme['fg_secondary']
            )
            info_label.pack(pady=5)
        else:
            no_overdue_label = tk.Label(
                content_frame,
                text="No members with overdue books",
                font=('Arial', 12),
                bg=self._current_theme['bg_primary'],
                fg=self._current_theme['fg_secondary']
            )
            no_overdue_label.pack(pady=50)
    
    def run(self):
        """Start the application"""
        self._root.mainloop()
        
        # Cleanup
        self._data_storage.close()

