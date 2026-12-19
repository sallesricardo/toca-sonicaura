"""Schemas Pydantic, um módulo por domínio; tudo é reexportado aqui (`from app.schemas import X`)."""
from app.schemas.user import AdminUserCreate, AdminUserUpdate, PasswordChange, Token, TokenData, UserBase, UserCreate, UserListItem, UserLogin, UserRead  # noqa: F401
from app.schemas.track import BulkFailure, BulkLicenseUpdate, BulkMetadataResult, BulkMetadataUpdate, MetadataUpdate, RandomTracksRequest, TrackBase, TrackLicenseUpdate, TrackRead  # noqa: F401
from app.schemas.scan import HealthRead, ScanRequest, ScanStatus  # noqa: F401
from app.schemas.audit import AuditPage, AuditPurgeRequest, AuditPurgeResult, AuditRead, AuditSummary  # noqa: F401
from app.schemas.duplicate import DuplicateGroup, ResolveAction, ResolveRequest, ResolveResult  # noqa: F401
from app.schemas.catalog import AlbumListItem, AlbumSuggestion, ArtistListItem, ArtistSuggestion, CountItem, StatsRead, SuggestionsRead  # noqa: F401
from app.schemas.trash import RestoreResult, TrashItemRead  # noqa: F401
from app.schemas.organize import OrganizeMove, OrganizeRequest, OrganizeResult  # noqa: F401
from app.schemas.now_playing import NowPlayingBeat, NowPlayingRead, NowPlayingTrack  # noqa: F401
from app.schemas.playlist import ExportInfo, ExportJobRead, PlaylistAddResult, PlaylistAddTracks, PlaylistCreate, PlaylistDetail, PlaylistExportRequest, PlaylistItem, PlaylistOrder, PlaylistSummary, PlaylistUpdate  # noqa: F401
from app.schemas.license import LicenseBase, LicenseCreate, LicenseRead, LicenseUpdate  # noqa: F401
from app.schemas.musicbrainz import MusicBrainzCandidate, MusicBrainzCoverRequest, MusicBrainzSearchResult  # noqa: F401
from app.schemas.lyrics import LyricsRead  # noqa: F401
from app.schemas.credits import CreditItem, CreditLicense, CreditsRead  # noqa: F401
from app.schemas.queue import QueueSource, QueueState  # noqa: F401
from app.schemas.stats import (  # noqa: F401
    DatabaseStats, FormatStat, LastScan, LibraryStats, NameCount, AdminStats, StorageStats, TableCount, TopPlayed, UsageStats,
)
from app.schemas.podcast import EpisodeRead, PodcastCheckResult, PodcastCreate, PodcastRead, PodcastUpdate  # noqa: F401
