from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import os
import urllib.parse
import assignment
import auth
import billing
import booking
import database
import estimator
import menu
import setup_db

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))


# Reads an HTML template file and replaces {{key}} placeholders safely.
def render_template(name, values):
    path = os.path.join("templates", name)
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    for key, val in values.items():
        text = text.replace("{{" + key + "}}", str(val))
    return text


# Escapes user-provided strings for safe HTML rendering.
def esc(value):
    return html.escape("" if value is None else str(value))


# Builds an alert banner HTML block for error or success messages.
def make_alert(error="", success=""):
    if error:
        return '<div class="alert alert-error">' + esc(error) + "</div>"
    if success:
        return '<div class="alert alert-success">' + esc(success) + "</div>"
    return ""


# Returns colored CSS badge HTML for a booking status.
def status_badge(status):
    css = "badge-" + status.lower()
    return '<span class="badge ' + css + '">' + esc(status) + "</span>"


# Returns colored CSS badge HTML for a package category.
def category_badge(category):
    css = "badge-nonveg" if category == "Non-Veg" else ("badge-veg" if category == "Veg" else "badge-custom")
    return '<span class="badge ' + css + '">' + esc(category) + "</span>"


# Builds role-specific navigation bar links for base.html.
def build_nav_links(user):
    if not user:
        return '<a href="/">Home</a><a href="/menu">Menu</a><a href="/login">Login</a><a href="/register">Register</a>'
    tag = '<span class="nav-user">' + esc(user["name"]) + " (" + esc(user["role"]) + ")</span>"
    if user["role"] == "admin":
        links = ('<a href="/admin/dashboard">Dashboard</a><a href="/admin/packages">Packages</a>'
                 '<a href="/admin/bookings">Bookings</a><a href="/admin/assignments">Staff &amp; Inventory</a>'
                 '<a href="/admin/invoices">Invoices</a><a href="/admin/feedback">Feedback</a>'
                 '<a href="/logout">Logout</a>')
        return tag + links
    links = ('<a href="/home">Home</a><a href="/menu">Menu</a><a href="/book">Book Event</a>'
             '<a href="/my-bookings">My Bookings</a><a href="/profile">Profile</a><a href="/logout">Logout</a>')
    return tag + links


# Wraps page content inside templates/base.html with navbar and alerts.
def render_page(title, content, user, error="", success=""):
    brand_url = "/admin/dashboard" if (user and user["role"] == "admin") else "/"
    return render_template("base.html", {
        "title": esc(title),
        "brand_url": brand_url,
        "nav_links": build_nav_links(user),
        "alert_html": make_alert(error, success),
        "content": content,
    })


# Builds HTML <option> tags from (value, label) pairs with selected state.
def build_options(pairs, selected_val):
    parts = []
    for val, label in pairs:
        sel = ' selected' if str(val) == str(selected_val) else ""
        parts.append('<option value="' + esc(val) + '"' + sel + ">" + esc(label) + "</option>")
    return "".join(parts)


# Renders the public/customer Home page with featured packages.
def page_home(user):
    pkgs = database.get_available_packages()[:3]
    cards = []
    for p in pkgs:
        cards.append(build_package_card(p, user))
    cta_url = "/book" if (user and user["role"] == "customer") else ("/admin/dashboard" if user else "/login")
    cta_label = "Book an Event" if (user and user["role"] == "customer") else ("Admin Dashboard" if user else "Login / Register")
    body = render_template("home.html", {"featured_cards": "".join(cards), "cta_url": cta_url, "cta_label": cta_label})
    return render_page("Home", body, user)


# Builds one HTML package card for the Home and Menu pages.
def build_package_card(p, user):
    btn_url = "/book?package_id=" + str(p["id"]) if (user and user["role"] == "customer") else "/login"
    btn_text = "Book This Package" if (user and user["role"] == "customer") else "Login to Book"
    return ('<div class="card package-card">' + category_badge(p["category"]) + "<h3>" + esc(p["name"]) + "</h3>"
            + "<p>" + esc(p["items"]) + "</p>"
            + '<div class="price-tag">Rs. ' + f'{p["price_per_plate"]:.2f}' + " / plate</div>"
            + '<a class="btn" href="' + btn_url + '">' + btn_text + "</a></div>")


