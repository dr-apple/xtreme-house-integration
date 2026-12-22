# xtreme house für Home Assistant

[English](README.md) · **Deutsch**

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)

![xtreme house Integration](docs/images/banner.svg)

Home-Assistant-Integration für die **xtreme house**-Module:

- **16-Kanal-Eingangsmodul** (16 Taster / Wandschalter, Firmware `xh16io`)
- **16-Kanal-Relaismodul** (16 Relais für Licht, Rollläden, Tore, Sirenen usw., Firmware `relais16`)

Die Integration findet beide Module über MQTT-Discovery, verknüpft jeden Taster mit einem oder mehreren Ausgängen und schreibt pro Eingangsmodul eine Automation, die Home Assistant ausführt.

![So funktioniert es](docs/images/how-it-works.de.svg)

## Funktionen

- **Automatische Erkennung** von Eingangs- und Relaismodulen über MQTT.
- **Verknüpfungen** im Optionen-Dialog: Kanal, Tastermodus, Aktion und Ziel.
- **Tastermodi:** einzeln, doppelt, dreifach und lang (nur bei Kanälen mit mehreren Modi).
- **Aktionen:** umschalten, einschalten, ausschalten, öffnen, schließen, stoppen, 50 % (Rollläden), Position ±10 % (Rollläden), Steuerung halten (Rollläden: solange gedrückt fahren, beim Loslassen stoppen) und Dimmen (Lichter: heller/dunkler, Halten dimmt in 3-%-Schritten). Rollläden und Tore nutzen öffnen/schließen, Schalter umschalten.
- **Gesten je Taster:** einzeln, doppelt, dreifach und lang. Die Namen der Zweige in der Automation enden mit der Geste, z. B. „Rollladen 1 Position dreifach“.
- **Eine Automation pro Eingangsmodul** mit sprechenden Namen („Lautsprecher umschalten“, „Rollladen 1 öffnen“) und der Kategorie *xtreme house*.
- **Deine Änderungen bleiben:** Die Integration aktualisiert nur Teile, die sie selbst geschrieben hat. Alles, was du an der Automation geändert hast, bleibt erhalten, und du bekommst eine Meldung, wenn eine Änderung überschrieben worden wäre.

## Screenshots

![Integrationsseite in Home Assistant](docs/images/screenshot-integration.jpg)

![Von der Integration angelegte Automation](docs/images/screenshot-automation.jpg)

## Voraussetzungen

- Home Assistant 2024.1 oder neuer
- MQTT-Integration mit dem Broker, an dem die Module hängen
- Firmware Eingangsmodul `xh16io` ab 0.1.27 (Gesten einzeln, doppelt, dreifach, lang, Kombi)
- Firmware Relaismodul `relais16` ab 0.1.28 (Rollladen-Position live)

## Installation

1. HACS → Benutzerdefinierte Repositories → `https://github.com/dr-apple/xtreme-house-integration` als Typ *Integration* hinzufügen und installieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste. Beide Module werden als gefundene Geräte angezeigt: hinzufügen.

## Taster verknüpfen

Einstellungen → Geräte & Dienste → **xtreme house** → **16 Kanal Eingang** → Konfigurieren:

1. Kanal mit seinem Tastermodus (einzeln, doppelt, dreifach oder lang) hinzufügen.
2. Aktion wählen (z. B. *umschalten*).
3. Ziel wählen (ein Schaltkanal oder ein Rollladenkanal des Relaismoduls).
4. Speichern.

Jede Verknüpfung wird in den Optionen der Integration gespeichert. Die Automation entsteht aus diesen Verknüpfungen.

## Die Automation

Für jedes Eingangsmodul pflegt die Integration eine Automation, zum Beispiel `xtreme house: 16 Kanal Eingang`:

- **Auslöser:** der Taster-Sensor (einzelner Druck) bzw. die Ereignis-Entität (doppelt, dreifach, lang).
- **Aktionen:** ein Zweig pro Taster mit dem passenden Dienst (`switch.toggle`, `cover.open_cover`, `lock.unlock`, ...).
- **Aliase:** Auslöser = Gerätename, Aktion = Zielname und Verb.
- **Kategorie:** *xtreme house*, wird angelegt, falls sie fehlt.

Die Automation wird **nur** geschrieben, wenn du den Dienst aufrufst:

```yaml
service: xtreme_house.sync_automations
```

Beim Neustart oder beim Speichern der Optionen wird sie nicht verändert.

### Was der Sync mit deinen Änderungen macht

| Situation | Was passiert |
|---|---|
| Teil seit dem letzten Sync unverändert | Wird auf den neuen Stand gebracht |
| Teil, das du geändert hast | Bleibt so, wie du es hast, Meldung in Home Assistant |
| Teil, das du selbst ergänzt hast (z. B. ein weiterer Tastermodus oder Dimmen) | Bleibt unberührt |
| Teil, das du gelöscht hast | Wird nicht wieder angelegt |
| Verknüpfung in der Integration entfernt | Teil wird entfernt, solange du es nicht geändert hast |

Alles, was die Integration nicht kennt (Dimmen, kombinierte Aktionen, Verzögerungen), baust du im Automations-Editor ein.

## Beispiel: lang halten zum Dimmen

Die Integration kann Dimm-Aktionen für Lichter anlegen (Dimmen mit Halten, Helligkeit einstellen). Das Beispiel unten zeigt, wie du eine eigene Variante in der Automation baust. Der Sync lässt deine Änderungen stehen.

- Auslöser: der Taster-Sensor wird `on` (Tastendruck).
- Aktion: 0,5 s warten, dann in 3-%-Schritten dimmen, solange der Sensor `on` bleibt. Die Richtung ergibt sich aus der aktuellen Helligkeit: unter 50 % heller, sonst dunkler.

## Fehlerbehebung

- **Kein Modul gefunden:** prüfen, ob beide Module am selben MQTT-Broker hängen und die Firmware aktuell ist.
- **Meldung „von dir geändert“:** der Sync hat deine Version behalten. Wenn du wieder die Version der Integration willst, lösche dein Teil in der Automation und rufe den Dienst erneut auf.
- **Warnung „Kategorie konnte nicht angelegt werden“ im Log:** die Automation wird trotzdem geschrieben, nur die Kategorie fehlt eventuell.

## Entwicklung

```bash
python3 -m unittest discover -s tests
```

## Verwandte Projekte

- Firmware Eingangsmodul: `xtreme-house-16-channel-io`
- Firmware Relaismodul: `xtreme-house-16-channel-relay`
- Gemeinsame Bibliothek: `xtreme-house-core`

## Lizenz

Siehe Repository.
