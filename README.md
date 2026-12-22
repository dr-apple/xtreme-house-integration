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
- **Actions:** toggle, on, off, open, close, stop, 50 % (shutters), position ±10 % (shutters), hold control (shutters: move while pressed, stop on release) and dimming (lights: brighter/darker, holding dims in 3 % steps). Roller shutters and gates use open/close, switches use toggle.
- **Gestures per button:** single, double, triple and long press. The branch names in the automation end with the gesture, e.g. "Rollladen 1 Position dreifach".
- **One automation per input module** with aliases ("Lautsprecher umschalten", "Rollladen 1 öffnen") and the category *xtreme house*.
- **Your changes are kept:** The integration only updates parts it wrote itself. Anything you changed in the automation stays as it is, and you get a notification when a change would have been overwritten.

## Screenshots

![Integration page in Home Assistant](docs/images/screenshot-integration.jpg)

![Automation created by the integration](docs/images/screenshot-automation.jpg)

## Requirements

- Home Assistant 2024.1 or newer
- MQTT integration with a broker the modules are connected to
- Input module firmware `xh16io` 0.1.27 or newer (gestures single, double, triple, long, combo)
- Relay module firmware `relais16` 0.1.28 or newer (live shutter position)

## Installation

1. HACS → Custom repositories → add `https://github.com/dr-apple/xtreme-house-integration` (type *Integration*) and install it.
2. Restart Home Assistant.
3. Settings → Devices & services. Both modules appear as discovered devices: add them.

## Linking buttons

Settings → Devices & services → **xtreme house** → **16 Kanal Eingang** → Configure:

1. Add a channel with its press mode (single, double, triple or long).
2. Pick the action (e.g. *toggle*).
3. Pick the target (a switch channel or a roller shutter channel of the relay module).
4. Save.

Each link is stored in the integration's options. The automation is built from these links.

## The automation

For each input module the integration maintains one automation, for example `xtreme house: 16 Kanal Eingang`:

- **Triggers:** the button's sensor (single press) or its event entity (double, triple, long).
- **Actions:** one branch per button, using the matching Home Assistant service (`switch.toggle`, `cover.open_cover`, `lock.unlock`, ...).
- **Aliases:** trigger = device name, action = target name and verb.
- **Category:** *xtreme house*, created if it does not exist yet.

The automation is **only** written when you call the service:

```yaml
service: xtreme_house.sync_automations
```

It is never changed on restart or when you save the options.

### How the sync treats your changes

| Situation | What happens |
|---|---|
| Part unchanged since the last sync | Updated to the new state |
| Part you changed | Kept as you made it, notification in Home Assistant |
| Part you added yourself (e.g. an extra press mode or a dimming action) | Kept untouched |
| Part you deleted | Not added back |
| Link removed in the integration | Part removed, unless you changed it |

Use the automation editor for everything the integration does not know, such as combined actions or delays.

## Example: hold to dim a light

The integration can create dimming actions for lights (dim with hold, set brightness). The example above shows how to build your own variant in the automation. The sync keeps your changes.

- Trigger: the button's sensor turns `on` (press).
- Action: wait 0.5 s, then dim in 3 % steps while the sensor stays `on`. The direction follows the current brightness: below 50 % brighter, otherwise darker.

## Troubleshooting

- **No module found:** check that both modules are connected to the same MQTT broker and that the firmware is current.
- **Notification "changed by you":** the sync kept your version. Delete your part in the automation if you want the integration's version back, then run the sync again.
- **Warning *Kategorie konnte nicht angelegt werden* in the log:** the automation is still written. Only the category may be missing.

## Development

```bash
python3 -m unittest discover -s tests
```

## Related projects

- Input module firmware: `xtreme-house-16-channel-io`
- Relay module firmware: `xtreme-house-16-channel-relay`
- Shared library: `xtreme-house-core`

## License

See the repository.
