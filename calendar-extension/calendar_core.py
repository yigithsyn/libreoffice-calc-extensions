import calendar
from datetime import date, datetime, timedelta


MONTH_NAMES = (
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
)


def parse_date(value):
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except (AttributeError, ValueError) as exc:
        raise ValueError("Tarih YYYY-MM-DD biçiminde olmalıdır.") from exc


def validate_event(title, event_date, start_time, end_time, description):
    title = title.strip()
    if not title:
        raise ValueError("Etkinlik başlığı boş olamaz.")

    parsed_date = parse_date(event_date)
    try:
        start = datetime.strptime(start_time.strip(), "%H:%M").time()
        end = datetime.strptime(end_time.strip(), "%H:%M").time()
    except (AttributeError, ValueError) as exc:
        raise ValueError("Saatler HH:MM biçiminde olmalıdır.") from exc
    if end <= start:
        raise ValueError("Bitiş saati başlangıç saatinden sonra olmalıdır.")

    return {
        "title": title,
        "date": parsed_date.isoformat(),
        "start": start.strftime("%H:%M"),
        "end": end.strftime("%H:%M"),
        "description": description.strip(),
    }


def month_dates(year, month):
    weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(year, month)
    return [
        [day if day.month == month else None for day in week]
        for week in weeks
    ]


def month_sheet_name(month):
    if month < 1 or month > len(MONTH_NAMES):
        raise ValueError("Ay 1 ile 12 arasında olmalıdır.")
    return MONTH_NAMES[month - 1]


def format_day_cell(day, events):
    lines = [str(day.day)]
    for event in sorted(events, key=lambda item: (item["start"], item["title"].casefold())):
        lines.append("{} {}".format(event["start"], event["title"]))
    return "\n".join(lines)
