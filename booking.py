import datetime
import database
import estimator

ALLOWED_TRANSITIONS = {
    "Pending": ["Confirmed", "Cancelled"],
    "Confirmed": ["Completed", "Cancelled"],
    "Completed": [],
    "Cancelled": [],
}


# Validates date string and ensures it is not in the past.
def validate_future_date(date_text):
    try:
        chosen = datetime.date.fromisoformat(date_text.strip())
    except ValueError:
        return "Please enter a valid event date in YYYY-MM-DD format."
    if chosen < datetime.date.today():
        return "Event date cannot be in the past."
    return ""


# Validates booking inputs and creates a new Pending booking.
def submit_booking(user_id, form):
    event_type = form.get("event_type", "").strip()
    event_date = form.get("event_date", "").strip()
    time_slot = form.get("time_slot", "").strip()
    venue = form.get("venue", "").strip()
    guests_text = form.get("guest_count", "").strip()
    package_id = form.get("package_id", "").strip()
    err = check_booking_rules(event_type, event_date, time_slot, venue, guests_text, package_id)
    if err:
        return None, err
    est, est_err = estimator.calculate_estimate(package_id, guests_text, form.get("addons_list", []))
    if est_err:
        return None, est_err
    return save_booking_row(user_id, int(package_id), event_type, event_date, time_slot, venue, est, form), ""


# Validates SRS 3.2.4.1 rules: venue, date, slot availability, and min 20 guests.
def check_booking_rules(event_type, event_date, time_slot, venue, guests_text, package_id):
    if event_type not in ["Wedding", "Birthday", "Corporate", "Other"]:
        return "Please choose a valid event type."
    date_err = validate_future_date(event_date)
    if date_err:
        return date_err
    if time_slot not in ["Lunch", "Dinner"]:
        return "Please choose Lunch or Dinner time slot."
    if not venue:
        return "Venue address is required."
    if not guests_text.isdigit() or int(guests_text) < 20:
        return "Minimum guest count for a booking is 20."
    if database.has_confirmed_slot(event_date, time_slot):
        return "This date and time slot is already taken by a Confirmed booking."
    return ""


# Inserts the validated booking row into SQLite and returns its booking code.
def save_booking_row(user_id, pkg_id, event_type, event_date, time_slot, venue, est, form):
    code = database.next_booking_code()
    notes = form.get("special_instructions", "").strip()
    row = (
        code, user_id, pkg_id, event_type, event_date, time_slot, venue,
        est["guests"], est["addons_text"], est["addons_cost"], est["subtotal"],
        est["service_charge"], est["gst"], est["grand_total"], notes, "Pending", "",
    )
    database.insert_booking(row)
    return code


# Validates and performs an admin booking status transition.
def change_booking_status(booking_id_text, new_status, remarks):
    if not booking_id_text.isdigit():
        return False, "Invalid booking ID."
    booking = database.get_booking_detail(int(booking_id_text))
    if not booking:
        return False, "Booking record not found."
    allowed = ALLOWED_TRANSITIONS.get(booking["status"], [])
    if new_status not in allowed:
        return False, "Invalid status transition from " + booking["status"] + " to " + new_status + "."
    if new_status == "Confirmed" and database.has_confirmed_slot(booking["event_date"], booking["time_slot"], booking["id"]):
        return False, "Cannot confirm: another Confirmed booking already uses this date and time slot."
    database.update_booking_status(booking["id"], new_status, remarks.strip())
    return True, "Booking " + booking["booking_code"] + " updated to " + new_status + "."
