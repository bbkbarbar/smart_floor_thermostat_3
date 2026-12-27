from __future__ import annotations

from datetime import time
from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, CONF_NAME


def _parse_time(value: str | time) -> time:
    if isinstance(value, time):
        return value
    parts = [int(p) for p in value.split(":")]
    return time(parts[0], parts[1], parts[2] if len(parts) > 2 else 0)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    cfg = {**entry.data, **entry.options}
    device_name = cfg[CONF_NAME]
    async_add_entities(
        [
            ScheduleTime(hass, entry.entry_id, device_name, "night_start"),
            ScheduleTime(hass, entry.entry_id, device_name, "restore_time_cold"),
            ScheduleTime(hass, entry.entry_id, device_name, "restore_time_warm"),
        ]
    )


class ScheduleTime(TimeEntity, RestoreEntity):
    """UI-ról állítható éjszakai csökkentési / visszaállítási időpont."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:clock-outline"

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        device_name: str,
        key: str,
    ) -> None:
        self.hass = hass
        self._entry_id = entry_id
        self._key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
        }

    @property
    def native_value(self) -> time:
        return _parse_time(self.hass.data[DOMAIN][self._entry_id][self._key])

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                t = _parse_time(last_state.state)
                self.hass.data[DOMAIN][self._entry_id][self._key] = t.strftime("%H:%M:%S")
            except (ValueError, TypeError):
                pass

    async def async_set_value(self, value: time) -> None:
        self.hass.data[DOMAIN][self._entry_id][self._key] = value.strftime("%H:%M:%S")
        self.async_write_ha_state()
        for cb in self.hass.data[DOMAIN][self._entry_id]["callbacks"]:
            cb()