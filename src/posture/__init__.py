"""Runtime-agnostic CCM (Continuous Control Monitoring) data collection.

The entire contract: credentials in, DataFrame out.

    from posture import CCM

    ccm = CCM("crowdstrike")
    df = ccm.collect("hosts")
"""

from __future__ import annotations

import logging
import os
from typing import Any

from dotenv import dotenv_values, find_dotenv, load_dotenv

from posture._version_check import check_for_update
from posture.base import Collector
from posture.exceptions import (
    AuthenticationError,
    IncompleteCollection,
    PostureError,
    RateLimitExhausted,
    ResourceUnknown,
    SourceUnknown,
    StorageConfigError,
    StorageError,
    StorageWriteError,
)
from posture.storage import open_storage, storage_catalog, write_storage

logging.getLogger("posture").addHandler(logging.NullHandler())

logger = logging.getLogger("posture")
_dotenv_path = find_dotenv(usecwd=True)
#: Keys the auto-loaded .env actually set — i.e. not already in the
#: environment, since load_dotenv never overrides. Lets the CLI's --env swap
#: in a different file without this one's values leaking into that run.
_DOTENV_KEYS = frozenset(dotenv_values(_dotenv_path)) - frozenset(os.environ)
load_dotenv(_dotenv_path)
logger.debug("loaded .env via python-dotenv")

__version__ = "2.1.0"

__all__ = [
    "CCM",
    "AuthenticationError",
    "IncompleteCollection",
    "PostureError",
    "RateLimitExhausted",
    "ResourceUnknown",
    "SourceUnknown",
    "StorageConfigError",
    "StorageError",
    "StorageWriteError",
    "catalog",
    "check_for_update",
    "open_storage",
    "runnable_sources",
    "storage_catalog",
    "write_storage",
]

_SOURCES: dict[str, type[Collector]] = {}


