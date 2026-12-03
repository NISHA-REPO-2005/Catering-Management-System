import datetime
import database


# Retrieves or generates an invoice for a Confirmed or Completed booking.
def get_or_issue_invoice(booking_id_text, user):
    if not booking_id_text.isdigit():
        return None, None, "Invalid booking ID."
    booking = database.get_booking_detail(int(booking_id_text))
    if not booking:
        return None, None, "Missing booking record."
    if user["role"] != "admin" and booking["user_id"] != user["id"]:
        return None, None, "Access denied: you can only view invoices for your own bookings."
    if booking["status"] not in ["Confirmed", "Completed"]:
        return None, None, "Invoice is only available for Confirmed or Completed bookings."
    invoice = database.get_invoice_by_booking(booking["id"])
    if not invoice:
        today = datetime.date.today().isoformat()
        invoice = database.create_invoice(booking["id"], today, booking["grand_total"])
    return booking, invoice, ""


# Validates and saves customer feedback once for a Completed booking.
def submit_feedback(booking_id_text, user_id, rating_text, comment):
    if not booking_id_text.isdigit():
        return False, "Invalid booking ID."
    booking = database.get_booking_detail(int(booking_id_text))
    if not booking or booking["user_id"] != user_id:
        return False, "Booking not found for your account."
    if booking["status"] != "Completed":
        return False, "Feedback can only be submitted after the event is Completed."
    if database.get_feedback_by_booking(booking["id"]):
        return False, "Feedback has already been submitted for this booking."
    if not rating_text or rating_text not in ["1", "2", "3", "4", "5"]:
        return False, "Please select a star rating between 1 and 5."
    today = datetime.date.today().isoformat()
    database.insert_feedback(booking["id"], user_id, int(rating_text), comment.strip(), today)
    return True, "Thank you! Your feedback has been submitted."


# Computes average star rating across all submitted reviews.
def get_feedback_summary():
    reviews = database.get_all_feedback()
    if not reviews:
        return reviews, 0.0
    total = 0
    for r in reviews:
        total += r["rating"]
    avg = round(total / len(reviews), 2)
    return reviews, avg
