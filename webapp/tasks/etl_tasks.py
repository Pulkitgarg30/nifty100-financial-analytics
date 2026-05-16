"""
Celery tasks for scheduled ETL refresh, ML scoring, and analytics.

Schedule (configured via django-celery-beat):
    run_etl_pipeline    — Daily  01:00 AM  — Clean + load (scripts 2 & 3)
    score_all_companies — Daily  02:00 AM  — Recalculate health scores
    generate_pros_cons  — Daily  02:30 AM  — Re-run pros/cons rule engine
    detect_anomalies    — Weekly Sunday    — Z-score anomaly detection
    detect_trends       — Weekly Sunday    — Linear regression trend labels
    invalidate_cache    — Triggered after score/pros-cons tasks complete

Beat schedule (add to settings/base.py CELERY_BEAT_SCHEDULE or configure
via Admin → Periodic Tasks if using django-celery-beat):

    "run_etl_pipeline":    crontab(hour=1,  minute=0)
    "score_all_companies": crontab(hour=2,  minute=0)
    "generate_pros_cons":  crontab(hour=2,  minute=30)
    "detect_anomalies":    crontab(day_of_week=0, hour=3, minute=0)
    "detect_trends":       crontab(day_of_week=0, hour=3, minute=30)
"""

import logging
import subprocess
import sys
from pathlib import Path

from celery import shared_task, chain

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _run_script(script_path: Path, *args) -> None:
    """Run an ETL script as a subprocess and raise on non-zero exit."""
    cmd = [sys.executable, str(script_path)] + list(args)
    logger.info("Running: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(PROJECT_ROOT))
    if result.stdout:
        logger.info(result.stdout)
    if result.stderr:
        logger.warning(result.stderr)
    if result.returncode != 0:
        raise RuntimeError(
            f"Script failed with exit code {result.returncode}:\n{result.stderr}"
        )


@shared_task(bind=True, name="tasks.run_etl_pipeline", max_retries=2)
def run_etl_pipeline(self):
    """
    Daily ETL refresh: transform + load (steps 2 and 3 only).
    Extract (step 1) is run manually when source Excel files are updated.
    Scheduled: daily 01:00 AM.
    """
    try:
        logger.info("ETL pipeline starting …")
        _run_script(PROJECT_ROOT / "etl" / "02_transform.py")
        _run_script(PROJECT_ROOT / "etl" / "03_load.py")
        logger.info("ETL pipeline complete.")
        return {"status": "success"}
    except Exception as exc:
        logger.error("ETL pipeline failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


@shared_task(bind=True, name="tasks.score_all_companies", max_retries=2)
def score_all_companies(self):
    """
    Recalculate ML health scores for all 100 companies and persist to DB.
    Scheduled: daily 02:00 AM (after ETL pipeline completes).
    Triggers invalidate_cache on success.
    """
    try:
        logger.info("ML scoring starting …")
        _run_script(PROJECT_ROOT / "etl" / "04_ml_score.py", "--load")
        logger.info("ML scoring complete.")
        invalidate_cache.delay(reason="score_all_companies")
        return {"status": "success"}
    except Exception as exc:
        logger.error("ML scoring failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


@shared_task(bind=True, name="tasks.generate_pros_cons", max_retries=2)
def generate_pros_cons(self):
    """
    Re-run auto pros/cons rule engine for all companies and persist to DB.
    Scheduled: daily 02:30 AM (after ML scoring completes).
    Triggers invalidate_cache on success.
    """
    try:
        logger.info("Pros/cons generation starting …")
        _run_script(PROJECT_ROOT / "etl" / "05_pros_cons.py", "--load")
        logger.info("Pros/cons generation complete.")
        invalidate_cache.delay(reason="generate_pros_cons")
        return {"status": "success"}
    except Exception as exc:
        logger.error("Pros/cons generation failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


@shared_task(bind=True, name="tasks.detect_anomalies", max_retries=1)
def detect_anomalies(self):
    """
    Z-score anomaly detection across all fact tables.
    Flags unusual company-year combinations and writes to fact_anomaly_flags.
    Scheduled: weekly Sunday 03:00 AM.
    """
    try:
        logger.info("Anomaly detection starting …")
        _run_script(PROJECT_ROOT / "etl" / "06_anomaly_detect.py", "--load")
        logger.info("Anomaly detection complete.")
        return {"status": "success"}
    except Exception as exc:
        logger.error("Anomaly detection failed: %s", exc)
        raise self.retry(exc=exc, countdown=600)


@shared_task(bind=True, name="tasks.detect_trends", max_retries=1)
def detect_trends(self):
    """
    Linear regression trend analysis for all companies (UP/FLAT/DOWN labels).
    Scheduled: weekly Sunday 03:30 AM.
    """
    try:
        logger.info("Trend analysis starting …")
        _run_script(PROJECT_ROOT / "etl" / "07_trend_analysis.py", "--load")
        logger.info("Trend analysis complete.")
        return {"status": "success"}
    except Exception as exc:
        logger.error("Trend analysis failed: %s", exc)
        raise self.retry(exc=exc, countdown=600)


@shared_task(name="tasks.invalidate_cache")
def invalidate_cache(reason: str = "manual") -> dict:
    """
    Clear Redis cache keys for company health data.
    Called automatically after score_all_companies and generate_pros_cons.
    """
    try:
        import django
        from django.core.cache import cache

        deleted = cache.delete_pattern("company:*")
        deleted += cache.delete_pattern("sector:*")
        deleted += cache.delete_pattern("health:*")
        logger.info("Cache invalidated (%s) — %d keys cleared.", reason, deleted)
        return {"status": "success", "keys_cleared": deleted, "reason": reason}
    except Exception as exc:
        logger.warning("Cache invalidation failed (%s): %s", reason, exc)
        return {"status": "skipped", "error": str(exc)}


# ── Legacy task aliases (kept for backward-compat with existing beat entries) ──

@shared_task(bind=True, name="tasks.refresh_warehouse", max_retries=2)
def refresh_warehouse(self):
    """Alias for run_etl_pipeline — kept for existing beat schedule entries."""
    return run_etl_pipeline.apply(throw=True).get()


@shared_task(bind=True, name="tasks.refresh_ml_scores", max_retries=2)
def refresh_ml_scores(self):
    """Alias for score_all_companies — kept for existing beat schedule entries."""
    return score_all_companies.apply(throw=True).get()
