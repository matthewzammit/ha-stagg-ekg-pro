<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/banner-dark.png">
  <img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/banner-light.png" alt="ha-stagg-ekg-pro: your Stagg EKG Pro in Home Assistant. Heat your kettle from your dashboard, your phone or a morning routine." width="100%">
</picture>

# Fellow Stagg EKG Pro for Home Assistant

**Control your Fellow Stagg EKG Pro from Home Assistant, over your own Wi-Fi.**

Heat to the exact degree from a dashboard, your phone, an automation or a voice assistant, and watch
the water temperature live. Home Assistant finds the kettle on your network by itself, and three
dashboard cards come with it: the kettle's own screen, a brew card for a tablet or phone, and one
with every setting.

This is the Home Assistant side of [stagg-ekg-pro](https://github.com/matthewzammit/stagg-ekg-pro),
our Python library for the kettle, so every heat gets the same safety checks: it won't heat the
kettle off its base, it switches it off if someone lifts it or it runs dry, and it won't try again
after running dry until the kettle has been lifted to refill. Not using Home Assistant? The library
also works from the command line, from Python and from Claude Desktop.

<img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/dashboard.png" alt="A Home Assistant dashboard with the brew card heating to 94 °C, the card with every setting, a water temperature graph and the round screen card" width="100%">

> Not affiliated with or endorsed by Fellow Industries. "Fellow", "Stagg" and "EKG" are their
> trademarks, and the kettle photo in the header is Fellow's own product image, used only to show
> which kettle this works with. It uses commands Fellow doesn't publish, so a firmware update could
> break it. Tested on a Stagg EKG Pro with firmware 1.2.28 (1.2.26 or newer
> is needed).

## Install

You need [HACS](https://hacs.xyz) in Home Assistant.

1. In HACS, open the menu (⋮) → **Custom repositories**.
2. Add `https://github.com/matthewzammit/ha-stagg-ekg-pro` with type **Integration**.
3. Find **Fellow Stagg EKG Pro** in HACS, download it, then restart Home Assistant.
4. Go to **Settings → Devices & services**. The kettle shows up under **Discovered**: press **Add**.
   If it doesn't, press **Add integration**, search for **Fellow Stagg EKG Pro** and enter its IP
   address.

The kettle has to be on your Wi-Fi first (set up once with the Fellow app). Reserving its IP address
in your router is a good idea, although Home Assistant follows the kettle if its address changes.

## What you get

| Entity | What it does |
|---|---|
| **Stagg EKG Pro** (water heater) | On/off and target temperature, from 40 °C up to boiling at the altitude set on the kettle (99.5 °C at 120 m). Works with voice assistants and automations. |
| Water temperature | Live, every few seconds. Empty while the kettle is off its base. |
| State | Off, heating, pre-boiling, holding, no water, fault, updating firmware |
| Water | `present`, `unknown` or `likely empty`: a best guess, since the kettle has no water sensor |
| Last heat | How the last heat started from Home Assistant ended: reached target or boiled, switched off early, safety stop, refused, lost contact |
| On base, Heating | Yes/no |
| Hold time, Units, Clock display, Language | Kettle settings |
| Chime volume, Altitude, Pre-boil | Kettle settings |
| Sync clock | Sets the kettle's clock to Home Assistant's time |

Every setting is read back from the kettle to confirm it took.

<img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/device.png" alt="The kettle's device page in Home Assistant: controls, sensors, settings and recent activity" width="100%">

## Dashboard cards

All three cards load automatically: there's nothing to add under dashboard resources. Find them in
the card picker under **Stagg EKG Pro**, and set them up there, or add them in YAML.

<table>
  <tr>
    <td width="38%"><img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/card-brew.png" alt="Brew card heating to 94 °C, with presets for AeroPress, French press, pour-over and boil"></td>
    <td width="24%"><img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/card-screen.png" alt="The round screen card, holding at 100 °C"></td>
    <td width="38%"><img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/card-all.png" alt="The card with every setting: hold, pre-boil, chime, units, clock, altitude and language"></td>
  </tr>
  <tr>
    <td><b>Brew</b>: a big screen, your favourite temperatures and one button</td>
    <td><b>Screen</b>: the kettle's round screen and a power button</td>
    <td><b>Everything</b>: target, heating and every kettle setting</td>
  </tr>
</table>

```yaml
type: custom:stagg-ekg-pro-brew-card
entity: water_heater.stagg_ekg_pro
presets: 85 AeroPress, 90 French press, 94 Pour-over, 100 Boil   # optional
```

```yaml
type: custom:stagg-ekg-pro-display-card
entity: water_heater.stagg_ekg_pro
```

```yaml
type: custom:stagg-ekg-pro-card
entity: water_heater.stagg_ekg_pro
```

Tap a preset to set the target, then press **Heat**. Tap the round screen on any card for Home
Assistant's own controls and history.

### On a tablet or phone

The brew card is made for a tablet on the kitchen wall or the Home Assistant app on your phone.
Everything scales to the space it's given.

<table>
  <tr>
    <td width="70%"><img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/tablet.png" alt="A tablet dashboard: the brew card holding at 94 °C next to a water temperature graph, keep-warm time, pre-boil and last heat"></td>
    <td width="30%"><img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/phone.png" alt="The brew card in the Home Assistant app on a phone, heating to 94 °C"></td>
  </tr>
</table>

### Make it yours

<img src="https://raw.githubusercontent.com/matthewzammit/ha-stagg-ekg-pro/main/assets/screenshots/card-brew-colour.png" alt="The brew card in green, heating to 100 °C" width="260" align="right">

- **Temperatures:** as many as you like, each with an optional name, like `94 Pour-over`. In
  °F if Home Assistant uses °F. Without any, the brew card offers 85, 90, 94 and 100 °C.
- **Colour:** type a hex colour in the card editor, or set `color: "#4caf50"` in YAML. The default
  is `#ff5a36`. To change it on every card at once, set `stagg-ekg-pro-color` in your theme.

<br clear="right">

## Automations

Every heat started from Home Assistant fires a `stagg_ekg_pro_heat_finished` event when it ends,
with `outcome` (`reached`, `switched_off`, `stopped`, `safety_stop`, `refused`, `lost_contact` or
`error`) and a `message`. For example, a phone notification when the water is ready:

```yaml
triggers:
  - trigger: event
    event_type: stagg_ekg_pro_heat_finished
    event_data:
      outcome: reached
actions:
  - action: notify.mobile_app_your_phone
    data:
      message: "{{ trigger.event.data.message }}"
```

And one for a safety stop, so you know to refill:

```yaml
triggers:
  - trigger: event
    event_type: stagg_ekg_pro_heat_finished
    event_data:
      outcome: safety_stop
actions:
  - action: notify.mobile_app_your_phone
    data:
      message: "Kettle stopped: {{ trigger.event.data.message }}"
```

## Safety

Home Assistant runs all the time, so the library's watchdog watches every heat it starts, all the way
to the target. Turning the kettle on from a voice assistant or an automation can't confirm there's
water in it, so the protection works like this:

- **Before heating:** refused if the kettle is off its base, reports no water, or ran dry last time
  and hasn't been lifted since.
- **While heating:** switched off if it's lifted, the kettle reports no water, or the water heats
  faster than a kettle with water in it can (less than about 0.1 L).
- **Heats started on the kettle itself** aren't watched by Home Assistant. The kettle's own
  protection still applies.

More in the library's [SAFETY.md](https://github.com/matthewzammit/stagg-ekg-pro/blob/main/docs/SAFETY.md).

Anyone on your network can control the kettle directly: it has no password. Put it on a separate
network for smart devices if your router supports one. See
[SECURITY.md](https://github.com/matthewzammit/stagg-ekg-pro/blob/main/docs/SECURITY.md).

## Troubleshooting

- **Not discovered:** check the kettle is on the same network as Home Assistant, then add it by IP
  address.
- **"No kettle answered":** check it's on Wi-Fi (the Wi-Fi icon on its screen) and plugged in.
- **Changed its IP address:** Home Assistant usually follows it. If not, open the integration's menu
  (⋮) → **Reconfigure** and enter the new address.
- **Debug logs:** add this to `configuration.yaml`:

  ```yaml
  logger:
    logs:
      custom_components.stagg_ekg_pro: debug
      stagg_ekg_pro: debug
  ```

## Development

```bash
uv venv --python 3.14 && uv pip install pytest-homeassistant-custom-component stagg-ekg-pro ruff
.venv/bin/pytest            # runs Home Assistant against the library's simulated kettle
```

## Credits

The kettle's local protocol was worked out by the projects credited in
[stagg-ekg-pro](https://github.com/matthewzammit/stagg-ekg-pro#credits), including
[stagg-ekg-plus-ha](https://github.com/bramboe/stagg-ekg-plus-ha) by Bram Boersma and
[StaggAssistant](https://github.com/fabiankirchen/staggassistant), both Home Assistant integrations
for the same kettle.

## License

MIT, for our code and docs only.

"Fellow", "Stagg" and "EKG" are trademarks of Fellow Industries, Inc. The kettle in the header
images and the social preview is Fellow's product photo, © Fellow Industries, Inc. Both remain
Fellow's property, are used here only to say which kettle this works with, and are not covered by
the MIT licence. If you're from Fellow and would like anything changed, please
[open an issue](https://github.com/matthewzammit/ha-stagg-ekg-pro/issues).
