from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    CONF_NIGHT_START,
    CONF_OUTDOOR_TEMP_THRESHOLD,
    CONF_OVERHEAT,
    CONF_OVERHEAT_BOOST,
    CONF_OVERHEAT_NIGHT,
    CONF_OVERHEAT_NORMAL,
    CONF_RESTORE_TIME_COLD,
    CONF_RESTORE_TIME_WARM,
    DEFAULT_NIGHT_START,
    DEFAULT_OUTDOOR_TEMP_THRESHOLD,
    DEFAULT_OVERHEAT,
    DEFAULT_OVERHEAT_BOOST,
    DEFAULT_OVERHEAT_NIGHT,
    DEFAULT_RESTORE_TIME_COLD,
    DEFAULT_RESTORE_TIME_WARM,
)

PLATFORMS: list[Platform] = [
    Platform.CLIMATE,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.TIME,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    cfg = {**entry.data, **entry.options}
    default_oh = float(cfg.get(CONF_OVERHEAT, DEFAULT_OVERHEAT))
    hass.data[DOMAIN][entry.entry_id] = {
        "overheat": default_oh,
        "overheat_normal": float(cfg.get(CONF_OVERHEAT_NORMAL, default_oh)),
        "overheat_night": float(cfg.get(CONF_OVERHEAT_NIGHT, DEFAULT_OVERHEAT_NIGHT)),
        "overheat_boost": float(cfg.get(CONF_OVERHEAT_BOOST, DEFAULT_OVERHEAT_BOOST)),
        "outdoor_temp_threshold": float(
            cfg.get(CONF_OUTDOOR_TEMP_THRESHOLD, DEFAULT_OUTDOOR_TEMP_THRESHOLD)
        ),
        "night_start": cfg.get(CONF_NIGHT_START, DEFAULT_NIGHT_START),
        "restore_time_cold": cfg.get(CONF_RESTORE_TIME_COLD, DEFAULT_RESTORE_TIME_COLD),
        "restore_time_warm": cfg.get(CONF_RESTORE_TIME_WARM, DEFAULT_RESTORE_TIME_WARM),
        "effective_target": None,
        "callbacks": [],
        "sensor_callbacks": [],
        "number_callbacks": [],
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)