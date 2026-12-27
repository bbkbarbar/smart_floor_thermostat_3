from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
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
            ResetOverheatButton(hass, entry.entry_id, device_name),
        ]
    )


class ResetOverheatButton(ButtonEntity):
    """Visszaállítja az aktuális overheating értéket a normál értékre."""

    _attr_has_entity_name = True
    _attr_translation_key = "reset_overheat"
    _attr_icon = "mdi:restore"

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        device_name: str,
    ) -> None:
        self.hass = hass
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_reset_overheat"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
        }

    async def async_press(self) -> None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if not shared:
            return
        shared["overheat"] = float(shared["overheat_normal"])
        # Number entitások frissítése a felületen
        for cb in shared.get("number_callbacks", []):
            cb()
        # Termosztát és effektív célhőmérséklet szenzor azonnali frissítése
        for cb in shared.get("callbacks", []):
            cb()