# Renders the Customer Menu & Packages catalog page with filters.
def page_menu(user, query):
    cat = query.get("category", "All")
    min_p = query.get("min_price", "")
    max_p = query.get("max_price", "")
    kw = query.get("q", "")
    packages, err = menu.browse_packages(cat, min_p, max_p, kw)
    cards_html = "".join([build_package_card(p, user) for p in packages])
    if not cards_html:
        cards_html = '<div class="card"><h3>No matching packages found</h3><p>Try clearing your filters or searching another keyword.</p></div>'
    cat_opts = build_options([("All", "All Categories"), ("Veg", "Veg"), ("Non-Veg", "Non-Veg"), ("Custom", "Custom")], cat)
    body = render_template("menu.html", {"category_options": cat_opts, "min_price": esc(min_p), "max_price": esc(max_p), "keyword": esc(kw), "package_cards": cards_html})
    return render_page("Menu Catalog", body, user, error=err)


# Builds the Cost Estimator breakdown HTML box for the booking page.
def build_estimate_box(est):
    if not est:
        return ('<div class="card"><h2>Cost Estimate Preview</h2><div class="estimate-box">'
                '<p>Select a package, enter guest count, pick optional add-ons, and click '
                '<strong>Calculate Estimate</strong> to view the itemized breakdown.</p></div></div>')
    return ('<div class="card"><h2>Cost Estimate Breakdown</h2><div class="estimate-box">'
            '<div class="estimate-row"><span>Package (' + esc(est["package_name"]) + ')</span><span>Rs. ' + f'{est["price_per_plate"]:.2f}' + ' / plate</span></div>'
            '<div class="estimate-row"><span>Plates (' + str(est["guests"]) + ' guests)</span><span>Rs. ' + f'{est["plate_total"]:.2f}' + '</span></div>'
            '<div class="estimate-row"><span>Add-ons (' + esc(est["addons_text"]) + ')</span><span>Rs. ' + f'{est["addons_cost"]:.2f}' + '</span></div>'
            '<div class="estimate-row"><span><strong>Subtotal</strong></span><span><strong>Rs. ' + f'{est["subtotal"]:.2f}' + '</strong></span></div>'
            '<div class="estimate-row"><span>Service Charge (10%)</span><span>Rs. ' + f'{est["service_charge"]:.2f}' + '</span></div>'
            '<div class="estimate-row"><span>GST (5%)</span><span>Rs. ' + f'{est["gst"]:.2f}' + '</span></div>'
            '<div class="estimate-total"><span>Grand Total</span><span>Rs. ' + f'{est["grand_total"]:.2f}' + '</span></div></div></div>')


# Builds checkbox HTML elements for optional event add-ons.
def build_addon_checkboxes(selected_list):
    parts = []
    for name, price in estimator.ADDONS.items():
        chk = " checked" if name in selected_list else ""
        parts.append('<label class="checkbox-item"><input type="checkbox" name="addons" value="' + esc(name) + '"' + chk + "> " + esc(name) + " (Rs. " + str(int(price)) + ")</label>")
    return "".join(parts)


# Renders the Estimator & Event Booking page with preserved form values.
def page_book(user, form, est=None, error="", success=""):
    pkgs = database.get_available_packages()
    pkg_pairs = [(p["id"], p["name"] + " (" + p["category"] + " - Rs. " + str(int(p["price_per_plate"])) + "/plate)") for p in pkgs]
    ev_opts = build_options([("Wedding", "Wedding"), ("Birthday", "Birthday"), ("Corporate", "Corporate"), ("Other", "Other")], form.get("event_type", "Wedding"))
    slot_opts = build_options([("Lunch", "Lunch"), ("Dinner", "Dinner")], form.get("time_slot", "Dinner"))
    body = render_template("book.html", {
        "event_type_options": ev_opts,
        "event_date": esc(form.get("event_date", "")),
        "time_slot_options": slot_opts,
        "guest_count": esc(form.get("guest_count", "")),
        "package_options": build_options(pkg_pairs, form.get("package_id", "")),
        "addon_checkboxes": build_addon_checkboxes(form.get("addons_list", [])),
        "venue": esc(form.get("venue", "")),
        "special_instructions": esc(form.get("special_instructions", "")),
        "estimate_html": build_estimate_box(est),
    })
    return render_page("Book Event", body, user, error=error, success=success)


