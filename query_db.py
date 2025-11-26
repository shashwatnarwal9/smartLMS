"""Quick script to query SQLite database"""
import sqlite3

conn = sqlite3.connect('smartlms.db')
cursor = conn.cursor()

print("=" * 80)
print("DATABASE TABLES")
print("=" * 80)
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
for table in tables:
    print(f"  - {table[0]}")

print("\n" + "=" * 80)
print("USERS TABLE")
print("=" * 80)
cursor.execute("SELECT user_id, name, email, role, created_at FROM users")
rows = cursor.fetchall()
print(f"{'User ID':<15} {'Name':<20} {'Email':<30} {'Role':<10} {'Created At':<20}")
print("-" * 80)
for row in rows:
    print(f"{row[0]:<15} {row[1]:<20} {row[2]:<30} {row[3]:<10} {row[4][:19] if row[4] else 'N/A':<20}")
print(f"\nTotal users: {len(rows)}")

print("\n" + "=" * 80)
print("BOOKS TABLE (first 15 rows)")
print("=" * 80)
cursor.execute("SELECT book_id, title, author, genre, available_copies, total_copies FROM books LIMIT 15")
rows = cursor.fetchall()
print(f"{'Book ID':<10} {'Title':<35} {'Author':<25} {'Genre':<20} {'Avail':<8} {'Total':<8}")
print("-" * 100)
for row in rows:
    title = row[1][:34] if len(row[1]) > 34 else row[1]
    author = row[2][:24] if len(row[2]) > 24 else row[2]
    genre = row[3][:19] if row[3] and len(row[3]) > 19 else (row[3] or 'N/A')
    print(f"{row[0]:<10} {title:<35} {author:<25} {genre:<20} {row[4]:<8} {row[5]:<8}")

cursor.execute("SELECT COUNT(*) FROM books")
total = cursor.fetchone()[0]
print(f"\nTotal books: {total}")

print("\n" + "=" * 80)
print("TRANSACTIONS TABLE (last 15 transactions)")
print("=" * 80)
cursor.execute("SELECT transaction_id, book_id, user_id, transaction_type, transaction_date, status FROM transactions ORDER BY transaction_date DESC LIMIT 15")
rows = cursor.fetchall()
print(f"{'Transaction ID':<25} {'Book ID':<10} {'User ID':<15} {'Type':<10} {'Date':<20} {'Status':<10}")
print("-" * 100)
for row in rows:
    trans_id = row[0][:24] if len(row[0]) > 24 else row[0]
    date = row[4][:19] if row[4] else 'N/A'
    print(f"{trans_id:<25} {row[1]:<10} {row[2]:<15} {row[3]:<10} {date:<20} {row[5]:<10}")

cursor.execute("SELECT COUNT(*) FROM transactions")
total = cursor.fetchone()[0]
print(f"\nTotal transactions: {total}")

print("\n" + "=" * 80)
print("REQUESTS TABLE")
print("=" * 80)
cursor.execute("SELECT request_id, book_id, user_id, status, request_date FROM requests ORDER BY request_date DESC LIMIT 10")
rows = cursor.fetchall()
if rows:
    print(f"{'Request ID':<30} {'Book ID':<10} {'User ID':<15} {'Status':<15} {'Date':<20}")
    print("-" * 100)
    for row in rows:
        req_id = row[0][:29] if len(row[0]) > 29 else row[0]
        date = row[4][:19] if row[4] else 'N/A'
        print(f"{req_id:<30} {row[1]:<10} {row[2]:<15} {row[3]:<15} {date:<20}")
    cursor.execute("SELECT COUNT(*) FROM requests")
    total = cursor.fetchone()[0]
    print(f"\nTotal requests: {total}")
else:
    print("No requests found")

conn.close()

