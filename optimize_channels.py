#!/usr/bin/env python3
"""
MovingData — Cross-Platform Channel & Page Optimizer (YouTube, Facebook Page, Instagram)

Audits current channel/page metadata across all three platforms and applies supported
API optimizations when invoked with `--apply`:
  - YouTube: Sets channel description, keywords, unsubscribedTrailer (ep07), creates/updates
    the public "Best of MovingData — Data Paradoxes" playlist, and adds a singlePlaylist
    Home tab section (preserving existing sections and video privacy statuses).
  - Facebook Page: Updates Page `about` / `description` and attempts best-effort post pinning
    for ep09 (falling back cleanly to SCOPE_NEEDED / MANUAL_UI_ONLY if blocked by permissions
    or New Pages Experience API restrictions).
  - Instagram: Audits live profile metadata and outputs exact copy-paste bio + top-3 Reel
    pinning instructions (MANUAL_UI_ONLY, as Instagram Graph API has no bio/pin write endpoints).

Usage:
  python3 optimize_channels.py            # Audit / dry-run only
  python3 optimize_channels.py --apply    # Apply supported API updates and verify via readback
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any


def _req():
    import requests
    return requests


GRAPH_API = "https://graph.facebook.com/v21.0"
REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_CREDS_DIR = REPO_ROOT / "credentials"

# ---------------------------------------------------------------------------
# Optimization payloads
# ---------------------------------------------------------------------------
YT_TRAILER_VIDEO_ID = "mOTVE6O625c"  # ep07 Grind Paradox (#1 YT views: 374, 77.9% avg view)
YT_DESCRIPTION = (
    "Real-world data turned into physics simulations.\n\n"
    "Every day, MovingData transforms verified global datasets "
    "(Our World in Data, UN, World Bank) into 40-second kinetic visual stories — "
    "exposing surprising paradoxes about wealth, work, health, population, and human limits.\n\n"
    "New visual data paradox daily.\n"
    "Subscribe so you don't miss the next simulation."
)
YT_KEYWORDS = (
    '"data visualization" "moving data" "physics simulation" "data shorts" '
    '"world statistics" "economic paradox" "our world in data" "infographics"'
)
YT_PLAYLIST_TITLE = "Best of MovingData — Data Paradoxes"
YT_PLAYLIST_DESCRIPTION = (
    "Verified global datasets turned into 40-second kinetic physics simulations. "
    "Start here with MovingData's highest-retention paradoxes."
)
YT_PLAYLIST_VIDEO_IDS = [
    "mOTVE6O625c",  # ep07 Grind Paradox
    "Yn7t_tHJbdU",  # ep09 Health vs. Lifespan
    "Thz2XxoENUk",  # ep05 Humanity Migration
    "CvOFirNkWYk",  # ep08 Loneliness Paradox
    "JSGuH1KNhPc",  # ep06 Life Train Cabin
]

FB_ABOUT = (
    "Real-world data turned into physics simulations. "
    "New visual data paradox daily — powered by verified global datasets."
)
FB_DESCRIPTION = (
    "MovingData turns verified global datasets (Our World in Data, UN, World Bank) "
    "into 40-second kinetic physics simulations exposing surprising paradoxes about "
    "wealth, work, health, and humanity."
)
FB_EP09_POST_ID = "122101065189572486"
FB_EP09_VIDEO_ID = "2569752536843815"

IG_RECOMMENDED_BIO = (
    "Real-world data turned into physics simulations ⚡\n"
    "New visual paradox daily · Verified global data\n"
    "👇 Start with the 3 pinned Reels"
)
IG_PIN_REELS = [
    {
        "episode": "ep05 Humanity Migration",
        "stats": "6,245 plays · 4,645 reach · 26.6s avg watch",
        "url": "https://www.instagram.com/reel/Dgb5siwhp39/",
    },
    {
        "episode": "ep09 Health vs. Lifespan",
        "stats": "1,844 plays · 51.7% avg watch (#1 IG % watched)",
        "url": "https://www.instagram.com/reel/Dgm9oZkh912/",
    },
    {
        "episode": "ep07 Grind Paradox",
        "stats": "1,568 plays · 49.4% avg watch · 2 DM shares",
        "url": "https://www.instagram.com/reel/DghwioBRjJC/",
    },
]


# ---------------------------------------------------------------------------
# Secret redaction helper
# ---------------------------------------------------------------------------
class SecretRedactor:
    def __init__(self) -> None:
        self._secrets: list[str] = []

    def add(self, value: str | None) -> None:
        if value and len(value.strip()) >= 6:
            s = value.strip()
            if s not in self._secrets:
                self._secrets.append(s)

    def clean(self, text: Any) -> str:
        out = str(text)
        for sec in self._secrets:
            out = out.replace(sec, "***")
        out = re.sub(r"(access_token|client_secret|refresh_token)=([^&\s\"']+)", r"\1=***", out)
        return out


# ---------------------------------------------------------------------------
# Credential loaders (mirrored from check_performance.py)
# ---------------------------------------------------------------------------
def _load_youtube_creds(redactor: SecretRedactor):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    env_cid = os.environ.get("YOUTUBE_CLIENT_ID")
    env_csec = os.environ.get("YOUTUBE_CLIENT_SECRET")
    env_rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    redactor.add(env_csec)
    redactor.add(env_rtok)

    if env_cid and env_csec and env_rtok:
        creds = Credentials(
            token=None,
            refresh_token=env_rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=env_cid,
            client_secret=env_csec,
        )
        creds.refresh(Request())
        redactor.add(creds.token)
        return creds

    for candidate in [
        DEFAULT_CREDS_DIR / "youtube_token.json",
        DEFAULT_CREDS_DIR / "token.json",
    ]:
        if candidate.exists():
            creds = Credentials.from_authorized_user_file(str(candidate))
            redactor.add(creds.client_secret)
            redactor.add(creds.refresh_token)
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
            redactor.add(creds.token)
            return creds
    return None


def _load_instagram_creds(redactor: SecretRedactor) -> tuple[str | None, str | None]:
    tok = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    uid = os.environ.get("INSTAGRAM_USER_ID")
    redactor.add(tok)
    if tok and uid:
        return tok.strip(), uid.strip()

    for candidate in [
        DEFAULT_CREDS_DIR / "instagram_config.json",
        DEFAULT_CREDS_DIR / "instagram_token.json",
        REPO_ROOT / "instagram_config.json",
    ]:
        if candidate.exists():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            t = data.get("access_token") or data.get("system_user_token") or data.get("token")
            u = str(data.get("ig_user_id") or data.get("instagram_account_id") or data.get("instagram_user_id") or "")
            redactor.add(t)
            if t and u:
                return str(t).strip(), u.strip()
    return None, None


def _resolve_fb_page_token(page_id: str, token: str, redactor: SecretRedactor) -> tuple[str, dict[str, Any]]:
    requests = _req()
    page_info: dict[str, Any] = {"id": page_id}
    try:
        resp = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={"fields": "access_token,name,followers_count,fan_count", "access_token": token},
            timeout=30,
        )
        if resp.ok:
            data = resp.json()
            page_info["name"] = data.get("name")
            page_info["followers"] = data.get("followers_count")
            page_info["fans"] = data.get("fan_count")
            derived = data.get("access_token")
            if derived:
                redactor.add(derived)
                return derived, page_info
    except requests.RequestException:
        pass
    return token, page_info


def _load_facebook_creds(redactor: SecretRedactor) -> tuple[str | None, str | None, dict[str, Any]]:
    tok = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN")
    pid = os.environ.get("FACEBOOK_PAGE_ID")
    redactor.add(tok)
    if tok and pid:
        page_tok, info = _resolve_fb_page_token(pid.strip(), tok.strip(), redactor)
        return page_tok, pid.strip(), info

    for candidate in [
        DEFAULT_CREDS_DIR / "facebook_config.json",
        DEFAULT_CREDS_DIR / "facebook_token.json",
        REPO_ROOT / "facebook_config.json",
    ]:
        if candidate.exists():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            t = data.get("page_access_token") or data.get("access_token") or data.get("system_user_token") or data.get("token")
            p = str(data.get("page_id") or data.get("facebook_page_id") or "").strip()
            redactor.add(t)
            if t and p:
                page_tok, info = _resolve_fb_page_token(p, str(t).strip(), redactor)
                return page_tok, p, info
    return None, None, {}


# ---------------------------------------------------------------------------
# 1. YouTube Channel Optimization
# ---------------------------------------------------------------------------
def _classify_google_http_error(exc: Exception, redactor: SecretRedactor) -> tuple[str, str]:
    status = getattr(getattr(exc, "resp", None), "status", None)
    msg = redactor.clean(exc)
    low = msg.lower()
    if status == 403 and (
        "insufficientpermissions" in low
        or "insufficient authentication scopes" in low
        or "insufficient permission" in low
        or "accessnotconfigured" in low
    ):
        return "SCOPE_NEEDED", msg
    return "ERROR", msg


def _fetch_yt_playlists(yt) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page_token = None
    while True:
        resp = yt.playlists().list(
            part="snippet,status,contentDetails",
            mine=True,
            maxResults=25,
            pageToken=page_token,
        ).execute()
        items.extend(resp.get("items", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return items


def _fetch_yt_playlist_video_ids(yt, playlist_id: str) -> list[str]:
    vids: list[str] = []
    page_token = None
    while True:
        resp = yt.playlistItems().list(
            part="contentDetails",
            playlistId=playlist_id,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        for it in resp.get("items", []):
            vid = it.get("contentDetails", {}).get("videoId")
            if vid:
                vids.append(vid)
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return vids


def _snapshot_yt_channel(yt) -> dict[str, Any]:
    ch_resp = yt.channels().list(
        part="snippet,brandingSettings,contentDetails,status,statistics",
        mine=True,
    ).execute()
    ch_items = ch_resp.get("items", [])
    if not ch_items:
        return {}
    ch = ch_items[0]
    sn = ch.get("snippet", {})
    bs = ch.get("brandingSettings", {})
    bs_ch = bs.get("channel", {})
    bs_img = bs.get("image", {})
    st = ch.get("statistics", {})
    cd = ch.get("contentDetails", {})
    return {
        "id": ch.get("id"),
        "title": sn.get("title"),
        "handle": sn.get("customUrl"),
        "description": sn.get("description") or "",
        "country": sn.get("country"),
        "defaultLanguage": sn.get("defaultLanguage"),
        "subscribers": st.get("subscriberCount"),
        "total_views": st.get("viewCount"),
        "public_video_count": st.get("videoCount"),
        "uploads_playlist": cd.get("relatedPlaylists", {}).get("uploads"),
        "branding_channel": {
            "description": bs_ch.get("description") or "",
            "keywords": bs_ch.get("keywords") or "",
            "unsubscribedTrailer": bs_ch.get("unsubscribedTrailer") or "",
            "country": bs_ch.get("country") or "",
            "defaultLanguage": bs_ch.get("defaultLanguage") or "",
            "trackingAnalyticsAccountId": bs_ch.get("trackingAnalyticsAccountId") or "",
        },
        "bannerExternalUrl": bs_img.get("bannerExternalUrl") or "",
    }


def optimize_youtube(apply: bool, redactor: SecretRedactor) -> dict[str, Any]:
    report: dict[str, Any] = {
        "platform": "YouTube",
        "status": "ok",
        "granted_scopes": [],
        "before": {},
        "videos": [],
        "actions": [],
        "after": {},
        "notes": [],
        "manual_actions": [],
    }

    try:
        creds = _load_youtube_creds(redactor)
    except Exception as exc:
        report["status"] = "error"
        report["notes"].append(f"YouTube OAuth refresh failed: {redactor.clean(exc)}")
        return report

    if creds is None:
        report["status"] = "skipped"
        report["notes"].append("Missing YouTube credentials.")
        return report

    # Query OAuth token scopes only (never log token or user claims)
    try:
        requests = _req()
        ti_resp = requests.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"access_token": creds.token},
            timeout=20,
        )
        if ti_resp.ok:
            scope_str = ti_resp.json().get("scope", "")
            report["granted_scopes"] = sorted(scope_str.split())
        else:
            report["notes"].append(f"tokeninfo returned HTTP {ti_resp.status_code}")
    except Exception as exc:
        report["notes"].append(f"tokeninfo check error: {redactor.clean(exc)}")

    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except ImportError as exc:
        report["status"] = "error"
        report["notes"].append(f"Missing google-api-python-client: {exc}")
        return report

    yt = build("youtube", "v3", credentials=creds)

    # Read current channel state
    try:
        before_ch = _snapshot_yt_channel(yt)
        if not before_ch:
            report["status"] = "error"
            report["notes"].append("No authenticated YouTube channel returned by channels.list(mine=True).")
            return report
        report["before"]["channel"] = before_ch
    except HttpError as exc:
        code, msg = _classify_google_http_error(exc, redactor)
        report["status"] = code.lower()
        report["notes"].append(f"channels.list failed ({code}): {msg}")
        return report
    except Exception as exc:
        report["status"] = "error"
        report["notes"].append(f"channels.list error: {redactor.clean(exc)}")
        return report

    channel_id = before_ch["id"]

    # Audit up to 15 uploaded videos (read-only; never alter visibility)
    uploads_pl = before_ch.get("uploads_playlist")
    if uploads_pl:
        try:
            pl_resp = yt.playlistItems().list(
                part="contentDetails",
                playlistId=uploads_pl,
                maxResults=15,
            ).execute()
            vids = [
                it["contentDetails"]["videoId"]
                for it in pl_resp.get("items", [])
                if it.get("contentDetails", {}).get("videoId")
            ]
            if vids:
                v_resp = yt.videos().list(
                    part="snippet,status,statistics",
                    id=",".join(vids),
                ).execute()
                for v in v_resp.get("items", []):
                    sn = v.get("snippet", {})
                    st = v.get("status", {})
                    stats = v.get("statistics", {})
                    report["videos"].append(
                        {
                            "id": v["id"],
                            "title": sn.get("title"),
                            "privacyStatus": st.get("privacyStatus"),
                            "publishedAt": sn.get("publishedAt"),
                            "views": int(stats["viewCount"]) if "viewCount" in stats else None,
                            "likes": int(stats["likeCount"]) if "likeCount" in stats else None,
                            "comments": int(stats["commentCount"]) if "commentCount" in stats else None,
                        }
                    )
        except Exception as exc:
            report["notes"].append(f"Uploads audit warning: {redactor.clean(exc)}")

    # Audit existing playlists
    before_playlists: list[dict[str, Any]] = []
    try:
        raw_pls = _fetch_yt_playlists(yt)
        for p in raw_pls:
            before_playlists.append(
                {
                    "id": p["id"],
                    "title": p.get("snippet", {}).get("title"),
                    "privacyStatus": p.get("status", {}).get("privacyStatus"),
                    "itemCount": p.get("contentDetails", {}).get("itemCount"),
                }
            )
    except Exception as exc:
        report["notes"].append(f"playlists.list warning: {redactor.clean(exc)}")
    report["before"]["playlists"] = before_playlists

    # Audit existing channel sections
    before_sections: list[dict[str, Any]] = []
    try:
        sec_resp = yt.channelSections().list(
            part="snippet,contentDetails",
            mine=True,
        ).execute()
        for s in sec_resp.get("items", []):
            before_sections.append(
                {
                    "id": s["id"],
                    "type": s.get("snippet", {}).get("type"),
                    "title": s.get("snippet", {}).get("title"),
                    "position": s.get("snippet", {}).get("position"),
                    "playlists": s.get("contentDetails", {}).get("playlists", []),
                }
            )
    except Exception as exc:
        report["notes"].append(f"channelSections.list warning: {redactor.clean(exc)}")
    report["before"]["sections"] = before_sections

    # Flag handle note if auto-generated suffix exists
    handle = before_ch.get("handle") or ""
    if handle.startswith("@movingdata-"):
        report["manual_actions"].append(
            f"YouTube handle is currently `{handle}` — claim a cleaner handle like `@movingdata` "
            "(or `@movingdata_io` if taken) in YouTube Studio → Customization → Basic info."
        )

    # Check if any legacy ep01-ep04 videos appear public (audit only, never mutate)
    legacy_public = [
        v for v in report["videos"]
        if v.get("privacyStatus") == "public" and v["id"] not in set(YT_PLAYLIST_VIDEO_IDS)
    ]
    if legacy_public:
        titles = ", ".join(f"{v['id']} (`{v['title']}`)" for v in legacy_public)
        report["manual_actions"].append(
            f"Audit note: {len(legacy_public)} older non-flagship video(s) are currently `public` on YouTube ({titles}). "
            "No visibility was modified automatically; unlist them in YouTube Studio only if you want your public Shorts tab strictly limited to `ep05`+."
        )

    if not apply:
        report["actions"].append(
            {
                "action": "audit_dry_run",
                "status": "DRY_RUN",
                "detail": "Skipped writes (`--apply` not set). Would update brandingSettings, create/sync curated playlist, and add singlePlaylist Home section.",
            }
        )
        return report

    # ------------------------------------------------------------------
    # Write 1: Channel brandingSettings (description, keywords, trailer)
    # ------------------------------------------------------------------
    existing_brand_ch = before_ch.get("branding_channel", {})
    new_brand_ch: dict[str, Any] = {}
    for preserved_key in ("country", "defaultLanguage", "trackingAnalyticsAccountId"):
        val = existing_brand_ch.get(preserved_key)
        if val:
            new_brand_ch[preserved_key] = val
    new_brand_ch["unsubscribedTrailer"] = YT_TRAILER_VIDEO_ID
    new_brand_ch["description"] = YT_DESCRIPTION
    new_brand_ch["keywords"] = YT_KEYWORDS

    branding_payload: dict[str, Any] = {"channel": new_brand_ch}
    banner_url = before_ch.get("bannerExternalUrl")
    if banner_url:
        branding_payload["image"] = {"bannerExternalUrl": banner_url}

    try:
        yt.channels().update(
            part="brandingSettings",
            body={
                "id": channel_id,
                "brandingSettings": branding_payload,
            },
        ).execute()
        report["actions"].append(
            {
                "action": "channels.update(brandingSettings)",
                "status": "APPLIED",
                "detail": f"Set description, SEO keywords, and unsubscribedTrailer={YT_TRAILER_VIDEO_ID} (ep07 Grind Paradox).",
            }
        )
    except HttpError as exc:
        # Retry once without brandingSettings.image if bannerExternalUrl was rejected
        if banner_url and getattr(getattr(exc, "resp", None), "status", None) == 400:
            try:
                yt.channels().update(
                    part="brandingSettings",
                    body={
                        "id": channel_id,
                        "brandingSettings": {"channel": new_brand_ch},
                    },
                ).execute()
                report["actions"].append(
                    {
                        "action": "channels.update(brandingSettings)",
                        "status": "APPLIED",
                        "detail": f"Set description, SEO keywords, and unsubscribedTrailer={YT_TRAILER_VIDEO_ID} (retried without image field).",
                    }
                )
            except HttpError as exc2:
                status_lbl, msg = _classify_google_http_error(exc2, redactor)
                report["actions"].append(
                    {
                        "action": "channels.update(brandingSettings)",
                        "status": status_lbl,
                        "detail": msg,
                    }
                )
        else:
            status_lbl, msg = _classify_google_http_error(exc, redactor)
            report["actions"].append(
                {
                    "action": "channels.update(brandingSettings)",
                    "status": status_lbl,
                    "detail": msg,
                }
            )
    except Exception as exc:
        report["actions"].append(
            {
                "action": "channels.update(brandingSettings)",
                "status": "ERROR",
                "detail": redactor.clean(exc),
            }
        )

    # ------------------------------------------------------------------
    # Write 2: Curated public Shorts playlist + items
    # ------------------------------------------------------------------
    target_playlist_id: str | None = None
    existing_match = next(
        (p for p in before_playlists if p.get("title") == YT_PLAYLIST_TITLE),
        None,
    )
    if existing_match:
        target_playlist_id = existing_match["id"]
        report["actions"].append(
            {
                "action": "playlists.insert",
                "status": "ALREADY_EXISTS",
                "detail": f"Reusing existing playlist `{YT_PLAYLIST_TITLE}` ({target_playlist_id}).",
            }
        )
    else:
        try:
            pl_res = yt.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {
                        "title": YT_PLAYLIST_TITLE,
                        "description": YT_PLAYLIST_DESCRIPTION,
                        "defaultLanguage": "en",
                    },
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            target_playlist_id = pl_res["id"]
            report["actions"].append(
                {
                    "action": "playlists.insert",
                    "status": "APPLIED",
                    "detail": f"Created public playlist `{YT_PLAYLIST_TITLE}` ({target_playlist_id}).",
                }
            )
        except HttpError as exc:
            status_lbl, msg = _classify_google_http_error(exc, redactor)
            report["actions"].append(
                {
                    "action": "playlists.insert",
                    "status": status_lbl,
                    "detail": msg,
                }
            )
        except Exception as exc:
            report["actions"].append(
                {
                    "action": "playlists.insert",
                    "status": "ERROR",
                    "detail": redactor.clean(exc),
                }
            )

    if target_playlist_id:
        try:
            existing_vids = set(_fetch_yt_playlist_video_ids(yt, target_playlist_id))
            added: list[str] = []
            skipped: list[str] = []
            for vid in YT_PLAYLIST_VIDEO_IDS:
                if vid in existing_vids:
                    skipped.append(vid)
                    continue
                yt.playlistItems().insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "playlistId": target_playlist_id,
                            "resourceId": {
                                "kind": "youtube#video",
                                "videoId": vid,
                            },
                        }
                    },
                ).execute()
                added.append(vid)
                existing_vids.add(vid)
            report["actions"].append(
                {
                    "action": "playlistItems.insert",
                    "status": "APPLIED" if added else "ALREADY_SYNCED",
                    "detail": f"Playlist {target_playlist_id}: added={added}, already_present={skipped}.",
                }
            )
        except HttpError as exc:
            status_lbl, msg = _classify_google_http_error(exc, redactor)
            report["actions"].append(
                {
                    "action": "playlistItems.insert",
                    "status": status_lbl,
                    "detail": msg,
                }
            )
        except Exception as exc:
            report["actions"].append(
                {
                    "action": "playlistItems.insert",
                    "status": "ERROR",
                    "detail": redactor.clean(exc),
                }
            )

        # ------------------------------------------------------------------
        # Write 3: Channel Home tab section (singlePlaylist)
        # ------------------------------------------------------------------
        already_featured = any(
            s.get("type") == "singlePlaylist" and target_playlist_id in (s.get("playlists") or [])
            for s in before_sections
        )
        if already_featured:
            report["actions"].append(
                {
                    "action": "channelSections.insert",
                    "status": "ALREADY_EXISTS",
                    "detail": f"Home tab already features singlePlaylist section for {target_playlist_id}.",
                }
            )
        else:
            try:
                yt.channelSections().insert(
                    part="snippet,contentDetails",
                    body={
                        "snippet": {
                            "type": "singlePlaylist",
                            "position": 1,
                        },
                        "contentDetails": {
                            "playlists": [target_playlist_id],
                        },
                    },
                ).execute()
                report["actions"].append(
                    {
                        "action": "channelSections.insert",
                        "status": "APPLIED",
                        "detail": f"Added singlePlaylist Home section at position 1 for {target_playlist_id}.",
                    }
                )
            except HttpError as exc:
                if getattr(getattr(exc, "resp", None), "status", None) == 400:
                    try:
                        yt.channelSections().insert(
                            part="snippet,contentDetails",
                            body={
                                "snippet": {
                                    "type": "singlePlaylist",
                                },
                                "contentDetails": {
                                    "playlists": [target_playlist_id],
                                },
                            },
                        ).execute()
                        report["actions"].append(
                            {
                                "action": "channelSections.insert",
                                "status": "APPLIED",
                                "detail": f"Added singlePlaylist Home section (appended position) for {target_playlist_id}.",
                            }
                        )
                    except HttpError as exc2:
                        status_lbl, msg = _classify_google_http_error(exc2, redactor)
                        report["actions"].append(
                            {
                                "action": "channelSections.insert",
                                "status": status_lbl,
                                "detail": msg,
                            }
                        )
                else:
                    status_lbl, msg = _classify_google_http_error(exc, redactor)
                    report["actions"].append(
                        {
                            "action": "channelSections.insert",
                            "status": status_lbl,
                            "detail": msg,
                        }
                    )
            except Exception as exc:
                report["actions"].append(
                    {
                        "action": "channelSections.insert",
                        "status": "ERROR",
                        "detail": redactor.clean(exc),
                    }
                )

    # ------------------------------------------------------------------
    # Verification readback
    # ------------------------------------------------------------------
    try:
        report["after"]["channel"] = _snapshot_yt_channel(yt)
    except Exception as exc:
        report["notes"].append(f"Post-update channels.list readback error: {redactor.clean(exc)}")

    try:
        after_pls = _fetch_yt_playlists(yt)
        report["after"]["playlists"] = [
            {
                "id": p["id"],
                "title": p.get("snippet", {}).get("title"),
                "privacyStatus": p.get("status", {}).get("privacyStatus"),
                "itemCount": p.get("contentDetails", {}).get("itemCount"),
            }
            for p in after_pls
        ]
    except Exception as exc:
        report["notes"].append(f"Post-update playlists.list readback error: {redactor.clean(exc)}")

    try:
        sec_after = yt.channelSections().list(part="snippet,contentDetails", mine=True).execute()
        report["after"]["sections"] = [
            {
                "id": s["id"],
                "type": s.get("snippet", {}).get("type"),
                "title": s.get("snippet", {}).get("title"),
                "position": s.get("snippet", {}).get("position"),
                "playlists": s.get("contentDetails", {}).get("playlists", []),
            }
            for s in sec_after.get("items", [])
        ]
    except Exception as exc:
        report["notes"].append(f"Post-update channelSections.list readback error: {redactor.clean(exc)}")

    return report


# ---------------------------------------------------------------------------
# 2. Facebook Page Optimization
# ---------------------------------------------------------------------------
def _fetch_fb_page_fields(page_id: str, page_token: str, redactor: SecretRedactor) -> tuple[dict[str, Any], list[str]]:
    requests = _req()
    notes: list[str] = []
    fields = ["name", "about", "description", "website", "category", "username", "followers_count", "fan_count"]
    resp = requests.get(
        f"{GRAPH_API}/{page_id}",
        params={"fields": ",".join(fields), "access_token": page_token},
        timeout=30,
    )
    if resp.ok:
        return resp.json(), notes

    # Graceful field-by-field fallback if any field is restricted on this Page type
    collected: dict[str, Any] = {"id": page_id}
    for f in fields:
        r = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={"fields": f, "access_token": page_token},
            timeout=20,
        )
        if r.ok:
            data = r.json()
            if f in data:
                collected[f] = data[f]
        else:
            notes.append(f"Facebook field `{f}` unreadable ({r.status_code}): {redactor.clean(r.text[:180])}")
    return collected, notes


def optimize_facebook(apply: bool, redactor: SecretRedactor) -> dict[str, Any]:
    requests = _req()
    report: dict[str, Any] = {
        "platform": "Facebook Page",
        "status": "ok",
        "before": {},
        "actions": [],
        "after": {},
        "notes": [],
        "manual_actions": [],
    }

    page_token, page_id, page_info = _load_facebook_creds(redactor)
    if not page_token or not page_id:
        report["status"] = "skipped"
        report["notes"].append("Missing FACEBOOK_PAGE_ACCESS_TOKEN or FACEBOOK_PAGE_ID.")
        return report

    before_page, f_notes = _fetch_fb_page_fields(page_id, page_token, redactor)
    report["notes"].extend(f_notes)
    if not before_page.get("name") and page_info.get("name"):
        before_page["name"] = page_info["name"]
    report["before"]["page"] = before_page

    # Best-effort locate compound post ID for ep09
    compound_post_id: str | None = None
    try:
        posts_resp = requests.get(
            f"{GRAPH_API}/{page_id}/posts",
            params={"fields": "id,created_time,permalink_url", "limit": 10, "access_token": page_token},
            timeout=30,
        )
        if posts_resp.ok:
            posts = posts_resp.json().get("data", [])
            report["before"]["recent_posts_count"] = len(posts)
            for p in posts:
                pid = str(p.get("id") or "")
                perm = str(p.get("permalink_url") or "")
                if FB_EP09_POST_ID in pid or FB_EP09_VIDEO_ID in perm or FB_EP09_POST_ID in perm:
                    compound_post_id = pid
                    break
        else:
            report["notes"].append(
                f"GET /{{page_id}}/posts returned {posts_resp.status_code}: {redactor.clean(posts_resp.text[:200])}"
            )
    except Exception as exc:
        report["notes"].append(f"GET /{{page_id}}/posts error: {redactor.clean(exc)}")

    if compound_post_id:
        report["before"]["ep09_compound_post_id"] = compound_post_id

    if not apply:
        report["actions"].append(
            {
                "action": "audit_dry_run",
                "status": "DRY_RUN",
                "detail": "Skipped writes (`--apply` not set). Would update Page about/description and attempt ep09 post pin.",
            }
        )
        return report

    # Write 1: Update Page about / description
    try:
        upd_resp = requests.post(
            f"{GRAPH_API}/{page_id}",
            data={
                "about": FB_ABOUT,
                "description": FB_DESCRIPTION,
                "access_token": page_token,
            },
            timeout=30,
        )
        if upd_resp.ok:
            report["actions"].append(
                {
                    "action": "POST /{page_id} (about, description)",
                    "status": "APPLIED",
                    "detail": "Updated Page `about` and `description`.",
                }
            )
        else:
            err_txt = redactor.clean(upd_resp.text[:300])
            low = err_txt.lower()
            # If `description` is rejected as non-writable on New Pages Experience, retry with `about` only
            if upd_resp.status_code == 400 and "description" in low and "permission" not in low:
                upd2 = requests.post(
                    f"{GRAPH_API}/{page_id}",
                    data={"about": FB_ABOUT, "access_token": page_token},
                    timeout=30,
                )
                if upd2.ok:
                    report["actions"].append(
                        {
                            "action": "POST /{page_id} (about)",
                            "status": "APPLIED",
                            "detail": "Updated Page `about` (`description` not writable via API on this Page type).",
                        }
                    )
                else:
                    err2 = redactor.clean(upd2.text[:300])
                    st2 = "SCOPE_NEEDED" if upd2.status_code in (400, 403) and ("permission" in err2.lower() or "pages_manage_metadata" in err2.lower() or "(#200)" in err2.lower() or "(#10)" in err2.lower()) else "ERROR"
                    report["actions"].append(
                        {
                            "action": "POST /{page_id} (about)",
                            "status": st2,
                            "detail": f"HTTP {upd2.status_code}: {err2}",
                        }
                    )
            else:
                st = (
                    "SCOPE_NEEDED"
                    if upd_resp.status_code in (400, 403)
                    and (
                        "permission" in low
                        or "pages_manage_metadata" in low
                        or "(#200)" in low
                        or "(#10)" in low
                        or "manage" in low
                    )
                    else "ERROR"
                )
                report["actions"].append(
                    {
                        "action": "POST /{page_id} (about, description)",
                        "status": st,
                        "detail": f"HTTP {upd_resp.status_code}: {err_txt}",
                    }
                )
    except Exception as exc:
        report["actions"].append(
            {
                "action": "POST /{page_id} (about, description)",
                "status": "ERROR",
                "detail": redactor.clean(exc),
            }
        )

    # Write 2: Best-effort pin on ep09 Page post
    target_pin_id = compound_post_id or f"{page_id}_{FB_EP09_POST_ID}"
    try:
        pin_resp = requests.post(
            f"{GRAPH_API}/{target_pin_id}",
            data={"is_pinned": "true", "access_token": page_token},
            timeout=30,
        )
        if pin_resp.ok:
            report["actions"].append(
                {
                    "action": "POST /{compound_post_id} (is_pinned=true)",
                    "status": "APPLIED",
                    "detail": f"Pinned ep09 post ({target_pin_id}).",
                }
            )
        else:
            report["actions"].append(
                {
                    "action": "POST /{compound_post_id} (is_pinned=true)",
                    "status": "MANUAL_UI_ONLY",
                    "detail": f"Meta rejected API post pinning (HTTP {pin_resp.status_code}): {redactor.clean(pin_resp.text[:240])}",
                }
            )
            report["manual_actions"].append(
                "Pin `ep09` Health vs. Lifespan (`https://www.facebook.com/reel/2569752536843815/`) on your Facebook Page manually via the 3-dot post menu."
            )
    except Exception as exc:
        report["actions"].append(
            {
                "action": "POST /{compound_post_id} (is_pinned=true)",
                "status": "MANUAL_UI_ONLY",
                "detail": redactor.clean(exc),
            }
        )
        report["manual_actions"].append(
            "Pin `ep09` Health vs. Lifespan (`https://www.facebook.com/reel/2569752536843815/`) on your Facebook Page manually."
        )

    # Readback
    after_page, _ = _fetch_fb_page_fields(page_id, page_token, redactor)
    report["after"]["page"] = after_page

    # Add manual fallback for Page bio if API update didn't apply
    bio_action = next((a for a in report["actions"] if a["action"].startswith("POST /{page_id}")), None)
    if bio_action and bio_action["status"] != "APPLIED":
        report["manual_actions"].append(
            f"Update Facebook Page Bio/Intro manually to: `{FB_ABOUT}` (and About/Description: `{FB_DESCRIPTION}`)."
        )

    return report


# ---------------------------------------------------------------------------
# 3. Instagram Audit & Manual Recommendations
# ---------------------------------------------------------------------------
def audit_instagram(redactor: SecretRedactor) -> dict[str, Any]:
    requests = _req()
    report: dict[str, Any] = {
        "platform": "Instagram",
        "status": "ok",
        "before": {},
        "actions": [],
        "recommended_bio": IG_RECOMMENDED_BIO,
        "recommended_bio_length": len(IG_RECOMMENDED_BIO),
        "recommended_pins": IG_PIN_REELS,
        "notes": [],
        "manual_actions": [],
    }

    token, ig_user_id = _load_instagram_creds(redactor)
    if not token or not ig_user_id:
        report["status"] = "skipped"
        report["notes"].append("Missing INSTAGRAM_ACCESS_TOKEN or INSTAGRAM_USER_ID.")
        return report

    # Profile read
    fields = "username,name,biography,website,followers_count,media_count"
    resp = requests.get(
        f"{GRAPH_API}/{ig_user_id}",
        params={"fields": fields, "access_token": token},
        timeout=30,
    )
    if not resp.ok:
        resp = requests.get(
            f"{GRAPH_API}/{ig_user_id}",
            params={"fields": "username,biography,website,followers_count,media_count", "access_token": token},
            timeout=30,
        )
    if resp.ok:
        prof = resp.json()
        prof.pop("id", None)
        report["before"]["profile"] = prof
    else:
        report["status"] = "error"
        report["notes"].append(f"Instagram profile fetch failed ({resp.status_code}): {redactor.clean(resp.text[:240])}")

    # Media summary
    m_resp = requests.get(
        f"{GRAPH_API}/{ig_user_id}/media",
        params={"fields": "id,media_product_type,permalink,timestamp", "limit": 15, "access_token": token},
        timeout=30,
    )
    if m_resp.ok:
        report["before"]["recent_media_count"] = len(m_resp.json().get("data", []))
    else:
        report["notes"].append(f"Instagram media fetch warning ({m_resp.status_code}): {redactor.clean(m_resp.text[:180])}")

    report["actions"].append(
        {
            "action": "instagram_bio_and_pinning",
            "status": "MANUAL_UI_ONLY",
            "detail": "Instagram Graph API provides read-only profile fields (`biography`, `username`, `website`) and does not support updating bio or pinning Reels to the profile grid.",
        }
    )
    report["manual_actions"].append(
        f"Update Instagram Bio in app (`Edit profile → Bio`, {len(IG_RECOMMENDED_BIO)}/150 chars):\n```\n{IG_RECOMMENDED_BIO}\n```"
    )
    report["manual_actions"].append(
        "Pin top 3 Reels to the top row of your Instagram grid (`⋮ → Pin to your main grid`):\n"
        + "\n".join(f"  {idx}. **{r['episode']}** ({r['stats']}): {r['url']}" for idx, r in enumerate(IG_PIN_REELS, start=1))
    )
    return report


# ---------------------------------------------------------------------------
# Markdown Report Builder
# ---------------------------------------------------------------------------
def build_markdown_report(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# MovingData — Channel & Page Optimization Report")
    lines.append(f"*Generated at `{payload['generated_at']}` · mode: `{'APPLY' if payload['apply'] else 'DRY_RUN'}`*")
    lines.append("")

    # Summary Table
    lines.append("## Execution Summary")
    lines.append("")
    lines.append("| Platform | Action | Status | Details |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for key in ("youtube", "facebook", "instagram"):
        block = payload[key]
        plat = block["platform"]
        actions = block.get("actions", [])
        if not actions:
            lines.append(f"| **{plat}** | — | `{block.get('status', 'unknown')}` | {'; '.join(block.get('notes', [])) or '—'} |")
            continue
        for act in actions:
            detail = str(act.get("detail", "")).replace("\n", " ").replace("|", "/")
            lines.append(f"| **{plat}** | `{act['action']}` | `{act['status']}` | {detail} |")
    lines.append("")

    # YouTube Details
    yt = payload["youtube"]
    lines.append("## 1. YouTube Audit & Verification")
    if yt.get("granted_scopes"):
        lines.append(f"- **Granted OAuth Scopes:** {', '.join(f'`{s}`' for s in yt['granted_scopes'])}")
    yb = yt.get("before", {}).get("channel", {})
    ya = yt.get("after", {}).get("channel", {})
    if yb:
        lines.append(
            f"- **Channel:** `{yb.get('title')}` · handle: `{yb.get('handle')}` · "
            f"subscribers: `{yb.get('subscribers')}` · total views: `{yb.get('total_views')}` · "
            f"public video count: `{yb.get('public_video_count')}`"
        )
        b_ch = yb.get("branding_channel", {})
        lines.append(f"- **Trailer (Before):** `{b_ch.get('unsubscribedTrailer') or '(none)'}`")
        lines.append(f"- **Description (Before):**\n```text\n{yb.get('description') or '(empty)'}\n```")
        lines.append(f"- **Keywords (Before):** `{b_ch.get('keywords') or '(empty)'}`")
    if ya:
        a_ch = ya.get("branding_channel", {})
        lines.append(f"- **Trailer (After):** `{a_ch.get('unsubscribedTrailer') or '(none)'}`")
        lines.append(f"- **Description (After):**\n```text\n{ya.get('description') or '(empty)'}\n```")
        lines.append(f"- **Keywords (After):** `{a_ch.get('keywords') or '(empty)'}`")
    if yt.get("before", {}).get("playlists") is not None:
        lines.append(f"- **Playlists (Before):** `{json.dumps(yt['before']['playlists'])}`")
    if yt.get("after", {}).get("playlists") is not None:
        lines.append(f"- **Playlists (After):** `{json.dumps(yt['after']['playlists'])}`")
    if yt.get("before", {}).get("sections") is not None:
        lines.append(f"- **Home Sections (Before):** `{json.dumps(yt['before']['sections'])}`")
    if yt.get("after", {}).get("sections") is not None:
        lines.append(f"- **Home Sections (After):** `{json.dumps(yt['after']['sections'])}`")

    if yt.get("videos"):
        lines.append("")
        lines.append("### YouTube Uploads Audit (Read-Only)")
        lines.append("| Video ID | Privacy | Published | Views | Likes | Title |")
        lines.append("| :--- | :--- | :--- | :---: | :---: | :--- |")
        for v in yt["videos"]:
            pub = (v.get("publishedAt") or "—")[:10]
            lines.append(
                f"| `{v['id']}` | `{v.get('privacyStatus')}` | `{pub}` | "
                f"{v.get('views') if v.get('views') is not None else '—'} | "
                f"{v.get('likes') if v.get('likes') is not None else '—'} | {v.get('title')} |"
            )
    if yt.get("notes"):
        lines.append("")
        for n in yt["notes"]:
            lines.append(f"> Note: {n}")
    lines.append("")

    # Facebook Details
    fb = payload["facebook"]
    lines.append("## 2. Facebook Page Audit & Verification")
    fb_before = fb.get("before", {}).get("page", {})
    fb_after = fb.get("after", {}).get("page", {})
    if fb_before:
        lines.append(
            f"- **Page:** `{fb_before.get('name')}` · category: `{fb_before.get('category')}` · "
            f"followers: `{fb_before.get('followers_count')}` · fans: `{fb_before.get('fan_count')}`"
        )
        lines.append(f"- **About (Before):** `{fb_before.get('about') or '(empty)'}`")
        lines.append(f"- **Description (Before):** `{fb_before.get('description') or '(empty)'}`")
        lines.append(f"- **Website (Before):** `{fb_before.get('website') or '(empty)'}`")
    if fb_after:
        lines.append(f"- **About (After):** `{fb_after.get('about') or '(empty)'}`")
        lines.append(f"- **Description (After):** `{fb_after.get('description') or '(empty)'}`")
    if fb.get("notes"):
        for n in fb["notes"]:
            lines.append(f"> Note: {n}")
    lines.append("")

    # Instagram Details
    ig = payload["instagram"]
    lines.append("## 3. Instagram Profile Audit & Playbook")
    ig_prof = ig.get("before", {}).get("profile", {})
    if ig_prof:
        lines.append(
            f"- **Account:** `@{ig_prof.get('username')}` · name: `{ig_prof.get('name') or '—'}` · "
            f"followers: `{ig_prof.get('followers_count')}` · media_count: `{ig_prof.get('media_count')}`"
        )
        lines.append(f"- **Current Bio:**\n```text\n{ig_prof.get('biography') or '(empty)'}\n```")
        lines.append(f"- **Current Website:** `{ig_prof.get('website') or '(empty)'}`")
    lines.append(f"- **Recommended Bio ({ig['recommended_bio_length']}/150 chars):**\n```text\n{ig['recommended_bio']}\n```")
    if ig.get("notes"):
        for n in ig["notes"]:
            lines.append(f"> Note: {n}")
    lines.append("")

    # Manual Actions Consolidated
    lines.append("## 4. Manual UI Actions Required")
    any_manual = False
    for key in ("youtube", "facebook", "instagram"):
        for item in payload[key].get("manual_actions", []):
            any_manual = True
            lines.append(f"- **[{payload[key]['platform']}]** {item}")
    if not any_manual:
        lines.append("- None.")
    lines.append("")

    return "\n".join(lines).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit and optimize MovingData YouTube, Facebook, and Instagram presence.")
    parser.add_argument("--apply", action="store_true", help="Apply supported API optimizations (defaults to audit dry-run)")
    parser.add_argument("--md-out", default="output/channel_optimization_report.md", help="Path to write Markdown report")
    parser.add_argument("--json-out", default="output/channel_optimization_report.json", help="Path to write JSON report")
    args = parser.parse_args()

    redactor = SecretRedactor()
    generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    yt_rep = optimize_youtube(apply=args.apply, redactor=redactor)
    fb_rep = optimize_facebook(apply=args.apply, redactor=redactor)
    ig_rep = audit_instagram(redactor=redactor)

    payload = {
        "generated_at": generated_at,
        "apply": bool(args.apply),
        "youtube": yt_rep,
        "facebook": fb_rep,
        "instagram": ig_rep,
    }

    md_report = build_markdown_report(payload)
    print(md_report)

    if args.md_out:
        md_path = Path(args.md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md_report, encoding="utf-8")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(md_report)


if __name__ == "__main__":
    main()
