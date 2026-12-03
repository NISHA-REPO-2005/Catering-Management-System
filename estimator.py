import database

ADDONS = {
    "Decoration": 5000.0,
    "Live Counter": 8000.0,
    "Extra Desserts": 3000.0,
    "Extra Waiters": 4000.0,
}


# Calculates an itemized catering estimate and returns (estimate_dict, error_message).
def calculate_estimate(package_id_text, guest_count_text, selected_addons):
    if not package_id_text or not package_id_text.isdigit():
        return None, "Please select a catering package."
    pkg = database.get_package_by_id(int(package_id_text))
    if not pkg or pkg["is_available"] != 1:
        return None, "Selected package is invalid or unavailable."
    try:
        guests = int(guest_count_text.strip())
    except ValueError:
        return None, "Guest count must be a whole number."
    if guests <= 0:
        return None, "Guest count must be greater than zero."
    return build_breakdown(pkg, guests, selected_addons), ""


# Computes subtotal, 10% service charge, 5% GST, and grand total.
def build_breakdown(pkg, guests, selected_addons):
    plate_total = round(pkg["price_per_plate"] * guests, 2)
    addon_names, addons_cost = summarize_addons(selected_addons)
    subtotal = round(plate_total + addons_cost, 2)
    service_charge = round(subtotal * 0.10, 2)
    gst = round(subtotal * 0.05, 2)
    grand_total = round(subtotal + service_charge + gst, 2)
    return {
        "package_name": pkg["name"],
        "price_per_plate": pkg["price_per_plate"],
        "guests": guests,
        "plate_total": plate_total,
        "addons_text": ", ".join(addon_names) if addon_names else "None",
        "addons_cost": addons_cost,
        "subtotal": subtotal,
        "service_charge": service_charge,
        "gst": gst,
        "grand_total": grand_total,
    }


# Sums the costs and names of valid checked add-ons.
def summarize_addons(selected_addons):
    names = []
    cost = 0.0
    for name in selected_addons:
        if name in ADDONS:
            names.append(name)
            cost += ADDONS[name]
    return names, round(cost, 2)
