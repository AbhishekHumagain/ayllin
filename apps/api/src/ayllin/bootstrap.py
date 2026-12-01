"""Composition root. Concrete dependencies are assembled here, outside use cases."""

from dataclasses import dataclass
from pathlib import Path

from ayllin.application.accounts import AccountService, SpeechService
from ayllin.application.dashboard import DashboardService
from ayllin.application.jobs import JobEmailService
from ayllin.application.voice import VoiceService
from ayllin.infrastructure.accounts import LocalAccountRepository, PiperSpeechEngine
from ayllin.infrastructure.job_repository import LocalJobRepository
from ayllin.infrastructure.projections import (
    LocalNotificationStatus,
    MarkdownProjectNotes,
    SqliteActivityRepository,
    SqliteImportOverview,
)


@dataclass(frozen=True)
class Services:
    jobs: JobEmailService
    dashboard: DashboardService
    voice: VoiceService
    accounts: AccountService
    speech: SpeechService
    imports: SqliteImportOverview
    notifications: LocalNotificationStatus


def build_services() -> Services:
    imports = SqliteImportOverview()
    jobs = JobEmailService(LocalJobRepository(), imports, LocalNotificationStatus())
    dashboard = DashboardService(imports, jobs, SqliteActivityRepository())
    notes = MarkdownProjectNotes(Path("docs/STATUS.md"))
    return Services(
        jobs,
        dashboard,
        VoiceService(dashboard, notes),
        AccountService(LocalAccountRepository(), LocalNotificationStatus()),
        SpeechService(PiperSpeechEngine()),
        imports,
        LocalNotificationStatus(),
    )
