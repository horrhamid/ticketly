import logging

from celery import shared_task
from django.utils import timezone

from .models import Ticket

logger = logging.getLogger(__name__)


@shared_task
def send_daily_ticket_digest():
    open_count = Ticket.objects.filter(status=Ticket.Status.OPEN).count()
    logger.info(
        "Daily ticket digest at %s: %s open tickets",
        timezone.now().isoformat(),
        open_count,
    )
    return {"open_tickets": open_count, "generated_at": timezone.now().isoformat()}
