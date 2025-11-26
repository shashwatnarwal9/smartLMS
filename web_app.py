"""
Smart Library Management System - Web Application
Flask-based web interface
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from utils.data_storage import DataStorage
from utils.authentication_manager import AuthenticationManager
from utils.logger import Logger
from utils.fine_calculator import FineCalculator
from utils.search_engine import SearchEngine
from managers.inventory_manager import InventoryManager
from managers.notification_manager import NotificationManager
from managers.report_generator import ReportGenerator
from managers.book_recommendation_engine import BookRecommendationEngine
from managers.request_manager import RequestManager
from managers.member_analytics import MemberAnalytics
from managers.gamification_helper import GamificationHelper
from utils.theme_manager import ThemeManager
from models.user import Member, Librarian
from models.book import Book
from models.transaction import IssueTransaction, ReturnTransaction
from models.request import BookRequest
from datetime import datetime
import json
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'smartlms_secret_key_2024'  # Change this in production

# Initialize components - Use same database file
DB_PATH = 'smartlms.db'
data_storage = DataStorage(DB_PATH)
logger = Logger()
fine_calculator = FineCalculator()
auth_manager = AuthenticationManager(data_storage)
inventory_manager = InventoryManager(data_storage, logger, fine_calculator)
notification_manager = NotificationManager(data_storage, logger)
report_generator = ReportGenerator(data_storage, inventory_manager, logger)
recommendation_engine = BookRecommendationEngine(data_storage, logger)
request_manager = RequestManager(data_storage, inventory_manager, logger)
member_analytics = MemberAnalytics(data_storage, inventory_manager, logger)
gamification_helper = GamificationHelper(data_storage, logger)
theme_manager = ThemeManager(data_storage, logger)

# Set up notification manager dependencies
notification_manager.set_inventory_manager(inventory_manager)
notification_manager.set_fine_calculator(fine_calculator)

# Configuration
UPLOAD_FOLDER = 'uploads/pdfs'
ALLOWED_EXTENSIONS = {'pdf'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_current_user():
    """Get current logged-in user"""
    if 'user_id' in session:
        try:
            user_data = data_storage.get_user(session['user_id'])
            if user_data:
                if user_data['role'] == 'Member':
                    member = Member(
                        user_data['user_id'],
                        user_data['name'],
                        user_data['email'],
                        user_data['password'],
                        user_data.get('membership_type', 'Standard')
                    )
                    member._borrowed_books = user_data.get('borrowed_books', [])
                    member._borrow_history = user_data.get('borrow_history', [])
                    member._favorite_genres = user_data.get('favorite_genres', [])
                    member._theme_preference = user_data.get('theme_preference')  # Restore theme preference
                    return member
                else:
                    librarian = Librarian(
                        user_data['user_id'],
                        user_data['name'],
                        user_data['email'],
                        user_data['password'],
                        user_data.get('employee_id'),
                        user_data.get('department', 'General')
                    )
                    librarian._theme_preference = user_data.get('theme_preference')  # Restore theme preference
                    return librarian
        except Exception as e:
            app.logger.error(f"Error getting current user: {e}")
            import traceback
            app.logger.error(traceback.format_exc())
            # Clear session on error
            session.clear()
    return None


@app.route('/')
def index():
    """Home page - redirect to login"""
    if 'user_id' in session:
        user = get_current_user()
        if isinstance(user, Member):
            return redirect(url_for('member_dashboard'))
        else:
            return redirect(url_for('librarian_dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        user_id = request.form.get('user_id', '').strip()
        password = request.form.get('password', '')
        
        if not user_id or not password:
            flash('Please enter both User ID and Password', 'error')
            return render_template('login.html')
        
        try:
            # Debug: Check if user exists
            user_data = data_storage.get_user(user_id)
            app.logger.info(f"Login attempt for user_id: {user_id}, user exists: {user_data is not None}")
            
            if not user_data:
                app.logger.warning(f"User {user_id} not found in database")
                flash('User ID not found. Please check your credentials or visit /init-data to initialize data.', 'error')
                return render_template('login.html')
            
            # Test authentication
            result = auth_manager.authenticate(user_id, password)
            app.logger.info(f"Authentication result for {user_id}: {result is not None}")
            
            if result:
                user, role = result
                session['user_id'] = user.user_id
                session['role'] = role
                session['user_name'] = user.name
                logger.log_login(user_id, role, True)
                app.logger.info(f"User {user_id} logged in successfully as {role}")
                
                if role == 'Member':
                    return redirect(url_for('member_dashboard'))
                else:
                    return redirect(url_for('librarian_dashboard'))
            else:
                logger.log_login(user_id, 'Unknown', False)
                app.logger.warning(f"Failed login attempt for user {user_id} - password mismatch")
                # Test password hash
                import hashlib
                test_hash = hashlib.sha256(password.encode()).hexdigest()
                stored_hash = user_data.get('password', '')[:20] if user_data.get('password') else 'N/A'
                app.logger.debug(f"Input hash: {test_hash[:20]}..., Stored hash: {stored_hash}...")
                flash('Invalid password. Please check your credentials. Try: admin/admin123 or member1/pass123', 'error')
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            app.logger.error(f"Login exception: {str(e)}")
            import traceback
            app.logger.error(traceback.format_exc())
            flash(f'Login error occurred: {str(e)}. Please try again or visit /init-data to reset.', 'error')
    
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    if request.method == 'POST':
        user_id = request.form.get('user_id', '').strip()
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        membership_type = request.form.get('membership_type', 'Standard')
        
        if not all([user_id, name, email, password]):
            flash('Please fill all required fields', 'error')
            return render_template('register.html')
        
        success = auth_manager.register_member(user_id, name, email, password, membership_type)
        if success:
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        else:
            flash('User ID already exists', 'error')
    
    return render_template('register.html')


@app.route('/logout')
def logout():
    """Logout"""
    session.clear()
    flash('Logged out successfully', 'info')
    return redirect(url_for('login'))


@app.route('/member/dashboard')
def member_dashboard():
    """Member dashboard"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    # Get member statistics
    stats = member_analytics.get_member_statistics(user.user_id)
    
    # Get badges
    badges = gamification_helper.get_badges_for_member(user.user_id)
    
    # Get notifications
    notifications = notification_manager.get_notifications_for_member(user.user_id)
    
    # Get recently viewed books (from borrow history)
    recently_viewed = []
    if user.borrow_history:
        for book_id in user.borrow_history[-5:]:  # Last 5 books
            book = data_storage.get_book(book_id)
            if book:
                recently_viewed.append(book)
    
    # Get theme
    theme_name = theme_manager.get_user_theme_preference(user.user_id)
    theme = theme_manager.get_theme(theme_name)
    
    return render_template('member_dashboard.html', 
                         user=user, 
                         stats=stats,
                         badges=badges,
                         notifications=notifications,
                         recently_viewed=recently_viewed,
                         theme=theme,
                         theme_name=theme_name)


