#!/usr/bin/env python3
"""
MovingData — Cross-Platform Performance Checker (YouTube Shorts, Instagram Reels, Facebook Page Reels)

Queries the official APIs using the same credentials / GitHub Actions Secrets as the uploaders:
  - YouTube:   YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
               (falls back to public YouTube watch-page metadata if the OAuth token is upload-only)
  - Instagram: INSTAGRAM_ACCESS_TOKEN, INSTAGRAM_USER_ID (Meta Graph API v21.0)
  - Facebook:  FACEBOOK_PAGE_ACCESS_TOKEN, FACEBOOK_PAGE_ID (Meta Graph API v21.0)

Usage:
  python3 check_performance.py                    # check latest upload (limit=1)
  python3 check_performance.py --limit 5          # check latest 5 uploads per platform
  python3 check_performance.py --json-out output/performance_report.json --md-out output/performance_report.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests

GRAPH_API = "https://graph.facebook.com/v21.0"
REPO_ROOT = Path(__file__).resolve().parent
PUBLISHED_LOG = REPO_ROOT / "published_log.json"
DEFAULT_CREDS_DIR = REPO_ROOT / "credentials"


def fmt_int(val: Any) -> str:
    if val is None or val == "":
        return "—"
    try:
        return f"{int(val):,}"
    except (TypeError, ValueError):
        return str(val)


def fmt_ms(ms: Any) -> str:
    if ms is None:
        return "—"
    try:
        secs = float(ms) / 1000.0
    except (TypeError, ValueError):
        return str(ms)
    if secs >= 3600:
        return f"{secs / 3600:.2f}h"
    if secs >= 60:
        mins = int(secs // 60)
        rem = secs % 60
        return f"{mins}m {rem:.1f}s"
    return f"{secs:.1f}s"


def truncate(text: str | None, max_len: int = 60) -> str:
    if not text:
        return ""
    first_line = text.strip().splitlines()[0].strip()
    if len(first_line) <= max_len:
        return first_line
    return first_line[: max_len - 1] + "…"


def load_published_log() -> dict[str, Any]:
    if not PUBLISHED_LOG.exists():
        return {}
    try:
        data = json.loads(PUBLISHED_LOG.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_published_entries() -> dict[str, dict[str, Any]]:
    published = load_published_log().get("published", {})
    return published if isinstance(published, dict) else {}


def load_recent_youtube_ids(limit: int) -> list[str]:
    entries = load_published_entries()
    yt_entries = [
        (slug, entry)
        for slug, entry in entries.items()
        if isinstance(entry, dict) and entry.get("youtube_id")
    ]
    yt_entries.sort(
        key=lambda kv: kv[1].get("youtube_published_at_utc") or kv[1].get("published_at_utc") or "",
        reverse=True,
    )
    return [str(entry["youtube_id"]) for _, entry in yt_entries[: max(1, limit)]]


def load_latest_published_entry() -> tuple[str | None, dict[str, Any]]:
    published = load_published_entries()
    if not published:
        return None, {}
    try:
        slug, entry = max(
            published.items(),
            key=lambda kv: kv[1].get("published_at_utc", ""),
        )
        return slug, entry
    except Exception:
        return None, {}


# ---------------------------------------------------------------------------
# 1. YouTube Shorts
# ---------------------------------------------------------------------------
def _youtube_public_fallback(video_id: str) -> dict[str, Any]:
    """Fetch public views, likes, comments, and title from the watch page when OAuth lacks youtube.readonly."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    resp = requests.get(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=30,
    )
    resp.raise_for_status()
    html = resp.text

    title = None
    views = None
    likes = None
    comments = None
    published_at = None
    duration_s = None

    # Extract ytInitialPlayerResponse cleanly via JSONDecoder (avoids non-greedy `};` truncation)
    marker = "var ytInitialPlayerResponse = "
    idx = html.find(marker)
    if idx != -1:
        try:
            pr, _ = json.JSONDecoder().raw_decode(html[idx + len(marker) :])
            vd = pr.get("videoDetails", {})
            title = vd.get("title")
            if vd.get("viewCount") is not None:
                views = int(vd["viewCount"])
            if vd.get("lengthSeconds") is not None:
                duration_s = int(vd["lengthSeconds"])
            micro = pr.get("microformat", {}).get("playerMicroformatRenderer", {})
            published_at = micro.get("publishDate") or micro.get("uploadDate")
        except Exception:
            pass

    if views is None:
        m_views = re.search(r'"viewCount"\s*:\s*"(\d+)"', html) or re.search(
            r'itemprop="interactionCount"\s+content="(\d+)"', html
        )
        if m_views:
            views = int(m_views.group(1))

    if not title:
        m_title = re.search(r'<meta\s+name="title"\s+content="([^"]+)"', html)
        if m_title:
            title = m_title.group(1)

    if not published_at:
        m_pub = re.search(r'"publishDate"\s*:\s*"([^"]+)"', html)
        if m_pub:
            published_at = m_pub.group(1)

    # Extract like count from ytInitialData (accessibility label or defaultText)
    m_like = re.search(r'"likeCount"\s*:\s*(\d+)', html)
    if m_like:
        likes = int(m_like.group(1))
    else:
        m_like_lbl = re.search(r'like this video along with ([\d,]+) other', html, re.IGNORECASE)
        if m_like_lbl:
            likes = int(m_like_lbl.group(1).replace(",", ""))

    m_comm = re.search(r'"commentCount"\s*:\s*\{\s*"simpleText"\s*:\s*"([\d,]+)"', html)
    if m_comm:
        comments = int(m_comm.group(1).replace(",", ""))
    else:
        comments = 0

    return {
        "id": video_id,
        "title": title or video_id,
        "url": f"https://youtube.com/shorts/{video_id}",
        "published_at": published_at,
        "duration_s": duration_s,
        "views": views,
        "likes": likes,
        "comments": comments,
        "source": "public_watch_page",
    }