# Builds HTML table rows for the Customer My Bookings page.
def build_customer_booking_rows(rows):
    if not rows:
        return '<tr><td colspan="7">You have no bookings yet. Click "+ Book New Event" to get started!</td></tr>'
    parts = []
    for r in rows:
        actions = '<a class="btn btn-sm btn-navy" href="/booking-detail?id=' + str(r["id"]) + '">Details</a>'
        if r["status"] in ["Confirmed", "Completed"]:
            actions += ' <a class="btn btn-sm btn-blue" href="/invoice?booking_id=' + str(r["id"]) + '">Invoice</a>'
        if r["status"] == "Completed" and not database.get_feedback_by_booking(r["id"]):
            actions += ' <a class="btn btn-sm" href="/feedback?booking_id=' + str(r["id"]) + '">Give Feedback</a>'
        parts.append("<tr><td><strong>" + esc(r["booking_code"]) + "</strong></td><td>" + esc(r["event_type"]) + "<br><small>" + esc(r["event_date"]) + " (" + esc(r["time_slot"]) + ")</small></td><td>" + esc(r["package_name"]) + "</td><td>" + str(r["guest_count"]) + "</td><td>Rs. " + f'{r["grand_total"]:.2f}' + "</td><td>" + status_badge(r["status"]) + '</td><td class="inline-actions">' + actions + "</td></tr>")
    return "".join(parts)


# Renders the Customer My Bookings page.
def page_my_bookings(user, success="", error=""):
    rows = database.get_bookings_by_user(user["id"])
    body = render_template("my_bookings.html", {"booking_rows": build_customer_booking_rows(rows)})
    return render_page("My Bookings", body, user, error=error, success=success)


# Builds HTML rows for assigned staff and equipment on booking_detail.html.
def build_detail_allocations(booking_id):
    staff = database.get_staff_for_booking(booking_id)
    inv = database.get_inventory_for_booking(booking_id)
    s_html = "".join(["<tr><td>" + esc(s["name"]) + "</td><td>" + esc(s["role"]) + "</td><td>" + esc(s["phone"]) + "</td><td>" + esc(s["duty_note"]) + "</td></tr>" for s in staff])
    i_html = "".join(["<tr><td>" + esc(i["item_name"]) + "</td><td>" + esc(i["category"]) + "</td><td>" + str(i["quantity"]) + " " + esc(i["unit"]) + "</td></tr>" for i in inv])
    if not s_html:
        s_html = '<tr><td colspan="4">No staff assigned yet.</td></tr>'
    if not i_html:
        i_html = '<tr><td colspan="3">No equipment allocated yet.</td></tr>'
    return s_html, i_html


# Renders the Booking Detail view for either the owning customer or admin.
def page_booking_detail(user, booking_id_text):
    if not booking_id_text.isdigit():
        return render_page("Error", '<div class="card"><h1>Invalid Booking</h1></div>', user, error="Invalid booking ID.")
    b = database.get_booking_detail(int(booking_id_text))
    if not b or (user["role"] != "admin" and b["user_id"] != user["id"]):
        return render_page("Access Denied", '<div class="card"><h1>Not Found</h1></div>', user, error="Booking record not found or access denied.")
    s_html, i_html = build_detail_allocations(b["id"])
    fb = database.get_feedback_by_booking(b["id"])
    fb_html = ("<p><strong>Rating:</strong> " + str(fb["rating"]) + " / 5 Stars</p><p>" + esc(fb["comment"]) + "</p>") if fb else "<p>No feedback submitted yet.</p>"
    btns = '<a class="btn btn-blue" href="/invoice?booking_id=' + str(b["id"]) + '">Printable Invoice</a>' if b["status"] in ["Confirmed", "Completed"] else ""
    body = render_template("booking_detail.html", {
        "booking_code": esc(b["booking_code"]), "action_buttons": btns, "back_url": "/admin/bookings" if user["role"] == "admin" else "/my-bookings",
        "status_badge": status_badge(b["status"]), "customer_name": esc(b["customer_name"]), "customer_phone": esc(b["customer_phone"]),
        "event_type": esc(b["event_type"]), "event_date": esc(b["event_date"]), "time_slot": esc(b["time_slot"]), "venue": esc(b["venue"]),
        "guest_count": b["guest_count"], "package_name": esc(b["package_name"]), "price_per_plate": f'{b["price_per_plate"]:.2f}',
        "package_items": esc(b["package_items"]), "addons_text": esc(b["addons_text"]), "addons_cost": f'{b["addons_cost"]:.2f}',
        "special_instructions": esc(b["special_instructions"] or "None"), "admin_remarks": esc(b["admin_remarks"] or "None"),
        "subtotal": f'{b["subtotal"]:.2f}', "service_charge": f'{b["service_charge"]:.2f}', "gst": f'{b["gst"]:.2f}', "grand_total": f'{b["grand_total"]:.2f}',
        "feedback_section": fb_html, "staff_rows": s_html, "inventory_rows": i_html,
    })
    return render_page("Booking " + b["booking_code"], body, user)