@app.route('/member/books')
def member_books():
    """Member book browsing"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    search_query = request.args.get('search', '').strip()
    books = data_storage.get_all_books()
    
    if search_query:
        search_engine = SearchEngine(books)
        books = search_engine.search_all(search_query)
    
    return render_template('member_books.html', user=user, books=books, search_query=search_query)


@app.route('/member/my-books')
def member_my_books():
    """Member's borrowed books"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    # Get transactions
    transactions = data_storage.get_user_transactions(user.user_id, "Issue")
    borrowed_books = []
    
    for trans in transactions:
        if trans['book_id'] in user.borrowed_books and not trans.get('return_date'):
            book = data_storage.get_book(trans['book_id'])
            if book:
                due_date = datetime.fromisoformat(trans['due_date'])
                is_overdue = datetime.now() > due_date
                borrowed_books.append({
                    'book': book,
                    'transaction': trans,
                    'due_date': due_date,
                    'is_overdue': is_overdue
                })
    
    return render_template('member_my_books.html', user=user, borrowed_books=borrowed_books)


@app.route('/member/recommendations')
def member_recommendations():
    """Book recommendations for member with strategy selection"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    # Get strategy from query parameter
    strategy = request.args.get('strategy', 'hybrid')
    if strategy not in ['hybrid', 'popularity', 'genre', 'recent']:
        strategy = 'hybrid'
    
    books = data_storage.get_all_books()
    recommendations = recommendation_engine.recommend(user, books, strategy=strategy, limit=10)
    
    # Get theme
    theme_name = theme_manager.get_user_theme_preference(user.user_id)
    theme = theme_manager.get_theme(theme_name)
    
    return render_template('member_recommendations.html', 
                         user=user, 
                         recommendations=recommendations,
                         strategy=strategy,
                         theme=theme,
                         theme_name=theme_name)


@app.route('/member/request-book/<book_id>', methods=['POST'])
def member_request_book(book_id):
    """Request a book (new request system)"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    request_obj = request_manager.create_request(book_id, user.user_id)
    if request_obj:
        flash('Book request submitted successfully! Admin will review your request.', 'success')
    else:
        flash('Failed to submit request. You may already have a pending request or already have this book.', 'error')
    
    return redirect(url_for('member_books'))


