"""Composition root. Concrete dependencies are assembled here, outside use cases."""

from dataclasses import dataclass
from pathlib import Path

from ayllin.application.accounts import AccountService, SpeechService
from ayllin.application.connection_transfer import ConnectionTransferService
from ayllin.application.conversations import ConversationService
from ayllin.application.dashboard import DashboardService
from ayllin.application.jobs import JobEmailService
from ayllin.application.projects import NetryxaService
from ayllin.application.voice import VoiceService
from ayllin.infrastructure.accounts import LocalAccountRepository, PiperSpeechEngine
from ayllin.infrastructure.connection_transfer import LocalConnectionImporter
from ayllin.infrastructure.conversation_context import ConnectedConversationContext
from ayllin.infrastructure.conversation_store import StoredConversations
from ayllin.infrastructure.job_repository import LocalJobRepository
from ayllin.infrastructure.netryxa import NetryxaTemplate
from ayllin.infrastructure.ollama import OllamaModel
from ayllin.infrastructure.projections import (
    LocalNotificationStatus,
    MarkdownProjectNotes,
    StoredActivityRepository,
    StoredImportOverview,
)


@dataclass(frozen=True)
class Services:
    jobs: JobEmailService
    dashboard: DashboardService
    voice: VoiceService
    accounts: AccountService
    speech: SpeechService
    imports: StoredImportOverview
    notifications: LocalNotificationStatus
    transfer: ConnectionTransferService
    projects: NetryxaService

    conversations: ConversationService


def build_services() -> Services:
    imports = StoredImportOverview()
    jobs = JobEmailService(LocalJobRepository(), imports, LocalNotificationStatus())
    dashboard = DashboardService(imports, jobs, StoredActivityRepository())
    notes = MarkdownProjectNotes(Path("docs/STATUS.md"))
    return Services(
        jobs,
        dashboard,
        VoiceService(dashboard, notes),
        AccountService(LocalAccountRepository(), LocalNotificationStatus()),
        SpeechService(PiperSpeechEngine()),
        imports,
        LocalNotificationStatus(),
        ConnectionTransferService(LocalConnectionImporter()),
        NetryxaService(NetryxaTemplate()),
        ConversationService(
            StoredConversations(),
            OllamaModel(),
            ConnectedConversationContext(dashboard, jobs, imports, notes),
        ),
    )
