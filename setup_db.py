import hashlib
import sqlite3

DB_FILE = "cms.db"


# Returns SHA-256 hex digest for a plaintext password.
def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# Creates users and packages tables with constraints.
def create_core_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL,
            address TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'customer')),
            created_at TEXT NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN ('Veg', 'Non-Veg', 'Custom')),
            items TEXT NOT NULL,
            price_per_plate REAL NOT NULL CHECK (price_per_plate >= 0),
            is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1))
        );
    """)


# Creates bookings, staff, and inventory tables with constraints.
def create_booking_and_resource_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_code TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            package_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            event_date TEXT NOT NULL,
            time_slot TEXT NOT NULL CHECK (time_slot IN ('Lunch', 'Dinner')),
            venue TEXT NOT NULL,
            guest_count INTEGER NOT NULL CHECK (guest_count >= 20),
            addons_text TEXT NOT NULL DEFAULT 'None',
            addons_cost REAL NOT NULL DEFAULT 0 CHECK (addons_cost >= 0),
            subtotal REAL NOT NULL CHECK (subtotal >= 0),
            service_charge REAL NOT NULL CHECK (service_charge >= 0),
            gst REAL NOT NULL CHECK (gst >= 0),
            grand_total REAL NOT NULL CHECK (grand_total >= 0),
            special_instructions TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL CHECK (status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
            admin_remarks TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (package_id) REFERENCES packages(id)
        );
    """)


# Creates staff and inventory tables.
def create_resource_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            phone TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active'
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            total_qty INTEGER NOT NULL CHECK (total_qty >= 0),
            available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
            unit TEXT NOT NULL
        );
    """)


# Creates booking_staff and booking_inventory junction allocation tables.
def create_junction_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS booking_staff (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            staff_id INTEGER NOT NULL,
            duty_note TEXT NOT NULL DEFAULT '',
            UNIQUE (booking_id, staff_id),
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (staff_id) REFERENCES staff(id)
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS booking_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            inventory_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (inventory_id) REFERENCES inventory(id)
        );
    """)


