import logging
import time
from typing import Any

logger = logging.getLogger("cloakbrowser.manager.browser")


def test_proxy_sync(proxy: str) -> dict[str, Any]:
    from cloakbrowser.geoip import COUNTRY_LOCALE_MAP, _ensure_geoip_db, resolve_proxy_exit_ip

    t0 = time.monotonic()
    try:
        ip = resolve_proxy_exit_ip(proxy)
    except Exception as exc:
        logger.warning("Proxy test failed: %s", type(exc).__name__)
        return {"ok": False, "error": "Could not connect through proxy"}
    latency_ms = round((time.monotonic() - t0) * 1000)
    if not ip:
        return {"ok": False, "error": "Proxy did not return an exit IP (timeout or blocked)"}
    country = region = city = timezone = None
    try:
        import geoip2.database

        with geoip2.database.Reader(_ensure_geoip_db()) as reader:
            resp = reader.city(ip)
            country, city = resp.country.iso_code, resp.city.name
            region = resp.subdivisions.most_specific.name
            timezone = resp.location.time_zone
    except Exception as exc:
        logger.debug("Proxy test geo lookup failed for %s: %s", ip, exc)
    return {
        "ok": True,
        "ip": ip,
        "country": country,
        "region": region,
        "city": city,
        "timezone": timezone,
        "locale": COUNTRY_LOCALE_MAP.get(country) if country else None,
        "latency_ms": latency_ms,
    }
