"""Sensor platform for Pont Chaban-Delmas integration."""
from __future__ import annotations

import aiohttp
import async_timeout
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    DOMAIN,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    API_BASE_URL,
    MANUFACTURER,
    MODEL,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor from a config entry."""
    update_interval = timedelta(
        seconds=config_entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
    )
    coordinator = ChabanBridgeDataUpdateCoordinator(hass, update_interval)
    await coordinator.async_config_entry_first_refresh()
    async_add_entities([ChabanBridgeSensor(coordinator, config_entry)], True)


class ChabanBridgeDataUpdateCoordinator(DataUpdateCoordinator):
    """Fetch data from the Bordeaux Metropole Open Data API."""

    def __init__(self, hass: HomeAssistant, update_interval: timedelta) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Chaban Bridge",
            update_interval=update_interval,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch upcoming bridge closures."""
        try:
            async with async_timeout.timeout(15):
                async with aiohttp.ClientSession() as session:
                    today = datetime.now().strftime("%Y-%m-%d")
                    url = (
                        f"{API_BASE_URL}?limit=10&order_by=date_passage"
                        f"&where=date_passage>='{today}'"
                    )
                    async with session.get(url) as response:
                        if response.status != 200:
                            raise UpdateFailed(
                                f"API returned status {response.status}"
                            )
                        data = await response.json()

                    results = data.get("results", [])
                    now = datetime.now()
                    closures = []
                    is_closed = False

                    for record in results:
                        date_str = record.get("date_passage", "")
                        close_time = record.get("fermeture_a_la_circulation", "")
                        open_time = record.get("re_ouverture_a_la_circulation", "")
                        vessel = record.get("bateau", "Inconnu")
                        closure_type = record.get("type_de_fermeture", "Totale")

                        if not date_str or not close_time:
                            continue

                        try:
                            start_dt = datetime.strptime(
                                f"{date_str} {close_time}", "%Y-%m-%d %H:%M"
                            )
                            if open_time:
                                end_dt = datetime.strptime(
                                    f"{date_str} {open_time}", "%Y-%m-%d %H:%M"
                                )
                                # Handle overnight closures
                                if end_dt <= start_dt:
                                    end_dt += timedelta(days=1)
                            else:
                                end_dt = start_dt + timedelta(hours=2)

                            duration = int(
                                (end_dt - start_dt).total_seconds() / 60
                            )

                            if start_dt <= now <= end_dt:
                                is_closed = True

                            if end_dt > now:
                                closures.append(
                                    {
                                        "reason": vessel,
                                        "start_date": start_dt.isoformat(),
                                        "end_date": end_dt.isoformat(),
                                        "closure_type": closure_type,
                                        "duration_minutes": duration,
                                    }
                                )
                        except (ValueError, TypeError):
                            continue

                    closures.sort(key=lambda x: x["start_date"])

                    state = "Ferme" if is_closed else "Ouvert"

                    return {
                        "closures": closures[:5],
                        "count": len(closures),
                        "is_closed": is_closed,
                        "state": state,
                    }
        except TimeoutError as exc:
            raise UpdateFailed("Timeout connecting to API") from exc
        except aiohttp.ClientError as exc:
            raise UpdateFailed(f"Error connecting to API: {exc}") from exc


class ChabanBridgeSensor(SensorEntity):
    """Representation of the Pont Chaban-Delmas sensor."""

    def __init__(
        self,
        coordinator: ChabanBridgeDataUpdateCoordinator,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        self.coordinator = coordinator
        self._config_entry = config_entry
        self._attr_unique_id = "chaban_bridge"
        self._attr_name = "Pont Chaban Delmas"
        self._attr_should_poll = False
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "chaban_bridge")},
            name="Pont Chaban-Delmas",
            manufacturer=MANUFACTURER,
            model=MODEL,
        )
        self._attr_native_value = None
        self._attr_icon = "mdi:bridge"
        self._attr_extra_state_attributes = {}
        self._attr_available = True

    async def async_added_to_hass(self) -> None:
        """Register update listener."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    async def async_update(self) -> None:
        """Request a coordinator refresh."""
        await self.coordinator.async_request_refresh()

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._attr_available = self.coordinator.last_update_success

        if not self.coordinator.data:
            self._attr_native_value = None
            self._attr_icon = "mdi:bridge"
            self._attr_extra_state_attributes = {}
        else:
            data = self.coordinator.data
            self._attr_native_value = data["state"]
            self._attr_icon = (
                "mdi:bridge-off" if data["is_closed"] else "mdi:bridge"
            )
            self._attr_extra_state_attributes = {
                "is_closed": data["is_closed"],
                "closures_count": data["count"],
                "closures": data["closures"],
            }

        self.async_write_ha_state()