# Creates invoices and feedback tables with unique constraints.
def create_billing_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_code TEXT NOT NULL UNIQUE,
            booking_id INTEGER NOT NULL UNIQUE,
            issued_date TEXT NOT NULL,
            total_amount REAL NOT NULL CHECK (total_amount >= 0),
            FOREIGN KEY (booking_id) REFERENCES bookings(id)
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            comment TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """)


# Inserts 1 admin and 4 sample customer accounts.
def seed_users(cur):
    users = [
        ("CMS Admin", "admin@cms.com", "9800000001", "HQ Office, Bengaluru", hash_password("Admin@123"), "admin", "2026-11-01"),
        ("Aarav Sharma", "aarav@example.com", "9876543210", "14 MG Road, Bengaluru", hash_password("Customer@123"), "customer", "2026-11-05"),
        ("Priya Nair", "priya@example.com", "9845011223", "22 Indiranagar, Bengaluru", hash_password("Customer@123"), "customer", "2026-11-08"),
        ("Rohan Kulkarni", "rohan@example.com", "9900123456", "8 Koramangala, Bengaluru", hash_password("Customer@123"), "customer", "2026-11-10"),
        ("Meera Iyer", "meera@example.com", "9741234567", "45 Jayanagar, Bengaluru", hash_password("Customer@123"), "customer", "2026-11-12"),
    ]
    cur.executemany(
        "INSERT INTO users (name, email, phone, address, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?, ?);",
        users,
    )


# Inserts 10 food packages across Veg, Non-Veg, and Custom categories.
def seed_packages(cur):
    packages = [
        ("Classic Veg Thali", "Veg", "Paneer Butter Masala, Dal Tadka, Jeera Rice, 2 Rotis, Gulab Jamun, Raita", 450.0, 1),
        ("Royal Vegetarian Feast", "Veg", "Paneer Tikka, Veg Manchurian, Kadai Paneer, Dal Makhani, Veg Pulao, Assorted Naan, Rasmalai", 750.0, 1),
        ("South Indian Banana Leaf", "Veg", "Masala Dosa, Medu Vada, Sambar, Avial, Curd Rice, Payasam, Filter Coffee", 520.0, 1),
        ("Jain Satvik Banquet", "Veg", "No-onion-garlic Paneer Makhani, Yellow Dal, Steamed Rice, Phulka, Dry Fruit Kheer", 600.0, 1),
        ("Executive Non-Veg Combo", "Non-Veg", "Chicken Tikka, Butter Chicken, Dal Fry, Chicken Biryani, Garlic Naan, Brownie", 680.0, 1),
        ("Grand Nawabi Non-Veg", "Non-Veg", "Mutton Seekh Kebab, Chicken Malai Tikka, Mutton Rogan Josh, Hyderabadi Biryani, Shahi Tukda", 1050.0, 1),
        ("Coastal Spice Buffet", "Non-Veg", "Fish Fry, Prawn Ghee Roast, Chicken Sukka, Neer Dosa, Boiled Rice, Coconut Payasam", 950.0, 1),
        ("Wedding Silver Custom", "Custom", "4 Starters (2 Veg + 2 Non-Veg), 4 Main Courses, Live Pasta, Assorted Breads, 2 Desserts", 1200.0, 1),
        ("Corporate High-Tea Custom", "Custom", "Samosa, Veg Cutlets, Grilled Sandwiches, Muffins, Masala Chai, Cold Coffee", 350.0, 1),
        ("Birthday Party Kids Custom", "Custom", "Mini Burgers, French Fries, Cheese Pizza Slices, Hakka Noodles, Chocolate Cupcakes", 500.0, 1),
    ]
    cur.executemany(
        "INSERT INTO packages (name, category, items, price_per_plate, is_available) VALUES (?, ?, ?, ?, ?);",
        packages,
    )


# Inserts 8 catering staff members.
def seed_staff(cur):
    staff = [
        ("Chef Rajesh Menon", "Head Chef", "9811122334", "Active"),
        ("Chef Suresh Gowda", "Sous Chef", "9822233445", "Active"),
        ("Kavita Shetty", "Event Coordinator", "9833344556", "Active"),
        ("Manoj Kumar", "Lead Server", "9844455667", "Active"),
        ("Deepak Singh", "Server", "9855566778", "Active"),
        ("Lakshmi Devi", "Dessert Chef", "9866677889", "Active"),
        ("Arjun Nair", "Coordinator", "9877788990", "Active"),
        ("Ramesh Babu", "Server", "9888899001", "Active"),
    ]
    cur.executemany(
        "INSERT INTO staff (name, role, phone, status) VALUES (?, ?, ?, ?);",
        staff,
    )


# Inserts 8 equipment and catering inventory items.
def seed_inventory(cur):
    items = [
        ("Banquet Tables", "Furniture", 60, 45, "pcs"),
        ("Banquet Chairs", "Furniture", 500, 380, "pcs"),
        ("Steel Chafing Dishes", "Serving", 40, 30, "pcs"),
        ("Ceramic Dinner Plates", "Crockery", 800, 650, "pcs"),
        ("Glass Water Tumblers", "Crockery", 800, 650, "pcs"),
        ("Canopy Tent 20x20", "Setup", 10, 8, "units"),
        ("Live Counter Stalls", "Equipment", 8, 6, "units"),
        ("Serving Spoon Sets", "Serving", 100, 80, "sets"),
    ]
    cur.executemany(
        "INSERT INTO inventory (item_name, category, total_qty, available_qty, unit) VALUES (?, ?, ?, ?, ?);",
        items,
    )


# Inserts 6 realistic bookings across all four statuses plus allocations, invoice, and feedback.
def seed_bookings_and_records(cur):
    bookings = [
        ("BK-0001", 2, 1, "Birthday", "2026-11-20", "Dinner", "The Park Hotel, Bengaluru", 60, "Extra Desserts", 3000.0, 30000.0, 3000.0, 1500.0, 34500.0, "Eggless cake table needed", "Completed", "Completed smoothly"),
        ("BK-0002", 3, 6, "Wedding", "2026-12-20", "Dinner", "Palace Grounds, Bengaluru", 200, "Decoration, Live Counter", 13000.0, 223000.0, 22300.0, 11150.0, 256450.0, "VIP buffet counter separate", "Confirmed", "Advance received and team booked"),
        ("BK-0003", 4, 9, "Corporate", "2026-12-24", "Lunch", "Manyata Tech Park, Bengaluru", 100, "Extra Waiters", 4000.0, 39000.0, 3900.0, 1950.0, 44850.0, "Serve promptly at 1 PM", "Confirmed", "Confirmed for lunch slot"),
        ("BK-0004", 5, 2, "Wedding", "2027-01-12", "Lunch", "Jayanagar Convention Hall", 150, "Decoration", 5000.0, 117500.0, 11750.0, 5875.0, 135125.0, "Pure veg separate utensils", "Pending", ""),
        ("BK-0005", 2, 10, "Birthday", "2027-01-18", "Dinner", "Indiranagar Club, Bengaluru", 45, "None", 0.0, 22500.0, 2250.0, 1125.0, 25875.0, "Less spicy food for kids", "Pending", ""),
        ("BK-0006", 3, 5, "Other", "2026-11-15", "Lunch", "Koramangala Community Hall", 80, "None", 0.0, 54400.0, 5440.0, 2720.0, 62560.0, "Anniversary lunch", "Cancelled", "Cancelled by customer"),
    ]
    cur.executemany(
        """INSERT INTO bookings (booking_code, user_id, package_id, event_type, event_date, time_slot,
           venue, guest_count, addons_text, addons_cost, subtotal, service_charge, gst, grand_total,
           special_instructions, status, admin_remarks)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
        bookings,
    )
    seed_allocations_invoice_feedback(cur)


