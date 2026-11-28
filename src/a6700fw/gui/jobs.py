"""Run blocking work off the UI thread; every job is written to history.jsonl."""
from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from a6700fw.history import log_event


class _Signals(QObject):
    progress = Signal(str)
    done = Signal(object)
    failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, fn: Callable[[Callable[[str], None]], object]) -> None:
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn(self.signals.progress.emit)
        except Exception as exc:  # noqa: BLE001 - reported to the user and to history
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.signals.done.emit(result)


class JobRunner(QObject):
    log = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, actor: str) -> None:
        super().__init__()
        self.actor = actor
        self._pool = QThreadPool.globalInstance()
        self._active: set[_Job] = set()

    @property
    def busy(self) -> bool:
        return bool(self._active)

    def run(
        self,
        action: str,
        fn: Callable[[Callable[[str], None]], object],
        *,
        on_done: Callable[[object], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        summarize: Callable[[object], tuple[bool, str]] | None = None,
    ) -> None:
        job = _Job(fn)
        self._active.add(job)
        self.busy_changed.emit(True)
        self.log.emit(f"▶ {action}")
        job.signals.progress.connect(lambda msg: self.log.emit(f"   {msg}"))
        job.signals.done.connect(lambda result: self._finish(job, action, result, on_done, summarize))
        job.signals.failed.connect(lambda err: self._fail(job, action, err, on_error))
        self._pool.start(job)

    def _finish(self, job, action, result, on_done, summarize) -> None:
        ok, detail = summarize(result) if summarize else (True, "")
        log_event(self.actor, action, ok=ok, detail=detail)
        self.log.emit(f"{'✔' if ok else '✖'} {action}{' — ' + detail if detail else ''}")
        self._release(job)
        if on_done:
            on_done(result)

    def _fail(self, job, action, err, on_error) -> None:
        log_event(self.actor, action, ok=False, detail=err)
        self.log.emit(f"✖ {action} — {err}")
        self._release(job)
        if on_error:
            on_error(err)

    def _release(self, job: _Job) -> None:
        self._active.discard(job)
        self.busy_changed.emit(self.busy)