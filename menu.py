import database

VALID_CATEGORIES = ["Veg", "Non-Veg", "Custom"]


# Validates package fields and returns (parsed_price, error_message).
def validate_package_inputs(name, category, items, price_text):
    if not name.strip() or not items.strip():
        return None, "Package name and included items cannot be blank."
    if category not in VALID_CATEGORIES:
        return None, "Category must be Veg, Non-Veg, or Custom."
    try:
        price = float(price_text.strip())
    except ValueError:
        return None, "Per-plate price must be a valid number."
    if price < 0:
        return None, "Per-plate price cannot be negative."
    return round(price, 2), ""


# Adds a new catering package for the admin catalog.
def add_package(name, category, items, price_text, is_available):
    price, err = validate_package_inputs(name, category, items, price_text)
    if err:
        return False, err
    avail = 1 if is_available == "1" else 0
    database.insert_package(name.strip(), category, items.strip(), price, avail)
    return True, "Package added successfully."


# Updates an existing catering package by ID.
def edit_package(pkg_id_text, name, category, items, price_text, is_available):
    if not pkg_id_text.isdigit():
        return False, "Invalid package ID."
    price, err = validate_package_inputs(name, category, items, price_text)
    if err:
        return False, err
    avail = 1 if is_available == "1" else 0
    database.update_package(int(pkg_id_text), name.strip(), category, items.strip(), price, avail)
    return True, "Package updated successfully."


# Deletes a package by ID if no bookings depend on it.
def remove_package(pkg_id_text):
    if not pkg_id_text.isdigit():
        return False, "Invalid package ID."
    pkg_id = int(pkg_id_text)
    if database.count_bookings_for_package(pkg_id) > 0:
        return False, "Cannot delete package because existing bookings reference it. Mark it unavailable instead."
    database.delete_package(pkg_id)
    return True, "Package deleted successfully."


# Parses optional price filter values safely for customer catalog search.
def parse_optional_price(text):
    cleaned = text.strip() if text else ""
    if not cleaned:
        return None, ""
    try:
        val = float(cleaned)
        if val < 0:
            return None, "Price filter cannot be negative."
        return val, ""
    except ValueError:
        return None, "Price filter must be a numeric value."


# Searches available packages by category, price range, and keyword.
def browse_packages(category, min_price_text, max_price_text, keyword):
    min_p, err1 = parse_optional_price(min_price_text)
    if err1:
        return [], err1
    max_p, err2 = parse_optional_price(max_price_text)
    if err2:
        return [], err2
    if min_p is not None and max_p is not None and min_p > max_p:
        return [], "Minimum price cannot exceed maximum price."
    clean_kw = keyword.strip() if keyword else ""
    results = database.search_packages(category, min_p, max_p, clean_kw)
    return results, ""