@app.route('/member/my-requests')
def member_my_requests():
    """Member's book requests"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    requests = request_manager.get_user_requests(user.user_id)
    # Get book details for each request
    request_details = []
    for req in requests:
        book = data_storage.get_book(req['book_id'])
        if book:
            request_details.append({
                'request': req,
                'book': book
            })
    
    theme_name = theme_manager.get_user_theme_preference(user.user_id)
    theme = theme_manager.get_theme(theme_name)
    
    return render_template('member_requests.html', 
                         user=user, 
                         requests=request_details,
                         theme=theme,
                         theme_name=theme_name)


@app.route('/member/return/<book_id>', methods=['POST'])
def member_return_book(book_id):
    """Return a book"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    transaction = inventory_manager.return_book(book_id, user.user_id)
    if transaction:
        fine_msg = f" Fine: ${transaction.fine_amount:.2f}" if transaction.fine_amount > 0 else ""
        flash(f'Book returned successfully!{fine_msg}', 'success')
    else:
        flash('Failed to return book.', 'error')
    
    return redirect(url_for('member_my_books'))


@app.route('/librarian/dashboard')
def librarian_dashboard():
    """Librarian dashboard with tracking"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    # Get statistics
    total_books = len(data_storage.get_all_books())
    total_members = len(data_storage.get_all_users('Member'))
    total_transactions = len(data_storage.get_all_transactions())
    pending_requests = len(request_manager.get_pending_requests())
    
    # Get overdue books
    overdue_books = inventory_manager.get_overdue_books()
    total_fines = sum(item['fine'] for item in overdue_books)
    
    # Get recent transactions
    recent_transactions = data_storage.get_all_transactions()[:10]
    
    # Get books with low availability
    all_books = data_storage.get_all_books()
    low_availability = [b for b in all_books if b.available_copies == 0]
    
    return render_template('librarian_dashboard.html', user=user, 
                         total_books=total_books, total_members=total_members, 
                         total_transactions=total_transactions,
                         pending_requests=pending_requests,
                         overdue_count=len(overdue_books),
                         total_fines=total_fines,
                         recent_transactions=recent_transactions,
                         low_availability=low_availability)


@app.route('/librarian/books')
def librarian_books():
    """View all books"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    books = data_storage.get_all_books()
    return render_template('librarian_books.html', user=user, books=books)


