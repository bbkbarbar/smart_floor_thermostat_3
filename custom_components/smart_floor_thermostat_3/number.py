from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import (
    DOMAIN,
    CONF_NAME,
    CONF_OVERHEAT_MIN,
    CONF_OVERHEAT_MAX,
    CONF_OVERHEAT_BOOST_MIN,
    CONF_OVERHEAT_BOOST_MAX,
    DEFAULT_OVERHEAT_MIN,
    DEFAULT_OVERHEAT_MAX,
    DEFAULT_OVERHEAT_BOOST_MIN,
    DEFAULT_OVERHEAT_BOOST_MAX,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    cfg = {**entry.data, **entry.options}
    name = cfg[CONF_NAME]

    oh_min = float(cfg.get(CONF_OVERHEAT_MIN, DEFAULT_OVERHEAT_MIN))
    oh_max = float(cfg.get(CONF_OVERHEAT_MAX, DEFAULT_OVERHEAT_MAX))
    boost_min = float(cfg.get(CONF_OVERHEAT_BOOST_MIN, DEFAULT_OVERHEAT_BOOST_MIN))
    boost_max = float(cfg.get(CONF_OVERHEAT_BOOST_MAX, DEFAULT_OVERHEAT_BOOST_MAX))

    async_add_entities(
        [
            OverheatNumber(hass, entry.entry_id, name, "overheat", oh_min, oh_max),
            OverheatNumber(hass, entry.entry_id, name, "overheat_normal", oh_min, oh_max),
            OverheatNumber(hass, entry.entry_id, name, "overheat_night", oh_min, oh_max),
            OverheatNumber(hass, entry.entry_id, name, "overheat_boost", boost_min, boost_max),
            OverheatNumber(
                hass,
                entry.entry_id,
                name,
                "outdoor_temp_threshold",
                -20.0,
                20.0,
                step=0.5,
            ),
        ]
    )


class OverheatNumber(NumberEntity, RestoreEntity):
    """UI-ról állítható érték (slider)."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        device_name: str,
        key: str,
        min_val: float,
        max_val: float,
        step: float = 0.1,
    ) -> None:
        self.hass = hass
        self._entry_id = entry_id
        self._key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_native_min_value = min_val
        self._attr_native_max_value = max_val
        self._attr_native_step = step
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
        }

    @property
    def native_value(self) -> float:
        return float(self.hass.data[DOMAIN][self._entry_id][self._key])

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                val = float(last_state.state)
                val = max(self._attr_native_min_value, min(self._attr_native_max_value, val))
                self.hass.data[DOMAIN][self._entry_id][self._key] = val
            except (ValueError, TypeError):
                pass
        self.hass.data[DOMAIN][self._entry_id]["number_callbacks"].append(
            self._async_refresh_state
        )

    async def async_will_remove_from_hass(self) -> None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if shared and self._async_refresh_state in shared["number_callbacks"]:
            shared["number_callbacks"].remove(self._async_refresh_state)

    @callback
    def _async_refresh_state(self) -> None:
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        self.hass.data[DOMAIN][self._entry_id][self._key] = float(value)
        self.async_write_ha_state()
        for cb in self.hass.data[DOMAIN][self._entry_id]["callbacks"]:
            cb()