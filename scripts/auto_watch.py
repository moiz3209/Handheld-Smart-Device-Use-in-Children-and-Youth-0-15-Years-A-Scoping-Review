"""auto_watch.py - Silent multi-PC background watcher (6s debounce + 10-min GitHub pull)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import OFFICIAL_TITLE, REPO_ROOT, run_git  # noqa: E402

WATCHER_LOCK = REPO_ROOT / "scripts" / ".watcher.lock"
LOG_FILE = REPO_ROOT / "scripts" / "watcher.log"
DEBOUNCE_SECONDS = 6.0
PULL_INTERVAL_SECONDS = 600.0

IGNORED_SUBSTRINGS = (
    "_NEEDS_REVIEW",
    ".git",
    "__pycache__",
    "watcher.log",
    ".lock",
    "_agreement_summary.txt",
    "file_routing_audit.csv",
    "audit_status.json",
    "PROGRESS_DASHBOARD.md",
)
IGNORED_SUFFIXES = (".tmp", ".crdownload", ".part")


def _setup_logging() -> logging.Logger:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("auto_watch")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [auto_watch] %(levelname)s: %(message)s")
        fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def _notify_windows(title: str, message: str) -> None:
    """Best-effort lightweight Windows toast notification; fails silently."""
    try:
        ps_script = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
            "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            f"$template.GetElementsByTagName('text')[0].AppendChild($template.CreateTextNode('{title}')) > $null; "
            f"$template.GetElementsByTagName('text')[1].AppendChild($template.CreateTextNode('{message}')) > $null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($template); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Windows PowerShell').Show($toast)"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def _is_relevant_path(path_str: str) -> bool:
    p = Path(path_str)
    name = p.name
    if not name or name.startswith("~$") or name.startswith(".") or name == ".gitkeep":
        return False
    if p.suffix.lower() in IGNORED_SUFFIXES:
        return False
    norm = path_str.replace("\\", "/")
    if any(tok in norm for tok in IGNORED_SUBSTRINGS):
        return False
    if "/_DROP_HERE/" in norm:
        return True
    if ("/screening/" in norm or "/data/" in norm) and p.suffix.lower() == ".csv":
        return True
    return False


class DebouncedHandler(FileSystemEventHandler):
    """Triggers run_all.py after a quiet 6-second debounce window."""

    def __init__(self, logger: logging.Logger) -> None:
        super().__init__()
        self.logger = logger
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._suppress_until = 0.0

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        if time.time() < self._suppress_until:
            return
        src = getattr(event, "src_path", "")
        dest = getattr(event, "dest_path", "")
        if not (_is_relevant_path(src) or (dest and _is_relevant_path(dest))):
            return
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(DEBOUNCE_SECONDS, self._trigger_run_all)
            self._timer.daemon = True
            self._timer.start()

    def _trigger_run_all(self) -> None:
        self._suppress_until = time.time() + 15.0
        self.logger.info("Change detected; executing run_all.py...")
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
        res = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "run_all.py")],
            cwd=str(REPO_ROOT),
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._suppress_until = time.time() + 3.0
        if res.returncode == 0:
            _notify_windows("Scoping Review Synced", f"{OFFICIAL_TITLE}: Pipeline & GitHub sync complete.")
        else:
            self.logger.warning("run_all.py exited with code %s", res.returncode)


def _pull_now(logger: logging.Logger) -> None:
    res = run_git(["pull", "--rebase", "--autostash"])
    if res.returncode == 0:
        out = res.stdout.strip()
        if out and "Already up to date" not in out and "is up to date" not in out:
            logger.info("Pulled remote updates: %s", out)
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "03_build_outputs.py")],
                cwd=str(REPO_ROOT),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
    else:
        logger.warning("Background git pull failed/offline: %s", res.stderr.strip())


def main() -> int:
    os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
    os.environ.setdefault("GCM_INTERACTIVE", "never")
    logger = _setup_logging()
    WATCHER_LOCK.write_text(f"{os.getpid()}\n", encoding="utf-8")
    logger.info("Watcher starting in %s (PID %s)", REPO_ROOT, os.getpid())

    _pull_now(logger)

    handler = DebouncedHandler(logger)
    observer = Observer()
    for rel in ("_DROP_HERE", "screening", "data"):
        watch_path = REPO_ROOT / rel
        watch_path.mkdir(parents=True, exist_ok=True)
        observer.schedule(handler, str(watch_path), recursive=True)

    observer.start()
    last_pull = time.time()
    try:
        while True:
            time.sleep(5.0)
            if time.time() - last_pull >= PULL_INTERVAL_SECONDS:
                _pull_now(logger)
                last_pull = time.time()
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()
        WATCHER_LOCK.unlink(missing_ok=True)
        logger.info("Watcher stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