@app.route('/librarian/book-management', methods=['GET', 'POST'])
def librarian_book_management():
    """Book management with PDF upload"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        book_id = request.form.get('book_id', '').strip()
        title = request.form.get('title', '').strip()
        author = request.form.get('author', '').strip()
        isbn = request.form.get('isbn', '').strip()
        genre = request.form.get('genre', '').strip()
        year = request.form.get('year', '2024')
        copies = request.form.get('copies', '1')
        description = request.form.get('description', '').strip()
        
        if not all([book_id, title, author]):
            flash('Please fill required fields (ID, Title, Author)', 'error')
        else:
            try:
                book = Book(book_id, title, author, isbn, genre, int(year), int(copies), int(copies), description)
                
                # Handle PDF upload
                pdf_file = request.files.get('pdf_file')
                pdf_path = None
                
                if pdf_file and pdf_file.filename:
                    if allowed_file(pdf_file.filename):
                        filename = secure_filename(f"{book_id}_{pdf_file.filename}")
                        pdf_path = os.path.join(UPLOAD_FOLDER, filename)
                        pdf_file.save(pdf_path)
                        pdf_path = pdf_path.replace('\\', '/')  # Normalize path
                    else:
                        flash('Invalid file type. Only PDF files are allowed.', 'error')
                        return redirect(url_for('librarian_book_management'))
                
                if inventory_manager.add_book(book):
                    if pdf_path:
                        data_storage.update_book_pdf(book_id, pdf_path)
                    flash('Book added successfully!', 'success')
                else:
                    flash('Failed to add book', 'error')
            except ValueError:
                flash('Invalid year or copies value', 'error')
            except Exception as e:
                flash(f'Error: {str(e)}', 'error')
        
        return redirect(url_for('librarian_book_management'))
    
    return render_template('librarian_book_management.html', user=user)


@app.route('/librarian/upload-pdf/<book_id>', methods=['POST'])
def librarian_upload_pdf(book_id):
    """Upload PDF for existing book"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        flash('Unauthorized access', 'error')
        return redirect(url_for('login'))
    
    try:
        pdf_file = request.files.get('pdf_file')
        
        if not pdf_file:
            flash('No file provided', 'error')
            return redirect(url_for('librarian_books'))
        
        if not pdf_file.filename:
            flash('No file selected', 'error')
            return redirect(url_for('librarian_books'))
        
        if not allowed_file(pdf_file.filename):
            flash('Invalid file type. Only PDF files are allowed.', 'error')
            return redirect(url_for('librarian_books'))
        
        # Check if book exists
        book = data_storage.get_book(book_id)
        if not book:
            flash('Book not found', 'error')
            return redirect(url_for('librarian_books'))
        
        # Create secure filename
        filename = secure_filename(f"{book_id}_{pdf_file.filename}")
        
        # Ensure directory exists
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        
        # Get absolute path for saving
        pdf_path = os.path.abspath(os.path.join(UPLOAD_FOLDER, filename))
        
        # Save the file
        pdf_file.save(pdf_path)
        
        # Verify file was saved
        if not os.path.exists(pdf_path):
            flash('Failed to save PDF file', 'error')
            app.logger.error(f"PDF file not saved: {pdf_path}")
            return redirect(url_for('librarian_books'))
        
        # Normalize path for database (use relative path)
        pdf_path_normalized = os.path.join(UPLOAD_FOLDER, filename).replace('\\', '/')
        
        # Update database
        if data_storage.update_book_pdf(book_id, pdf_path_normalized):
            flash(f'PDF uploaded successfully for {book.title}!', 'success')
            app.logger.info(f"PDF uploaded: {pdf_path_normalized} for book {book_id}")
        else:
            flash('Failed to update PDF in database', 'error')
            app.logger.error(f"Failed to update PDF for book {book_id}")
            
    except Exception as e:
        flash(f'Error uploading PDF: {str(e)}', 'error')
        app.logger.error(f"PDF upload error: {str(e)}", exc_info=True)
    
    return redirect(url_for('librarian_books'))