# Renders the Customer Feedback submission page.
def page_feedback_form(user, booking_id_text, error=""):
    if not booking_id_text.isdigit():
        return page_my_bookings(user, error="Invalid booking ID.")
    b = database.get_booking_detail(int(booking_id_text))
    if not b or b["user_id"] != user["id"] or b["status"] != "Completed":
        return page_my_bookings(user, error="Feedback is only allowed for your Completed bookings.")
    if database.get_feedback_by_booking(b["id"]):
        return page_my_bookings(user, error="Feedback has already been submitted for this booking.")
    body = render_template("feedback_form.html", {"booking_id": b["id"], "booking_code": esc(b["booking_code"]), "event_type": esc(b["event_type"]), "event_date": esc(b["event_date"])})
    return render_page("Give Feedback", body, user, error=error)


# Renders the printable Invoice page for Confirmed or Completed bookings.
def page_invoice(user, booking_id_text):
    b, inv, err = billing.get_or_issue_invoice(booking_id_text, user)
    if err:
        return render_page("Invoice Error", '<div class="card"><h1>Invoice Unavailable</h1></div>', user, error=err)
    plate_total = b["guest_count"] * b["price_per_plate"]
    body = render_template("invoice.html", {
        "back_url": "/admin/invoices" if user["role"] == "admin" else "/my-bookings",
        "invoice_code": esc(inv["invoice_code"]), "booking_code": esc(b["booking_code"]),
        "issued_date": esc(inv["issued_date"]), "status": esc(b["status"]),
        "customer_name": esc(b["customer_name"]), "customer_phone": esc(b["customer_phone"]),
        "customer_email": esc(b["customer_email"]), "customer_address": esc(b["customer_address"]),
        "event_type": esc(b["event_type"]), "event_date": esc(b["event_date"]), "time_slot": esc(b["time_slot"]),
        "venue": esc(b["venue"]), "guest_count": b["guest_count"], "package_name": esc(b["package_name"]),
        "price_per_plate": f'{b["price_per_plate"]:.2f}', "plate_total": f'{plate_total:.2f}',
        "addons_text": esc(b["addons_text"]), "addons_cost": f'{b["addons_cost"]:.2f}',
        "subtotal": f'{b["subtotal"]:.2f}', "service_charge": f'{b["service_charge"]:.2f}',
        "gst": f'{b["gst"]:.2f}', "grand_total": f'{b["grand_total"]:.2f}',
    })
    return render_page("Invoice " + inv["invoice_code"], body, user)


# Renders the Admin Dashboard with KPI cards and recent bookings.
def page_admin_dashboard(user):
    stats = database.get_dashboard_stats()
    recent = database.get_all_bookings()[:6]
    rows_html = "".join(["<tr><td><strong>" + esc(r["booking_code"]) + "</strong></td><td>" + esc(r["customer_name"]) + "</td><td>" + esc(r["event_type"]) + "</td><td>" + esc(r["event_date"]) + " (" + esc(r["time_slot"]) + ")</td><td>" + str(r["guest_count"]) + "</td><td>Rs. " + f'{r["grand_total"]:.2f}' + "</td><td>" + status_badge(r["status"]) + "</td></tr>" for r in recent])
    body = render_template("admin_dashboard.html", {
        "total_bookings": stats["total"], "pending_bookings": stats["pending"],
        "confirmed_bookings": stats["confirmed"], "total_revenue": f'{stats["revenue"]:.2f}',
        "recent_rows": rows_html or '<tr><td colspan="7">No bookings found.</td></tr>',
    })
    return render_page("Admin Dashboard", body, user)


