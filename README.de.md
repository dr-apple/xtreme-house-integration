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
- **Aktionen:** schalten, Rollläden fahren und stoppen, Rollläden fahren, solange der Taster gehalten wird. Alle Aktionen stehen [unten in der Tabelle](#aktionen).
- **Eine Automation pro Eingangsmodul** mit sprechenden Namen („Lautsprecher umschalten“, „Rollladen 1 öffnen“) und der Kategorie *xtreme house*.
- **Entity-IDs aus Raum und Name**, z. B. `switch.kueche_backofen`, siehe [unten](#entity-ids).
- **Zeitplan** der Zeitschaltuhr im Gerät ansehen und ändern, siehe [unten](#zeitplan).
- **Firmware-Updates** für alle Module direkt in Home Assistant, siehe [unten](#firmware-updates).
- **Deine Änderungen bleiben:** Die Integration aktualisiert nur Teile, die sie selbst geschrieben hat. Alles, was du an der Automation geändert hast, bleibt erhalten, und du bekommst eine Meldung, wenn eine Änderung überschrieben worden wäre.

## Screenshots

Die Integration mit beiden Modulen und einem neu gefundenen DC-Dimmer:

![Integrationsseite in Home Assistant](docs/images/screenshot-integration.png)

## Voraussetzungen

- Home Assistant 2025.8 oder neuer
- MQTT-Integration mit dem Broker, an dem die Module hängen
- Firmware Eingangsmodul `xh16io` ab 0.1.13, getestet mit 0.1.39. Ab 0.1.39 stehen zusammengehörige Taster (Licht 1 bis 4, Rollladen öffnen/schließen) in einem gemeinsamen Gerät, dafür ist die Integration ab 0.1.62 nötig. Verknüpfungen und Entity-IDs bleiben gleich
- Firmware Relaismodul `relais16` ab 0.1.21, getestet mit 0.1.28
- Optional: Firmware [DC-Dimmer](https://github.com/dr-apple/xtreme-house-dc-dimmer), getestet mit 0.2.21
- Optional: Firmware [xtreme house 1L](https://github.com/dr-apple/xtreme-house-1l) für den Shelly 1L, ein Relais mit zwei Eingängen. Nötig ist die Integration ab 0.1.55
- Optional: Firmware [xtreme house S-Mini](https://github.com/dr-apple/xtreme-house-s-mini) für den Sonoff Mini, ein Relais mit Schalter-Eingang und Taster am Gehäuse. Nötig ist die Integration ab 0.1.57
- Optional: Firmware [xtreme house 2.5](https://github.com/dr-apple/xtreme-house-2.5) für den Shelly 2.5, zwei Relais oder ein Rollladen mit zwei Eingängen. Ab Firmware 0.1.4 ist die Integration ab 0.1.46 nötig. Ab 0.1.53 hat er nur noch einen Eintrag, die Taster verknüpfst du über dessen Zahnrad. Ein vorhandener Eintrag *Eingänge* wird samt Verknüpfungen übernommen
- Optional: Firmware [iPlug S60](https://github.com/dr-apple/xtreme-house-iplug-s60) für den Zwischenstecker Sonoff S60, mit Leistungsmessung und Bluetooth-Proxy. Nötig ist die Integration ab 0.1.47
- Optional: Firmware [IR Bridge](https://github.com/dr-apple/xtreme-house-ir-bridge) für einen Wemos D1 mini mit IR-Empfänger und Sendediode. Gelernte Tasten der Fernbedienung lassen sich wie Taster verknüpfen (`single`, `long`), ein Taster am Eingangsmodul kann einen IR-Befehl senden. Nötig ist die Integration ab 0.1.48. Ab Firmware 0.2.0 und Integration 0.1.61 ist die Bridge außerdem IR-Proxy (Sender und Empfänger der Home-Assistant-Plattform `infrared`, ab Home Assistant 2026.6). Kurzer und langer Druck sind mit echter Fernbedienung getestet, das Senden per Taster noch nicht

## Installation

1. HACS → Benutzerdefinierte Repositories → `https://github.com/dr-apple/xtreme-house-integration` als Typ *Integration* hinzufügen und installieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste. Beide Module werden als gefundene Geräte angezeigt: hinzufügen. Ab 0.1.58 geht das auch, bevor am Modul Kanäle eingerichtet sind; verknüpft wird dann später über das Zahnrad.

## Taster verknüpfen

Einstellungen → Geräte & Dienste → **xtreme house** → Zahnrad bei **16 Kanal Eingang**:

![Menü der Verknüpfungen](docs/images/dialog-menue.png)

1. *Verknüpfung hinzufügen* wählen, dann den Taster-Kanal und den Tastermodus.

   ![Taster-Kanal und Tastermodus](docs/images/dialog-taster.png)

2. Einen oder mehrere Ausgänge und die Aktion wählen. Passende Ausgänge aus demselben Raum sind nach dem Namen vorgeschlagen, andere Taster stehen nicht zur Wahl. Kanäle ohne Raum zählen für jeden Raum, überflüssige entfernst du mit dem X.

   ![Ausgänge und Aktion](docs/images/dialog-ausgaenge.png)

3. Mit OK speichern.
4. Den Dienst `xtreme_house.sync_automations` aufrufen, damit die Automation geschrieben wird.

*Zuordnung zu anderen Modulen* legt alle 16 Eingänge auf einmal fest, *Verknüpfung entfernen* löscht eine einzelne.

### Tastermodi

| Modus | Auslöser |
|---|---|
| `single` | Einmal drücken |
| `double` | Zweimal kurz drücken |
| `triple` | Dreimal kurz drücken |
| `long` | Lang drücken |
| `kombi` | Zwei Taster gleichzeitig drücken. Der Dialog fragt danach den zweiten Taster ab (ab 0.1.36) |

### Aktionen

| Aktion | Ziel | Wirkung |
|---|---|---|
| `toggle` | Schalter, Licht, Ventil | Umschalten (Ventil ab 0.1.38) |
| `toggle` | Rollladen | Steht er offen oder geschlossen: umschalten. Fährt er: stoppen |
| `toggle` | Summer, Türöffner | Impuls auslösen |
| `on`, `off` | Schalter, Licht | Ein- oder ausschalten |
| `open`, `close`, `stop` | Rollladen, Tor, Leinwand | Öffnen, schließen, stoppen |
| `hold_open` | Rollladen | Fährt, solange der Taster gehalten wird, und stoppt beim Loslassen. Ist er offen, schließt er, sonst öffnet er (ab 0.1.35) |
| `hold_close` | Rollladen | Schließt, solange der Taster gehalten wird |
| `half` | Rollladen | Auf 50 % fahren |
| `pos_step` | Rollladen | Ab 50 % um 10 % weiter zu, darunter um 10 % weiter auf |
| `full` | Dimmer | Aus → 100 %, an → aus |
| `step` | Dimmer | Aus → 10 %, ab 50 % um 10 % dunkler, darunter um 10 % heller |
| `dim_up`, `dim_down`, `dim_auto` | Dimmer | Dimmt, solange der Taster gehalten wird, 10 % je Sekunde. Der Dimmer fährt selbst, Home Assistant gibt nur Start und Stopp vor. `dim_auto` wählt die Richtung zu Beginn: unter 50 % heller, sonst dunkler. Sie bleibt bis zum Loslassen |

**Einschränkungen:**

- `half` und `pos_step` brauchen einen Rollladen, der eine Position anfahren kann. Das Relaismodul kann das nicht.
- `full`, `step` und die `dim_…`-Aktionen gelten nur für Kanäle des DC-Dimmers (im Dialog ab 0.1.36). Für andere Lampen baust du das Dimmen in der Automation, siehe [Beispiel](#beispiel-lang-halten-zum-dimmen).
- `hold_…` und `dim_…` gehen nicht mit `kombi`, weil eine Kombi kein Loslassen meldet.
- Werden zwei Taster gleichzeitig gedrückt, zählt das als Kombi: `hold_…` und `dim_…` starten dann nicht (ab 0.1.38).
- Liegen mehrere Ziele auf einem `hold_…` oder `dim_…`, laufen sie gleichzeitig (ab 0.1.38).

## Die Automation

Für jedes Eingangsmodul pflegt die Integration eine Automation, zum Beispiel `xtreme house: 16 Kanal Eingang`:

- **Auslöser:** der Taster-Sensor (einzelner Druck) bzw. die Ereignis-Entität (doppelt, dreifach, lang).
- **Aktionen:** ein Zweig pro Taster mit dem passenden Dienst (`switch.toggle`, `cover.open_cover`, `lock.unlock`, ...).
- **Aliase:** Auslöser = Gerätename, Aktion = Zielname, Verb und Geste, z. B. „Testlampe 1 dimmen lang“.
- **Kategorie:** *xtreme house*, wird angelegt, falls sie fehlt.

Die Automation wird **nur** geschrieben, wenn du den Dienst aufrufst:

```yaml
service: xtreme_house.sync_automations
```

Beim Neustart oder beim Speichern der Optionen wird sie nicht verändert. Nur umbenannte [Entity-IDs](#entity-ids) werden von selbst nachgezogen.

Der Abgleich ersetzt nur, was die Integration selbst geschrieben hat. Deine Änderungen bleiben: geänderte Zweige und Auslöser, eigene Zweige und Auslöser, der Standard-Zweig sowie Aktionen vor oder nach dem Auswahlblock (die letzten beiden ab 0.1.60). Der Modus wird immer auf `parallel` gesetzt.

Die Auslöser, einer pro Taster und Geste:

![Auslöser der Automation](docs/images/screenshot-ausloeser.png)

Die Aktionen einer angepassten Automation, die Namen der Optionen sind hier teils von Hand geändert:

![Aktionen der Automation](docs/images/screenshot-automation.png)

### Was der Sync mit deinen Änderungen macht

| Situation | Was passiert |
|---|---|
| Teil seit dem letzten Sync unverändert | Wird auf den neuen Stand gebracht |
| Teil, das du geändert hast | Bleibt so, wie du es hast, Meldung in Home Assistant |
| Teil, das du selbst ergänzt hast (z. B. ein weiterer Tastermodus oder Dimmen) | Bleibt unberührt |
| Teil, das du gelöscht hast | Wird nicht wieder angelegt |
| Verknüpfung in der Integration entfernt | Teil wird entfernt, solange du es nicht geändert hast |

Alles, was die Integration nicht anlegen kann (Dimmen fremder Lampen, Verzögerungen, Bedingungen), baust du im Automations-Editor ein.

## Entity-IDs

Die Entity-IDs folgen Raum und Gerätename: Steckdose „Backofen“ in der „Küche“ wird zu `switch.kueche_backofen` und `sensor.kueche_backofen_leistung`. Umlaute werden zu ae, oe, ue und ss. Steht der Raum schon im Gerätenamen, kommt er nur einmal vor. Die Firmware-Entität trägt keine Nummer (`update.kueche_backofen_firmware`, ab 0.1.56).

- Neue Geräte bekommen die passende ID von selbst, einige Sekunden nach dem Anmelden
- Änderst du Name oder Raum am Gerät oder in Home Assistant, ziehen die IDs nach. Der Verlauf bleibt erhalten
- Die Automationen der Integration werden dabei mit umgestellt
- IDs, die du selbst vergeben hast, bleiben. Benennst du eine Entität von Hand um, stellt die Integration ihre Verknüpfungen und Automationen nach einigen Sekunden darauf um, auch bei Entitäten anderer Geräte (ab 0.1.59). Trägt inzwischen ein anderes Gerät die alte ID, bleibt alles, wie es ist. Deine eigenen Automationen, Skripte und Dashboards musst du selbst anpassen
- IDs, die in deinen Automationen, Skripten, Dashboards, YAML-Dateien oder anderen Integrationen stehen, bleiben ebenfalls. Du bekommst eine Benachrichtigung mit dem Vorschlag

Geräte, die es vor Version 0.1.50 schon gab, behalten ihre IDs, bis sich Name oder Raum ändern. Mit dem Dienst gleichst du sie auf einmal an. Ohne `apply` zeigt er nur die Liste:

```yaml
service: xtreme_house.rename_entities
data:
  apply: true
```

## Zeitplan

Ab 0.1.51, für Module mit Zeitschaltuhr ([xtreme house 2.5](https://github.com/dr-apple/xtreme-house-2.5) ab Firmware 0.1.9, [16-Kanal-Relais](https://github.com/dr-apple/xtreme-house-16-channel-relay) ab 0.1.38, [DC-Dimmer](https://github.com/dr-apple/xtreme-house-dc-dimmer) ab 0.2.26, [IR Bridge](https://github.com/dr-apple/xtreme-house-ir-bridge) ab 0.1.2 und Integration 0.1.54, [xtreme house 1L](https://github.com/dr-apple/xtreme-house-1l) mit Integration 0.1.55, [xtreme house S-Mini](https://github.com/dr-apple/xtreme-house-s-mini) mit Integration 0.1.57). Öffne das Gerät in Home Assistant und klicke auf *Besuchen* (ab 0.1.53). Auf der Zeitplan-Seite legst du Schaltzeiten mit Wochentagen, Uhrzeit und Aktion an, änderst, pausierst oder löschst sie:

![Zeitplan-Seite](docs/images/screenshot-zeitplan.jpg)

Das geht auch unterwegs. Der Knopf *Weboberfläche* oben rechts führt zum Gerät selbst und funktioniert nur im Heimnetz. Eine einfache Fassung steckt auch im Zahnrad des Moduls unter *Zeitplan*. Benutzer ohne Administratorrechte erreichen die Seite unter `/xtreme-house`, zum Beispiel über einen Link im Dashboard.

Der Plan liegt im Gerät und läuft auch ohne Home Assistant. Änderungen in der Weboberfläche des Moduls erscheinen hier und umgekehrt. Ist das Gerät offline, lehnt Home Assistant die Änderung ab.

Für Automationen gibt es zwei Dienste: `xtreme_house.get_schedule` liest den Plan, `xtreme_house.set_schedule` ersetzt ihn oder pausiert ihn mit `enabled: false`. Beispiel für den Urlaub:

```yaml
action: xtreme_house.set_schedule
data:
  device_id: <Gerät>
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

`action` ist `on`, `off`, `open`, `close`, `pos`, `dim` oder `send` (IR Bridge, `channel` ist die Kennung des Befehls), ohne `days` gilt die Zeit täglich, bei mehreren Kanälen kommt `channel` dazu.

## Firmware-Updates

Ab 0.1.43 kümmert sich die Integration um die Firmware der Module. Jedes hinzugefügte Modul bekommt an seinem Gerät die Entität *Firmware*. Gibt es auf GitHub ein neues Release, meldet Home Assistant das Update, und du installierst es dort mit einem Klick.

- Die Integration fragt GitHub alle 6 Stunden ab. Versionshinweise stehen im Update-Dialog.
- Vor dem Upload prüft sie Größe und Prüfsumme der Datei, danach wartet sie, bis sich das Modul mit der neuen Version meldet.
- Module mit älterer Firmware (Eingang vor 0.1.34, Relais vor 0.1.36, Dimmer vor 0.2.23) startet sie vor dem Update einmal neu. Dort konnte ein abgebrochener Upload die Firmware beschädigen.
- Der DC-Dimmer meldet seine IP-Adresse ab Firmware 0.2.24. Mit älterer Firmware zeigt Home Assistant Updates nur an, installieren kannst du sie über die Weboberfläche des Dimmers.
- Ist die Weboberfläche eines Moduls mit einem Passwort geschützt, trägst du es über das Zahnrad des Moduls unter *Passwort der Weboberfläche* ein.
- Die bisherige Firmware-Anzeige, die Eingang und Relais selbst anlegen, schaltet die Integration einmalig ab, damit nichts doppelt erscheint. Entfernst du das Modul aus der Integration, kommt sie zurück.

## Beispiel: lang halten zum Dimmen

Für Kanäle des DC-Dimmers wählst du im Dialog `long` und `dim_auto`. Bei anderen Lampen ergänzt du das Dimmen selbst in der Automation, der Sync lässt deine Änderungen stehen:

- Auslöser: der Taster-Sensor wird `on` (Tastendruck).
- Aktion: 1 s warten (länger als die Haltezeit des Eingangs, ab Werk 0,8 s, sonst zählt der Druck zusätzlich als Klick), dann in 3-%-Schritten dimmen, solange der Sensor `on` bleibt. Die Richtung legst du vor der Schleife in einer Variablen fest: unter 50 % heller, sonst dunkler. In der Schleife neu berechnet, pendelt die Lampe bei 50 %.

## Fehlerbehebung

- **Kein Modul gefunden:** prüfen, ob beide Module am selben MQTT-Broker hängen und die Firmware aktuell ist.
- **Meldung „von dir geändert“:** der Sync hat deine Version behalten. Wenn du wieder die Version der Integration willst, lösche dein Teil in der Automation und rufe den Dienst erneut auf.
- **Warnung „Kategorie konnte nicht angelegt werden“ im Log:** die Automation wird trotzdem geschrieben, nur die Kategorie fehlt eventuell.

## Entwicklung

```bash
python3 -m unittest discover -s tests

# mit Home Assistant und nachgebildetem Modul
pip install pytest-homeassistant-custom-component paho-mqtt
pytest tests/ha --asyncio-mode=auto
```

## Testmatrix

Alle 100 Testfälle, die Belegung der Taster und die dabei gefundenen Fehler: [docs/testmatrix.md](docs/testmatrix.md).

## Verwandte Projekte

- Firmware Eingangsmodul: `xtreme-house-16-channel-io`
- Firmware Relaismodul: `xtreme-house-16-channel-relay`
- Gemeinsame Bibliothek: `xtreme-house-core`

## Lizenz

Siehe Repository.
