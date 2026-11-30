"""Who watches the channel: countries, age and gender, devices, traffic sources (YouTube Analytics, last 28 days).

  python -m bot.audience     (prints a short report; read-only)
"""
import datetime as dt

from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

from .util import env
from .youtube import TOKEN_URI


def main() -> None:
    creds = Credentials(token=None, refresh_token=env("YT_REFRESH_TOKEN"), client_id=env("YT_CLIENT_ID"),
                        client_secret=env("YT_CLIENT_SECRET"), token_uri=TOKEN_URI)
    ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
    end = dt.date.today()
    start = end - dt.timedelta(days=28)

    def q(dimensions, metrics, sort=None, n=15):
        try:
            res = ya.reports().query(ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
                                     dimensions=dimensions, metrics=metrics, sort=sort, maxResults=n).execute()
            return res.get("rows") or []
        except Exception as exc:
            print(f"  ({dimensions}: not available: {str(exc)[-160:]})")
            return []

    total = sum(r[1] for r in q("day", "views", n=60))
    print(f"AUDIENCE {start} – {end}: {total} views")
    print("COUNTRIES (views, minutes watched, avg % watched):")
    for c, v, m, p in q("country", "views,estimatedMinutesWatched,averageViewPercentage", "-views"):
        print(f"  {c}: {v} views ({100 * v / max(total, 1):.0f}%), {m} min, {p:.0f}% watched")
    print("AGE / GENDER (% of viewers):")
    for a, g, p in q("ageGroup,gender", "viewerPercentage", None, 30):
        if p >= 1:
            print(f"  {a} {g}: {p:.0f}%")
    print("DEVICES:")
    for d, v in q("deviceType", "views", "-views"):
        print(f"  {d}: {v}")
    print("HOW PEOPLE FIND THE VIDEOS:")
    for s, v in q("insightTrafficSourceType", "views", "-views"):
        print(f"  {s}: {v}")
    sub = q("day", "subscribersGained,subscribersLost", n=60)
    print(f"SUBSCRIBERS: +{sum(r[1] for r in sub)} / -{sum(r[2] for r in sub)}")


if __name__ == "__main__":
    main()