# Renders the Admin Packages management screen with optional edit prefill.
def page_admin_packages(user, edit_id="", error="", success=""):
    edit_pkg = database.get_package_by_id(int(edit_id)) if edit_id.isdigit() else None
    pkgs = database.get_all_packages()
    rows = []
    for p in pkgs:
        avail_txt = '<span class="badge badge-confirmed">Available</span>' if p["is_available"] == 1 else '<span class="badge badge-cancelled">Hidden</span>'
        del_form = '<form method="POST" action="/admin/packages" style="display:inline;"><input type="hidden" name="action" value="delete"><input type="hidden" name="pkg_id" value="' + str(p["id"]) + '"><button type="submit" class="btn btn-sm btn-red">Delete</button></form>'
        rows.append("<tr><td>" + str(p["id"]) + "</td><td><strong>" + esc(p["name"]) + "</strong></td><td>" + category_badge(p["category"]) + "</td><td>" + esc(p["items"]) + "</td><td>Rs. " + f'{p["price_per_plate"]:.2f}' + "</td><td>" + avail_txt + '</td><td class="inline-actions"><a class="btn btn-sm btn-navy" href="/admin/packages?edit_id=' + str(p["id"]) + '">Edit</a> ' + del_form + "</td></tr>")
    body = render_template("admin_packages.html", {
        "form_heading": "Edit Package #" + str(edit_pkg["id"]) if edit_pkg else "Add New Catering Package",
        "form_action": "edit" if edit_pkg else "add", "edit_id": edit_pkg["id"] if edit_pkg else "",
        "edit_name": esc(edit_pkg["name"]) if edit_pkg else "", "edit_price": str(edit_pkg["price_per_plate"]) if edit_pkg else "",
        "edit_items": esc(edit_pkg["items"]) if edit_pkg else "",
        "category_options": build_options([("Veg", "Veg"), ("Non-Veg", "Non-Veg"), ("Custom", "Custom")], edit_pkg["category"] if edit_pkg else "Veg"),
        "availability_options": build_options([("1", "Available"), ("0", "Unavailable")], str(edit_pkg["is_available"]) if edit_pkg else "1"),
        "submit_label": "Update Package" if edit_pkg else "Add Package",
        "cancel_edit_btn": '<a class="btn btn-navy" href="/admin/packages">Cancel Edit</a>' if edit_pkg else "",
        "package_rows": "".join(rows),
    })
    return render_page("Manage Packages", body, user, error=error, success=success)


# Renders the Admin Bookings screen with status transition controls.
def page_admin_bookings(user, error="", success=""):
    rows = []
    for b in database.get_all_bookings():
        opts = build_options([("Pending", "Pending"), ("Confirmed", "Confirmed"), ("Completed", "Completed"), ("Cancelled", "Cancelled")], b["status"])
        wf = '<form method="POST" action="/admin/bookings" class="inline-actions"><input type="hidden" name="booking_id" value="' + str(b["id"]) + '"><select name="new_status">' + opts + '</select><input type="text" name="remarks" value="' + esc(b["admin_remarks"]) + '" placeholder="Remarks" style="width:120px;"><button type="submit" class="btn btn-sm">Update</button></form>'
        links = '<a class="btn btn-sm btn-navy" href="/booking-detail?id=' + str(b["id"]) + '">Detail</a>'
        if b["status"] in ["Confirmed", "Completed"]:
            links += ' <a class="btn btn-sm btn-blue" href="/invoice?booking_id=' + str(b["id"]) + '">Invoice</a>'
        rows.append("<tr><td><strong>" + esc(b["booking_code"]) + "</strong></td><td>" + esc(b["customer_name"]) + "<br><small>" + esc(b["customer_phone"]) + "</small></td><td>" + esc(b["event_type"]) + "<br><small>" + esc(b["venue"]) + "</small></td><td>" + esc(b["event_date"]) + "<br><small>" + esc(b["time_slot"]) + "</small></td><td>" + esc(b["package_name"]) + " (" + str(b["guest_count"]) + ")</td><td>Rs. " + f'{b["grand_total"]:.2f}' + "</td><td>" + status_badge(b["status"]) + "</td><td>" + wf + '</td><td class="inline-actions">' + links + "</td></tr>")
    body = render_template("admin_bookings.html", {"booking_rows": "".join(rows) or '<tr><td colspan="9">No bookings yet.</td></tr>'})
    return render_page("Manage Bookings", body, user, error=error, success=success)


