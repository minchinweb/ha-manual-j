# Copyright (c) 2026 MinchinWeb
"""The design outdoor temperatures for heating and cooling, as sensors.

They are the values the HVAC design tab calculates with (``panel._design``),
worked out again each hour, since the outdoor record only changes hourly. The
attributes say where they came from: the recorded sensor, Open-Meteo, or the
assumed values.
"""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from .constants import DOMAIN
from .panel import _design

_LOGGER = logging.getLogger(__name__)
REFRESH = timedelta(hours=1)


class DesignCoordinator(DataUpdateCoordinator[dict]):
    """Works out the design temperatures, hourly."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Set up the coordinator for the entry's settings."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} design temperatures",
            update_interval=REFRESH,
        )
        self._settings = dict(entry.data)

    async def _async_update_data(self) -> dict:
        """The heating and cooling outdoor design temperatures, and their source."""
        design, info, _ = await _design(self.hass, self._settings)
        return {
            "heat_outdoor_c": design.heat_outdoor_c,
            "cool_outdoor_c": design.cool_outdoor_c,
            "info": info,
        }


class DesignTemperature(CoordinatorEntity[DesignCoordinator], SensorEntity):
    """One design outdoor temperature."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: DesignCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        icon: str,
    ) -> None:
        """Name the sensor, give it its icon, and tie it to the integration's device."""
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title
        )

    @property
    def native_value(self) -> float | None:
        """The temperature, °C, or None until the first calculation."""
        if self.coordinator.data is None:
            return None
        return round(self.coordinator.data[self._key], 1)

    @property
    def extra_state_attributes(self) -> dict | None:
        """Where the design temperatures came from (recorded, downloaded or assumed)."""
        if self.coordinator.data is None:
            return None
        return dict(self.coordinator.data["info"])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the heating and cooling design temperature sensors."""
    coordinator = DesignCoordinator(hass, entry)
    async_add_entities(
        [
            DesignTemperature(
                coordinator,
                entry,
                "heat_outdoor_c",
                "Heating design outdoor temperature",
                "mdi:snowflake-thermometer",
            ),
            DesignTemperature(
                coordinator,
                entry,
                "cool_outdoor_c",
                "Cooling design outdoor temperature",
                "mdi:sun-thermometer",
            ),
        ]
    )
    # The first calculation reads the recorder, so it runs in the background.
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN} design temperatures"
    )
