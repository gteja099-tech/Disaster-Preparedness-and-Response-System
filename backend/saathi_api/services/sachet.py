"""Official NDMA SACHET CAP v1.2 RSS/HTML + XML ingestion adapter.

NDMA SACHET serves an HTML index wrapper at ``rss_india.xml`` containing direct
links to ``FetchXMLFile?identifier=<ID>`` CAP v1.2 XML alerts, each of which
supports HTTP ``ETag`` / ``If-None-Match`` caching (returning ``304 Not Modified``)
and optionally links to ``FetchPolygonXMLFile?identifier=<ID>`` for district
polygon boundaries.

Uses ``defusedxml`` for safe XML parsing and Shapely topology-preserving
simplification so large official polygons store and render smoothly.
Never fabricates live alerts when upstream is unreachable.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import re
from typing import Any
from urllib.parse import quote

from defusedxml import ElementTree as ET
import httpx
from shapely.geometry import mapping, shape
from shapely.validation import make_valid

logger = logging.getLogger("saathi_api.sachet")

CAP_XML_BASE = "https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile"
_EXCLUDED_STATUSES = {"test", "draft", "exercise", "system"}
_FETCH_XML_RE = re.compile(
    r"https://sachet\.ndma\.gov\.in/cap_public_website/FetchXMLFile\?identifier=[0-9A-Za-z._-]+"
)
_IDENT_FROM_URL_RE = re.compile(r"identifier=([0-9A-Za-z._-]+)")


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _map_hazard(event: str, headline: str) -> str:
    text = f"{event} {headline}".lower()
    if "cyclone" in text or "depression" in text:
        return "cyclone"
    if "flood" in text or "inundation" in text or "waterlog" in text:
        return "flood"
    if "earthquake" in text or "seismic" in text or "tremor" in text:
        return "earthquake"
    if "landslide" in text or "avalanche" in text:
        return "landslide"
    if "fire" in text:
        return "fire"
    return "severe_storm"


def _parse_cap_polygon(text: str | None, *, simplify_tol: float = 0.0) -> dict[str, Any] | None:
    """Parse CAP ``lat,lon lat,lon ...`` string into GeoJSON Polygon ``[lon, lat]``."""
    if not text:
        return None
    ring: list[list[float]] = []
    for pair in text.strip().split():
        parts = pair.split(",")
        if len(parts) != 2:
            continue
        try:
            lat = float(parts[0])
            lon = float(parts[1])
            if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                ring.append([lon, lat])
        except ValueError:
            continue
    if len(ring) < 3:
        return None
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    geom: dict[str, Any] = {"type": "Polygon", "coordinates": [ring]}
    if simplify_tol > 0 and len(ring) > 40:
        try:
            sg = shape(geom)
            if not sg.is_valid:
                sg = make_valid(sg)
            sg = sg.simplify(simplify_tol, preserve_topology=True)
            if sg.geom_type in {"Polygon", "MultiPolygon"} and not sg.is_empty:
                return mapping(sg)  # type: ignore[return-value]
        except Exception:
            pass
    return geom


def _parse_cap_circle(text: str | None) -> dict[str, float] | None:
    """Parse CAP ``lat,lon radius_km`` into ``{lat, lon, radiusKm}``."""
    if not text:
        return None
    parts = text.strip().split()
    if len(parts) != 2 or "," not in parts[0]:
        return None
    try:
        lat_s, lon_s = parts[0].split(",", 1)
        lat = float(lat_s)
        lon = float(lon_s)
        radius_km = float(parts[1])
        if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0 and radius_km > 0:
            return {"lat": lat, "lon": lon, "radiusKm": radius_km}
    except ValueError:
        return None
    return None


def parse_polygon_xml(xml_bytes: bytes, *, simplify_tol: float = 0.008) -> dict[str, Any] | None:
    """Parse NDMA ``FetchPolygonXMLFile`` into simplified GeoJSON Polygon/MultiPolygon."""
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as exc:
        logger.warning("Failed to parse SACHET Polygon XML: %s", exc)
        return None

    polys: list[dict[str, Any]] = []
    for elem in root.iter():
        if _local_tag(elem.tag) == "polygon" and (elem.text or "").strip():
            poly = _parse_cap_polygon(elem.text, simplify_tol=simplify_tol)
            if poly:
                polys.append(poly)
    if not polys:
        return None
    if len(polys) == 1:
        return polys[0]
    # Collect outer rings safely into MultiPolygon if all are Polygons
    coords = [p["coordinates"] for p in polys if p.get("type") == "Polygon"]
    if coords:
        return {"type": "MultiPolygon", "coordinates": coords}
    return polys[0]


def _select_primary_info(infos: list[dict[str, Any]]) -> dict[str, Any]:
    if not infos:
        return {}
    for info in infos:
        lang = str(info.get("language") or "").lower()
        if lang.startswith("en"):
            return info
    return infos[0]


def parse_cap_xml(
    xml_bytes: bytes,
    *,
    source_url: str | None = None,
    etag: str | None = None,
) -> dict[str, Any] | None:
    """Safely parse a CAP v1.2 XML alert payload into normalized dict format."""
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as exc:
        logger.warning("Failed to parse CAP XML: %s", exc)
        return None

    data: dict[str, Any] = {
        "officialId": "",
        "issuer": "NDMA SACHET",
        "status": "Actual",
        "msgType": "Alert",
        "sent": None,
        "references": [],
        "infos": [],
    }

    for child in root:
        tag = _local_tag(child.tag)
        if tag == "identifier":
            data["officialId"] = (child.text or "").strip()
        elif tag == "sender":
            if (child.text or "").strip():
                data["issuer"] = (child.text or "").strip()
        elif tag == "status":
            data["status"] = (child.text or "Actual").strip()
        elif tag == "msgType":
            data["msgType"] = (child.text or "Alert").strip()
        elif tag == "sent":
            data["sent"] = _parse_iso(child.text)
        elif tag == "references":
            data["references"] = [r.strip() for r in (child.text or "").split() if r.strip()]
        elif tag == "info":
            info: dict[str, Any] = {
                "areas": [],
                "areaCodes": [],
                "polygons": [],
                "circles": [],
                "polygonUrl": None,
            }
            for ic in child:
                itag = _local_tag(ic.tag)
                if itag in {
                    "language",
                    "event",
                    "urgency",
                    "severity",
                    "certainty",
                    "headline",
                    "description",
                    "instruction",
                    "senderName",
                    "web",
                }:
                    info[itag] = (ic.text or "").strip()
                elif itag in {"effective", "onset", "expires"}:
                    info[itag] = _parse_iso(ic.text)
                elif itag == "parameter":
                    pname = ""
                    pval = ""
                    for pc in ic:
                        pt = _local_tag(pc.tag)
                        if pt == "valueName":
                            pname = (pc.text or "").strip()
                        elif pt == "value":
                            pval = (pc.text or "").strip()
                    if pname.lower() == "polygon url" and pval.startswith(
                        "https://sachet.ndma.gov.in/"
                    ):
                        info["polygonUrl"] = pval
                elif itag == "area":
                    for ac in ic:
                        atag = _local_tag(ac.tag)
                        if atag == "areaDesc" and (ac.text or "").strip():
                            info["areas"].append((ac.text or "").strip())
                        elif atag == "polygon":
                            poly = _parse_cap_polygon(ac.text, simplify_tol=0.004)
                            if poly:
                                info["polygons"].append(poly)
                        elif atag == "circle":
                            circ = _parse_cap_circle(ac.text)
                            if circ:
                                info["circles"].append(circ)
                        elif atag == "geocode":
                            val = None
                            for gc in ac:
                                if _local_tag(gc.tag) == "value" and (gc.text or "").strip():
                                    val = (gc.text or "").strip()
                            if val:
                                info["areaCodes"].append(val)
            data["infos"].append(info)

    if not data["officialId"]:
        return None
    if data["status"].lower() in _EXCLUDED_STATUSES:
        return None

    now = datetime.now(timezone.utc)
    primary = _select_primary_info(data["infos"])
    event = primary.get("event", "")
    headline = primary.get("headline") or event or "Official Disaster Alert"
    expires_at = primary.get("expires") or (now + timedelta(hours=6))

    geometry: dict[str, Any] | None = None
    polygons = primary.get("polygons") or []
    if len(polygons) == 1:
        geometry = polygons[0]
    elif len(polygons) > 1:
        geometry = {"type": "MultiPolygon", "coordinates": [p["coordinates"] for p in polygons]}

    circle = (primary.get("circles") or [None])[0]
    polygon_url = primary.get("polygonUrl") or next(
        (i.get("polygonUrl") for i in data["infos"] if i.get("polygonUrl")), None
    )
    localized_headlines = {
        str(i.get("language") or "und").lower(): i["headline"]
        for i in data["infos"]
        if i.get("headline")
    }

    return {
        "officialId": data["officialId"],
        "source": "ndma_sachet",
        "issuer": primary.get("senderName") or data["issuer"],
        "hazardType": _map_hazard(event, headline),
        "event": event,
        "headline": headline,
        "localizedHeadlines": localized_headlines,
        "description": primary.get("description", ""),
        "severity": (primary.get("severity") or "moderate").lower(),
        "urgency": (primary.get("urgency") or "expected").lower(),
        "certainty": (primary.get("certainty") or "possible").lower(),
        "msgType": data["msgType"],
        "status": data["status"],
        "issuedAt": data["sent"] or now,
        "effectiveAt": primary.get("effective") or primary.get("onset") or data["sent"] or now,
        "expiresAt": expires_at,
        "areas": primary.get("areas") or [],
        "areaCodes": primary.get("areaCodes") or [],
        "geometry": geometry,
        "polygonUrl": polygon_url,
        "circle": circle,
        "instructions": primary.get("instruction", ""),
        "sourceUrl": primary.get("web") or source_url or "https://sachet.ndma.gov.in/",
        "language": primary.get("language") or "en",
        "references": data["references"],
        "retrievedAt": now,
        "etag": etag,
        "isDemo": False,
    }


def parse_rss_identifiers(
    payload_bytes: bytes,
    *,
    content_type: str = "",
    max_items: int = 25,
) -> list[dict[str, str]]:
    """Extract official alert links from either RSS XML or SACHET's HTML index wrapper."""
    ct_lower = (content_type or "").lower()
    text_prefix = payload_bytes[:200].decode("utf-8", errors="ignore").lstrip().lower()
    looks_html = "text/html" in ct_lower or text_prefix.startswith("<html") or text_prefix.startswith("<!doctype html")

    if looks_html:
        text = payload_bytes.decode("utf-8", errors="ignore")
        seen: set[str] = set()
        items: list[dict[str, str]] = []
        for match in _FETCH_XML_RE.findall(text):
            if match in seen:
                continue
            seen.add(match)
            id_m = _IDENT_FROM_URL_RE.search(match)
            guid = id_m.group(1) if id_m else ""
            items.append({"guid": guid, "link": match, "title": ""})
            if len(items) >= max_items:
                break
        return items

    try:
        root = ET.fromstring(payload_bytes)
    except Exception as exc:
        logger.warning("Failed to parse SACHET RSS XML: %s", exc)
        return []

    items = []
    for elem in root.iter():
        if _local_tag(elem.tag) != "item":
            continue
        guid = ""
        link = ""
        title = ""
        for ch in elem:
            t = _local_tag(ch.tag)
            if t == "guid":
                guid = (ch.text or "").strip()
            elif t == "link":
                link = (ch.text or "").strip()
            elif t == "title":
                title = (ch.text or "").strip()
        if guid or link:
            items.append({"guid": guid, "link": link, "title": title})
        if len(items) >= max_items:
            break
    return items