# Renders the Admin Staff & Inventory Assignment page.
def page_admin_assignments(user, error="", success=""):
    confirmed = database.get_confirmed_bookings()
    b_opts = build_options([(b["id"], b["booking_code"] + " - " + b["event_type"] + " (" + b["event_date"] + ")") for b in confirmed], "")
    s_opts = build_options([(s["id"], s["name"] + " (" + s["role"] + ")") for s in database.get_all_staff()], "")
    i_opts = build_options([(i["id"], i["item_name"] + " [Avail: " + str(i["available_qty"]) + " " + i["unit"] + "]") for i in database.get_all_inventory()], "")
    s_alloc, i_alloc = database.get_all_allocations()
    s_rows = "".join(["<tr><td>" + esc(r["booking_code"]) + "</td><td>" + esc(r["event_date"]) + "</td><td>" + esc(r["staff_name"]) + "</td><td>" + esc(r["role"]) + "</td><td>" + esc(r["duty_note"]) + "</td></tr>" for r in s_alloc])
    i_rows = "".join(["<tr><td>" + esc(r["booking_code"]) + "</td><td>" + esc(r["event_date"]) + "</td><td>" + esc(r["item_name"]) + "</td><td>" + str(r["quantity"]) + " " + esc(r["unit"]) + "</td></tr>" for r in i_alloc])
    body = render_template("admin_assignments.html", {
        "booking_options": b_opts or '<option value="">No Confirmed Bookings</option>',
        "staff_options": s_opts, "inventory_options": i_opts,
        "staff_alloc_rows": s_rows or '<tr><td colspan="5">No staff assigned yet.</td></tr>',
        "inv_alloc_rows": i_rows or '<tr><td colspan="4">No equipment allocated yet.</td></tr>',
    })
    return render_page("Staff & Inventory", body, user, error=error, success=success)


# Renders the Admin Invoices list page.
def page_admin_invoices(user):
    rows = []
    for b in database.get_billable_bookings():
        rows.append("<tr><td><strong>" + esc(b["invoice_code"]) + "</strong></td><td>" + esc(b["booking_code"]) + "</td><td>" + esc(b["customer_name"]) + "</td><td>" + esc(b["event_type"]) + " (" + esc(b["event_date"]) + ")</td><td>" + status_badge(b["status"]) + "</td><td>Rs. " + f'{b["grand_total"]:.2f}' + '</td><td><a class="btn btn-sm btn-blue" href="/invoice?booking_id=' + str(b["id"]) + '">View / Print Invoice</a></td></tr>')
    body = render_template("admin_invoices.html", {"invoice_rows": "".join(rows) or '<tr><td colspan="7">No Confirmed or Completed bookings yet.</td></tr>'})
    return render_page("Invoices", body, user)


# Renders the Admin Feedback list and average rating page.
def page_admin_feedback(user):
    reviews, avg = billing.get_feedback_summary()
    rows = "".join(["<tr><td><strong>" + esc(r["booking_code"]) + "</strong></td><td>" + esc(r["customer_name"]) + "</td><td>" + esc(r["event_type"]) + " (" + esc(r["event_date"]) + ")</td><td><strong>" + str(r["rating"]) + " / 5</strong></td><td>" + esc(r["comment"]) + "</td><td>" + esc(r["created_at"]) + "</td></tr>" for r in reviews])
    body = render_template("admin_feedback.html", {"avg_rating": f"{avg:.2f}", "feedback_rows": rows or '<tr><td colspan="6">No feedback submitted yet.</td></tr>'})
    return render_page("Customer Feedback", body, user)


