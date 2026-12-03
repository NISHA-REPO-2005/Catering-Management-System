import database


# Assigns a staff member to a Confirmed booking after checking clashes.
def assign_staff_to_booking(booking_id_text, staff_id_text, duty_note):
    if not booking_id_text.isdigit() or not staff_id_text.isdigit():
        return False, "Please select both a booking and a staff member."
    booking_id = int(booking_id_text)
    staff_id = int(staff_id_text)
    booking = database.get_booking_detail(booking_id)
    if not booking or booking["status"] != "Confirmed":
        return False, "Staff can only be assigned to Confirmed bookings."
    if database.is_staff_assigned_to_booking(booking_id, staff_id):
        return False, "This staff member is already assigned to this booking."
    if database.is_staff_busy_on_date(staff_id, booking["event_date"]):
        return False, "Staff member is already assigned to another event on " + booking["event_date"] + "."
    database.insert_booking_staff(booking_id, staff_id, duty_note.strip())
    return True, "Staff assigned successfully to " + booking["booking_code"] + "."


# Allocates an equipment quantity to a Confirmed booking if stock suffices.
def assign_inventory_to_booking(booking_id_text, inv_id_text, qty_text):
    if not booking_id_text.isdigit() or not inv_id_text.isdigit():
        return False, "Please select both a booking and an equipment item."
    booking = database.get_booking_detail(int(booking_id_text))
    if not booking or booking["status"] != "Confirmed":
        return False, "Equipment can only be assigned to Confirmed bookings."
    if not qty_text.strip().isdigit() or int(qty_text.strip()) <= 0:
        return False, "Requested quantity must be a positive whole number."
    qty = int(qty_text.strip())
    item = database.get_inventory_by_id(int(inv_id_text))
    if not item:
        return False, "Selected inventory item does not exist."
    if qty > item["available_qty"]:
        return False, "Requested quantity (" + str(qty) + ") exceeds available stock (" + str(item["available_qty"]) + ")."
    database.allocate_inventory(booking["id"], item["id"], qty)
    return True, "Allocated " + str(qty) + " " + item["unit"] + " of " + item["item_name"] + "."
