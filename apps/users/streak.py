from datetime import timedelta

from django.utils import timezone

from .models import StreakLog

DAY_NAMES = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']
MAX_FREEZES = 3


def weekly_streak(user):
    """Status of each day (Mon..Sun) of the current week: active / freeze / missed / future."""
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    logs = StreakLog.objects.filter(user=user, date__gte=monday, date__lte=monday + timedelta(days=6))
    log_map = {log.date: log.log_type for log in logs}

    week = []
    for i in range(7):
        day = monday + timedelta(days=i)
        log_type = log_map.get(day)
        if day > today:
            status = 'future'
        elif log_type in ('active', 'freeze'):
            status = log_type
        else:
            status = 'missed'
        week.append({'name': DAY_NAMES[i], 'date': day, 'status': status, 'is_today': day == today})
    return week