# Inserts sample staff/inventory allocations, one invoice, and one feedback.
def seed_allocations_invoice_feedback(cur):
    cur.executemany(
        "INSERT INTO booking_staff (booking_id, staff_id, duty_note) VALUES (?, ?, ?);",
        [(2, 1, "Main wedding kitchen"), (2, 3, "Stage & VIP supervision"), (3, 4, "Corporate buffet lead")],
    )
    cur.executemany(
        "INSERT INTO booking_inventory (booking_id, inventory_id, quantity) VALUES (?, ?, ?);",
        [(2, 1, 15), (2, 2, 120), (2, 3, 10), (3, 7, 2)],
    )
    cur.execute(
        "INSERT INTO invoices (invoice_code, booking_id, issued_date, total_amount) VALUES (?, ?, ?, ?);",
        ("INV-0001", 1, "2026-11-20", 34500.0),
    )
    cur.execute(
        "INSERT INTO feedback (booking_id, user_id, rating, comment, created_at) VALUES (?, ?, ?, ?, ?);",
        (1, 2, 5, "Food was delicious and service staff arrived right on time!", "2026-11-21"),
    )


# Creates tables and seeds sample data if users table is empty.
def setup_database():
    conn = sqlite3.connect(DB_FILE)
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON;")
        create_core_tables(cur)
        create_booking_and_resource_tables(cur)
        create_resource_tables(cur)
        create_junction_tables(cur)
        create_billing_tables(cur)
        cur.execute("SELECT COUNT(*) FROM users;")
        if cur.fetchone()[0] == 0:
            seed_users(cur)
            seed_packages(cur)
            seed_staff(cur)
            seed_inventory(cur)
            seed_bookings_and_records(cur)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    setup_database()
    print("Database setup complete:", DB_FILE)
