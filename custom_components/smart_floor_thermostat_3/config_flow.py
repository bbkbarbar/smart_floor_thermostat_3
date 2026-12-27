from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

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
    CONF_NIGHT_START,
    CONF_OUTDOOR_SENSOR,
    CONF_OUTDOOR_TEMP_THRESHOLD,
    CONF_OVERHEAT,
    CONF_OVERHEAT_BOOST_MAX,
    CONF_OVERHEAT_BOOST_MIN,
    CONF_OVERHEAT_MAX,
    CONF_OVERHEAT_MIN,
    CONF_OVERHEAT_NIGHT,
    CONF_RESTORE_TIME_COLD,
    CONF_RESTORE_TIME_WARM,
    CONF_SENSOR,
    CONF_TARGET_TEMP_STEP,
    DEFAULT_COLD_TOLERANCE,
    DEFAULT_ECO_TEMP,
    DEFAULT_HOT_TOLERANCE,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_CYCLE_DURATION,
    DEFAULT_MIN_TEMP,
    DEFAULT_NAME,
    DEFAULT_NIGHT_START,
    DEFAULT_OUTDOOR_TEMP_THRESHOLD,
    DEFAULT_OVERHEAT,
    DEFAULT_OVERHEAT_BOOST_MAX,
    DEFAULT_OVERHEAT_BOOST_MIN,
    DEFAULT_OVERHEAT_MAX,
    DEFAULT_OVERHEAT_MIN,
    DEFAULT_OVERHEAT_NIGHT,
    DEFAULT_RESTORE_TIME_COLD,
    DEFAULT_RESTORE_TIME_WARM,
    DEFAULT_TARGET_TEMP_STEP,
)


def _build_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(CONF_SENSOR, default=defaults.get(CONF_SENSOR)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            vol.Required(CONF_HEATER, default=defaults.get(CONF_HEATER)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_CHEAP_POWER_SENSOR,
                default=defaults.get(CONF_CHEAP_POWER_SENSOR),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
            vol.Optional(
                CONF_OUTDOOR_SENSOR,
                default=defaults.get(CONF_OUTDOOR_SENSOR),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            vol.Required(
                CONF_OUTDOOR_TEMP_THRESHOLD,
                default=defaults.get(
                    CONF_OUTDOOR_TEMP_THRESHOLD, DEFAULT_OUTDOOR_TEMP_THRESHOLD
                ),
            ): vol.Coerce(float),
            vol.Required(
                CONF_NIGHT_START,
                default=defaults.get(CONF_NIGHT_START, DEFAULT_NIGHT_START),
            ): selector.TimeSelector(),
            vol.Required(
                CONF_RESTORE_TIME_COLD,
                default=defaults.get(CONF_RESTORE_TIME_COLD, DEFAULT_RESTORE_TIME_COLD),
            ): selector.TimeSelector(),
            vol.Required(
                CONF_RESTORE_TIME_WARM,
                default=defaults.get(CONF_RESTORE_TIME_WARM, DEFAULT_RESTORE_TIME_WARM),
            ): selector.TimeSelector(),
            vol.Required(
                CONF_OVERHEAT,
                default=defaults.get(CONF_OVERHEAT, DEFAULT_OVERHEAT),
            ): vol.Coerce(float),
            vol.Required(
                CONF_OVERHEAT_NIGHT,
                default=defaults.get(CONF_OVERHEAT_NIGHT, DEFAULT_OVERHEAT_NIGHT),
            ): vol.Coerce(float),
            vol.Required(
                CONF_OVERHEAT_MIN,
                default=defaults.get(CONF_OVERHEAT_MIN, DEFAULT_OVERHEAT_MIN),
            ): vol.Coerce(float),
            vol.Required(
                CONF_OVERHEAT_MAX,
                default=defaults.get(CONF_OVERHEAT_MAX, DEFAULT_OVERHEAT_MAX),
            ): vol.Coerce(float),
            vol.Required(
                CONF_OVERHEAT_BOOST_MIN,
                default=defaults.get(CONF_OVERHEAT_BOOST_MIN, DEFAULT_OVERHEAT_BOOST_MIN),
            ): vol.Coerce(float),
            vol.Required(
                CONF_OVERHEAT_BOOST_MAX,
                default=defaults.get(CONF_OVERHEAT_BOOST_MAX, DEFAULT_OVERHEAT_BOOST_MAX),
            ): vol.Coerce(float),
            vol.Required(
                CONF_COLD_TOLERANCE,
                default=defaults.get(CONF_COLD_TOLERANCE, DEFAULT_COLD_TOLERANCE),
            ): vol.Coerce(float),
            vol.Required(
                CONF_HOT_TOLERANCE,
                default=defaults.get(CONF_HOT_TOLERANCE, DEFAULT_HOT_TOLERANCE),
            ): vol.Coerce(float),
            vol.Required(
                CONF_MIN_CYCLE_DURATION,
                default=defaults.get(CONF_MIN_CYCLE_DURATION, DEFAULT_MIN_CYCLE_DURATION),
            ): vol.Coerce(int),
            vol.Required(
                CONF_MIN_TEMP,
                default=defaults.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP),
            ): vol.All(
                vol.Coerce(float),
                vol.Range(min=DEFAULT_MIN_TEMP, max=DEFAULT_MAX_TEMP),
            ),
            vol.Required(
                CONF_MAX_TEMP,
                default=defaults.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP),
            ): vol.All(
                vol.Coerce(float),
                vol.Range(min=DEFAULT_MIN_TEMP, max=DEFAULT_MAX_TEMP),
            ),
            vol.Required(
                CONF_TARGET_TEMP_STEP,
                default=defaults.get(CONF_TARGET_TEMP_STEP, DEFAULT_TARGET_TEMP_STEP),
            ): vol.Coerce(float),
            vol.Required(
                CONF_ECO_TEMP,
                default=defaults.get(CONF_ECO_TEMP, DEFAULT_ECO_TEMP),
            ): vol.Coerce(float),
        }
    )


def _validate_ranges(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if float(user_input[CONF_MIN_TEMP]) >= float(user_input[CONF_MAX_TEMP]):
        errors["base"] = "invalid_temp_range"
    elif float(user_input[CONF_OVERHEAT_MIN]) >= float(user_input[CONF_OVERHEAT_MAX]):
        errors["base"] = "invalid_temp_range"
    elif float(user_input[CONF_OVERHEAT_BOOST_MIN]) >= float(user_input[CONF_OVERHEAT_BOOST_MAX]):
        errors["base"] = "invalid_temp_range"
    return errors


class SmartFloorThermostatConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Konfigurációs varázsló a Smart Floor Thermostat 3-hoz."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_ranges(user_input)
            if not errors:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return SmartFloorThermostatOptionsFlowHandler(config_entry)


class SmartFloorThermostatOptionsFlowHandler(config_entries.OptionsFlow):
    """Beállítások módosítása a már létrehozott integrációhoz."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        current = {**self._config_entry.data, **self._config_entry.options}

        if user_input is not None:
            errors = _validate_ranges(user_input)
            if not errors:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(user_input or current),
            errors=errors,
        )