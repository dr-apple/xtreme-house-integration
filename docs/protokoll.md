# xtreme house Protokoll (Version 1)

Gemeinsame Regeln für alle Geräte von xtreme house: Relais-Module, Taster-Module und künftige Typen. Die Firmwares richten sich danach, die Home-Assistant-Integration liest danach. Abweichungen nur mit neuer Protokoll-Version.

## 1. Kennung

- **Modul-Kennung** (`<Modul>`): Basis des Moduls, z. B. `relais16`, `relais16-kueche`, `xh16io`, `xh16io-flur`.
  - Standard: der Gerätetyp.
  - Mit Gerätename: `<Typ>-<Slug>`. Der Slug ist der Name in Kleinbuchstaben, nur `a–z`, `0–9` und Bindestrich, Umlaute als `ae`, `oe`, `ue`, `ss`.
- **Kanal-Kennung**: `<Modul>_chNN` (Schalter, Taster) bzw. `<Modul>_rlNN` (Rollladen). `NN` ist zweistellig, mit führender Null, ab `01`.
- Die Modul-Kennung ist stabil. Ändert sich der Gerätename, ändert sich die Kennung und das Gerät startet neu.

## 2. Discovery (Home Assistant MQTT-Discovery)

Jedes Modul veröffentlicht seine Entitäten retained unter `homeassistant/<komponente>/<kennung>/config`.

Gemeinsame Regeln:
- **Hersteller:** `xtreme house`.
- **Modell:** Gerätetyp, z. B. `16-Kanal Relais`, `16-Kanal Eingang`.
- **Hauptgerät:** Kennung `<Modul>`, trägt das Firmware-Update (`homeassistant/update/<Modul>_fw/config`).
- **Kanal-Geräte:** je Kanal ein Gerät mit `identifiers = [<Kanal-Kennung>]`.
- **Raum:** `suggested_area` des Kanal-Geräts. Fehlt er, übernimmt er den Raum des Hauptgeräts.
- Nicht mehr benötigte Discovery-Einträge werden mit einer leeren Nachricht gelöscht.

Der Raum steht damit in der Discovery. Eine Abfrage der Konfiguration per HTTP ist für die Integration nicht nötig.

## 3. Kanaltypen

| Typ | Bedeutung | Entitäten |
|---|---|---|
| Schalter | Ausgang ein/aus | `switch` (oder `light`, `fan`, `siren`, `valve`, `lock` je Gewerk) |
| Rollladen | zwei Ausgänge Auf/Zu | `cover` auf `<Modul>_rlNN` |
| Taster | Eingang mit Tastenmustern | `binary_sensor` für den Zustand, `event` je Muster |

## 4. Befehle und Zustände

| Topic | Richtung | Payload | Retained |
|---|---|---|---|
| `<Modul>/chNN/set` | HA → Gerät | `ON` / `OFF` | nein |
| `<Modul>/chNN/state` | Gerät → HA | `ON` / `OFF` | ja |
| `<Modul>/rlNN/set` | HA → Gerät | `OPEN` / `CLOSE` / `STOP` | nein |
| `<Modul>/rlNN/state` | Gerät → HA | `opening` / `closing` / `open` / `closed` / `stopped` | ja |
| `<Modul>/rlNN/position` | Gerät → HA | `0`–`100` | ja |
| `<Modul>/fw/state` | Gerät → HA | JSON `installed_version`, `latest_version`, `release_url`, `ip` | ja |

## 5. Ereignisse (Taster)

Das Gerät meldet Tastenmuster auf zwei Wegen. Beide sind gültig.

**a) Sammel-Topic für Verknüpfungen (Vertrag v1):**
- Topic: `<Modul>/event`
- Payload: JSON `{"ch": 3, "event_type": "single"}`
- `ch` ist die Kanalnummer ohne führende Null (1–16). `event_type` ist `single`, `double`, `triple` oder `long`.
- Nicht retained.

**b) Entitäts-Topic je Muster (für Home-Assistant-Event-Entitäten):**
- Topic: `<Modul>/chNN/event/<muster>`
- Payload: JSON `{"event_type": "<muster>"}`
- Nicht retained. Klartext wird von HA ignoriert.

Ein Taster-Modul sendet immer beide Wege. Die Integration nutzt nur (a).

## 6. Versionen und Update

- `<Modul>/fw/state` alle 60 s, außerdem nach dem Verbinden.
- Felder: `installed_version`, `latest_version`, `release_url`, `ip`. Ohne `ip` kann die Integration Updates nur anzeigen.
- Die Update-Entität stellt die Integration bereit. Sie holt das neueste Release von GitHub und lädt die `.bin` per `POST /api/update?md5=<Prüfsumme>` auf das Modul (200 = angenommen, 500 = abgelehnt, 503 = beschäftigt).

## 7. Konfiguration

- Eine Konfiguration liegt im Gerät (EEPROM) und ist über die Weboberfläche bzw. HTTP-API `GET/POST /api/config` lesbar und änderbar.
- Export und Import als verschlüsselte Datei. Das Format trägt eine `version`. Version 2 nutzt Millisekunden für Laufzeiten.
- Zugangsdaten (WLAN, MQTT-Passwort) werden nie unverschlüsselt exportiert und nie in Dokumenten oder Repositories abgelegt.

## 8. Gerätetypen und Firmware-Stand

| Modul | Repo | Stand | Kennung |
|---|---|---|---|
| 16-Kanal Relais | `xtreme-house-16-channel-relay` | 0.1.17 | `relais16` |
| 16-Kanal Eingang (Taster) | `xtreme-house-16-channel-io` | 0.1.8 | `xh16io` |

## 9. Änderungen an diesem Protokoll

- Neue Gerätetypen fügen sich in die Abschnitte 1 bis 4 ein. Neue Ereignistypen bekommen einen neuen Eintrag in Abschnitt 5.
- Ein Feld zu ergänzen ist abwärtskompatibel. Ein Feld umzubenennen oder den Typ zu ändern nicht.
