"""Entry point for Docker/gunicorn: `gunicorn wsgi:app`.

Prepares MongoDB indexes in the background (retrying while the database container
starts), so the web page opens at once even with no database or API keys set."""
import threading
import time

import config
import database
from app import app  # noqa: F401  (gunicorn imports `app` from here)


def _prepare_database():
    if config.is_placeholder(config.MONGO_URI):
        print("[WARN] MONGO_URI is not set: the site opens, but sign-up and data need a database.")
        return
    for _ in range(20):
        ok, _msg = database.test_connection()
        if ok:
            try:
                database.init_indexes()
                print("[OK] MongoDB connected, indexes ready")
            except Exception as e:  # keep the site up even if index setup fails
                print("[WARN] Index setup skipped:", type(e).__name__)
            return
        time.sleep(3)
    print("[WARN] MongoDB not reachable yet; the site is up, data features will retry per request.")


threading.Thread(target=_prepare_database, daemon=True).start()
