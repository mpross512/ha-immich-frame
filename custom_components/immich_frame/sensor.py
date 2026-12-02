"""Sensor platform for Immich Frame."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ImmichFrameCoordinator
from .entity import ImmichFrameEntity, get_coordinator

# Keyed by the field name in the frame's status report.
# The app's uptime is shown as the time it last started, which moves forward when the app
# restarts (making a crash or restart visible) but otherwise stays put between polls.
SENSORS = (
    SensorEntityDescription(
        key="uptimeSeconds",
        name="Last restart",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)

# Polling jitter moves the computed start time by a few seconds; ignore changes below this
RESTART_TOLERANCE = timedelta(seconds=60)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors for frames that report their status."""
    coordinator = get_coordinator(hass, config_entry)
    if not coordinator.supports_status:
        return

    async_add_entities(
        ImmichFrameSensor(coordinator, config_entry, description)
        for description in SENSORS
    )


class ImmichFrameSensor(ImmichFrameEntity, SensorEntity):
    """Immich Frame sensor entity."""

    _attr_has_entity_name = True
    entity_description: SensorEntityDescription

    def __init__(
        self,
        coordinator: ImmichFrameCoordinator,
        config_entry: ConfigEntry,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(
            coordinator=coordinator,
            config_entry=config_entry,
            name=description.name,
            key=description.key,
        )
        self.entity_description = description
        self._started_at: datetime | None = None
        self._update_started_at()

    def _update_started_at(self) -> None:
        status = self.status
        uptime = status.get(self.entity_description.key) if status else None
        if not isinstance(uptime, (int, float)):
            self._started_at = None
            return

        started_at = (dt_util.utcnow() - timedelta(seconds=uptime)).replace(microsecond=0)
        if self._started_at is None or abs(started_at - self._started_at) > RESTART_TOLERANCE:
            self._started_at = started_at

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_started_at()
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> datetime | None:
        return self._started_at
