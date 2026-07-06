from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import HISTORY_RETENTION_DAYS
from app.services.monitoring import purge_old_results, run_check_for_all_due

scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    scheduler.add_job(run_check_for_all_due, "interval", seconds=10, id="run_due_checks", replace_existing=True)
    scheduler.add_job(
        purge_old_results,
        "interval",
        hours=6,
        id="purge_old_results",
        replace_existing=True,
        kwargs={"retention_days": HISTORY_RETENTION_DAYS},
    )
    scheduler.start()
