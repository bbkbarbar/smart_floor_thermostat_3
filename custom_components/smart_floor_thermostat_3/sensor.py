from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, CONF_NAME


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    cfg = {**entry.data, **entry.options}
    device_name = cfg[CONF_NAME]
    async_add_entities(
        [
            EffectiveTargetSensor(hass, entry.entry_id, device_name),
        ]
    )


class EffectiveTargetSensor(SensorEntity):
    """A termosztát aktuális, túlfűtéssel korrigált célhőmérséklete."""

    _attr_has_entity_name = True
    _attr_translation_key = "effective_target"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:thermometer-chevron-up"

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        device_name: str,
    ) -> None:
        self.hass = hass
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_effective_target"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
        }

    @property
    def native_value(self) -> float | None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if not shared:
            return None
        return shared.get("effective_target")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.hass.data[DOMAIN][self._entry_id]["sensor_callbacks"].append(
            self._async_update_from_thermostat
        )

    async def async_will_remove_from_hass(self) -> None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if shared and self._async_update_from_thermostat in shared["sensor_callbacks"]:
            shared["sensor_callbacks"].remove(self._async_update_from_thermostat)

    @callback
    def _async_update_from_thermostat(self) -> None:
        self.async_write_ha_state()