def _load_youtube_creds():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    env_cid = os.environ.get("YOUTUBE_CLIENT_ID")
    env_csec = os.environ.get("YOUTUBE_CLIENT_SECRET")
    env_rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if env_cid and env_csec and env_rtok:
        creds = Credentials(
            token=None,
            refresh_token=env_rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=env_cid,
            client_secret=env_csec,
        )
        creds.refresh(Request())
        return creds

    for candidate in [
        DEFAULT_CREDS_DIR / "youtube_token.json",
        DEFAULT_CREDS_DIR / "token.json",
    ]:
        if candidate.exists():
            creds = Credentials.from_authorized_user_file(str(candidate))
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
            return creds
    return None


def check_youtube(limit: int, explicit_video_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "platform": "YouTube Shorts",
        "status": "ok",
        "channel": {},
        "items": [],
        "notes": [],
    }

    creds = None
    try:
        creds = _load_youtube_creds()
    except Exception as exc:
        result["notes"].append(f"YouTube OAuth refresh failed: {exc}")

    if creds is not None:
        try:
            from googleapiclient.discovery import build

            yt = build("youtube", "v3", credentials=creds)
            video_ids: list[str] = []

            if explicit_video_id:
                video_ids = [explicit_video_id]
            else:
                ch_resp = yt.channels().list(
                    part="snippet,statistics,contentDetails", mine=True
                ).execute()
                ch_items = ch_resp.get("items", [])
                if ch_items:
                    ch = ch_items[0]
                    ch_stats = ch.get("statistics", {})
                    result["channel"] = {
                        "title": ch.get("snippet", {}).get("title"),
                        "handle": ch.get("snippet", {}).get("customUrl"),
                        "subscribers": ch_stats.get("subscriberCount"),
                        "total_views": ch_stats.get("viewCount"),
                        "video_count": ch_stats.get("videoCount"),
                    }
                    uploads_pl = (
                        ch.get("contentDetails", {})
                        .get("relatedPlaylists", {})
                        .get("uploads")
                    )
                    if uploads_pl:
                        pl_resp = yt.playlistItems().list(
                            part="contentDetails",
                            playlistId=uploads_pl,
                            maxResults=limit,
                        ).execute()
                        video_ids = [
                            it["contentDetails"]["videoId"]
                            for it in pl_resp.get("items", [])
                            if it.get("contentDetails", {}).get("videoId")
                        ]

            if video_ids:
                v_resp = yt.videos().list(
                    part="snippet,statistics,contentDetails,status",
                    id=",".join(video_ids),
                ).execute()
                for v in v_resp.get("items", []):
                    vid = v["id"]
                    sn = v.get("snippet", {})
                    st = v.get("statistics", {})
                    result["items"].append(
                        {
                            "id": vid,
                            "title": sn.get("title"),
                            "url": f"https://youtube.com/shorts/{vid}",
                            "published_at": sn.get("publishedAt"),
                            "privacy": v.get("status", {}).get("privacyStatus"),
                            "views": int(st["viewCount"]) if "viewCount" in st else None,
                            "likes": int(st["likeCount"]) if "likeCount" in st else None,
                            "comments": int(st["commentCount"]) if "commentCount" in st else None,
                            "source": "youtube_data_api_v3",
                        }
                    )

                # Best-effort YouTube Analytics API v2 (retention, watch time, shares, subs gained)
                try:
                    yta = build("youtubeAnalytics", "v2", credentials=creds)
                    today_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
                    start_str = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).strftime("%Y-%m-%d")
                    a_resp = yta.reports().query(
                        ids="channel==MINE",
                        startDate=start_str,
                        endDate=today_str,
                        metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,shares,subscribersGained",
                        dimensions="video",
                        filters=f"video=={','.join(video_ids)}",
                    ).execute()
                    headers = [h["name"] for h in a_resp.get("columnHeaders", [])]
                    rows_by_vid = {}
                    for row in a_resp.get("rows", []):
                        row_dict = dict(zip(headers, row))
                        if "video" in row_dict:
                            rows_by_vid[row_dict["video"]] = row_dict
                    if rows_by_vid:
                        for item in result["items"]:
                            ar = rows_by_vid.get(item["id"])
                            if not ar:
                                continue
                            if ar.get("averageViewDuration") is not None:
                                item["avg_watch_time_ms"] = float(ar["averageViewDuration"]) * 1000.0
                            if ar.get("averageViewPercentage") is not None:
                                item["avg_view_pct"] = round(float(ar["averageViewPercentage"]), 1)
                            if ar.get("estimatedMinutesWatched") is not None:
                                item["watch_time_min"] = round(float(ar["estimatedMinutesWatched"]), 1)
                            if ar.get("shares") is not None:
                                item["shares"] = int(ar["shares"])
                            if ar.get("subscribersGained") is not None:
                                item["subs_gained"] = int(ar["subscribersGained"])
                    else:
                        result["notes"].append(
                            "YouTube Analytics API v2 connected, but no rows returned yet "
                            "(YouTube Analytics has a ~24–48h reporting delay for newly published Shorts)."
                        )
                except Exception as a_exc:
                    a_msg = str(a_exc)
                    if "403" in a_msg or "insufficientPermissions" in a_msg or "has not been used" in a_msg:
                        result["notes"].append(
                            "YouTube Analytics API v2 unavailable (enable YouTube Analytics API and include `yt-analytics.readonly` scope)."
                        )
                    else:
                        result["notes"].append(f"YouTube Analytics API note: {a_msg[:200]}")

                return result
        except Exception as exc:
            msg = str(exc)
            if "insufficientPermissions" in msg or "403" in msg:
                result["notes"].append(
                    "YouTube OAuth token only has `youtube.upload` scope (no `youtube.readonly`); "
                    "fell back to public watch-page stats."
                )
            else:
                result["notes"].append(f"YouTube Data API error: {msg}")

    # Fallback: public watch-page metadata for explicit_video_id or recent YouTube entries in published_log.json
    fallback_ids = [explicit_video_id] if explicit_video_id else load_recent_youtube_ids(limit)
    if fallback_ids:
        any_ok = False
        for vid in fallback_ids:
            try:
                result["items"].append(_youtube_public_fallback(vid))
                any_ok = True
            except Exception as exc:
                result["notes"].append(f"Public YouTube fallback failed for {vid}: {exc}")
        if any_ok:
            return result
        result["status"] = "error"
        return result

    result["status"] = "skipped"
    result["notes"].append(
        "No YouTube credentials with read scope and no youtube_id found in published_log.json."
    )
    return result