def _register_sources() -> None:
    if _SOURCES:
        return
    from posture.collectors.aikido import AikidoCollector
    from posture.collectors.alphaess import AlphaessCollector
    from posture.collectors.appomni import AppOmniCollector
    from posture.collectors.azure_entra import AzureEntraCollector
    from posture.collectors.bigfix import BigfixCollector
    from posture.collectors.cloudflare import CloudflareCollector
    from posture.collectors.cortex_cloud import CortexCloudCollector
    from posture.collectors.crowdstrike import CrowdstrikeCollector
    from posture.collectors.crowdstrike_cspm import CrowdstrikeCspmCollector
    from posture.collectors.crowdstrike_identity import CrowdstrikeIdentityCollector
    from posture.collectors.cve_db import CveDbCollector
    from posture.collectors.cyberark import CyberarkCollector
    from posture.collectors.defender_for_cloud import DefenderForCloudCollector
    from posture.collectors.dependency_track import DependencyTrackCollector
    from posture.collectors.dnsimple import DnsimpleCollector
    from posture.collectors.docker import DockerCollector
    from posture.collectors.drata import DrataCollector
    from posture.collectors.duo import DuoCollector
    from posture.collectors.endoflife import EndoflifeCollector
    from posture.collectors.gcp_security_command_center import (
        GcpSecurityCommandCenterCollector,
    )
    from posture.collectors.github import GithubCollector
    from posture.collectors.google_workspace import GoogleWorkspaceCollector
    from posture.collectors.healthchecks import HealthchecksCollector
    from posture.collectors.http import HttpCollector
    from posture.collectors.intune import IntuneCollector
    from posture.collectors.jamf import JamfCollector
    from posture.collectors.jfrog import JfrogCollector
    from posture.collectors.jira import JiraCollector
    from posture.collectors.kandji import KandjiCollector
    from posture.collectors.knowbe4 import Knowbe4Collector
    from posture.collectors.macadmins import MacadminsCollector
    from posture.collectors.mailgun import MailgunCollector
    from posture.collectors.mde import MdeCollector
    from posture.collectors.meraki import MerakiCollector
    from posture.collectors.miro import MiroCollector
    from posture.collectors.nullify import NullifyCollector
    from posture.collectors.obsidian import ObsidianCollector
    from posture.collectors.okta import OktaCollector
    from posture.collectors.phriendly_phishing import PhriendlyPhishingCollector
    from posture.collectors.plerion import PlerionCollector
    from posture.collectors.precise import PreciseCollector
    from posture.collectors.proofpoint_sat import ProofpointSatCollector
    from posture.collectors.qualys import QualysCollector
    from posture.collectors.rapid7_insightvm import Rapid7InsightVMCollector
    from posture.collectors.recorded_future import RecordedFutureCollector
    from posture.collectors.runzero import RunzeroCollector
    from posture.collectors.sailpoint import SailpointCollector
    from posture.collectors.salesforce import SalesforceCollector
    from posture.collectors.securityscorecard import SecurityScorecardCollector
    from posture.collectors.select_star import SelectStarCollector
    from posture.collectors.sentinelone import SentinelOneCollector
    from posture.collectors.servicenow import ServicenowCollector
    from posture.collectors.slack import SlackCollector
    from posture.collectors.snyk import SnykCollector
    from posture.collectors.sonarcloud import SonarcloudCollector
    from posture.collectors.teams import TeamsCollector
    from posture.collectors.tenableio import TenableioCollector
    from posture.collectors.tenablesc import TenablescCollector
    from posture.collectors.trello import TrelloCollector
    from posture.collectors.upguard import UpGuardCollector
    from posture.collectors.uptimerobot import UptimeRobotCollector
    from posture.collectors.vanta import VantaCollector
    from posture.collectors.whistic import WhisticCollector
    from posture.collectors.wiz import WizCollector
    from posture.collectors.workspaceone import WorkspaceOneCollector

    _SOURCES["aikido"] = AikidoCollector
    _SOURCES["alphaess"] = AlphaessCollector
    _SOURCES["appomni"] = AppOmniCollector
    _SOURCES["azure_entra"] = AzureEntraCollector
    _SOURCES["bigfix"] = BigfixCollector
    _SOURCES["cloudflare"] = CloudflareCollector
    _SOURCES["cortex_cloud"] = CortexCloudCollector
    _SOURCES["crowdstrike"] = CrowdstrikeCollector
    _SOURCES["crowdstrike_cspm"] = CrowdstrikeCspmCollector
    _SOURCES["crowdstrike_identity"] = CrowdstrikeIdentityCollector
    _SOURCES["cve_db"] = CveDbCollector
    _SOURCES["cyberark"] = CyberarkCollector
    _SOURCES["defender_for_cloud"] = DefenderForCloudCollector
    _SOURCES["dependency_track"] = DependencyTrackCollector
    _SOURCES["dnsimple"] = DnsimpleCollector
    _SOURCES["docker"] = DockerCollector
    _SOURCES["drata"] = DrataCollector
    _SOURCES["duo"] = DuoCollector
    _SOURCES["endoflife"] = EndoflifeCollector
    _SOURCES["gcp_security_command_center"] = GcpSecurityCommandCenterCollector
    _SOURCES["github"] = GithubCollector
    _SOURCES["google_workspace"] = GoogleWorkspaceCollector
    _SOURCES["healthchecks"] = HealthchecksCollector
    _SOURCES["http"] = HttpCollector
    _SOURCES["intune"] = IntuneCollector
    _SOURCES["jamf"] = JamfCollector
    _SOURCES["jfrog"] = JfrogCollector
    _SOURCES["jira"] = JiraCollector
    _SOURCES["kandji"] = KandjiCollector
    _SOURCES["knowbe4"] = Knowbe4Collector
    _SOURCES["macadmins"] = MacadminsCollector
    _SOURCES["mde"] = MdeCollector
    _SOURCES["mailgun"] = MailgunCollector
    _SOURCES["meraki"] = MerakiCollector
    _SOURCES["miro"] = MiroCollector
    _SOURCES["nullify"] = NullifyCollector
    _SOURCES["obsidian"] = ObsidianCollector
    _SOURCES["okta"] = OktaCollector
    _SOURCES["phriendly_phishing"] = PhriendlyPhishingCollector
    _SOURCES["plerion"] = PlerionCollector
    _SOURCES["precise"] = PreciseCollector
    _SOURCES["proofpoint_sat"] = ProofpointSatCollector
    _SOURCES["qualys"] = QualysCollector
    _SOURCES["rapid7_insightvm"] = Rapid7InsightVMCollector
    _SOURCES["recorded_future"] = RecordedFutureCollector
    _SOURCES["runzero"] = RunzeroCollector
    _SOURCES["sailpoint"] = SailpointCollector
    _SOURCES["salesforce"] = SalesforceCollector
    _SOURCES["securityscorecard"] = SecurityScorecardCollector
    _SOURCES["select_star"] = SelectStarCollector
    _SOURCES["sentinelone"] = SentinelOneCollector
    _SOURCES["servicenow"] = ServicenowCollector
    _SOURCES["slack"] = SlackCollector
    _SOURCES["snyk"] = SnykCollector
    _SOURCES["sonarcloud"] = SonarcloudCollector
    _SOURCES["teams"] = TeamsCollector
    _SOURCES["tenableio"] = TenableioCollector
    _SOURCES["tenablesc"] = TenablescCollector
    _SOURCES["trello"] = TrelloCollector
    _SOURCES["upguard"] = UpGuardCollector
    _SOURCES["uptimerobot"] = UptimeRobotCollector
    _SOURCES["vanta"] = VantaCollector
    _SOURCES["whistic"] = WhisticCollector
    _SOURCES["wiz"] = WizCollector
    _SOURCES["workspaceone"] = WorkspaceOneCollector


