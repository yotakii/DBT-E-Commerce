from datetime import datetime


def format_date(date_str):
    # Parse date in YYYY-MM-DD format and convert to Month D, YYYY
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    month_name = dt.strftime("%B")
    day = str(int(dt.strftime("%d")))  # Remove leading zero
    year = dt.strftime("%Y")
    return f"{month_name} {day}, {year}"


def format_iso_datetime(iso_str):
    # Parse the ISO 8601 string into a datetime object
    dt = datetime.strptime(iso_str, "%Y-%m-%dT%H:%M:%S")
    # Format as "Month D, YYYY" and "HH:MM:SS AM/PM"
    month_name = dt.strftime("%B")
    day = str(int(dt.strftime("%d")))  # Remove leading zero
    year = dt.strftime("%Y")
    date_str = f"{month_name} {day}, {year}"
    time_str = dt.strftime("%I:%M:%S %p")  # 12-hour format with AM/PM

    return {
        "date": date_str,
        "time": time_str
    }
