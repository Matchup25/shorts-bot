"""Holidays and seasonal moments our (mostly American) viewers are about to live, so World Explained can
explain the history or science behind them at the right time (e.g. why Christmas is on December 25).

  python -m bot.occasions            # what is coming up in the next 4 weeks
"""
import datetime as dt


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    """n-th weekday of a month (weekday: Monday=0); n=-1 for the last one."""
    if n > 0:
        d = dt.date(year, month, 1)
        d += dt.timedelta(days=(weekday - d.weekday()) % 7)
        return d + dt.timedelta(weeks=n - 1)
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year: int) -> dt.date:
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month, day = divmod(h + l_ - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def _year(y: int) -> list:
    mon, thu, sun = 0, 3, 6
    thanksgiving = _nth_weekday(y, 11, thu, 4)
    return [
        (dt.date(y, 1, 1), "New Year's Day"),
        (_nth_weekday(y, 1, mon, 3), "Martin Luther King Jr. Day"),
        (dt.date(y, 2, 2), "Groundhog Day"),
        (_nth_weekday(y, 2, sun, 2), "Super Bowl (played in early or mid February)"),
        (dt.date(y, 2, 14), "Valentine's Day"),
        (_nth_weekday(y, 2, mon, 3), "Presidents' Day"),
        (_nth_weekday(y, 3, sun, 2), "clocks go forward (daylight saving time starts)"),
        (dt.date(y, 3, 17), "St. Patrick's Day"),
        (dt.date(y, 3, 20), "spring equinox"),
        (dt.date(y, 4, 1), "April Fools' Day"),
        (_easter(y), "Easter"),
        (dt.date(y, 4, 22), "Earth Day"),
        (_nth_weekday(y, 5, sun, 2), "Mother's Day"),
        (_nth_weekday(y, 5, mon, -1), "Memorial Day"),
        (_nth_weekday(y, 6, sun, 3), "Father's Day"),
        (dt.date(y, 6, 19), "Juneteenth"),
        (dt.date(y, 6, 21), "summer solstice, the longest day"),
        (dt.date(y, 7, 4), "Independence Day (Fourth of July)"),
        (_nth_weekday(y, 9, mon, 1), "Labor Day"),
        (dt.date(y, 9, 22), "autumn equinox"),
        (dt.date(y, 10, 31), "Halloween"),
        (_nth_weekday(y, 11, sun, 1), "clocks go back (daylight saving time ends)"),
        (dt.date(y, 11, 11), "Veterans Day"),
        (thanksgiving, "Thanksgiving"),
        (thanksgiving + dt.timedelta(days=1), "Black Friday"),
        (dt.date(y, 12, 21), "winter solstice, the shortest day"),
        (dt.date(y, 12, 25), "Christmas"),
        (dt.date(y, 12, 31), "New Year's Eve"),
    ]


def upcoming(today: dt.date | None = None, days: int = 28) -> list:
    """Occasions from today to `days` ahead, as short text, nearest first."""
    today = today or dt.date.today()
    found = [(d, name) for y in (today.year, today.year + 1) for d, name in _year(y)
             if 0 <= (d - today).days <= days]
    out = []
    for d, name in sorted(found):
        left = (d - today).days
        when = "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days"
        # an approximate occasion keeps its own wording instead of an exact date
        out.append(name if "(" in name else f"{name} ({d:%B} {d.day}, {when})")
    return out


if __name__ == "__main__":
    print("\n".join(upcoming()) or "(nothing in the next 4 weeks)")
