from __future__ import annotations

from datetime import datetime, time, timedelta
import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
    PRESET_BOOST,
    PRESET_ECO,
    PRESET_NONE,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    CONF_CHEAP_POWER_SENSOR,
    CONF_COLD_TOLERANCE,
    CONF_ECO_TEMP,
    CONF_HEATER,
    CONF_HOT_TOLERANCE,
    CONF_MAX_TEMP,
    CONF_MIN_CYCLE_DURATION,
    CONF_MIN_TEMP,
    CONF_NAME,
    CONF_OUTDOOR_SENSOR,
    CONF_OUTDOOR_TEMP_THRESHOLD,
    CONF_SENSOR,
    CONF_TARGET_TEMP_STEP,
    DEFAULT_ECO_TEMP,
    DEFAULT_OUTDOOR_TEMP_THRESHOLD,
)

_LOGGER = logging.getLogger(__name__)


def _parse_time_hm(value: str | time) -> str:
    if isinstance(value, time):
        return value.strftime("%H:%M")
    parts = [int(p) for p in value.split(":")]
    return f"{parts[0]:02d}:{parts[1]:02d}"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    cfg = {**entry.data, **entry.options}
    async_add_entities([SmartFloorThermostat(hass, entry.entry_id, cfg)], True)


class SmartFloorThermostat(ClimateEntity, RestoreEntity):
    """Okos padlófűtés termosztát tarifa-, külső hőmérséklet- és ütemezés-kezeléssel."""

    _attr_has_entity_name = True
    _attr_translation_key = "smart_floor_thermostat"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    )
    _attr_preset_modes = [
        PRESET_NONE,
        PRESET_ECO,
        PRESET_BOOST,
    ]

    def __init__(self, hass: HomeAssistant, entry_id: str, cfg: dict[str, Any]) -> None:
        self.hass = hass
        self._entry_id = entry_id
        self._attr_unique_id = entry_id
        self._attr_name = None
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": cfg[CONF_NAME],
        }

        self._sensor_entity_id: str = cfg[CONF_SENSOR]
        self._heater_entity_id: str = cfg[CONF_HEATER]
        self._cheap_power_entity_id: str | None = cfg.get(CONF_CHEAP_POWER_SENSOR)
        self._outdoor_sensor_entity_id: str | None = cfg.get(CONF_OUTDOOR_SENSOR)
        self._outdoor_temp_threshold: float = float(
            cfg.get(CONF_OUTDOOR_TEMP_THRESHOLD, DEFAULT_OUTDOOR_TEMP_THRESHOLD)
        )

        self._eco_temp: float = float(cfg.get(CONF_ECO_TEMP, DEFAULT_ECO_TEMP))
        self._cold_tolerance: float = float(cfg[CONF_COLD_TOLERANCE])
        self._hot_tolerance: float = float(cfg[CONF_HOT_TOLERANCE])
        self._min_temp: float = float(cfg[CONF_MIN_TEMP])
        self._max_temp: float = float(cfg[CONF_MAX_TEMP])
        self._attr_target_temperature_step: float = float(cfg[CONF_TARGET_TEMP_STEP])

        self._min_cycle_duration = timedelta(seconds=int(cfg[CONF_MIN_CYCLE_DURATION]))

        self._cur_temp: float | None = None
        self._target_temp: float = 22.0
        self._saved_target_temp: float | None = None
        self._enabled: bool = True
        self._preset_mode: str = PRESET_NONE
        self._last_switch_time: datetime | None = None
        self._last_schedule_hm: str | None = None
        self._unsubs: list[Any] = []

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        if (old_state := await self.async_get_last_state()) is not None:
            if old_state.state == HVACMode.OFF:
                self._enabled = False
            elif old_state.state in (HVACMode.HEAT, HVACMode.AUTO):
                self._enabled = True
            if (temp := old_state.attributes.get(ATTR_TEMPERATURE)) is not None:
                self._target_temp = float(temp)
            if (saved_temp := old_state.attributes.get("saved_target_temp")) is not None:
                self._saved_target_temp = float(saved_temp)
            if (preset := old_state.attributes.get("preset_mode")) in self._attr_preset_modes:
                self._preset_mode = preset

        entities_to_track = [self._sensor_entity_id, self._heater_entity_id]
        if self._cheap_power_entity_id:
            entities_to_track.append(self._cheap_power_entity_id)

        self._unsubs.append(
            async_track_state_change_event(
                self.hass, entities_to_track, self._async_on_state_change
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_periodic_check, timedelta(minutes=1)
            )
        )
        self.hass.data[DOMAIN][self._entry_id]["callbacks"].append(
            self._async_periodic_check_now
        )

        self._read_current_temp()
        await self._async_control_heating()
        self._sync_effective_target()

    async def async_will_remove_from_hass(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if shared and self._async_periodic_check_now in shared["callbacks"]:
            shared["callbacks"].remove(self._async_periodic_check_now)

    @property
    def min_temp(self) -> float:
        return self._min_temp

    @property
    def max_temp(self) -> float:
        return self._max_temp

    @property
    def current_temperature(self) -> float | None:
        return self._cur_temp

    @property
    def target_temperature(self) -> float | None:
        return self._target_temp

    @property
    def hvac_mode(self) -> HVACMode:
        if not self._enabled:
            return HVACMode.OFF
        return HVACMode.HEAT if self._is_device_active else HVACMode.AUTO

    @property
    def hvac_action(self) -> HVACAction:
        if not self._enabled:
            return HVACAction.OFF
        return HVACAction.HEATING if self._is_device_active else HVACAction.IDLE

    @property
    def preset_mode(self) -> str:
        return self._preset_mode

    @property
    def _is_device_active(self) -> bool:
        return self.hass.states.is_state(self._heater_entity_id, STATE_ON)

    @property
    def _is_cheap_power(self) -> bool:
        if not self._cheap_power_entity_id:
            return False
        return self.hass.states.is_state(self._cheap_power_entity_id, STATE_ON)

    @property
    def _outdoor_temp(self) -> float:
        """Külső hőmérséklet kiolvasása; elérhetetlenség esetén 0.0 °C."""
        if not self._outdoor_sensor_entity_id:
            return 0.0
        state = self.hass.states.get(self._outdoor_sensor_entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return 0.0
        try:
            return float(state.state)
        except (ValueError, TypeError):
            return 0.0

    @property
    def _active_overheat(self) -> float:
        shared = self.hass.data[DOMAIN][self._entry_id]
        # Minden módnál (beleértve a Boost-ot is) csak kedvező árszabású időszakban fűtünk túl
        if not self._is_cheap_power:
            return 0.0
        if self._preset_mode == PRESET_BOOST:
            return float(shared["overheat_boost"])
        return float(shared["overheat"])

    @property
    def _effective_target(self) -> float:
        return round(self._target_temp + self._active_overheat, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "effective_target": self._effective_target,
            "active_overheat": self._active_overheat,
            "cheap_power_active": self._is_cheap_power,
            "outdoor_temperature_used": self._outdoor_temp,
            "saved_target_temp": self._saved_target_temp,
        }

    def _set_overheat_value(self, value: float) -> None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if not shared:
            return
        shared["overheat"] = float(value)
        for cb in shared.get("number_callbacks", []):
            cb()

    def _process_schedule(self, now: datetime) -> None:
        """Napi egyszeri éjszakai csökkentés és külső hőmérséklet-függő visszaállítás."""
        now_hm = now.strftime("%H:%M")
        if now_hm == self._last_schedule_hm:
            return
        self._last_schedule_hm = now_hm

        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if not shared:
            return

        night_start = _parse_time_hm(shared["night_start"])
        restore_cold = _parse_time_hm(shared["restore_time_cold"])
        restore_warm = _parse_time_hm(shared["restore_time_warm"])

        current_oh = float(shared["overheat"])
        normal_oh = float(shared["overheat_normal"])
        night_oh = float(shared["overheat_night"])

        if now_hm == night_start:
            if current_oh > night_oh:
                self._set_overheat_value(night_oh)
        elif now_hm == restore_cold:
            if self._outdoor_temp < self._outdoor_temp_threshold and current_oh < normal_oh:
                self._set_overheat_value(normal_oh)
        elif now_hm == restore_warm:
            if current_oh < normal_oh:
                self._set_overheat_value(normal_oh)

    def _sync_effective_target(self) -> None:
        shared = self.hass.data.get(DOMAIN, {}).get(self._entry_id)
        if not shared:
            return
        eff = self._effective_target
        if shared.get("effective_target") != eff:
            shared["effective_target"] = eff
            for cb in shared.get("sensor_callbacks", []):
                cb()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            self._enabled = False
        elif hvac_mode in (HVACMode.HEAT, HVACMode.AUTO):
            self._enabled = True
        await self._async_control_heating(force=True)
        self._sync_effective_target()
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        self._target_temp = float(temp)
        if self._preset_mode != PRESET_ECO:
            self._saved_target_temp = self._target_temp
        await self._async_control_heating(force=True)
        self._sync_effective_target()
        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in self._attr_preset_modes:
            return
        if preset_mode == self._preset_mode:
            return

        if preset_mode == PRESET_ECO:
            self._saved_target_temp = self._target_temp
            self._target_temp = self._eco_temp
        elif self._preset_mode == PRESET_ECO:
            if self._saved_target_temp is not None:
                self._target_temp = self._saved_target_temp

        self._preset_mode = preset_mode
        await self._async_control_heating(force=True)
        self._sync_effective_target()
        self.async_write_ha_state()

    def _read_current_temp(self) -> None:
        state = self.hass.states.get(self._sensor_entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        try:
            self._cur_temp = float(state.state)
        except ValueError:
            _LOGGER.warning("Érvénytelen hőmérséklet érték: %s", state.state)

    @callback
    def _async_on_state_change(self, event) -> None:
        entity_id = event.data.get("entity_id")
        if entity_id == self._sensor_entity_id:
            self._read_current_temp()
            self.hass.async_create_task(self._async_control_heating())
        elif entity_id == self._cheap_power_entity_id:
            self.hass.async_create_task(self._async_control_heating())
        self._sync_effective_target()
        self.async_write_ha_state()

    @callback
    def _async_periodic_check(self, now) -> None:
        self._process_schedule(dt_util.as_local(now))
        self.hass.async_create_task(self._async_control_heating())
        self._sync_effective_target()
        self.async_write_ha_state()

    @callback
    def _async_periodic_check_now(self) -> None:
        self.hass.async_create_task(self._async_control_heating(force=True))
        self._sync_effective_target()
        self.async_write_ha_state()

    async def _async_control_heating(self, force: bool = False) -> None:
        if not self._enabled:
            if self._is_device_active:
                await self._async_set_heater(False)
            return

        if self._cur_temp is None:
            return

        if not force and self._last_switch_time is not None:
            if dt_util.utcnow() - self._last_switch_time < self._min_cycle_duration:
                return

        eff_target = self._effective_target
        too_cold = self._cur_temp <= eff_target - self._cold_tolerance
        too_hot = self._cur_temp >= eff_target + self._hot_tolerance

        if self._is_device_active and too_hot:
            await self._async_set_heater(False)
        elif not self._is_device_active and too_cold:
            await self._async_set_heater(True)

    async def _async_set_heater(self, turn_on: bool) -> None:
        if self._is_device_active == turn_on:
            return
        service = SERVICE_TURN_ON if turn_on else SERVICE_TURN_OFF
        await self.hass.services.async_call(
            "homeassistant",
            service,
            {ATTR_ENTITY_ID: self._heater_entity_id},
            blocking=False,
        )
        self._last_switch_time = dt_util.utcnow()