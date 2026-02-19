# Pont Chaban-Delmas - Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Custom Home Assistant integration that monitors the **Pont Chaban-Delmas** lift bridge in Bordeaux, France. Get real-time bridge status and upcoming closure schedules directly in your dashboard.

## Features

- Real-time bridge status (Open / Closed)
- Up to 5 upcoming scheduled closures
- Vessel name, closure times, duration and type for each closure
- Configurable update interval (60s to 24h)
- French and English translations

## Data Source

This integration uses the official [Bordeaux Metropole Open Data API](https://opendata.bordeaux-metropole.fr/explore/dataset/previsions_pont_chaban/) - no API key required, no third-party dependency.

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Go to **Integrations** > **3-dot menu** > **Custom repositories**
3. Add `https://github.com/Najius/chaban-bridge-ha` with category **Integration**
4. Search for **Pont Chaban-Delmas** and install
5. Restart Home Assistant
6. Go to **Settings** > **Devices & Services** > **Add Integration** > **Pont Chaban-Delmas**

### Manual

1. Copy the `custom_components/chaban_bridge` folder to your `config/custom_components/` directory
2. Restart Home Assistant
3. Go to **Settings** > **Devices & Services** > **Add Integration** > **Pont Chaban-Delmas**

## Sensor

**Entity:** `sensor.pont_chaban_delmas`

**State:** `Ouvert` or `Ferme`

### Attributes

| Attribute | Type | Description |
|---|---|---|
| `is_closed` | boolean | Whether the bridge is currently closed |
| `closures_count` | integer | Number of upcoming closures |
| `closures` | list | Array of upcoming closure objects |

Each closure object contains:

| Field | Description |
|---|---|
| `reason` | Vessel name or "MAINTENANCE" |
| `start_date` | Closure start (ISO 8601) |
| `end_date` | Reopening time (ISO 8601) |
| `closure_type` | Type of closure (e.g. "Totale") |
| `duration_minutes` | Duration in minutes |

## Dashboard Example

![Bridge card example](chaban-bridge-card.png)

```yaml
type: custom:button-card
entity: sensor.pont_chaban_delmas
show_name: false
show_icon: false
show_state: false
tap_action:
  action: more-info
custom_fields:
  bridge: |
    [[[
      var s = entity;
      if (!s || !s.attributes) return '';
      var closures = s.attributes.closures || [];
      if (!closures.length) return '<div style="display:flex;align-items:center;gap:8px;"><ha-icon icon="mdi:bridge" style="--mdc-icon-size:18px;color:#4CAF50;"></ha-icon><span style="font-size:12px;">Pont Chaban - Aucune fermeture prevue</span></div>';
      var next = closures[0];
      var start = new Date(next.start_date);
      var now = new Date();
      var diff = Math.floor((start - now) / 86400000);
      var dateStr = diff === 0 ? "aujourd'hui" : diff === 1 ? 'demain' : start.toLocaleDateString('fr-FR', {weekday:'short', day:'numeric', month:'numeric'});
      var timeStr = start.toLocaleTimeString('fr-FR', {hour:'2-digit', minute:'2-digit'});
      var color = s.state === 'Ferme' ? '#F44336' : diff <= 1 ? '#FF9800' : '#4CAF50';
      return '<div style="display:flex;align-items:center;gap:8px;"><ha-icon icon="mdi:bridge" style="--mdc-icon-size:18px;color:' + color + ';"></ha-icon><span style="font-size:12px;">' + next.reason + ' - ' + dateStr + ' ' + timeStr + '</span></div>';
    ]]]
styles:
  card:
    - background: rgba(255,255,255,0.04)
    - box-shadow: none
    - padding: 10px 16px
```

## License

MIT