class SachetAlertClient:
    """HTTP client fetching official NDMA SACHET CAP v1.2 feeds with ETag caching."""

    def __init__(
        self,
        rss_url: str = "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml",
        *,
        timeout_seconds: float = 10.0,
        enabled: bool = True,
        fetch_polygons: bool = True,
    ) -> None:
        self.rss_url = rss_url
        self.timeout_seconds = timeout_seconds
        self.enabled = enabled
        self.fetch_polygons = fetch_polygons
        self._rss_etag: str | None = None
        self._item_etags: dict[str, str] = {}
        self._poly_etags: dict[str, str] = {}
        self.last_success_at: datetime | None = None
        self.last_error: str | None = None

    async def fetch_active_alerts(
        self,
        *,
        max_items: int = 12,
    ) -> tuple[list[dict[str, Any]], str]:
        """Return ``(alerts, status)`` where status is ``ok`` | ``not_modified`` | ``unavailable``."""
        if not self.enabled or not self.rss_url:
            return [], "unavailable"

        headers: dict[str, str] = {
            "User-Agent": "Saathi-Preparedness-Assistant/1.0 (+https://sachet.ndma.gov.in)"
        }
        if self._rss_etag:
            headers["If-None-Match"] = self._rss_etag

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=True) as client:
                rss_res = await client.get(self.rss_url, headers=headers)
                if rss_res.status_code == 304:
                    self.last_success_at = datetime.now(timezone.utc)
                    self.last_error = None
                    return [], "not_modified"
                if rss_res.status_code >= 400:
                    self.last_error = f"HTTP {rss_res.status_code} from official feed"
                    return [], "unavailable"
                if "etag" in rss_res.headers:
                    self._rss_etag = rss_res.headers["etag"]

                entries = parse_rss_identifiers(
                    rss_res.content,
                    content_type=rss_res.headers.get("content-type", ""),
                    max_items=max_items,
                )
                if not entries:
                    self.last_error = "No official alert links found in SACHET feed"
                    return [], "unavailable"

                alerts: list[dict[str, Any]] = []
                now = datetime.now(timezone.utc)
                for entry in entries:
                    ident = entry.get("guid") or ""
                    url = entry.get("link") or ""
                    if not url and ident:
                        url = f"{CAP_XML_BASE}?identifier={quote(ident, safe='')}"
                    if not url.startswith("https://sachet.ndma.gov.in/"):
                        continue
                    item_headers: dict[str, str] = {"User-Agent": headers["User-Agent"]}
                    if ident and ident in self._item_etags:
                        item_headers["If-None-Match"] = self._item_etags[ident]
                    try:
                        cap_res = await client.get(url, headers=item_headers)
                        if cap_res.status_code == 304:
                            continue
                        if cap_res.status_code != 200:
                            continue
                        etag = cap_res.headers.get("etag")
                        if ident and etag:
                            self._item_etags[ident] = etag
                        parsed = parse_cap_xml(cap_res.content, source_url=url, etag=etag)
                        if not parsed:
                            continue
                        # Fetch official simplified polygon (only when active and Polygon URL present)
                        poly_url = parsed.get("polygonUrl")
                        if (
                            self.fetch_polygons
                            and parsed.get("geometry") is None
                            and poly_url
                            and parsed["expiresAt"] > now
                            and parsed.get("msgType", "").lower() != "cancel"
                        ):
                            try:
                                p_headers: dict[str, str] = {"User-Agent": headers["User-Agent"]}
                                if poly_url in self._poly_etags:
                                    p_headers["If-None-Match"] = self._poly_etags[poly_url]
                                p_res = await client.get(poly_url, headers=p_headers)
                                if p_res.status_code == 200 and len(p_res.content) <= 5_000_000:
                                    if "etag" in p_res.headers:
                                        self._poly_etags[poly_url] = p_res.headers["etag"]
                                    geom = parse_polygon_xml(p_res.content, simplify_tol=0.01)
                                    if geom is not None:
                                        parsed["geometry"] = geom
                            except Exception:
                                pass
                        if parsed["expiresAt"] > now or parsed.get("msgType", "").lower() == "cancel":
                            alerts.append(parsed)
                    except Exception:
                        continue

                self.last_success_at = datetime.now(timezone.utc)
                self.last_error = None
                return alerts, "ok"
        except Exception as exc:
            self.last_error = str(exc)[:200]
            logger.info("SACHET feed unreachable: %s", self.last_error)
            return [], "unavailable"