# ---------------------------------------------------------------------------
# 2. Instagram Reels
# ---------------------------------------------------------------------------
def _load_instagram_creds() -> tuple[str | None, str | None]:
    tok = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    uid = os.environ.get("INSTAGRAM_USER_ID")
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
            if t and u:
                return t.strip(), u.strip()
    return None, None


def _fetch_ig_media_insights(media_id: str, token: str) -> tuple[dict[str, Any], list[str]]:
    """Fetch Instagram Reel insights resiliently across Graph API v21/v22 metric changes."""
    notes: list[str] = []
    # Try v22+ (`views`) first, then v21 (`plays`), then individual metrics
    metric_batches = [
        [
            "views",
            "reach",
            "saved",
            "shares",
            "likes",
            "comments",
            "total_interactions",
            "ig_reels_avg_watch_time",
            "ig_reels_video_view_total_time",
        ],
        [
            "plays",
            "reach",
            "saved",
            "shares",
            "likes",
            "comments",
            "total_interactions",
            "ig_reels_avg_watch_time",
            "ig_reels_video_view_total_time",
        ],
    ]

    for batch in metric_batches:
        resp = requests.get(
            f"{GRAPH_API}/{media_id}/insights",
            params={"metric": ",".join(batch), "access_token": token},
            timeout=30,
        )
        if resp.ok:
            metrics: dict[str, Any] = {}
            for item in resp.json().get("data", []):
                name = item.get("name")
                vals = item.get("values", [])
                if name and vals:
                    metrics[name] = vals[0].get("value")
            return metrics, notes

    # Per-metric fallback so one deprecated/unsupported metric doesn't drop the rest
    metrics = {}
    individual = [
        "views",
        "plays",
        "reach",
        "saved",
        "shares",
        "likes",
        "comments",
        "total_interactions",
        "ig_reels_avg_watch_time",
        "ig_reels_video_view_total_time",
    ]
    last_err = None
    for m in individual:
        resp = requests.get(
            f"{GRAPH_API}/{media_id}/insights",
            params={"metric": m, "access_token": token},
            timeout=20,
        )
        if resp.ok:
            data = resp.json().get("data", [])
            if data and data[0].get("values"):
                metrics[m] = data[0]["values"][0].get("value")
        else:
            last_err = resp.text[:200]
    if not metrics and last_err:
        notes.append(f"Instagram insights unavailable (may need `instagram_manage_insights` permission): {last_err}")
    return metrics, notes