@app.route('/librarian/requests')
def librarian_requests():
    """Manage book requests"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    status_filter = request.args.get('status', 'Pending')
    all_requests = request_manager.get_all_requests(status_filter if status_filter != 'All' else None)
    
    # Get book and user details for each request
    request_details = []
    for req in all_requests:
        book = data_storage.get_book(req['book_id'])
        user_data = data_storage.get_user(req['user_id'])
        if book and user_data:
            request_details.append({
                'request': req,
                'book': book,
                'user': user_data
            })
    
    return render_template('librarian_requests.html', user=user, requests=request_details, status_filter=status_filter)


@app.route('/librarian/approve-request/<request_id>', methods=['POST'])
def librarian_approve_request(request_id):
    """Approve a book request"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    if request_manager.approve_request(request_id, user.user_id):
        flash('Request approved and book issued successfully!', 'success')
    else:
        flash('Failed to approve request', 'error')
    
    return redirect(url_for('librarian_requests'))


@app.route('/librarian/reject-request/<request_id>', methods=['POST'])
def librarian_reject_request(request_id):
    """Reject a book request"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    reason = request.form.get('reason', '').strip()
    if request_manager.reject_request(request_id, reason):
        flash('Request rejected', 'info')
    else:
        flash('Failed to reject request', 'error')
    
    return redirect(url_for('librarian_requests'))


@app.route('/download-pdf/<book_id>')
def download_pdf(book_id):
    """Download book PDF"""
    try:
        pdf_path = data_storage.get_book_pdf(book_id)
        if not pdf_path:
            flash('PDF not found for this book', 'error')
            return redirect(request.referrer or url_for('index'))
        
        # Handle both absolute and relative paths
        if not os.path.isabs(pdf_path):
            pdf_path = os.path.join(os.getcwd(), pdf_path)
        
        if os.path.exists(pdf_path):
            return send_file(pdf_path, as_attachment=True, download_name=os.path.basename(pdf_path))
        else:
            app.logger.error(f"PDF file not found: {pdf_path}")
            flash('PDF file not found on server', 'error')
            return redirect(request.referrer or url_for('index'))
    except Exception as e:
        app.logger.error(f"Error downloading PDF: {str(e)}", exc_info=True)
        flash(f'Error downloading PDF: {str(e)}', 'error')
        return redirect(request.referrer or url_for('index'))


@app.route('/member/notifications')
def member_notifications():
    """Member notifications page"""
    user = get_current_user()
    if not user or not isinstance(user, Member):
        return redirect(url_for('login'))
    
    notifications = notification_manager.get_notifications_for_member(user.user_id)
    
    theme_name = theme_manager.get_user_theme_preference(user.user_id)
    theme = theme_manager.get_theme(theme_name)
    
    return render_template('member_notifications.html', 
                         user=user, 
                         notifications=notifications,
                         theme=theme,
                         theme_name=theme_name)


@app.route('/librarian/overdue-members')
def librarian_overdue_members():
    """View members with overdue books"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    overdue_members = notification_manager.get_overdue_members_for_librarian()
    
    theme_name = theme_manager.get_user_theme_preference(user.user_id)
    theme = theme_manager.get_theme(theme_name)
    
    return render_template('librarian_overdue_members.html', 
                         user=user, 
                         overdue_members=overdue_members,
                         theme=theme,
                         theme_name=theme_name)


@app.route('/toggle-theme', methods=['POST'])
def toggle_theme():
    """Toggle theme for current user"""
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Not logged in'}), 401
    
    current_theme = theme_manager.get_user_theme_preference(user.user_id)
    new_theme = 'dark' if current_theme == 'light' else 'light'
    
    if theme_manager.set_theme(new_theme, user.user_id):
        return jsonify({'success': True, 'theme': new_theme})
    else:
        return jsonify({'error': 'Failed to update theme'}), 500


