# Solo X44 · Welche Wartezeiten der E-Dienst hinterlässt

**Bei festem I = 36 verbleiben nach dem vollständigen Zurücksetzen der
E-Uhr nur 0, 36 oder 40 Ticks im Restzähler.** Damit ist unter diesen
Voraussetzungen die bisher gesondert verlangte Untergrenze von 2.470
CPU-Takten bis zur nächsten autonomen COMPA-Auswahl hergeleitet.
Das ist keine Untergrenze für den ersten Dienst nach einer Aktivierung.

Der [Prüfer](solo_auto_cooldown.py) läuft innerhalb der
[Inventur](solo_auto_inventory.py) je X44-Programm. Er dekodiert aus
dem HEX unabhängig von den Textlisten die erreichbaren Schreibstellen
im Vordergrund und in allen Interrupts. Er prüft die Eintrittskanten
und den Inhalt der sechs betreffenden Codebereiche, einschließlich
der beiden identischen Rechenwege für das Zurücksetzen. Die Annahmen
über Registererhalt, r1, gültige Objekte, fremde indirekte Zugriffe und
die Sperre bei jeder Übergabe bleiben bestehen. Die Aussage gilt zwischen
abgeschlossenen Übergaben, nie für die vier Einzelbytes mitten im Schreiben.

## Induktion über die Schreibstellen

Für das Intervall gibt es vier direkte Bytezugriffe ab 0xa976.
Bei einer tatsächlichen Änderung steht der Aufruf von 0x1ec1e vor
einer möglichen Wiederfreigabe und vor der Wiederherstellung von SREG.
Ein unveränderter Wert überspringt dieses Zurücksetzen. In diesem Fall
muss der vorherige Zustand schon zur geprüften Menge gehören.

| Erste Schreibstelle | Wirkung auf die Restwartezeit |
|---|---|
| 0x1ec72 und 0xd9e2 | Die E-Uhr wird gesperrt. Abhängig von Richtung, altem Rest und Freigabe bleiben 36 oder 40. |
| 0x2ee56 | Beim Setzen eines neuen Ziels wird der Rest um höchstens 254 verkürzt. Ein beibehaltenes altes Ziel kann den Rest unverändert lassen. |
| 0xd980 | Ein positiver Rest wird um den kleineren Wert aus Rest und 254 verkürzt. |
| 0xdaa4 | Beim Puls wird das Intervall 36 vollständig für den neuen Vergleich abgezogen. |
| 0xda6e und 0xdad8 | Diese Zweige schreiben null. Der Intervall-Nullzweig wird bei 36 nicht gebraucht. |

Aus der Startmenge {36, 40} folgt durch wiederholte Anwendung aller
Übergänge genau die abgeschlossene Obermenge {0, 36, 40}. Ein fremder
Startrest von 255 würde nach dem Abziehen von 254 den Wert 1 erzeugen.
Das ist die Gegenprobe für einen unzulässigen Einstieg.

## Frühester nächster Vergleich

Der kürzeste Weg im Befehlsgraphen zur Zählerprobe kostet mindestens
101 Takte beim Warten, 137 beim Puls und 119 beim Richtungswechsel.
Die Rechnung lässt den Vektoreintritt weg, setzt die Pulsschleife so
kurz wie möglich an und verwendet für alle Wege die kleinste Grenze 101.
Mit den [Timer0-Bedingungen](solo_tx_balance.md) und Vorteiler 64 ergeben
sich für die beiden möglichen positiven Abstände 37 und 41 bis zur
Gleichheit frühestens 101 + 37 × 64 + 1 = **2.470** und
101 + 41 × 64 + 1 = **2.726** Takte. Für alle 64 Teilphasen wird
die Flagbildung im Folgetick berücksichtigt.

Endet der Dienst mit gesperrtem Vergleich, gibt es bis zur erneuten
Freigabe keinen autonomen Nachfolger. Nach dem erneuten Einschalten
kann ein älterer Vergleich schon beim nächsten Tick fällig werden.
Der [gesonderte Nachweis für eine neue Freigabe](solo_tx_rearm.md)
und die Bedingungen zum rechtzeitigen Löschen des Flags gelten weiter.

Liegt die letzte autonome Auswahl bei TX höchstens 1.072 CPU-Takte
zurück und ist die Kette unverändert, ergibt sich A ≥ 2.470 − 1.072
= 1.398. Erst zusammen mit den passenden Timer1-Grenzen reicht das
für die [fortgesetzte Fahrt](solo_auto.md). Die tatsächliche Vorgeschichte
an jedem Einstieg ist damit weiterhin zu prüfen. Die elf Gegenproben
je Programm verändern unter anderem Konstanten, Speicheradressen,
Einsprünge und den Rücksetzaufruf. Es gilt `releaseProof=False`.