def check_instagram(limit: int, explicit_media_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "platform": "Instagram Reels",
        "status": "ok",
        "account": {},
        "items": [],
        "notes": [],
    }
    token, ig_user_id = _load_instagram_creds()
    if not token or not ig_user_id:
        result["status"] = "skipped"
        result["notes"].append("Missing INSTAGRAM_ACCESS_TOKEN or INSTAGRAM_USER_ID.")
        return result

    # Account info
    acc_resp = requests.get(
        f"{GRAPH_API}/{ig_user_id}",
        params={"fields": "username,followers_count,media_count", "access_token": token},
        timeout=30,
    )
    if acc_resp.ok:
        acc = acc_resp.json()
        result["account"] = {
            "username": acc.get("username"),
            "followers": acc.get("followers_count"),
            "media_count": acc.get("media_count"),
        }

    # Media list or single media
    media_items: list[dict[str, Any]] = []
    if explicit_media_id:
        m_resp = requests.get(
            f"{GRAPH_API}/{explicit_media_id}",
            params={
                "fields": "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count",
                "access_token": token,
            },
            timeout=30,
        )
        if not m_resp.ok:
            result["status"] = "error"
            result["notes"].append(f"Instagram media fetch error ({m_resp.status_code}): {m_resp.text[:300]}")
            return result
        media_items = [m_resp.json()]
    else:
        m_resp = requests.get(
            f"{GRAPH_API}/{ig_user_id}/media",
            params={
                "fields": "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count",
                "limit": limit,
                "access_token": token,
            },
            timeout=30,
        )
        if not m_resp.ok:
            result["status"] = "error"
            result["notes"].append(f"Instagram media list error ({m_resp.status_code}): {m_resp.text[:300]}")
            return result
        media_items = m_resp.json().get("data", [])

    for m in media_items:
        mid = m["id"]
        ins, ins_notes = _fetch_ig_media_insights(mid, token)
        result["notes"].extend(ins_notes)
        views = ins.get("views") if ins.get("views") is not None else ins.get("plays")
        result["items"].append(
            {
                "id": mid,
                "title": truncate(m.get("caption"), 64),
                "url": m.get("permalink"),
                "published_at": m.get("timestamp"),
                "views": views,
                "reach": ins.get("reach"),
                "likes": m.get("like_count") if m.get("like_count") is not None else ins.get("likes"),
                "comments": m.get("comments_count") if m.get("comments_count") is not None else ins.get("comments"),
                "shares": ins.get("shares"),
                "saved": ins.get("saved"),
                "total_interactions": ins.get("total_interactions"),
                "avg_watch_time_ms": ins.get("ig_reels_avg_watch_time"),
                "total_watch_time_ms": ins.get("ig_reels_video_view_total_time"),
            }
        )

    return result


