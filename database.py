import os
import sqlite3
import setup_db

DB_FILE = "cms.db"


# Ensures cms.db exists and opens a row-factory SQLite connection.
def get_connection():
    if not os.path.exists(DB_FILE):
        setup_db.setup_database()
    conn = sqlite3.connect(DB_FILE, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


# Runs a SELECT query returning all rows as dictionaries.
def fetch_all(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
        rows = []
        for row in cur.fetchall():
            rows.append(dict(row))
        return rows
    finally:
        conn.close()


# Runs a SELECT query returning a single row dictionary or None.
def fetch_one(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# Runs an INSERT, UPDATE, or DELETE statement and returns lastrowid.
def execute_write(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# Finds a user row by email address.
def get_user_by_email(email):
    return fetch_one("SELECT * FROM users WHERE email = ?;", (email,))


# Finds a user row by user ID.
def get_user_by_id(user_id):
    return fetch_one("SELECT * FROM users WHERE id = ?;", (user_id,))


# Inserts a new customer account into users.
def create_user(name, email, phone, address, password_hash, role, created_at):
    sql = "INSERT INTO users (name, email, phone, address, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?, ?);"
    return execute_write(sql, (name, email, phone, address, password_hash, role, created_at))


# Updates a user's phone number and address.
def update_user_profile(user_id, phone, address):
    execute_write("UPDATE users SET phone = ?, address = ? WHERE id = ?;", (phone, address, user_id))


# Updates a user's hashed password.
def update_user_password(user_id, new_hash):
    execute_write("UPDATE users SET password_hash = ? WHERE id = ?;", (new_hash, user_id))


# Returns all food packages ordered by availability and name.
def get_all_packages():
    return fetch_all("SELECT * FROM packages ORDER BY is_available DESC, id DESC;")


# Returns only available food packages for customer booking.
def get_available_packages():
    return fetch_all("SELECT * FROM packages WHERE is_available = 1 ORDER BY category, price_per_plate;")


# Filters available packages by category, price range, and keyword.
def search_packages(category, min_price, max_price, keyword):
    sql = "SELECT * FROM packages WHERE is_available = 1 "
    params = []
    if category and category != "All":
        sql += "AND category = ? "
        params.append(category)
    if min_price is not None:
        sql += "AND price_per_plate >= ? "
        params.append(min_price)
    if max_price is not None:
        sql += "AND price_per_plate <= ? "
        params.append(max_price)
    if keyword:
        sql += "AND (name LIKE ? OR items LIKE ?) "
        like_val = "%" + keyword + "%"
        params.extend([like_val, like_val])
    sql += "ORDER BY price_per_plate ASC;"
    return fetch_all(sql, tuple(params))


# Finds a single package by ID.
def get_package_by_id(package_id):
    return fetch_one("SELECT * FROM packages WHERE id = ?;", (package_id,))


# Inserts a new catering package.
def insert_package(name, category, items, price, is_available):
    sql = "INSERT INTO packages (name, category, items, price_per_plate, is_available) VALUES (?, ?, ?, ?, ?);"
    return execute_write(sql, (name, category, items, price, is_available))


# Updates an existing catering package.
def update_package(pkg_id, name, category, items, price, is_available):
    sql = "UPDATE packages SET name = ?, category = ?, items = ?, price_per_plate = ?, is_available = ? WHERE id = ?;"
    execute_write(sql, (name, category, items, price, is_available, pkg_id))


# Deletes a package by ID if not referenced by bookings.
def delete_package(pkg_id):
    execute_write("DELETE FROM packages WHERE id = ?;", (pkg_id,))


# Checks whether a package is linked to any existing bookings.
def count_bookings_for_package(pkg_id):
    row = fetch_one("SELECT COUNT(*) AS cnt FROM bookings WHERE package_id = ?;", (pkg_id,))
    return row["cnt"] if row else 0


# Checks if a Confirmed booking already exists for the date and time slot.
def has_confirmed_slot(event_date, time_slot, exclude_booking_id=0):
    sql = "SELECT COUNT(*) AS cnt FROM bookings WHERE event_date = ? AND time_slot = ? AND status = 'Confirmed' AND id != ?;"
    row = fetch_one(sql, (event_date, time_slot, exclude_booking_id))
    return row["cnt"] > 0 if row else False


# Generates the next sequential BK-XXXX booking code.
def next_booking_code():
    row = fetch_one("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM bookings;")
    num = row["next_id"] if row else 1
    return "BK-" + str(num).zfill(4)


# Inserts a new booking record and returns its ID.
def insert_booking(data):
    sql = """INSERT INTO bookings (booking_code, user_id, package_id, event_type, event_date,
             time_slot, venue, guest_count, addons_text, addons_cost, subtotal, service_charge,
             gst, grand_total, special_instructions, status, admin_remarks)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"""
    return execute_write(sql, data)


# Returns all bookings for one customer joined with package info.
def get_bookings_by_user(user_id):
    sql = """SELECT b.*, p.name AS package_name, p.price_per_plate
             FROM bookings b JOIN packages p ON b.package_id = p.id
             WHERE b.user_id = ? ORDER BY b.id DESC;"""
    return fetch_all(sql, (user_id,))


# Returns all bookings for admin view joined with customer and package info.
def get_all_bookings():
    sql = """SELECT b.*, u.name AS customer_name, u.phone AS customer_phone,
             u.email AS customer_email, p.name AS package_name, p.price_per_plate
             FROM bookings b
             JOIN users u ON b.user_id = u.id
             JOIN packages p ON b.package_id = p.id
             ORDER BY b.id DESC;"""
    return fetch_all(sql)


# Returns one booking with full customer and package details.
def get_booking_detail(booking_id):
    sql = """SELECT b.*, u.name AS customer_name, u.phone AS customer_phone,
             u.email AS customer_email, u.address AS customer_address,
             p.name AS package_name, p.category AS package_category,
             p.items AS package_items, p.price_per_plate
             FROM bookings b
             JOIN users u ON b.user_id = u.id
             JOIN packages p ON b.package_id = p.id
             WHERE b.id = ?;"""
    return fetch_one(sql, (booking_id,))


# Updates booking status and admin remarks.
def update_booking_status(booking_id, new_status, remarks):
    execute_write("UPDATE bookings SET status = ?, admin_remarks = ? WHERE id = ?;", (new_status, remarks, booking_id))


# Returns Confirmed bookings for staff and inventory allocation.
def get_confirmed_bookings():
    sql = """SELECT b.*, u.name AS customer_name, p.name AS package_name
             FROM bookings b
             JOIN users u ON b.user_id = u.id
             JOIN packages p ON b.package_id = p.id
             WHERE b.status = 'Confirmed' ORDER BY b.event_date ASC;"""
    return fetch_all(sql)


# Returns all active staff members.
def get_all_staff():
    return fetch_all("SELECT * FROM staff ORDER BY role, name;")


# Returns all inventory items.
def get_all_inventory():
    return fetch_all("SELECT * FROM inventory ORDER BY category, item_name;")


# Finds a single inventory item by ID.
def get_inventory_by_id(inv_id):
    return fetch_one("SELECT * FROM inventory WHERE id = ?;", (inv_id,))


# Checks if a staff member is already assigned to any booking on a given date.
def is_staff_busy_on_date(staff_id, event_date):
    sql = """SELECT COUNT(*) AS cnt FROM booking_staff bs
             JOIN bookings b ON bs.booking_id = b.id
             WHERE bs.staff_id = ? AND b.event_date = ? AND b.status != 'Cancelled';"""
    row = fetch_one(sql, (staff_id, event_date))
    return row["cnt"] > 0 if row else False


# Checks if a staff member is already assigned to the specified booking.
def is_staff_assigned_to_booking(booking_id, staff_id):
    row = fetch_one("SELECT COUNT(*) AS cnt FROM booking_staff WHERE booking_id = ? AND staff_id = ?;", (booking_id, staff_id))
    return row["cnt"] > 0 if row else False


# Assigns a staff member to a confirmed booking.
def insert_booking_staff(booking_id, staff_id, duty_note):
    execute_write("INSERT INTO booking_staff (booking_id, staff_id, duty_note) VALUES (?, ?, ?);", (booking_id, staff_id, duty_note))


# Returns all staff assigned to a specific booking.
def get_staff_for_booking(booking_id):
    sql = """SELECT bs.id, s.name, s.role, s.phone, bs.duty_note
             FROM booking_staff bs JOIN staff s ON bs.staff_id = s.id
             WHERE bs.booking_id = ? ORDER BY s.role, s.name;"""
    return fetch_all(sql, (booking_id,))


# Assigns equipment quantity to a booking and deducts available stock.
def allocate_inventory(booking_id, inv_id, qty):
    conn = get_connection()
    try:
        conn.execute("UPDATE inventory SET available_qty = available_qty - ? WHERE id = ?;", (qty, inv_id))
        conn.execute("INSERT INTO booking_inventory (booking_id, inventory_id, quantity) VALUES (?, ?, ?);", (booking_id, inv_id, qty))
        conn.commit()
    finally:
        conn.close()


# Returns all inventory equipment allocated to a booking.
def get_inventory_for_booking(booking_id):
    sql = """SELECT bi.id, i.item_name, i.category, bi.quantity, i.unit
             FROM booking_inventory bi JOIN inventory i ON bi.inventory_id = i.id
             WHERE bi.booking_id = ? ORDER BY i.item_name;"""
    return fetch_all(sql, (booking_id,))


# Returns all staff and inventory allocations across confirmed bookings.
def get_all_allocations():
    staff_rows = fetch_all("""SELECT b.booking_code, b.event_date, b.event_type, s.name AS staff_name,
        s.role, bs.duty_note FROM booking_staff bs
        JOIN bookings b ON bs.booking_id = b.id JOIN staff s ON bs.staff_id = s.id
        ORDER BY b.event_date ASC;""")
    inv_rows = fetch_all("""SELECT b.booking_code, b.event_date, b.event_type, i.item_name,
        bi.quantity, i.unit FROM booking_inventory bi
        JOIN bookings b ON bi.booking_id = b.id JOIN inventory i ON bi.inventory_id = i.id
        ORDER BY b.event_date ASC;""")
    return staff_rows, inv_rows


# Finds an existing invoice for a booking ID.
def get_invoice_by_booking(booking_id):
    return fetch_one("SELECT * FROM invoices WHERE booking_id = ?;", (booking_id,))


# Generates and stores a new invoice record for a booking.
def create_invoice(booking_id, issued_date, total_amount):
    row = fetch_one("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM invoices;")
    num = row["next_id"] if row else 1
    code = "INV-" + str(num).zfill(4)
    execute_write("INSERT INTO invoices (invoice_code, booking_id, issued_date, total_amount) VALUES (?, ?, ?, ?);",
                  (code, booking_id, issued_date, total_amount))
    return get_invoice_by_booking(booking_id)


# Returns all Confirmed and Completed bookings with invoice codes.
def get_billable_bookings():
    sql = """SELECT b.*, u.name AS customer_name, p.name AS package_name,
             COALESCE(i.invoice_code, 'Not Issued') AS invoice_code
             FROM bookings b
             JOIN users u ON b.user_id = u.id
             JOIN packages p ON b.package_id = p.id
             LEFT JOIN invoices i ON b.id = i.booking_id
             WHERE b.status IN ('Confirmed', 'Completed') ORDER BY b.id DESC;"""
    return fetch_all(sql)


# Returns feedback for a specific booking ID if submitted.
def get_feedback_by_booking(booking_id):
    return fetch_one("SELECT * FROM feedback WHERE booking_id = ?;", (booking_id,))


# Inserts a new customer feedback record.
def insert_feedback(booking_id, user_id, rating, comment, created_at):
    sql = "INSERT INTO feedback (booking_id, user_id, rating, comment, created_at) VALUES (?, ?, ?, ?, ?);"
    execute_write(sql, (booking_id, user_id, rating, comment, created_at))


# Returns all feedback reviews with booking and customer details.
def get_all_feedback():
    sql = """SELECT f.*, b.booking_code, b.event_type, b.event_date, u.name AS customer_name
             FROM feedback f
             JOIN bookings b ON f.booking_id = b.id
             JOIN users u ON f.user_id = u.id
             ORDER BY f.id DESC;"""
    return fetch_all(sql)


# Returns admin dashboard summary counts and revenue from completed bookings.
def get_dashboard_stats():
    total = fetch_one("SELECT COUNT(*) AS cnt FROM bookings;")["cnt"]
    pending = fetch_one("SELECT COUNT(*) AS cnt FROM bookings WHERE status = 'Pending';")["cnt"]
    confirmed = fetch_one("SELECT COUNT(*) AS cnt FROM bookings WHERE status = 'Confirmed';")["cnt"]
    rev = fetch_one("SELECT COALESCE(SUM(grand_total), 0) AS total FROM bookings WHERE status = 'Completed';")["total"]
    return {"total": total, "pending": pending, "confirmed": confirmed, "revenue": rev}