class CMSHandler(BaseHTTPRequestHandler):

    # Extracts the logged-in user dictionary from the session cookie.
    def current_user(self):
        cookie_header = self.headers.get("Cookie", "")
        cookie = SimpleCookie()
        try:
            cookie.load(cookie_header)
        except Exception:
            return None
        token = cookie["cms_session"].value if "cms_session" in cookie else None
        return auth.get_user_from_session(token)

    # Reads and parses URL-encoded POST form data into a flat dictionary plus addons list.
    def read_form(self):
        length = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(length).decode("utf-8")
        parsed = urllib.parse.parse_qs(raw, keep_blank_values=True)
        form = {}
        for k, v in parsed.items():
            form[k] = v[0] if v else ""
        form["addons_list"] = parsed.get("addons", [])
        return form

    # Sends an HTML response with optional extra HTTP headers.
    def send_html(self, status_code, body, extra_headers=None):
        data = body.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    # Sends an HTTP 302 redirect response with optional Set-Cookie header.
    def redirect(self, location, cookie_header=None):
        self.send_response(302)
        self.send_header("Location", location)
        if cookie_header:
            self.send_header("Set-Cookie", cookie_header)
        self.end_headers()

    # Serves the static CSS stylesheet file.
    def serve_css(self):
        with open(os.path.join("static", "style.css"), "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/css; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # Routes incoming HTTP GET requests to the matching screen handler.
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        user = self.current_user()
        if path == "/favicon.ico":
            self.send_response(204)
            return self.end_headers()
        if path == "/static/style.css":
            return self.serve_css()
        if path in ["/", "/home"]:
            return self.send_html(200, page_home(user))
        if path == "/menu":
            return self.send_html(200, page_menu(user, query))
        if path == "/login":
            return self.send_html(200, render_page("Login", render_template("login.html", {"email": ""}), user))
        if path == "/register":
            return self.send_html(200, render_page("Register", render_template("register.html", {"name": "", "email": "", "phone": "", "address": ""}), user))
        if path == "/logout":
            return self.handle_logout()
        self.route_protected_get(path, query, user)

    # Routes authenticated customer and admin GET requests with access checks.
    def route_protected_get(self, path, query, user):
        if not user:
            return self.redirect("/login")
        if path == "/profile":
            body = render_template("profile.html", {"name": esc(user["name"]), "email": esc(user["email"]), "phone": esc(user["phone"]), "address": esc(user["address"])})
            return self.send_html(200, render_page("Profile", body, user))
        if path == "/book":
            return self.send_html(200, page_book(user, {"package_id": query.get("package_id", "")}))
        if path == "/my-bookings":
            return self.send_html(200, page_my_bookings(user))
        if path == "/booking-detail":
            return self.send_html(200, page_booking_detail(user, query.get("id", "")))
        if path == "/feedback":
            return self.send_html(200, page_feedback_form(user, query.get("booking_id", "")))
        if path == "/invoice":
            return self.send_html(200, page_invoice(user, query.get("booking_id", "")))
        self.route_admin_get(path, query, user)

    # Routes admin-only GET pages and blocks customer access.
    def route_admin_get(self, path, query, user):
        if user["role"] != "admin":
            return self.send_html(403, render_page("Forbidden", '<div class="card"><h1>Access Denied</h1></div>', user, error="Admin privileges required."))
        if path == "/admin/dashboard":
            return self.send_html(200, page_admin_dashboard(user))
        if path == "/admin/packages":
            return self.send_html(200, page_admin_packages(user, edit_id=query.get("edit_id", "")))
        if path == "/admin/bookings":
            return self.send_html(200, page_admin_bookings(user))
        if path == "/admin/assignments":
            return self.send_html(200, page_admin_assignments(user))
        if path == "/admin/invoices":
            return self.send_html(200, page_admin_invoices(user))
        if path == "/admin/feedback":
            return self.send_html(200, page_admin_feedback(user))
        return self.send_html(404, render_page("Not Found", '<div class="card"><h1>404 Page Not Found</h1></div>', user))

    # Routes incoming HTTP POST form submissions.
    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        form = self.read_form()
        user = self.current_user()
        if path == "/login":
            return self.handle_login_post(form)
        if path == "/register":
            return self.handle_register_post(form)
        if not user:
            return self.redirect("/login")
        if path == "/profile":
            return self.handle_profile_post(user, form)
        if path == "/book":
            return self.handle_book_post(user, form)
        if path == "/feedback":
            return self.handle_feedback_post(user, form)
        self.route_admin_post(path, user, form)

    # Clears session dictionary entry and expires cookie on logout.
    def handle_logout(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        if "cms_session" in cookie:
            auth.logout_session(cookie["cms_session"].value)
        return self.redirect("/login", "cms_session=; Path=/; Max-Age=0")

    # Handles POST /login with role-based dashboard redirect.
    def handle_login_post(self, form):
        u, err = auth.login_user(form.get("email", ""), form.get("password", ""))
        if err:
            body = render_template("login.html", {"email": esc(form.get("email", ""))})
            return self.send_html(200, render_page("Login", body, None, error=err))
        token = auth.create_session(u["id"])
        dest = "/admin/dashboard" if u["role"] == "admin" else "/home"
        return self.redirect(dest, "cms_session=" + token + "; Path=/; HttpOnly")

    # Handles POST /register with server-side validation.
    def handle_register_post(self, form):
        ok, msg = auth.register_customer(form.get("name", ""), form.get("email", ""), form.get("phone", ""), form.get("address", ""), form.get("password", ""))
        if ok:
            return self.send_html(200, render_page("Login", render_template("login.html", {"email": esc(form.get("email", ""))}), None, success=msg))
        body = render_template("register.html", {"name": esc(form.get("name", "")), "email": esc(form.get("email", "")), "phone": esc(form.get("phone", "")), "address": esc(form.get("address", ""))})
        return self.send_html(200, render_page("Register", body, None, error=msg))

    # Handles POST /profile for phone/address updates and password changes.
    def handle_profile_post(self, user, form):
        if form.get("action") == "change_password":
            ok, msg = auth.change_password(user["id"], form.get("current_password", ""), form.get("new_password", ""))
        else:
            ok, msg = auth.update_profile(user["id"], form.get("phone", ""), form.get("address", ""))
        refreshed = database.get_user_by_id(user["id"])
        body = render_template("profile.html", {"name": esc(refreshed["name"]), "email": esc(refreshed["email"]), "phone": esc(refreshed["phone"]), "address": esc(refreshed["address"])})
        return self.send_html(200, render_page("Profile", body, refreshed, error="" if ok else msg, success=msg if ok else ""))

    # Handles POST /book for both Calculate Estimate and Submit Booking.
    def handle_book_post(self, user, form):
        if form.get("action") == "estimate":
            est, err = estimator.calculate_estimate(form.get("package_id", ""), form.get("guest_count", ""), form.get("addons_list", []))
            return self.send_html(200, page_book(user, form, est=est, error=err))
        code, err = booking.submit_booking(user["id"], form)
        if err:
            est, _ = estimator.calculate_estimate(form.get("package_id", ""), form.get("guest_count", ""), form.get("addons_list", []))
            return self.send_html(200, page_book(user, form, est=est, error=err))
        return self.send_html(200, page_my_bookings(user, success="Booking " + code + " submitted with status Pending!"))

    # Handles POST /feedback for 1-5 star rating submission.
    def handle_feedback_post(self, user, form):
        bid = form.get("booking_id", "")
        ok, msg = billing.submit_feedback(bid, user["id"], form.get("rating", ""), form.get("comment", ""))
        if ok:
            return self.send_html(200, page_my_bookings(user, success=msg))
        return self.send_html(200, page_feedback_form(user, bid, error=msg))

    # Routes admin-only POST requests with role enforcement.
    def route_admin_post(self, path, user, form):
        if user["role"] != "admin":
            return self.send_html(403, render_page("Forbidden", '<div class="card"><h1>Access Denied</h1></div>', user, error="Admin privileges required."))
        if path == "/admin/packages":
            return self.handle_admin_packages_post(user, form)
        if path == "/admin/bookings":
            ok, msg = booking.change_booking_status(form.get("booking_id", ""), form.get("new_status", ""), form.get("remarks", ""))
            return self.send_html(200, page_admin_bookings(user, error="" if ok else msg, success=msg if ok else ""))
        if path == "/admin/assignments":
            return self.handle_admin_assignments_post(user, form)
        return self.send_html(404, render_page("Not Found", '<div class="card"><h1>404 Not Found</h1></div>', user))

    # Handles Add, Edit, and Delete actions on /admin/packages.
    def handle_admin_packages_post(self, user, form):
        act = form.get("action", "")
        if act == "delete":
            ok, msg = menu.remove_package(form.get("pkg_id", ""))
        elif act == "edit":
            ok, msg = menu.edit_package(form.get("pkg_id", ""), form.get("name", ""), form.get("category", ""), form.get("items", ""), form.get("price_per_plate", ""), form.get("is_available", "1"))
        else:
            ok, msg = menu.add_package(form.get("name", ""), form.get("category", ""), form.get("items", ""), form.get("price_per_plate", ""), form.get("is_available", "1"))
        return self.send_html(200, page_admin_packages(user, error="" if ok else msg, success=msg if ok else ""))

    # Handles staff and equipment allocation POST actions on /admin/assignments.
    def handle_admin_assignments_post(self, user, form):
        if form.get("action") == "assign_staff":
            ok, msg = assignment.assign_staff_to_booking(form.get("booking_id", ""), form.get("staff_id", ""), form.get("duty_note", ""))
        else:
            ok, msg = assignment.assign_inventory_to_booking(form.get("booking_id", ""), form.get("inventory_id", ""), form.get("quantity", ""))
        return self.send_html(200, page_admin_assignments(user, error="" if ok else msg, success=msg if ok else ""))


# Ensures database exists and starts the built-in multi-threaded HTTP server.
def run_server():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.exists("cms.db"):
        setup_db.setup_database()
    server = ThreadingHTTPServer((HOST, PORT), CMSHandler)
    print("Catering Management System running at http://" + HOST + ":" + str(PORT))
    server.serve_forever()


if __name__ == "__main__":
    run_server()