# ---------------------------------------------------------------------------
# 3. Facebook Page Reels
# ---------------------------------------------------------------------------
def _resolve_fb_page_token(page_id: str, token: str) -> tuple[str, dict[str, Any]]:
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
            if data.get("access_token"):
                return data["access_token"], page_info
    except requests.RequestException:
        pass
    return token, page_info


def _load_facebook_creds() -> tuple[str | None, str | None, dict[str, Any]]:
    tok = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN")
    pid = os.environ.get("FACEBOOK_PAGE_ID")
    if tok and pid:
        page_tok, info = _resolve_fb_page_token(pid.strip(), tok.strip())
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
            if t and p:
                page_tok, info = _resolve_fb_page_token(p, t.strip())
                return page_tok, p, info
    return None, None, {}


def _fetch_fb_video_insights(video_id: str, page_token: str) -> tuple[dict[str, Any], list[str]]:
    notes: list[str] = []
    # First try explicit Reel + video insight metrics, then fall back to default endpoint
    metric_batches = [
        [
            "blue_reels_play_count",
            "fb_reels_total_plays",
            "fb_reels_replay_count",
            "post_impressions_unique",
            "post_video_avg_time_watched",
            "post_video_view_time",
            "post_video_reactions_by_type_total",
            "post_video_social_actions",
        ],
        None,  # no metric param -> Meta returns default available video_insights
    ]

    for batch in metric_batches:
        params: dict[str, Any] = {"access_token": page_token}
        if batch:
            params["metric"] = ",".join(batch)
        resp = requests.get(f"{GRAPH_API}/{video_id}/video_insights", params=params, timeout=30)
        if resp.ok:
            metrics: dict[str, Any] = {}
            for item in resp.json().get("data", []):
                name = item.get("name")
                vals = item.get("values", [])
                if name and vals:
                    metrics[name] = vals[0].get("value")
            if metrics:
                return metrics, notes

    # Individual metric fallback
    metrics = {}
    last_err = None
    for m in [
        "blue_reels_play_count",
        "fb_reels_total_plays",
        "fb_reels_replay_count",
        "post_impressions_unique",
        "post_video_avg_time_watched",
        "post_video_view_time",
        "post_video_reactions_by_type_total",
        "post_video_social_actions",
        "total_video_views",
        "total_video_views_unique",
    ]:
        resp = requests.get(
            f"{GRAPH_API}/{video_id}/video_insights",
            params={"metric": m, "access_token": page_token},
            timeout=20,
        )
        if resp.ok:
            data = resp.json().get("data", [])
            if data and data[0].get("values"):
                metrics[m] = data[0]["values"][0].get("value")
        else:
            last_err = resp.text[:200]
    if not metrics and last_err:
        notes.append(f"Facebook video_insights unavailable (may need `read_insights` permission): {last_err}")
    return metrics, notes


