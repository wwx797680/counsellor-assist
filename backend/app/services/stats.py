from datetime import timedelta

from app.database import enquiries, utcnow

STATUS_ORDER = ["new", "contacted", "documents pending", "applied", "visa in process", "closed"]


def enquiry_stats() -> dict:
    now = utcnow()
    week_starts = _last_eight_mondays(now)
    window_start = week_starts[0]
    rows = list(
        enquiries().aggregate(
            [
                {
                    "$facet": {
                        "by_status": [
                            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
                        ],
                        "new_per_week": [
                            {"$match": {"created_at": {"$gte": window_start}}},
                            {
                                "$group": {
                                    "_id": {
                                        "$dateToString": {
                                            "format": "%Y-%m-%d",
                                            "date": {
                                                "$dateTrunc": {
                                                    "date": "$created_at",
                                                    "unit": "week",
                                                    "startOfWeek": "monday",
                                                }
                                            },
                                        }
                                    },
                                    "count": {"$sum": 1},
                                }
                            },
                        ],
                        "top_courses": [
                            {"$group": {"_id": "$course", "count": {"$sum": 1}}},
                            {"$sort": {"count": -1, "_id": 1}},
                            {"$limit": 5},
                        ],
                        "new_to_applied": [
                            {
                                "$project": {
                                    "new_at": _earliest_status("new"),
                                    "applied_at": _earliest_status("applied"),
                                }
                            },
                            {"$match": {"new_at": {"$ne": None}, "applied_at": {"$ne": None}}},
                            {
                                "$project": {
                                    "days": {
                                        "$divide": [
                                            {"$subtract": ["$applied_at", "$new_at"]},
                                            86_400_000,
                                        ]
                                    }
                                }
                            },
                            {
                                "$group": {
                                    "_id": None,
                                    "average_days": {"$avg": "$days"},
                                    "sample_size": {"$sum": 1},
                                }
                            },
                        ],
                    }
                }
            ]
        )
    )
    result = rows[0] if rows else {}
    counts = {item["_id"]: item["count"] for item in result.get("by_status", [])}
    weeks = {item["_id"]: item["count"] for item in result.get("new_per_week", [])}
    average_row = (result.get("new_to_applied") or [None])[0]
    average = None
    sample_size = 0
    if average_row:
        average = round(float(average_row["average_days"]), 1)
        sample_size = average_row["sample_size"]
    return {
        "count_by_status": [{"status": status, "count": counts.get(status, 0)} for status in STATUS_ORDER],
        "new_per_week": [
            {
                "week_start": start.date().isoformat(),
                "count": weeks.get(start.date().isoformat(), 0),
            }
            for start in week_starts
        ],
        "top_courses": [
            {"course": item["_id"], "count": item["count"]} for item in result.get("top_courses", [])
        ],
        "average_days_new_to_applied": average,
        "new_to_applied_sample_size": sample_size,
    }


def _earliest_status(status: str) -> dict:
    return {
        "$min": {
            "$map": {
                "input": {
                    "$filter": {
                        "input": "$status_history",
                        "as": "event",
                        "cond": {"$eq": ["$$event.status", status]},
                    }
                },
                "as": "event",
                "in": "$$event.changed_at",
            }
        }
    }


def _last_eight_mondays(now):
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return [monday - timedelta(weeks=offset) for offset in range(7, -1, -1)]
