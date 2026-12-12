"""Live system metric, interactive timer, and status provider for Apple-style widgets."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

_STATE_LOCK = threading.Lock()
_POMODORO_STATES: dict[str, dict[str, Any]] = {}
_STOPWATCH_STATES: dict[str, dict[str, Any]] = {}
_COUNTER_STATES: dict[str, int] = {}
_NET_PREV: dict[str, Any] = {}
_AUDIO_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_BATTERY_EXTRA_CACHE: dict[str, Any] = {"ts": 0.0, "devices": []}
_WEATHER_CACHE: dict[str, dict[str, Any]] = {}

DEFAULT_WORLD_ZONES = [
    {"label": "NYC", "tz": "America/New_York"},
    {"label": "LON", "tz": "Europe/London"},
    {"label": "TYO", "tz": "Asia/Tokyo"},
]


def _cpu_percent() -> int | None:
    try:
        import psutil  # type: ignore[import-not-found]

        return int(round(psutil.cpu_percent(interval=None)))
    except Exception:
        try:
            load1, _, _ = os.getloadavg()
            cores = os.cpu_count() or 1
            return min(100, int(round((load1 / cores) * 100)))
        except Exception:
            return None


def _ram_info() -> dict[str, Any]:
    try:
        import psutil  # type: ignore[import-not-found]

        vm = psutil.virtual_memory()
        return {
            "percent": int(round(vm.percent)),
            "usedGb": round(vm.used / (1024**3), 1),
            "totalGb": round(vm.total / (1024**3), 1),
        }
    except Exception:
        raw = _macos_or_linux_ram()
        pct = int(raw[:-1]) if raw.endswith("%") and raw[:-1].isdigit() else None
        return {"percent": pct, "usedGb": None, "totalGb": None}


def _ram_percent() -> int | None:
    return _ram_info().get("percent")


def _disk_info() -> dict[str, Any]:
    try:
        usage = shutil.disk_usage("/")
        if usage.total > 0:
            pct = int(round((usage.used / usage.total) * 100))
            return {
                "percent": pct,
                "usedGb": round(usage.used / (1024**3)),
                "freeGb": round(usage.free / (1024**3)),
                "totalGb": round(usage.total / (1024**3)),
            }
    except Exception:
        pass
    return {"percent": 0, "usedGb": 0, "freeGb": 0, "totalGb": 0}


def _disk_percent() -> int | None:
    return _disk_info().get("percent")


def _format_duration_clock(seconds: int) -> str:
    sec = max(0, int(seconds))
    hrs, rem = divmod(sec, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _format_bytes_rate(bps: float) -> str:
    val = max(0.0, bps)
    if val >= 1024 * 1024:
        return f"{val / (1024 * 1024):.1f} MB/s"
    if val >= 1024:
        return f"{round(val / 1024)} KB/s"
    return f"{round(val)} B/s"


def _local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _read_network_info() -> dict[str, Any]:
    down_bps = 0.0
    up_bps = 0.0
    now = time.monotonic()
    try:
        import psutil  # type: ignore[import-not-found]

        counters = psutil.net_io_counters()
        with _STATE_LOCK:
            prev_ts = _NET_PREV.get("ts")
            prev_rx = _NET_PREV.get("rx", 0)
            prev_tx = _NET_PREV.get("tx", 0)
            if isinstance(prev_ts, float) and now > prev_ts:
                dt = max(0.2, now - prev_ts)
                down_bps = max(0.0, (counters.bytes_recv - prev_rx) / dt)
                up_bps = max(0.0, (counters.bytes_sent - prev_tx) / dt)
            _NET_PREV["ts"] = now
            _NET_PREV["rx"] = counters.bytes_recv
            _NET_PREV["tx"] = counters.bytes_sent
    except Exception:
        pass

    ip = _local_ip()
    down_label = _format_bytes_rate(down_bps)
    up_label = _format_bytes_rate(up_bps)
    return {
        "value": down_label,
        "label": f"↓ {down_label} · ↑ {up_label}",
        "down": down_label,
        "up": up_label,
        "downBps": int(round(down_bps)),
        "upBps": int(round(up_bps)),
        "ip": ip,
    }


def _read_bluetooth_battery_macos() -> list[dict[str, Any]]:
    now = time.monotonic()
    with _STATE_LOCK:
        if now - float(_BATTERY_EXTRA_CACHE.get("ts", 0.0)) < 25.0:
            return list(_BATTERY_EXTRA_CACHE.get("devices", []))
    devices: list[dict[str, Any]] = []
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["ioreg", "-r", "-l", "-k", "BatteryPercent"],
                text=True,
                timeout=1.5,
            )
            cur_name: Optional[str] = None
            for line in out.splitlines():
                stripped = line.strip()
                if '"Product"' in stripped and "=" in stripped:
                    cur_name = stripped.split("=", 1)[1].strip().strip('"')
                elif '"BatteryPercent"' in stripped and "=" in stripped:
                    val_str = stripped.split("=", 1)[1].strip()
                    if val_str.isdigit():
                        devices.append(
                            {
                                "name": (cur_name or "Accessory")[:18],
                                "percent": max(0, min(100, int(val_str))),
                            }
                        )
                    cur_name = None
        except Exception:
            pass
    with _STATE_LOCK:
        _BATTERY_EXTRA_CACHE["ts"] = now
        _BATTERY_EXTRA_CACHE["devices"] = devices[:3]
    return devices[:3]


def _read_battery_info() -> dict[str, Any]:
    pct: Optional[int] = None
    charging = False
    source = "AC Power"
    try:
        import psutil  # type: ignore[import-not-found]

        batt = psutil.sensors_battery()
        if batt is not None:
            pct = int(round(batt.percent))
            charging = bool(batt.power_plugged)
            source = "Charging" if charging else "Battery"
    except Exception:
        pass

    if pct is None and sys.platform == "darwin":
        try:
            out = subprocess.check_output(["pmset", "-g", "batt"], text=True, timeout=1.5)
            for line in out.splitlines():
                if "%" in line:
                    for tok in line.replace(";", " ").split():
                        if tok.endswith("%") and tok[:-1].isdigit():
                            pct = int(tok[:-1])
                            break
                    charging = "charging" in line.lower() or "ac attached" in line.lower()
                    source = "Charging" if charging else ("AC Power" if "ac power" in line.lower() else "Battery")
                    break
        except Exception:
            pass

    accessories = _read_bluetooth_battery_macos()
    if pct is None:
        if accessories:
            first = accessories[0]
            return {
                "value": f"{first['percent']}%",
                "label": first["name"],
                "percent": first["percent"],
                "charging": True,
                "source": "Accessory",
                "hasBattery": True,
                "accessories": accessories,
            }
        return {
            "value": "AC",
            "label": "Desktop Power",
            "percent": 100,
            "charging": True,
            "source": "AC Power",
            "hasBattery": False,
            "accessories": [],
        }

    return {
        "value": f"{pct}%",
        "label": source,
        "percent": pct,
        "charging": charging,
        "source": source,
        "hasBattery": True,
        "accessories": accessories,
    }


def _read_uptime_info() -> dict[str, Any]:
    boot_secs: Optional[int] = None
    try:
        import psutil  # type: ignore[import-not-found]

        boot_secs = max(0, int(time.time() - psutil.boot_time()))
    except Exception:
        if sys.platform == "darwin":
            try:
                out = subprocess.check_output(["sysctl", "-n", "kern.boottime"], text=True, timeout=1.5)
                if "sec =" in out:
                    sec_part = out.split("sec =", 1)[1].split(",", 1)[0].strip()
                    if sec_part.isdigit():
                        boot_secs = max(0, int(time.time()) - int(sec_part))
            except Exception:
                pass
        elif sys.platform.startswith("linux"):
            try:
                with open("/proc/uptime", encoding="utf-8") as fh:
                    boot_secs = int(float(fh.read().split()[0]))
            except Exception:
                pass

    if boot_secs is None:
        up_str = "--"
    else:
        days, rem = divmod(boot_secs, 86400)
        hrs, rem2 = divmod(rem, 3600)
        mins = rem2 // 60
        if days > 0:
            up_str = f"{days}d {hrs}h"
        elif hrs > 0:
            up_str = f"{hrs}h {mins}m"
        else:
            up_str = f"{mins}m"

    try:
        load1, _, _ = os.getloadavg()
        load_str = f"{load1:.2f}"
    except Exception:
        load_str = "--"

    plat_label = "macOS" if sys.platform == "darwin" else ("Windows" if sys.platform.startswith("win") else "Linux")
    return {
        "value": up_str,
        "label": f"Load {load_str}",
        "uptime": up_str,
        "load": load_str,
        "cores": os.cpu_count() or 1,
        "os": plat_label,
    }


def _read_audio_hud() -> dict[str, Any]:
    now = time.monotonic()
    with _STATE_LOCK:
        if _AUDIO_CACHE.get("data") is not None and now - float(_AUDIO_CACHE.get("ts", 0.0)) < 2.0:
            return dict(_AUDIO_CACHE["data"])

    volume = 50
    muted = False
    mic_muted = False

    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["osascript", "-e", "get volume settings"],
                text=True,
                timeout=1.5,
            ).strip()
            # e.g. output volume:50, input volume:80, alert volume:100, output muted:false
            for part in out.split(","):
                k, _, v = part.strip().partition(":")
                key = k.strip().lower()
                val = v.strip().lower()
                if key == "output volume" and val.isdigit():
                    volume = max(0, min(100, int(val)))
                elif key == "output muted":
                    muted = val == "true"
                elif key == "input volume" and val.isdigit():
                    mic_muted = int(val) == 0
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        try:
            out = subprocess.check_output(
                ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                text=True,
                timeout=1.5,
            )
            for tok in out.split():
                if tok.endswith("%") and tok[:-1].isdigit():
                    volume = max(0, min(100, int(tok[:-1])))
                    break
            mute_out = subprocess.check_output(
                ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                text=True,
                timeout=1.5,
            ).lower()
            muted = "yes" in mute_out
        except Exception:
            pass

    data = {
        "value": "MUTED" if muted else f"{volume}%",
        "label": "Mic Muted" if mic_muted else ("Speaker Muted" if muted else "Audio Output"),
        "volume": 0 if muted else volume,
        "rawVolume": volume,
        "muted": muted,
        "micMuted": mic_muted,
    }
    with _STATE_LOCK:
        _AUDIO_CACHE["ts"] = now
        _AUDIO_CACHE["data"] = data
    return data


def invalidate_audio_hud_cache() -> None:
    with _STATE_LOCK:
        _AUDIO_CACHE["ts"] = 0.0


def _read_world_clock(params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    raw_zones = (params or {}).get("zones")
    zones = raw_zones if isinstance(raw_zones, list) and raw_zones else DEFAULT_WORLD_ZONES
    now_utc = datetime.now(ZoneInfo("UTC"))
    local_day = datetime.now().date()
    clocks: list[dict[str, Any]] = []
    for z in zones[:4]:
        if not isinstance(z, dict):
            continue
        tz_name = str(z.get("tz") or "UTC")
        lbl = str(z.get("label") or tz_name.split("/")[-1][:4].upper())
        try:
            dt = now_utc.astimezone(ZoneInfo(tz_name))
        except Exception:
            dt = now_utc
        hour = dt.hour
        day_diff = (dt.date() - local_day).days
        shift = "+1d" if day_diff > 0 else ("-1d" if day_diff < 0 else "Today")
        clocks.append(
            {
                "label": lbl[:6],
                "time": dt.strftime("%H:%M"),
                "isDay": 6 <= hour < 19,
                "shift": shift,
            }
        )
    summary = " · ".join(f"{c['label']} {c['time']}" for c in clocks[:2])
    return {
        "value": clocks[0]["time"] if clocks else "--:--",
        "label": summary or "World Clock",
        "clocks": clocks,
    }


def _pomodoro_state_snapshot(button_id: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    duration_min = max(1, min(180, int((params or {}).get("durationMinutes", 25))))
    total_sec = duration_min * 60
    with _STATE_LOCK:
        st = _POMODORO_STATES.get(button_id)
        if st is None:
            st = {
                "totalSeconds": total_sec,
                "remainingSeconds": float(total_sec),
                "running": False,
                "lastTick": time.monotonic(),
                "done": False,
            }
            _POMODORO_STATES[button_id] = st
        elif not st["running"] and not st["done"] and st["remainingSeconds"] == st["totalSeconds"]:
            st["totalSeconds"] = total_sec
            st["remainingSeconds"] = float(total_sec)

        now = time.monotonic()
        if st["running"]:
            elapsed = max(0.0, now - float(st["lastTick"]))
            st["remainingSeconds"] = max(0.0, float(st["remainingSeconds"]) - elapsed)
            st["lastTick"] = now
            if st["remainingSeconds"] <= 0.0:
                st["running"] = False
                st["done"] = True

        rem = int(round(st["remainingSeconds"]))
        tot = max(1, int(st["totalSeconds"]))
        running = bool(st["running"])
        done = bool(st["done"])

    pct = int(round(((tot - rem) / tot) * 100))
    status_label = "DONE!" if done else ("FOCUS" if running else ("PAUSED" if rem < tot else "READY"))
    return {
        "value": _format_duration_clock(rem),
        "label": status_label,
        "remainingSeconds": rem,
        "exactSeconds": round(float(st["remainingSeconds"]), 2),
        "totalSeconds": tot,
        "progressPct": pct,
        "running": running,
        "done": done,
    }


def _stopwatch_state_snapshot(button_id: str) -> dict[str, Any]:
    with _STATE_LOCK:
        st = _STOPWATCH_STATES.get(button_id)
        if st is None:
            st = {
                "elapsedSeconds": 0.0,
                "running": False,
                "lastTick": time.monotonic(),
            }
            _STOPWATCH_STATES[button_id] = st
        now = time.monotonic()
        if st["running"]:
            st["elapsedSeconds"] = float(st["elapsedSeconds"]) + max(0.0, now - float(st["lastTick"]))
            st["lastTick"] = now
        elapsed = int(st["elapsedSeconds"])
        running = bool(st["running"])

    status_label = "RUNNING" if running else ("PAUSED" if elapsed > 0 else "READY")
    return {
        "value": _format_duration_clock(elapsed),
        "label": status_label,
        "elapsedSeconds": elapsed,
        "exactSeconds": round(float(st["elapsedSeconds"]), 2),
        "running": running,
    }


def _counter_state_snapshot(button_id: str) -> dict[str, Any]:
    with _STATE_LOCK:
        val = int(_COUNTER_STATES.get(button_id, 0))
    return {
        "value": str(val),
        "label": "COUNT",
        "count": val,
    }


def _weather_code_summary(code: int) -> tuple[str, str]:
    if code == 0:
        return "Clear", "wb_sunny"
    if code in {1, 2}:
        return "Partly Cloudy", "partly_cloudy"
    if code == 3:
        return "Cloudy", "cloud"
    if code in {45, 48}:
        return "Foggy", "cloud"
    if code in {51, 53, 55, 61, 63, 65, 80, 81, 82}:
        return "Rainy", "rain"
    if code in {71, 73, 75, 85, 86}:
        return "Snowy", "snow"
    if code in {95, 96, 99}:
        return "Storm", "storm"
    return "Clear", "wb_sunny"


def _fetch_weather_bg(city_key: str, city_query: str) -> None:
    try:
        if city_query:
            q = urllib.parse.quote(city_query)
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&format=json"
            with urllib.request.urlopen(geo_url, timeout=2.5) as resp:
                geo = json.loads(resp.read().decode("utf-8"))
            results = geo.get("results") or []
            if not results:
                raise ValueError("City not found")
            lat = results[0]["latitude"]
            lon = results[0]["longitude"]
            city_name = results[0].get("name", city_query)
        else:
            with urllib.request.urlopen("http://ip-api.com/json/?fields=status,city,lat,lon", timeout=2.5) as resp:
                loc = json.loads(resp.read().decode("utf-8"))
            if loc.get("status") != "success":
                raise ValueError("Location unavailable")
            lat = loc["lat"]
            lon = loc["lon"]
            city_name = loc.get("city", "Local")

        wx_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=1"
        )
        with urllib.request.urlopen(wx_url, timeout=2.5) as resp:
            wx = json.loads(resp.read().decode("utf-8"))
        cur = wx.get("current", {})
        daily = wx.get("daily", {})
        temp = int(round(float(cur.get("temperature_2m", 0))))
        code = int(cur.get("weather_code", 0))
        cond, kind = _weather_code_summary(code)
        highs = daily.get("temperature_2m_max") or [temp]
        lows = daily.get("temperature_2m_min") or [temp]
        data = {
            "value": f"{temp}°",
            "label": city_name,
            "temp": f"{temp}°",
            "city": city_name,
            "condition": cond,
            "kind": kind,
            "high": f"{int(round(float(highs[0])))}°",
            "low": f"{int(round(float(lows[0])))}°",
            "offline": False,
        }
        with _STATE_LOCK:
            _WEATHER_CACHE[city_key] = {"ts": time.monotonic(), "fetching": False, "data": data}
    except Exception:
        with _STATE_LOCK:
            existing = _WEATHER_CACHE.get(city_key, {})
            if existing.get("data"):
                existing["fetching"] = False
                existing["ts"] = time.monotonic() - 800  # retry later
            else:
                _WEATHER_CACHE[city_key] = {
                    "ts": time.monotonic() - 800,
                    "fetching": False,
                    "data": {
                        "value": "--°",
                        "label": city_query or "Weather",
                        "temp": "--°",
                        "city": city_query or "Weather",
                        "condition": "Offline",
                        "kind": "cloud",
                        "high": "--°",
                        "low": "--°",
                        "offline": True,
                    },
                }


def _read_weather_info(params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    city_query = str((params or {}).get("city") or "").strip()
    city_key = city_query.lower() or "__auto__"
    now = time.monotonic()
    should_fetch = False
    cached_data: Optional[dict[str, Any]] = None
    with _STATE_LOCK:
        entry = _WEATHER_CACHE.get(city_key)
        if entry is not None:
            cached_data = dict(entry["data"]) if entry.get("data") else None
            if not entry.get("fetching") and (now - float(entry.get("ts", 0.0))) > 900.0:
                entry["fetching"] = True
                should_fetch = True
        else:
            _WEATHER_CACHE[city_key] = {"ts": 0.0, "fetching": True, "data": None}
            should_fetch = True

    if should_fetch:
        threading.Thread(
            target=_fetch_weather_bg,
            args=(city_key, city_query),
            daemon=True,
        ).start()

    if cached_data:
        return cached_data
    return {
        "value": "--°",
        "label": city_query or "Local Weather",
        "temp": "--°",
        "city": city_query or "Local Weather",
        "condition": "Updating…",
        "kind": "wb_sunny",
        "high": "--°",
        "low": "--°",
        "offline": True,
    }


def interact_live_widget(
    metric: str,
    button_id: str,
    *,
    op: str = "toggle",
    params: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Handle tap/reset interaction for interactive live widgets and return refreshed state."""
    if metric == "pomodoro":
        duration_min = max(1, min(180, int((params or {}).get("durationMinutes", 25))))
        total_sec = float(duration_min * 60)
        with _STATE_LOCK:
            st = _POMODORO_STATES.get(button_id)
            if st is None:
                st = {
                    "totalSeconds": int(total_sec),
                    "remainingSeconds": total_sec,
                    "running": False,
                    "lastTick": time.monotonic(),
                    "done": False,
                }
                _POMODORO_STATES[button_id] = st
            now = time.monotonic()
            if op == "reset":
                st["totalSeconds"] = int(total_sec)
                st["remainingSeconds"] = total_sec
                st["running"] = False
                st["done"] = False
                st["lastTick"] = now
            else:
                if st["done"]:
                    st["totalSeconds"] = int(total_sec)
                    st["remainingSeconds"] = total_sec
                    st["done"] = False
                    st["running"] = True
                    st["lastTick"] = now
                elif st["running"]:
                    st["remainingSeconds"] = max(0.0, float(st["remainingSeconds"]) - max(0.0, now - float(st["lastTick"])))
                    st["running"] = False
                    st["lastTick"] = now
                else:
                    st["running"] = True
                    st["lastTick"] = now
        return _pomodoro_state_snapshot(button_id, params)

    if metric == "stopwatch":
        with _STATE_LOCK:
            st = _STOPWATCH_STATES.get(button_id)
            if st is None:
                st = {"elapsedSeconds": 0.0, "running": False, "lastTick": time.monotonic()}
                _STOPWATCH_STATES[button_id] = st
            now = time.monotonic()
            if op == "reset":
                st["elapsedSeconds"] = 0.0
                st["running"] = False
                st["lastTick"] = now
            elif st["running"]:
                st["elapsedSeconds"] = float(st["elapsedSeconds"]) + max(0.0, now - float(st["lastTick"]))
                st["running"] = False
                st["lastTick"] = now
            else:
                st["running"] = True
                st["lastTick"] = now
        return _stopwatch_state_snapshot(button_id)

    if metric == "counter":
        step = int((params or {}).get("step", 1))
        with _STATE_LOCK:
            if op == "reset":
                _COUNTER_STATES[button_id] = 0
            elif op == "decrement":
                _COUNTER_STATES[button_id] = max(0, _COUNTER_STATES.get(button_id, 0) - step)
            else:
                _COUNTER_STATES[button_id] = _COUNTER_STATES.get(button_id, 0) + step
        return _counter_state_snapshot(button_id)

    return read_live_metric(metric, button_id=button_id, params=params)


