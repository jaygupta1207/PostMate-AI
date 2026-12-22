
import os
import json

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

ROUTINE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "routine.json"
)

DAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6
}


def save_routine(slots):
    try:
        validated_slots = []

        for slot in slots:
            day = slot["day"].strip().lower()
            time = slot["time"].strip()

            if day not in DAYS:
                raise ValueError(f"Invalid day: {day}")

            datetime.strptime(time, "%H:%M")

            validated_slots.append({
                "day": day.capitalize(),
                "time": time
            })

        if not validated_slots:
            return False

        with open(ROUTINE_FILE, "w", encoding="utf-8") as file:
            json.dump(validated_slots, file, indent=4)

        return True

    except Exception as e:
        print("Routine save error:", e)
        return False


def load_routine():
    if not os.path.exists(ROUTINE_FILE):
        return []

    try:
        with open(ROUTINE_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except Exception as e:
        print("Routine load error:", e)
        return []


def delete_routine():
    try:
        if os.path.exists(ROUTINE_FILE):
            os.remove(ROUTINE_FILE)
            return True

        return False

    except Exception as e:
        print("Routine delete error:", e)
        return False


def get_next_slot():
    slots = load_routine()

    if not slots:
        return None

    now = datetime.now(IST)
    available_slots = []

    for slot in slots:
        day = slot["day"].lower()

        if day not in DAYS:
            continue

        target_time = datetime.strptime(
            slot["time"], "%H:%M"
        ).time()

        days_ahead = (DAYS[day] - now.weekday()) % 7

        candidate = now.replace(
            hour=target_time.hour,
            minute=target_time.minute,
            second=0,
            microsecond=0
        ) + timedelta(days=days_ahead)

        if candidate <= now:
            candidate += timedelta(days=7)

        available_slots.append(candidate)

    return min(available_slots) if available_slots else None


def format_next_slot():
    next_slot = get_next_slot()

    if next_slot is None:
        return "Weekly routine set nahi hai."

    return next_slot.strftime(
        "%A, %d %B %Y at %I:%M %p IST"
    )
