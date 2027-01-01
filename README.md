# xtreme house for Home Assistant

**English** · [Deutsch](README.de.md)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)

![xtreme house integration](docs/images/banner.svg)

Home Assistant integration for the **xtreme house** modules:

- **16-channel input module** (16 wall switches / buttons, firmware `xh16io`)
- **16-channel relay module** (16 relays for lights, roller shutters, gates, sirens, ... firmware `relais16`)

The integration finds both modules through MQTT discovery, lets you link every button to one or more outputs, and writes one automation per input module that Home Assistant runs.

![How it works](docs/images/how-it-works.svg)

## Features

- **Automatic discovery** of input and relay modules via MQTT.
- **Bindings** in the options dialog: channel, press mode, action and target.
- **Press modes:** single, double, triple and long press (multi-press channels only).
- **Actions:** switch, move and stop shutters, move shutters for as long as the button is held. All actions are in the [table below](#actions).
- **One automation per input module** with aliases ("Lautsprecher umschalten", "Rollladen 1 öffnen") and the category *xtreme house*.
- **Your changes are kept:** The integration only updates parts it wrote itself. Anything you changed in the automation stays as it is, and you get a notification when a change would have been overwritten.
- **Entity IDs from room and name**, e.g. `switch.kueche_backofen`, see [below](#entity-ids).
- **Schedule** of the timer in the device, view and edit it, see [below](#schedule).
- **Firmware updates** for all modules directly in Home Assistant, see [below](#firmware-updates).

## Screenshots

The integration with both modules and a newly found DC dimmer:

![Integration page in Home Assistant](docs/images/screenshot-integration.png)

## Requirements

- Home Assistant 2025.8 or newer
- MQTT integration with a broker the modules are connected to
- Input module firmware `xh16io` 0.1.13 or newer, tested with 0.1.39. From 0.1.39 buttons that belong together (light 1 to 4, shutter open/close) share one device, which needs the integration from 0.1.62. Links and entity IDs stay the same
- Relay module firmware `relais16` 0.1.21 or newer, tested with 0.1.28
- Optional: [DC dimmer](https://github.com/dr-apple/xtreme-house-dc-dimmer) firmware, tested with 0.2.21
- Optional: [xtreme house 1L](https://github.com/dr-apple/xtreme-house-1l) firmware for the Shelly 1L, one relay with two inputs. Needs integration 0.1.55 or later
- Optional: [xtreme house S-Mini](https://github.com/dr-apple/xtreme-house-s-mini) firmware for the Sonoff Mini, one relay with a switch input and the button on the case. Needs integration 0.1.57 or later
- Optional: [xtreme house 2.5](https://github.com/dr-apple/xtreme-house-2.5) firmware for the Shelly 2.5, two relays or one blind with two inputs. Firmware 0.1.4 and later needs integration 0.1.46 or later. From 0.1.53 it has a single entry, link the buttons using its gear icon. An existing *Eingänge* (inputs) entry is taken over including its links
- Optional: [iPlug S60](https://github.com/dr-apple/xtreme-house-iplug-s60) firmware for the Sonoff S60 smart plug, with power metering and Bluetooth proxy. Needs integration 0.1.47 or later
- Optional: [IR Bridge](https://github.com/dr-apple/xtreme-house-ir-bridge) firmware for a Wemos D1 mini with IR receiver and IR LED. Learned buttons of a remote can be linked like wall buttons (`single`, `long`), a button on the input module can send an IR command. Needs integration 0.1.48 or later. Short and long press are tested with a real remote, sending from a push button is not yet. From firmware 0.2.0 and integration 0.1.61 the bridge is also an IR proxy (transmitter and receiver of Home Assistant's `infrared` platform, Home Assistant 2026.6 or later)

## Installation

1. HACS → Custom repositories → add `https://github.com/dr-apple/xtreme-house-integration` (type *Integration*) and install it.
2. Restart Home Assistant.
3. Settings → Devices & services. Both modules appear as discovered devices: add them. From 0.1.58 this also works before any channels are set up on the module; link them later via the gear icon.

## Linking buttons

Settings → Devices & services → **xtreme house** → gear icon next to **16 Kanal Eingang**:

![Link menu](docs/images/dialog-menue.png)

1. Choose *Add link*, then the button channel and the press mode.

   ![Button channel and press mode](docs/images/dialog-taster.png)

2. Pick one or more outputs and the action. Matching outputs in the same room are suggested by name, other buttons are not offered. Channels without a room count for every room, remove the ones you do not need with the X.

   ![Outputs and action](docs/images/dialog-ausgaenge.png)

3. Save with OK.
4. Call the service `xtreme_house.sync_automations` so that the automation is written.

The first menu entry assigns all 16 inputs at once, the last one removes a single link.

### Press modes

| Mode | Trigger |
|---|---|
| `single` | Press once |
| `double` | Press twice quickly |
| `triple` | Press three times quickly |
| `long` | Long press |
| `kombi` | Press two buttons at once. The dialog then asks for the second button (from 0.1.36) |

### Actions

| Action | Target | Effect |
|---|---|---|
| `toggle` | Switch, light, valve | Toggle (valve from 0.1.38) |
| `toggle` | Shutter | Open or closed: toggle. Moving: stop |
| `toggle` | Buzzer, door opener | Send a pulse |
| `on`, `off` | Switch, light | Turn on or off |
| `open`, `close`, `stop` | Shutter, gate, screen | Open, close, stop |
| `hold_open` | Shutter | Moves while the button is held and stops on release. Closes if it is open, otherwise opens (from 0.1.35) |
| `hold_close` | Shutter | Closes while the button is held |
| `half` | Shutter | Move to 50 % |
| `pos_step` | Shutter | From 50 % up: 10 % further closed, below: 10 % further open |
| `full` | Dimmer | Off → 100 %, on → off |
| `step` | Dimmer | Off → 10 %, from 50 % up: 10 % darker, below: 10 % brighter |
| `dim_up`, `dim_down`, `dim_auto` | Dimmer | Dims while the button is held, 10 % per second. The dimmer runs the fade itself, Home Assistant only sends start and stop. `dim_auto` picks the direction at the start: below 50 % brighter, otherwise darker. It stays until release |

**Limits:**

- `half` and `pos_step` need a shutter that can move to a position. The relay module cannot do that.
- `full`, `step` and the `dim_…` actions only work with channels of the DC dimmer (in the dialog from 0.1.36). For other lights, build dimming in the automation, see the [example](#example-hold-to-dim-a-light).
- `hold_…` and `dim_…` do not work with `kombi`, because a combo does not report a release.
- Two buttons pressed at the same time count as a combo: `hold_…` and `dim_…` do not start then (from 0.1.38).
- Several targets on one `hold_…` or `dim_…` run at the same time (from 0.1.38).

## The automation

For each input module the integration maintains one automation, for example `xtreme house: 16 Kanal Eingang`:

- **Triggers:** the button's sensor (single press) or its event entity (double, triple, long).
- **Actions:** one branch per button, using the matching Home Assistant service (`switch.toggle`, `cover.open_cover`, `lock.unlock`, ...).
- **Aliases:** trigger = device name, action = target name, verb and gesture, e.g. "Testlampe 1 dimmen lang".
- **Category:** *xtreme house*, created if it does not exist yet.

The automation is **only** written when you call the service:

```yaml
service: xtreme_house.sync_automations
```

It is never changed on restart or when you save the options. Only renamed [entity IDs](#entity-ids) are updated on their own.

The sync only replaces what the integration wrote itself. Your changes stay: edited branches and triggers, your own branches and triggers, the default branch, and actions before or after the choose block (the last two from 0.1.60). The mode is always set to `parallel`.

The triggers, one per button and gesture:

![Triggers of the automation](docs/images/screenshot-ausloeser.png)

The actions of a customised automation, some option names were changed by hand here:

![Actions of the automation](docs/images/screenshot-automation.png)

### How the sync treats your changes

| Situation | What happens |
|---|---|
| Part unchanged since the last sync | Updated to the new state |
| Part you changed | Kept as you made it, notification in Home Assistant |
| Part you added yourself (e.g. an extra press mode or a dimming action) | Kept untouched |
| Part you deleted | Not added back |
| Link removed in the integration | Part removed, unless you changed it |

Use the automation editor for everything the integration does not know, such as dimming other lights, delays or conditions.

## Entity IDs

Entity IDs follow the room and the device name: the plug "Backofen" in the room "Küche" becomes `switch.kueche_backofen` and `sensor.kueche_backofen_leistung`. Umlauts become ae, oe, ue and ss. If the device name already contains the room, it appears only once. The firmware entity has no number (`update.kueche_backofen_firmware`, from 0.1.56).

- New devices get the matching ID on their own, a few seconds after they register
- If you change the name or room on the device or in Home Assistant, the IDs follow. The history is kept
- The automations of this integration are updated along with them
- IDs you set yourself stay as they are. If you rename an entity by hand, the integration updates its own links and automations after a few seconds, also for entities of other devices (from 0.1.59). If another device has taken over the old ID in the meantime, nothing changes. You have to adjust your own automations, scripts and dashboards yourself
- IDs used in your automations, scripts, dashboards, YAML files or other integrations stay as well. You get a notification with the suggested ID

Devices that existed before version 0.1.50 keep their IDs until their name or room changes. The service converts them all at once. Without `apply` it only shows the list:

```yaml
service: xtreme_house.rename_entities
data:
  apply: true
```

## Schedule

From 0.1.51, for modules with a timer ([xtreme house 2.5](https://github.com/dr-apple/xtreme-house-2.5) from firmware 0.1.9, [16-channel relay](https://github.com/dr-apple/xtreme-house-16-channel-relay) from 0.1.38, [DC dimmer](https://github.com/dr-apple/xtreme-house-dc-dimmer) from 0.2.26, [IR Bridge](https://github.com/dr-apple/xtreme-house-ir-bridge) from 0.1.2 and integration 0.1.54, [xtreme house 1L](https://github.com/dr-apple/xtreme-house-1l) with integration 0.1.55, [xtreme house S-Mini](https://github.com/dr-apple/xtreme-house-s-mini) with integration 0.1.57). Open the device in Home Assistant and click *Visit* (from 0.1.53). On the schedule page you add, change, pause or delete switching times with weekdays, time and action:

![Schedule page](docs/images/screenshot-zeitplan.jpg)

This also works away from home. The *Web interface* button at the top right leads to the device itself and only works in your home network. A simple version is available from the gear icon of the module under *Schedule*. Users without administrator rights reach the page at `/xtreme-house`, for example through a dashboard link.

The plan is stored in the device and runs without Home Assistant. Changes made in the web interface of the module show up here and the other way round. If the device is offline, Home Assistant rejects the change.

Two services are available for automations: `xtreme_house.get_schedule` reads the plan, `xtreme_house.set_schedule` replaces it, or pauses it with `enabled: false`. Example for the holidays:

```yaml
action: xtreme_house.set_schedule
data:
  device_id: <device>
  slots:
    - days: [mon, tue, wed, thu, fri]
      time: "06:45"
      action: open
    - days: [sat, sun]
      time: "08:30"
      action: pos
      position: 50
    - time: "21:30"
      action: close
```

`action` is `on`, `off`, `open`, `close`, `pos`, `dim` or `send` (IR Bridge, `channel` is the ID of the command). Without `days` the time applies every day, devices with several channels also take `channel`.

## Firmware updates

From 0.1.43 the integration takes care of the module firmware. Every module you add gets a *Firmware* entity on its device. When a new release is on GitHub, Home Assistant reports the update and you install it there with one click.

- The integration checks GitHub every 6 hours. Release notes are shown in the update dialog.
- It verifies size and checksum of the file before the upload, then waits until the module reports the new version.
- Modules with older firmware (input before 0.1.34, relay before 0.1.36, dimmer before 0.2.23) are restarted once before the update. On those versions an aborted upload could corrupt the firmware.
- The DC dimmer reports its IP address from firmware 0.2.24. With older firmware Home Assistant only shows updates, and you install them in the web interface of the dimmer.
- If the web interface of a module is password protected, enter the password using the gear icon of the module under *Web interface password*.
- The previous firmware entity that the input and relay modules create themselves is disabled once so nothing shows up twice. It returns when you remove the module from the integration.

## Example: hold to dim a light

For channels of the DC dimmer, choose `long` and `dim_auto` in the dialog. For other lights, add dimming to the automation yourself, the sync keeps your changes:

- Trigger: the button's sensor turns `on` (press).
- Action: wait 1 s (longer than the hold time of the input module, 0.8 s by default, otherwise the press also counts as a click), then dim in 3 % steps while the sensor stays `on`. Set the direction in a variable before the loop: below 50 % brighter, otherwise darker. If you work it out again inside the loop, the light swings around 50 %.

## Troubleshooting

- **No module found:** check that both modules are connected to the same MQTT broker and that the firmware is current.
- **Notification "changed by you":** the sync kept your version. Delete your part in the automation if you want the integration's version back, then run the sync again.
- **Warning *Kategorie konnte nicht angelegt werden* in the log:** the automation is still written. Only the category may be missing.

## Development

```bash
python3 -m unittest discover -s tests

# with Home Assistant and a simulated module
pip install pytest-homeassistant-custom-component paho-mqtt
pytest tests/ha --asyncio-mode=auto
```

## Test matrix

All 100 test cases, the button assignment and the bugs found along the way: [docs/testmatrix.md](docs/testmatrix.md) (German).

## Related projects

- Input module firmware: `xtreme-house-16-channel-io`
- Relay module firmware: `xtreme-house-16-channel-relay`
- Shared library: `xtreme-house-core`

## License

See the repository.
