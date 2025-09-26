import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ticketly.settings")

app = Celery("ticketly")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    from celery.utils.log import get_task_logger

    logger = get_task_logger(__name__)
    logger.info("Debug task executed %s", self.request.id)
