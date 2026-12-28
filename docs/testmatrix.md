# xtreme house Testmatrix

100 Testfälle für das Zusammenspiel von Eingang, Relais, Dimmer und der Home-Assistant-Integration. Getestet wurde in einem Laboraufbau ohne angeschlossene Verbraucher.

**Stand 28.12.2026:** 99 von 100 Fällen mit simulierten Tastendrücken bestanden, 99 von 100 zusätzlich mit echten Tastern. Alle gefundenen Fehler der Module und der Integration sind behoben. Offen sind einzelne Aussetzer von Home Assistant in der Testumgebung (letzte Zeile unter „Gefundene Fehler“).

| Modul | Stand am Ende der Tests |
|---|---|
| Integration | 0.1.42 |
| 16-Kanal Eingang | 0.1.33 |
| 16-Kanal Relais | 0.1.35 |
| DC-Dimmer | 0.2.22 |

Die Tests liefen während der Entwicklung, einzelne Fälle deshalb mit früheren Versionen. Die 25 Fälle vom 28.12.2026 liefen mit Integration 0.1.56, Eingang 0.1.37, Relais 0.1.42 und DC-Dimmer 0.2.29.

- [Gesten](#gesten)
- [Belegung](#belegung)
- [Testfälle](#testfälle)
- [Gefundene Fehler](#gefundene-fehler)

## Gesten

| Geste | Erkennung |
|---|---|
| doppel, dreifach | Pause zwischen den Klicks unter 0,4 s |
| lang | ab 0,8 s |
| kombi | beide Taster innerhalb von 0,3 s, kurz drücken |

## Belegung

K1 bis K16 sind die Kanäle des Eingangsmoduls.

| Taster | Name am Eingang | einzel | doppel | dreifach | lang |
|---|---|---|---|---|---|
| K1 | Rollladen 1 | Rollladen 1 auf | Alle Rollläden auf | Alle Rollläden zu | Rollladen 1 fahren, solange gehalten |
| K2 | Rollladen 1 zu | Rollladen 1 zu |  |  |  |
| K3 | Garage Auf | Garagentor umschalten / stopp | Garagentor auf | Garagentor zu | Garagentor zu, solange gehalten |
| K4 | Garage Zu | Garagentor stopp |  |  |  |
| K5 | Leinw Auf | Leinwand auf | Leinwand zu | Leinwand stopp | Leinwand fahren, solange gehalten |
| K6 | Leinw Zu | Leinwand zu |  |  |  |
| K7 | E-Heizung | E-Heizung umschalten | Steckdose + Pumpe an | Steckdose + Pumpe aus | Lautsprecher + Subwoofer umschalten |
| K8 | Ventilator | Ventilator umschalten |  |  |  |
| K9 | Steckdose | Testlampe 1 umschalten | Testlampe 1 100 % / aus | Testlampe 1 10-%-Schritt | Testlampe 1 dimmen (Richtung automatisch) |
| K10 | Pumpe | Testlampe 2 an | Testlampe 2 aus | Testlampe 2 10-%-Schritt | Testlampe 2 heller |
| K11 | Ventil | Testlampe 3 umschalten | Testlampe 3 an |  | Testlampe 3 dunkler |
| K12 | Sirene | Testlampe 4 100 % / aus | Testlampe 4 10-%-Schritt | Testlampe 4 aus | Testlampe 4 dimmen (Richtung automatisch) |
| K13 | Lautsprech | Testlampe 5 + 6 umschalten | Testlampe 5 + 6 100 % / aus | Testlampe 5 + 6 10-%-Schritt | Testlampe 5 + 6 dimmen |
| K14 | Subwoofer | Testlampe 7 umschalten |  |  |  |
| K15 | Summer | Testlampe 8 + Lautsprecher umschalten | Testlampe 8 + Lautsprecher an | Testlampe 8 + Lautsprecher aus | Summer 3 s |
| K16 | Tuer | Testlampe 1 bis 8 100 % / aus | Alle Lampen + 6 Relais an | Alle Lampen + 6 Relais aus | Tür entriegeln |

| Kombi | Aktion |
|---|---|
| K1 + K2 | Alle Rollläden stopp |
| K3 + K4 | Ventil auf |
| K5 + K6 | Ventil zu |
| K7 + K8 | Sirene umschalten |
| K8 + K9 | Ventilator + Testlampe 1 an |
| K11 + K12 | Tür verriegeln |
| K15 + K16 | Summer 3 s |

## Testfälle

- **Simuliert:** Tastendruck über die Weboberfläche des Eingangs ausgelöst.
- **Echte Taster:** am verdrahteten Taster gedrückt. Ein leeres Feld heißt, dass dieser Fall genau so noch nicht mit echten Tastern geprüft wurde.

| Nr | Taster | Geste | Vorher | Erwartung | Simuliert | Echte Taster | Notiz |
|---|---|---|---|---|---|---|---|
| 1 | K1 | einzel | Rollladen 1 zu | Rollladen 1 fährt auf | OK | OK |  |
| 2 | K1 | einzel | Rollladen 1 fährt zu | Richtung wechselt, fährt auf | OK | OK |  |
| 3 | K1 | einzel | Rollladen 1 ganz auf | Nichts passiert | OK | OK | Behoben mit Relais-Firmware 0.1.34, nachgetestet am 23.12.2026 |
| 4 | K1 | lang | Rollladen 1 zu | Fährt auf, solange gedrückt. Loslassen stoppt | OK | OK |  |
| 5 | K1 | lang | Rollladen 1 steht dazwischen | Fährt zu, solange gedrückt. Loslassen stoppt | OK | OK |  |
| 6 | K1 | doppel | Alle drei Rollläden zu | Rollladen 1, Garagentor und Leinwand fahren gemeinsam auf | OK | OK |  |
| 7 | K1 | dreifach | Alle drei offen | Alle drei fahren gemeinsam zu | OK | OK |  |
| 8 | K2 | einzel | Rollladen 1 offen | Rollladen 1 fährt zu | OK | OK |  |
| 9 | K2 | einzel | Rollladen 1 fährt auf | Richtung wechselt, fährt zu | OK | OK |  |
| 10 | K3 | einzel | Garagentor zu | Garagentor fährt auf | OK | OK |  |
| 11 | K3 | einzel | Garagentor fährt | Garagentor stoppt | OK | OK |  |
| 12 | K3 | einzel | Garagentor ganz auf | Garagentor fährt zu | OK | OK |  |
| 13 | K3 | doppel | Garagentor zu | Garagentor fährt ganz auf | OK | OK |  |
| 14 | K3 | dreifach | Garagentor offen | Garagentor fährt ganz zu | OK | OK |  |
| 15 | K3 | lang | Garagentor offen | Fährt zu, solange gedrückt. Loslassen stoppt | OK | OK |  |
| 16 | K3 | lang bis zum Ende | Garagentor offen | Fährt zu und bleibt bei 0 % stehen | OK | OK |  |
| 17 | K4 | einzel | Garagentor fährt | Garagentor stoppt | OK | OK |  |
| 18 | K4 | einzel | Garagentor steht | Nichts passiert | OK | OK |  |
| 19 | K5 | einzel | Leinwand zu | Leinwand fährt auf | OK | OK |  |
| 20 | K5 | dreifach | Leinwand fährt | Leinwand stoppt | OK | OK |  |
| 21 | K5 | doppel | Leinwand offen | Leinwand fährt zu | OK | OK |  |
| 22 | K5 | lang | Leinwand zu | Fährt auf, solange gedrückt. Loslassen stoppt | OK | OK |  |
| 23 | K6 | einzel | Leinwand offen | Leinwand fährt zu | OK | OK |  |
| 24 | K7 | einzel, 2 Mal nacheinander | E-Heizung aus | E-Heizung an, dann wieder aus | OK | OK |  |
| 25 | K7 | doppel | Steckdose und Pumpe aus | Beide an | OK | OK |  |
| 26 | K7 | doppel | Steckdose und Pumpe an | Beide bleiben an | OK | OK |  |
| 27 | K7 | dreifach | Steckdose und Pumpe an | Beide aus | OK | OK |  |
| 28 | K7 | lang | Lautsprecher und Subwoofer aus | Beide schalten um, schon beim Halten nach 0,8 s | OK | OK | Im Vortest wurde nur der Subwoofer geprüft |
| 29 | K8 | einzel, 2 Mal nacheinander | Ventilator aus | Ventilator an, dann wieder aus | OK | OK |  |
| 30 | K8 | lang gedrückt | Ventilator aus | Zählt wie einzel: schaltet beim Loslassen um | OK | OK |  |
| 31 | K9 | einzel, 2 Mal nacheinander | Testlampe 1 aus | An mit letzter Helligkeit, dann aus | OK | OK |  |
| 32 | K9 | doppel | Testlampe 1 aus | An mit 100 % | OK | OK |  |
| 33 | K9 | doppel | Testlampe 1 an | Aus | OK | OK |  |
| 34 | K9 | dreifach | Testlampe 1 aus | An mit 10 % | OK | OK |  |
| 35 | K9 | dreifach | Testlampe 1 unter 50 % | 10 % heller | OK | OK |  |
| 36 | K9 | dreifach | Testlampe 1 ab 50 % | 10 % dunkler | OK | OK |  |
| 37 | K9 | lang | Testlampe 1 unter 50 % | Wird heller, Loslassen stoppt | OK | OK |  |
| 38 | K9 | sehr lang (14 s) | Testlampe 1 bei 10 % | Wird heller, auch über 50 % hinaus. Loslassen stoppt | OK | OK | Erwartung angepasst: Seit Integration 0.1.40 bleibt die Richtung bis zum Loslassen, vorher blieb die Lampe bei 50 % stehen. Am 28.12.2026 von 10 auf 86 % gedimmt |
| 39 | K10 | einzel, 2 Mal nacheinander | Testlampe 2 aus | An, bleibt beim zweiten Mal an | OK | OK |  |
| 40 | K10 | doppel, 2 Mal nacheinander | Testlampe 2 an | Aus, bleibt beim zweiten Mal aus | OK | OK |  |
| 41 | K10 | dreifach | Testlampe 2 unter 50 % | 10 % heller | OK | OK |  |
| 42 | K10 | lang | Testlampe 2 an | Wird nur heller, höchstens 100 % | OK | OK |  |
| 43 | K11 | einzel | Testlampe 3 an | Aus | OK | OK |  |
| 44 | K11 | doppel | Testlampe 3 aus | An | OK | OK |  |
| 45 | K11 | dreifach | beliebig | Nichts passiert (nicht belegt) | OK | OK |  |
| 46 | K11 | lang | Testlampe 3 an | Wird nur dunkler | OK | OK |  |
| 47 | K11 | lang bis zum Ende | Testlampe 3 an | Dimmt bis aus | OK | OK |  |
| 48 | K11 | lang | Testlampe 3 aus | Bleibt aus | OK | OK |  |
| 49 | K12 | einzel | Testlampe 4 aus | An mit 100 % | OK | OK |  |
| 50 | K12 | einzel | Testlampe 4 an | Aus | OK | OK |  |
| 51 | K12 | doppel | Testlampe 4 bei 100 % | 90 % | OK | OK |  |
| 52 | K12 | dreifach | Testlampe 4 an | Aus | OK | OK |  |
| 53 | K12 | lang | Testlampe 4 über 50 % | Wird dunkler, auch unter 50 %. Loslassen stoppt | OK | OK | Erwartung angepasst: Seit Integration 0.1.40 bleibt die Richtung bis zum Loslassen, vorher blieb die Lampe bei 50 % stehen |
| 54 | K13 | einzel | Testlampe 5 und 6 an | Beide aus | OK | OK |  |
| 55 | K13 | doppel | Testlampe 5 und 6 aus | Beide 100 % | OK | OK |  |
| 56 | K13 | dreifach | Testlampe 5 und 6 bei 100 % | Beide 90 % | OK | OK |  |
| 57 | K13 | lang | Testlampe 5 und 6 bei 90 % | Beide werden gleichzeitig dunkler | OK | OK | Behoben mit Integration 0.1.38, nachgetestet am 23.12.2026 |
| 58 | K14 | einzel, 2 Mal nacheinander | Testlampe 7 aus | An, dann aus | OK | OK |  |
| 59 | K14 | drücken und halten | Testlampe 7 aus | Schaltet sofort beim Drücken, nicht erst beim Loslassen | OK | OK |  |
| 60 | K14 | doppel | Testlampe 7 aus | An und gleich wieder aus (nur einzel belegt) | OK | OK |  |
| 61 | K15 | einzel, 2 Mal nacheinander | Testlampe 8 und Lautsprecher aus | Beide an, dann beide aus | OK | OK | Dimmer und Relais mit einem Taster |
| 62 | K15 | einzel | Nur Testlampe 8 an | Lampe geht aus, Lautsprecher geht an (jeder schaltet für sich um) | OK | OK |  |
| 63 | K15 | doppel | Beide aus | Beide an | OK | OK |  |
| 64 | K15 | dreifach | Beide an | Beide aus | OK | OK |  |
| 65 | K15 | lang | Summer aus | Summer 3 s an, fällt von selbst ab | OK | OK |  |
| 66 | K16 | einzel, 2 Mal nacheinander | Testlampe 1 bis 8 aus | Alle 8 auf 100 %, dann alle aus | OK | OK |  |
| 67 | K16 | einzel | Nur ein Teil der Lampen an | Jede schaltet für sich um: an wird aus, aus wird 100 % | OK | OK |  |
| 68 | K16 | doppel | Alles aus | Alle 8 Lampen und 6 Relais an (E-Heizung, Ventilator, Steckdose, Pumpe, Lautsprecher, Subwoofer) | OK | OK |  |
| 69 | K16 | dreifach | Alles an | Alle 8 Lampen und 6 Relais aus | OK | OK |  |
| 70 | K16 | lang | Tür verriegelt | Tür entriegelt und bleibt entriegelt | OK | OK |  |
| 71 | K1 + K2 | kombi | Rollläden fahren | Alle drei Rollläden stoppen | OK | OK | Mit echten Tastern geprüft: alle drei stoppten während der Fahrt |
| 72 | K3 + K4 | kombi | Ventil zu | Ventil öffnet, Garagentor bleibt stehen | OK | OK |  |
| 73 | K5 + K6 | kombi | Ventil offen | Ventil schließt, Leinwand bleibt stehen | OK | OK |  |
| 74 | K7 + K8 | kombi, 2 Mal nacheinander | Sirene aus | Sirene an, dann aus. E-Heizung und Ventilator bleiben, wie sie sind | OK | OK | Behoben mit Relais-Firmware 0.1.33, nachgetestet am 23.12.2026 |
| 75 | K8 + K9 | kombi | Ventilator und Testlampe 1 aus | Beide an | OK | OK | Dimmer und Relais |
| 76 | K11 + K12 | kombi | Tür entriegelt | Tür verriegelt, Testlampe 3 und 4 bleiben aus | OK | OK |  |
| 77 | K15 + K16 | kombi | Summer aus | Summer 3 s an, sonst schaltet nichts | OK | OK |  |
| 78 | K9 + K10 | kombi, kurz | Lampen aus | Nichts passiert (nicht belegt) | OK | OK |  |
| 79 | K5 + K6 | kombi, über 1 s gehalten | Leinwand offen | Nur das Ventil schaltet, Leinwand bleibt stehen | OK | OK | Behoben mit Integration 0.1.38, nachgetestet am 23.12.2026 |
| 80 | K9 + K10 | über 1 s zusammen gehalten | Lampen aus | Lampen bleiben aus | OK | OK | Behoben mit Integration 0.1.38, nachgetestet am 23.12.2026 |
| 81 | K8, dann K9 | mit 1 s Abstand | Beide aus | Zählt als zwei einzelne Drücke: Ventilator und Testlampe 1 an | OK | OK |  |
| 82 | K9 | 2 Klicks mit 1 s Pause | Testlampe 1 aus | Zählt als 2 Mal einzel: an, dann aus | OK | OK |  |
| 83 | K9 | 4 schnelle Klicks | Testlampe 1 aus | Zählt wie dreifach | OK | OK |  |
| 84 | K9 | ca. 0,7 s halten | Testlampe 1 aus | Dimmt kurz an und schaltet beim Loslassen zusätzlich um (Grenze zu lang: 0,8 s) | OK |  | Grenzfall: im Vortest war die Lampe danach aus. Mit echtem Taster nicht geprüft, 0,7 s lassen sich von Hand nicht zuverlässig treffen |
| 85 | K3 und K5 | nacheinander, beide fahren | Garagentor und Leinwand zu | Beide fahren unabhängig | OK | OK |  |
| 86 | K9 und K10 | nacheinander lang halten | Beide Lampen an | Beide dimmen gleichzeitig und unabhängig | OK | OK |  |
| 87 | Home Assistant | Rollladen 1 in der App auf, dann K2 | Rollladen 1 zu | K2 übernimmt, Rollladen 1 fährt zu | OK | OK |  |
| 88 | Home Assistant | Testlampe 1 in der App auf 30 %, dann K9 dreifach | beliebig | 40 % | OK | OK |  |
| 89 | Web-Oberfläche Relais | E-Heizung dort an, dann K7 einzel | E-Heizung aus | E-Heizung geht aus, Home Assistant zeigt beide Wechsel | OK | OK |  |
| 90 | Web-Oberfläche Dimmer | Testlampe 1 dort an, dann K9 einzel | Testlampe 1 aus | Lampe geht aus, Home Assistant zeigt beide Wechsel | OK | OK |  |
| 91 | Echter Taster | jede Geste an einem verdrahteten Eingang | beliebig | Wie im Test über die Weboberfläche | nicht getestet | OK | Am 23.12.2026 mit echten Tastern geprüft: alle 16 Taster mit jeder belegten Geste und alle 7 Kombis |
| 92 | Eingang neu starten | danach K9 einzel, doppel, dreifach, lang | beliebig | Alles geht wieder, beim Start schaltet nichts von selbst | OK | OK | Wieder verbunden nach 18 s. Dreifach einmal nicht erkannt, 4 Wiederholungen OK |
| 93 | Relais neu starten | während Rollladen 1 fährt | Rollladen 1 fährt | Fahrt endet, Position bleibt nach dem Start erhalten | OK | OK | Position nach dem Start 37 %, Relais aus. Mit Firmware 0.1.42 erneut geprüft: Position 33 % bleibt, in Home Assistant nach rund 15 s wieder da |
| 94 | Dimmer neu starten | danach K9 einzel | Testlampe 1 an | Lampe lässt sich wieder schalten | OK | OK | Wieder verbunden nach 7 s |
| 95 | Home Assistant neu starten | danach K1, K7, K9, Kombi 3+4 | beliebig | Alles geht wieder, beim Start schaltet nichts von selbst | OK | OK | Beim Neustart um 12:40 Uhr geprüft: nichts schaltete von selbst. Am 28.12.2026 mit HA 2026.12.3 erneut geprüft, alle vier Eingaben gingen |
| 96 | MQTT-Broker neu starten | danach K1, K7, K9, Kombi 3+4 | beliebig | Alle Module verbinden sich neu, alles geht wieder | OK | OK | Behoben mit Integration 0.1.39, nachgetestet: nichts löste aus, alle Module nach 8 s verbunden. Am 28.12.2026 erneut geprüft: alle Module nach rund 10 s verbunden, alle vier Eingaben gingen |
| 97 | Relais stromlos | K7 einzel drücken | beliebig | Home Assistant zeigt die Relais als nicht verfügbar, Dimmer gehen weiter | OK | OK | Behoben mit Relais 0.1.34 und Eingang 0.1.31. Ausfall über falschen MQTT-Port nachgestellt, Anzeige nach rund 22 s. Am 28.12.2026 mit echtem Stromausfall geprüft, K7 wird später nicht nachgeholt |
| 98 | Taster beim Loslassen stromlos | K1 lang halten, dabei Eingang ausschalten | Rollladen 1 zu | Rollladen stoppt spätestens nach 60 s oder am Ende der Laufzeit | OK | OK | Nachgestellt mit 63 s Halten. Ein Dimmvorgang endet auch, wenn der Eingang ausfällt. Am 28.12.2026 mit echtem Stromausfall geprüft: Fahrt endete nach 19 s |
| 99 | Update-Prüfung | während der Prüfung am Eingang K9 drücken | beliebig | Der Druck geht verloren (Prüfung dauert ca. 6 s), danach geht alles | OK | OK | Mit früherer Firmware und Belegung getestet. Seit Eingang 0.1.32 gehen dabei keine Klicks mehr verloren. Am 28.12.2026 mit Eingang 0.1.37: Druck 5 s nach Beginn der Prüfung kam an |
| 100 | Zum Schluss | K16 dreifach, dann K1 dreifach, dann Kombi 11 + 12 | beliebig | Alles aus, alle Rollläden zu, Tür verriegelt | OK | OK | Am 28.12.2026 geprüft |

## Gefundene Fehler

| Fehler | Test Nr | Ursache | Behebung in | Stand |
|---|---|---|---|---|
| Sirene lässt sich aus Home Assistant nicht schalten | 74 | Home Assistant schickt den Befehl als JSON, die Relais-Firmware versteht nur ON und OFF | Relais-Firmware | Behoben in 0.1.33 |
| Zwei Lampen an einem Taster: lang dimmt nur die erste | 57 | Die Automation dimmt die Lampen nacheinander statt gleichzeitig | Integration | Behoben in 0.1.38 |
| Zwei Taster zu lang zusammen gehalten: Rollladen fährt oder Lampe dimmt mit | 79, 80 | Das Halten startet nach 0,5 s, ohne den zweiten Taster zu beachten | Integration | Behoben in 0.1.38 |
| Ventil mit der Aktion umschalten tut nichts | nicht belegt | Für Ventile ist Umschalten nicht hinterlegt. Deshalb nutzt die Belegung an und aus | Integration | Behoben in 0.1.38 |
| Nach einem Broker-Neustart lösen Taster von selbst aus: 10 Abläufe, Rollladen 1, Leinwand und E-Heizung schalteten | 96 | Die Ereignisse der Taster kommen von „nicht verfügbar“ zurück, die Automation wertet das als Tastendruck | Integration | Behoben in Integration 0.1.39 |
| Home Assistant zeigt ein ausgefallenes Relais- oder Eingangsmodul nicht als nicht verfügbar | 97 | Die Firmware meldet ihre Verfügbarkeit nicht, der Dimmer tut es | Relais- und Eingangs-Firmware | Behoben in Relais 0.1.34 und Eingang 0.1.31 |
| Auf bei ganz offenem Rollladen schaltet das Relais noch einmal für die ganze Laufzeit | 3 | Die Firmware startet die Fahrt, ohne die Endlage zu prüfen. Der Motor steht dabei am Endschalter | Relais-Firmware | Behoben in Relais 0.1.34 |
| Während der Update-Prüfung gehen Klicks am Eingang verloren, aus dreifach wird zum Beispiel doppelt | nicht belegt | Die Verschlüsselung blockiert das Programm bis zu 0,7 s am Stück, solange werden keine Taster gelesen | Eingangs-Firmware | Behoben in Eingang 0.1.32 |
| Halten zum Dimmen wirkt nicht, wenn es ganz in die Update-Prüfung des Eingangs fällt | nicht belegt | Gedrückt und losgelassen kommen erst nach der Prüfung an, fast gleichzeitig. Fürs Dimmen bleibt keine Zeit | Eingangs-Firmware | Behoben in Eingang 0.1.33 |
| Dimmen durch Halten kommt nicht über die 50-%-Marke hinaus, die Helligkeit pendelt dort zwischen 47 und 50 % | nicht belegt | Die Automation entscheidet die Richtung bei jedem Schritt neu: unter 50 % heller, darüber dunkler | Integration | Behoben in Integration 0.1.40 |
| Dimmen durch Halten ist mal schneller, mal langsamer | nicht belegt | Home Assistant schickte jeden Dimmschritt einzeln. Stockt es, fallen Schritte aus | Integration | Behoben in Integration 0.1.41 |
| Taster zwischen 0,5 und 0,8 s gehalten: Lampe dimmt kurz und schaltet dann um | nicht belegt | Die Automation beginnt nach 0,5 s mit dem Dimmen, der Eingang wertet bis 0,8 s noch als einfachen Klick | Integration | Behoben in Integration 0.1.42 |
| Rollladen kurz nach dem Losfahren gestoppt: Home Assistant zeigt „geschlossen“ statt „offen“ | nicht belegt | Das Relaismodul meldete den Zustand vor der neuen Position | Relais-Firmware | Behoben in Relais 0.1.35 |
| Tastendruck wirkt in Lastphasen verspätet, einmal bis etwa 20 s | nicht belegt | Der Name einer Anzeige in Home Assistant wechselte etwa alle 25 s. Jedes Mal schrieb Home Assistant die ganze Entitätsliste neu | Home Assistant der Testumgebung, nicht xtreme house | Teilweise behoben am 23.12.2026. Zwei weitere Ursachen gefunden, noch offen: Eine andere Integration hält Home Assistant alle 30 min für rund 25 s an, und zeitweise ist der Arbeitsspeicher voll |

## IR Bridge

Zusätzlich zu den 100 Testfällen, mit Integration 0.1.48 und IR-Bridge-Firmware 0.1.0.

| Test | Erwartet | Ergebnis |
| --- | --- | --- |
| Taste der Fernbedienung einzeln (Bambu Lampe Rot), Ziel Testlampe 1, Aktion `full` | Lampe geht an, beim nächsten Druck aus | OK am 26.12.2026, vier Drücke mit echter Fernbedienung |
| Taste der Fernbedienung lang (Bambu Lampe Grün), Ziel Testlampe 1, Aktion `dim_auto` | Lampe dimmt, solange die Taste gehalten wird, und bleibt beim Loslassen stehen | OK am 26.12.2026 mit echter Fernbedienung |
| Taster am Eingangsmodul sendet einen IR-Befehl | Gerät reagiert auf den Befehl | nicht getestet |