def CCM(
    source: str,
    config: dict[str, Any] | None = None,
    *,
    record_limit: int | None = None,
) -> Collector:
    """Construct a collector for ``source``. One instance = one snapshot.

    ``record_limit`` caps raw records per resource — for a quick smoke test
    of a source's extraction, not a full collection run.
    """
    _register_sources()
    check_for_update()
    try:
        collector_cls = _SOURCES[source]
    except KeyError:
        raise SourceUnknown(
            f"Unknown source '{source}'. Available: {sorted(_SOURCES)}"
        ) from None
    return collector_cls(config, record_limit=record_limit)


def catalog(filter: str | None = None) -> dict[str, Any]:
    """Return what posture has to offer, read straight off the collector classes.

    No instantiation, no credentials, no network calls — just the sources
    registered, the required config each needs (as constructor keys and the
    env vars they fall back to), and each source's resources (including
    which are derived and their declared columns). Code as documentation:
    this is only ever as accurate as the classes it reads, and it stays that
    way for free as collectors change.

    ``filter`` narrows the result, reading ``os.environ`` to do so (a real
    environment check, unlike the unfiltered call):

    - ``None`` (default): every registered source, unconditionally.
    - ``"environment"``: only sources that require credentials and have every
      required env var set right now. A source with no required config (a
      no-auth source, e.g. a public API) is never "environment-driven" and is
      excluded here even though it would technically run — this is the lever
      a cycle-through-all caller uses to skip no-auth sources deliberately,
      per source, rather than needing per-collector opt-in gating.
    - ``"runnable"``: everything that would actually work if collected right
      now — the ``"environment"`` set, plus every no-auth source (empty
      ``required_config``).
    """
    if filter not in (None, "environment", "runnable"):
        raise ValueError(
            f"Unknown filter {filter!r}. Expected None, 'environment' or 'runnable'."
        )
    _register_sources()
    sources: dict[str, Any] = {}
    for name, cls in sorted(_SOURCES.items()):
        required_config = {
            key: f"{cls.env_prefix}_{key.upper()}"
            for key, required in cls.config_keys.items()
            if required
        }
        if filter == "environment" and (
            not required_config
            or not all(env_var in os.environ for env_var in required_config.values())
        ):
            continue
        if (
            filter == "runnable"
            and required_config
            and not all(env_var in os.environ for env_var in required_config.values())
        ):
            continue
        sources[name] = {
            "display_name": cls.display_name or cls.env_prefix,
            "required_config": required_config,
            "optional_config": {
                key: f"{cls.env_prefix}_{key.upper()}"
                for key, required in cls.config_keys.items()
                if not required
            },
            "resources": {
                resource: {
                    "derived_from": manifest.get("derived_from"),
                    "columns": list(manifest["columns"]),
                    "column_types": {
                        col: spec[1] for col, spec in manifest["columns"].items()
                    },
                }
                for resource, manifest in cls.manifest.items()
            },
        }
    return sources


def runnable_sources() -> dict[str, Any]:
    """Subset of :func:`catalog` that would actually run right now.

    Thin wrapper for ``catalog(filter="runnable")`` — kept as its own name
    since it's the common case for a universal collector cycling through
    sources.
    """
    return catalog(filter="runnable")