def check_facebook(limit: int, explicit_video_id: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "platform": "Facebook Page Reels",
        "status": "ok",
        "page": {},
        "items": [],
        "notes": [],
    }
    page_token, page_id, page_info = _load_facebook_creds()
    if not page_token or not page_id:
        result["status"] = "skipped"
        result["notes"].append("Missing FACEBOOK_PAGE_ACCESS_TOKEN or FACEBOOK_PAGE_ID.")
        return result

    result["page"] = page_info
    reels: list[dict[str, Any]] = []

    if explicit_video_id:
        r_resp = requests.get(
            f"{GRAPH_API}/{explicit_video_id}",
            params={
                "fields": "id,title,description,created_time,length,permalink_url,views,likes.summary(true),comments.summary(true)",
                "access_token": page_token,
            },
            timeout=30,
        )
        if not r_resp.ok:
            result["status"] = "error"
            result["notes"].append(f"Facebook video fetch error ({r_resp.status_code}): {r_resp.text[:300]}")
            return result
        reels = [r_resp.json()]
    else:
        r_resp = requests.get(
            f"{GRAPH_API}/{page_id}/video_reels",
            params={
                "fields": "id,description,created_time,length,permalink_url,views,likes.summary(true),comments.summary(true)",
                "limit": limit,
                "access_token": page_token,
            },
            timeout=30,
        )
        if not r_resp.ok:
            # Retry with minimal fields if `views` or summaries fail on video_reels edge
            r_resp = requests.get(
                f"{GRAPH_API}/{page_id}/video_reels",
                params={
                    "fields": "id,description,created_time,length,permalink_url",
                    "limit": limit,
                    "access_token": page_token,
                },
                timeout=30,
            )
        if not r_resp.ok:
            result["status"] = "error"
            result["notes"].append(f"Facebook video_reels list error ({r_resp.status_code}): {r_resp.text[:300]}")
            return result
        reels = r_resp.json().get("data", [])

    for r in reels:
        vid = r["id"]
        ins, ins_notes = _fetch_fb_video_insights(vid, page_token)
        result["notes"].extend(ins_notes)

        views = (
            ins.get("fb_reels_total_plays")
            if ins.get("fb_reels_total_plays") is not None
            else ins.get("blue_reels_play_count")
            if ins.get("blue_reels_play_count") is not None
            else ins.get("total_video_views")
            if ins.get("total_video_views") is not None
            else r.get("views")
        )
        reactions_dict = ins.get("post_video_reactions_by_type_total")
        if isinstance(reactions_dict, dict):
            likes = sum(int(v) for v in reactions_dict.values())
        else:
            likes = r.get("likes", {}).get("summary", {}).get("total_count")

        social = ins.get("post_video_social_actions")
        shares = social.get("SHARE") if isinstance(social, dict) else None
        comments = (
            social.get("COMMENT")
            if isinstance(social, dict) and "COMMENT" in social
            else r.get("comments", {}).get("summary", {}).get("total_count")
        )

        permalink = r.get("permalink_url")
        if permalink and permalink.startswith("/"):
            permalink = f"https://www.facebook.com{permalink}"
        elif not permalink:
            permalink = f"https://www.facebook.com/reel/{vid}"

        result["items"].append(
            {
                "id": vid,
                "title": truncate(r.get("title") or r.get("description"), 64),
                "url": permalink,
                "published_at": r.get("created_time"),
                "views": views,
                "initial_plays": ins.get("blue_reels_play_count"),
                "replays": ins.get("fb_reels_replay_count"),
                "reach": ins.get("post_impressions_unique") or ins.get("total_video_views_unique"),
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "avg_watch_time_ms": ins.get("post_video_avg_time_watched"),
                "total_watch_time_ms": ins.get("post_video_view_time"),
            }
        )

    return result


# ---------------------------------------------------------------------------
# Parallel track annotation & cross-promotion radar
# ---------------------------------------------------------------------------
def annotate_items_from_log(
    yt: dict[str, Any],
    ig: dict[str, Any],
    fb: dict[str, Any],
    log_data: dict[str, Any],
) -> None:
    published = log_data.get("published", {})
    if not isinstance(published, dict):
        return

    yt_map: dict[str, tuple[str, dict[str, Any]]] = {}
    ig_map: dict[str, tuple[str, dict[str, Any]]] = {}
    fb_map: dict[str, tuple[str, dict[str, Any]]] = {}
    for slug, entry in published.items():
        if not isinstance(entry, dict):
            continue
        if entry.get("youtube_id"):
            yt_map[str(entry["youtube_id"])] = (slug, entry)
        if entry.get("instagram_media_id"):
            ig_map[str(entry["instagram_media_id"])] = (slug, entry)
        if entry.get("facebook_video_id"):
            fb_map[str(entry["facebook_video_id"])] = (slug, entry)

    for block, id_map, default_track in (
        (yt, yt_map, "youtube"),
        (ig, ig_map, "instagram"),
        (fb, fb_map, "facebook"),
    ):
        for item in block.get("items", []):
            item_id = str(item.get("id") or "")
            match = id_map.get(item_id)
            if not match:
                continue
            slug, entry = match
            published_platforms = [
                p for p in ("youtube", "instagram", "facebook") if entry.get(p)
            ]
            track = entry.get("track") or (
                entry.get("fb_source_track")
                if default_track == "facebook"
                else default_track if default_track in ("youtube", "instagram") else None
            )
            item["episode_slug"] = slug
            if track:
                item["track"] = track
            if entry.get("fb_source_track"):
                item["fb_source_track"] = entry["fb_source_track"]
            item["published_platforms"] = published_platforms


