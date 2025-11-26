# New Features Added

## 1. PDF Upload System
- **Admin can upload PDFs** when adding books
- **PDFs are stored** in `uploads/pdfs/` directory
- **Users can download PDFs** directly from the book page
- **PDF path is stored** in the database for each book
- **Maximum file size**: 16MB

## 2. Request-Based Book Issue System
- **Users submit requests** instead of directly issuing books
- **Admin reviews requests** and can approve or reject
- **Request status tracking**: Pending, Approved, Rejected, Completed
- **Users can view** their request status
- **Automatic book issue** when admin approves

## 3. Admin Tracking Dashboard
- **Real-time statistics**:
  - Total books, members, transactions
  - Pending requests count
  - Overdue books count
  - Total fines amount
- **Low stock alerts** for out-of-stock books
- **Recent transactions** display
- **Quick access** to all management features

## 4. Request Management Interface
- **Admin can filter requests** by status (All, Pending, Approved, Rejected)
- **Approve/Reject buttons** for each pending request
- **Rejection reason** can be provided
- **Request details** including book, member, and dates

## 5. Enhanced Book Management
- **PDF upload** during book creation
- **PDF upload** for existing books
- **PDF download** link for users
- **Visual indicators** for books with PDFs

## How to Use

### For Members:
1. **Browse Books** - View all available books
2. **Request Book** - Click "Request Book" button (instead of direct issue)
3. **View My Requests** - Check status of your requests
4. **Download PDFs** - If available, download book PDFs

### For Admin:
1. **Upload PDFs** - When adding books or via "Upload PDF" button
2. **Manage Requests** - Go to "Manage Requests" to approve/reject
3. **Track Everything** - Dashboard shows all key metrics
4. **Monitor Fines** - View overdue books and fines in dashboard

## Database Changes
- New `requests` table added
- `books` table now includes `pdf_path` column
- All existing data is preserved