@app.route('/librarian/issue-return', methods=['GET', 'POST'])
def librarian_issue_return():
    """Issue/Return management"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        action = request.form.get('action')
        book_id = request.form.get('book_id', '').strip()
        member_id = request.form.get('member_id', '').strip()
        
        if not book_id or not member_id:
            flash('Please enter both Book ID and Member ID', 'error')
        elif action == 'issue':
            transaction = inventory_manager.issue_book(book_id, member_id)
            if transaction:
                flash('Book issued successfully!', 'success')
            else:
                flash('Failed to issue book', 'error')
        elif action == 'return':
            transaction = inventory_manager.return_book(book_id, member_id)
            if transaction:
                fine_msg = f" Fine: ${transaction.fine_amount:.2f}" if transaction.fine_amount > 0 else ""
                flash(f'Book returned successfully!{fine_msg}', 'success')
            else:
                flash('Failed to return book', 'error')
        
        return redirect(url_for('librarian_issue_return'))
    
    return render_template('librarian_issue_return.html', user=user)


@app.route('/librarian/reports')
def librarian_reports():
    """Reports page"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    report_type = request.args.get('type', '')
    report = None
    
    if report_type == 'daily_issue':
        report = report_generator.generate_daily_issue_report()
    elif report_type == 'daily_return':
        report = report_generator.generate_daily_return_report()
    elif report_type == 'fine':
        report = report_generator.generate_fine_report()
    elif report_type == 'inventory':
        report = report_generator.generate_inventory_report()
    
    return render_template('librarian_reports.html', user=user, report=report, report_type=report_type)


@app.route('/librarian/delete-book/<book_id>', methods=['POST'])
def librarian_delete_book(book_id):
    """Delete a book"""
    user = get_current_user()
    if not user or not isinstance(user, Librarian):
        return redirect(url_for('login'))
    
    if inventory_manager.delete_book(book_id):
        flash('Book deleted successfully', 'success')
    else:
        flash('Failed to delete book', 'error')
    
    return redirect(url_for('librarian_books'))


@app.route('/init-data', methods=['GET', 'POST'])
def init_data():
    """Initialize or reinitialize sample data (for testing)"""
    from main import initialize_sample_data
    import os
    
    try:
        # Delete existing database to force reinitialization
        db_path = 'smartlms.db'
        if os.path.exists(db_path):
            os.remove(db_path)
            app.logger.info("Deleted existing database")
        
        initialize_sample_data()
        # Refresh the web app's database connection to see the new data
        data_storage.refresh_connection()
        flash('Sample data initialized successfully! You can now login with: admin/admin123 or member1/pass123', 'success')
        return redirect(url_for('login'))
    except Exception as e:
        import traceback
        error_msg = f'Error initializing data: {str(e)}\n{traceback.format_exc()}'
        app.logger.error(error_msg)
        flash(f'Error initializing data: {str(e)}', 'error')
        return redirect(url_for('login'))


if __name__ == '__main__':
    # Initialize sample data
    from main import initialize_sample_data
    try:
        initialize_sample_data()
        # Refresh the web app's database connection to see the new data
        data_storage.refresh_connection()
        print("\n" + "="*60)
        print("Smart Library Management System - Web Application")
        print("="*60)
        print("Sample data initialized successfully!")
        print("Server starting on http://127.0.0.1:5000")
        print("Open your browser and navigate to the URL above")
        print("\nDefault Login Credentials:")
        print("  Librarian: admin / admin123")
        print("  Member: member1 / pass123")
        print("="*60 + "\n")
    except Exception as e:
        print(f"Warning: Error initializing sample data: {e}")
        print("You can reinitialize data by visiting /init-data")
        print("Server starting on http://127.0.0.1:5000\n")
    
    app.run(debug=True, host='127.0.0.1', port=5000)