def find_cross_promotion_candidates(
    yt: dict[str, Any],
    ig: dict[str, Any],
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()

    for item in yt.get("items", []):
        slug = item.get("episode_slug")
        published_platforms = item.get("published_platforms")
        if not slug or not isinstance(published_platforms, list):
            continue
        if "instagram" in published_platforms:
            continue

        avg_pct = item.get("avg_view_pct")
        views = item.get("views") or 0
        shares = item.get("shares") or 0
        comments = item.get("comments") or 0

        reasons: list[str] = []
        if avg_pct is not None and float(avg_pct) >= 75.0:
            reasons.append(f"avg_view_pct={float(avg_pct):.1f}%")
        if views >= 1000:
            reasons.append(f"views={int(views):,}")
        if shares >= 2:
            reasons.append(f"shares={int(shares)}")
        if comments >= 3:
            reasons.append(f"comments={int(comments)}")

        if reasons:
            targets = ["instagram"] + (["facebook"] if "facebook" not in published_platforms else [])
            key = (slug, tuple(targets))
            if key not in seen:
                seen.add(key)
                candidates.append(
                    {
                        "source": "YouTube Shorts",
                        "episode_slug": slug,
                        "targets": targets,
                        "reasons": reasons,
                        "command": (
                            f"python3 auto_publish_daily.py --promote {slug} "
                            f"--to {','.join(targets)} --privacy public --ignore-pause"
                        ),
                    }
                )

    for item in ig.get("items", []):
        slug = item.get("episode_slug")
        published_platforms = item.get("published_platforms")
        if not slug or not isinstance(published_platforms, list):
            continue
        if "youtube" in published_platforms:
            continue

        views = item.get("views") or 0
        reach = item.get("reach") or 0
        shares = item.get("shares")
        comments = item.get("comments") or 0
        sends_per_reach = (float(shares) / float(reach)) if (shares is not None and reach) else None

        reasons = []
        if sends_per_reach is not None and reach >= 200 and sends_per_reach >= 0.015:
            reasons.append(f"sends_per_reach={sends_per_reach:.1%}")
        if views >= 5000:
            reasons.append(f"views={int(views):,}")
        if comments >= 3:
            reasons.append(f"comments={int(comments)}")

        if reasons:
            targets = ["youtube"] + (["facebook"] if "facebook" not in published_platforms else [])
            key = (slug, tuple(targets))
            if key not in seen:
                seen.add(key)
                candidates.append(
                    {
                        "source": "Instagram Reels",
                        "episode_slug": slug,
                        "targets": targets,
                        "reasons": reasons,
                        "command": (
                            f"python3 auto_publish_daily.py --promote {slug} "
                            f"--to {','.join(targets)} --privacy public --ignore-pause"
                        ),
                    }
                )

    return candidates


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------
def build_markdown_report(
    yt: dict[str, Any],
    ig: dict[str, Any],
    fb: dict[str, Any],
    generated_at: str,
    log_data: dict[str, Any] | None = None,
) -> str:
    lines: list[str] = []
    lines.append("# MovingData — Cross-Platform Performance Report")
    lines.append(f"*Generated at `{generated_at}`*")
    last_fb = (log_data or {}).get("last_fb_source_track")
    if last_fb in ("youtube", "instagram"):
        next_fb = "instagram" if last_fb == "youtube" else "youtube"
        lines.append(
            f"*Facebook alternation: last published from `{last_fb}` track → next daily FB slot: `{next_fb}` track*"
        )
    lines.append("")

    def _fmt_episode_track(item: dict[str, Any]) -> str:
        slug = item.get("episode_slug")
        if not slug:
            return "—"
        track = item.get("fb_source_track") or item.get("track")
        return f"`{slug}` ({track})" if track else f"`{slug}`"

    def _fmt_watch(item: dict[str, Any]) -> str:
        base = fmt_ms(item.get("avg_watch_time_ms"))
        pct = item.get("avg_view_pct")
        if pct is not None and base != "—":
            return f"{base} ({pct}%)"
        return base

    # Quick latest-upload comparison table
    lines.append("## Latest Upload Summary")
    lines.append("")
    lines.append("| Platform | Episode (Track) | Views / Plays | Reach | Likes | Comments | Shares | Saves | Avg Watch | Link |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")

    total_views = 0
    for block in (yt, ig, fb):
        plat = block["platform"]
        items = block.get("items", [])
        if not items:
            status = block.get("status", "unknown")
            lines.append(f"| **{plat}** | — | *{status}* | — | — | — | — | — | — | — |")
            continue
        top = items[0]
        v = top.get("views")
        if isinstance(v, (int, float)):
            total_views += int(v)
        link = f"[Open]({top['url']})" if top.get("url") else "—"
        lines.append(
            f"| **{plat}** | {_fmt_episode_track(top)} | **{fmt_int(v)}** | {fmt_int(top.get('reach'))} | "
            f"{fmt_int(top.get('likes'))} | {fmt_int(top.get('comments'))} | "
            f"{fmt_int(top.get('shares'))} | {fmt_int(top.get('saved'))} | "
            f"{_fmt_watch(top)} | {link} |"
        )

    lines.append(f"| **Total (Latest)** | — | **{fmt_int(total_views)}** | — | — | — | — | — | — | — |")
    lines.append("")

    # Cross-promotion radar for parallel single-track breakouts
    promo_candidates = find_cross_promotion_candidates(yt, ig)
    lines.append("## Cross-Promotion Radar")
    lines.append("")
    if promo_candidates:
        lines.append("| Source | Episode | Signal(s) | Suggested Command |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for cand in promo_candidates:
            lines.append(
                f"| {cand['source']} | `{cand['episode_slug']}` | "
                f"{', '.join(cand['reasons'])} | `{cand['command']}` |"
            )
    else:
        lines.append("No unpromoted single-track episodes have crossed outlier promotion thresholds yet.")
    lines.append("")

    # Detailed per-platform tables when limit > 1 or extra details exist
    for block in (yt, ig, fb):
        lines.append(f"### {block['platform']}")
        acct = block.get("channel") or block.get("account") or block.get("page") or {}
        if acct:
            meta_parts = [f"{k}: `{v}`" for k, v in acct.items() if v is not None]
            if meta_parts:
                lines.append(" · ".join(meta_parts))
                lines.append("")
        items = block.get("items", [])
        if items:
            lines.append("| Published | Title / Caption | Views | Reach | Likes | Comments | Shares | Saves | Avg Watch |")
            lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
            for it in items:
                title_cell = f"[{it.get('title') or it['id']}]({it['url']})" if it.get("url") else (it.get("title") or it["id"])
                pub = (it.get("published_at") or "—")[:19].replace("T", " ")
                lines.append(
                    f"| `{pub}` | {title_cell} | {fmt_int(it.get('views'))} | "
                    f"{fmt_int(it.get('reach'))} | {fmt_int(it.get('likes'))} | "
                    f"{fmt_int(it.get('comments'))} | {fmt_int(it.get('shares'))} | "
                    f"{fmt_int(it.get('saved'))} | {_fmt_watch(it)} |"
                )
            lines.append("")
        notes = list(dict.fromkeys(block.get("notes", [])))
        for note in notes:
            lines.append(f"> Note: {note}")
        if notes:
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def main():
    parser = argparse.ArgumentParser(description="Check MovingData upload performance across YouTube, Instagram, and Facebook.")
    parser.add_argument("--limit", type=int, default=1, help="Number of recent uploads to fetch per platform (default: 1)")
    parser.add_argument("--youtube-id", default=None, help="Optional specific YouTube video ID")
    parser.add_argument("--instagram-id", default=None, help="Optional specific Instagram media ID")
    parser.add_argument("--facebook-id", default=None, help="Optional specific Facebook Reel video ID")
    parser.add_argument("--json-out", default=None, help="Optional path to save raw JSON report")
    parser.add_argument("--md-out", default=None, help="Optional path to save Markdown report")
    args = parser.parse_args()

    generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    yt = check_youtube(limit=args.limit, explicit_video_id=args.youtube_id)
    ig = check_instagram(limit=args.limit, explicit_media_id=args.instagram_id)
    fb = check_facebook(limit=args.limit, explicit_video_id=args.facebook_id)

    log_data = load_published_log()
    annotate_items_from_log(yt, ig, fb, log_data)

    md_report = build_markdown_report(yt, ig, fb, generated_at, log_data=log_data)
    print(md_report)

    if args.md_out:
        md_path = Path(args.md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md_report, encoding="utf-8")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": generated_at,
            "last_fb_source_track": log_data.get("last_fb_source_track"),
            "cross_promotion_candidates": find_cross_promotion_candidates(yt, ig),
            "youtube": yt,
            "instagram": ig,
            "facebook": fb,
        }
        json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(md_report)


if __name__ == "__main__":
    main()