def read_live_metric(
    metric: str,
    *,
    button_id: str = "__default__",
    params: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Return live value/label and rich Apple-widget metadata for supported metrics."""
    if metric == "clock":
        now = datetime.now()
        return {
            "value": now.strftime("%H:%M"),
            "seconds": now.strftime("%S"),
            "label": now.strftime("%a, %b %d"),
            "weekday": now.strftime("%a").upper(),
            "day": str(now.day),
            "month": now.strftime("%b").upper(),
        }

    if metric == "calendar":
        now = datetime.now()
        today = now.date()
        week_start = today - timedelta(days=today.weekday())
        week_strip = []
        for offset in range(7):
            d = week_start + timedelta(days=offset)
            week_strip.append(
                {
                    "dow": d.strftime("%a")[0],
                    "day": str(d.day),
                    "today": d == today,
                }
            )
        return {
            "value": str(now.day),
            "label": now.strftime("%A"),
            "weekday": now.strftime("%A").upper(),
            "day": str(now.day),
            "month": now.strftime("%B"),
            "year": str(now.year),
            "week": week_strip,
        }

    if metric == "world_clock":
        return _read_world_clock(params)

    if metric == "pomodoro":
        return _pomodoro_state_snapshot(button_id, params)

    if metric == "stopwatch":
        return _stopwatch_state_snapshot(button_id)

    if metric == "counter":
        return _counter_state_snapshot(button_id)

    if metric == "cpu":
        pct = _cpu_percent()
        try:
            load1, _, _ = os.getloadavg()
            load_str = f"{load1:.2f}"
        except Exception:
            load_str = "--"
        return {
            "value": f"{pct}%" if pct is not None else "--%",
            "label": "CPU",
            "percent": pct if pct is not None else 0,
            "cores": os.cpu_count() or 1,
            "load": load_str,
        }

    if metric == "ram":
        info = _ram_info()
        pct = info["percent"]
        return {
            "value": f"{pct}%" if pct is not None else "--%",
            "label": "RAM",
            "percent": pct if pct is not None else 0,
            "usedGb": info["usedGb"],
            "totalGb": info["totalGb"],
        }

    if metric == "storage":
        info = _disk_info()
        return {
            "value": f"{info['freeGb']} GB",
            "label": f"{info['usedGb']}/{info['totalGb']} GB",
            "percent": info["percent"],
            "freeGb": info["freeGb"],
            "usedGb": info["usedGb"],
            "totalGb": info["totalGb"],
        }

    if metric == "network":
        return _read_network_info()

    if metric == "battery":
        return _read_battery_info()

    if metric == "uptime":
        return _read_uptime_info()

    if metric == "audio_hud":
        return _read_audio_hud()

    if metric == "weather":
        return _read_weather_info(params)

    if metric == "system_vitals":
        cpu = _cpu_percent()
        ram = _ram_percent()
        disk = _disk_percent()
        cpu_v = cpu if cpu is not None else 0
        ram_v = ram if ram is not None else 0
        disk_v = disk if disk is not None else 0
        return {
            "value": f"{cpu_v}%",
            "label": f"CPU {cpu_v}% · RAM {ram_v}%",
            "cpu": cpu_v,
            "ram": ram_v,
            "disk": disk_v,
        }

    if metric == "now_playing":
        info = _read_now_playing_info()
        return {
            "value": info["summary"] or "Idle",
            "label": info["app"] if info["playing"] else "Not Playing",
            "track": info["track"],
            "artist": info["artist"],
            "app": info["app"],
            "playing": info["playing"],
        }

    return {"value": "--", "label": metric}


def _macos_or_linux_ram() -> str:
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(["memory_pressure"], text=True, timeout=2)
            for line in out.splitlines():
                if "System-wide memory free percentage:" in line:
                    free_pct = int(line.split(":")[-1].strip().rstrip("%"))
                    return f"{max(0, min(100, 100 - free_pct))}%"
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        try:
            meminfo: dict[str, int] = {}
            with open("/proc/meminfo", encoding="utf-8") as fh:
                for line in fh:
                    key, val = line.split(":", 1)
                    meminfo[key] = int(val.strip().split()[0])
            total = meminfo.get("MemTotal", 0)
            avail = meminfo.get("MemAvailable", 0)
            if total > 0:
                used_pct = int(round(((total - avail) / total) * 100))
                return f"{used_pct}%"
        except Exception:
            pass
    return "--%"


def _read_now_playing_info() -> dict[str, Any]:
    if sys.platform == "darwin":
        for app_name in ("Spotify", "Music"):
            script = (
                f'if application "{app_name}" is running then\n'
                f'  tell application "{app_name}"\n'
                f'    if player state is playing then return (name of current track as text) & "|||" & (artist of current track as text)\n'
                f'  end tell\n'
                f'end if'
            )
            try:
                out = subprocess.check_output(["osascript", "-e", script], text=True, timeout=2).strip()
                if out:
                    parts = out.split("|||", 1)
                    track = parts[0].strip()
                    artist = parts[1].strip() if len(parts) > 1 else ""
                    summary = f"{track} - {artist}" if artist else track
                    return {
                        "summary": summary[:32],
                        "track": track[:32],
                        "artist": artist[:28],
                        "app": app_name,
                        "playing": True,
                    }
            except Exception:
                continue
    elif sys.platform.startswith("linux"):
        try:
            out = subprocess.check_output(
                ["playerctl", "metadata", "--format", "{{title}}|||{{artist}}"],
                text=True,
                timeout=2,
            ).strip()
            if out:
                parts = out.split("|||", 1)
                track = parts[0].strip()
                artist = parts[1].strip() if len(parts) > 1 else ""
                summary = f"{track} - {artist}" if artist else track
                return {
                    "summary": summary[:32],
                    "track": track[:32],
                    "artist": artist[:28],
                    "app": "Player",
                    "playing": True,
                }
        except Exception:
            pass
    return {"summary": "", "track": "Nothing Playing", "artist": "Tap to play", "app": "Media", "playing": False}
