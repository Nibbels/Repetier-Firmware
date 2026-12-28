# Solo X44 · Welche Kalibrierung die Z-Warteschwelle belegt

**Ab 60 gespeicherten Schritten pro Millimeter auf Z ist die
Warteschwelle mindestens 15.** Die Werkseinstellung des X44 aus
Arduino #2995 liefert 1.280 Schritte/mm und damit 320 Schritte.
Ein gültiger EEPROM-Inhalt kann auch darunter liegen. Im Hosttest
akzeptiert die echte EEPROM-Sitzung beispielsweise 59 Schritte/mm,
also nur 14 Warteschritte. Der Wert bleibt bei einem normalen Neustart
erhalten. Er ist ein Testfall und keine Empfehlung zur Kalibrierung.

## Nachweis an einem konkreten Gerät

Für den [bedingten Timer1-Fall](solo_auto_reentry.md) genügt eine
erfolgreich geladene und bis zum Druck unveränderte Z-Kalibrierung.
Bei bekanntem Werkszustand ist die Bedingung erfüllt. Andernfalls kann
man vor dem Druck im Leerlauf die vorhandene Einstellung mit `M205`
auslesen. Entscheidend ist bei diesem Build nur das Feld 2088, zum
Beispiel die folgende Zeile für den Werkswert.

```text
EPR:3 2088 1280.0000 Z [steps/mm]
```

Der [Prüfer](solo_auto_zlimit.py) erkennt eine einzelne unveränderte
Zeile im Rohprotokoll. Ab einer Anzeige von **60.0001** genügt die
Genauigkeit bei regulären, gültigen Einstellungen. Eine Anzeige von
`60.0000` bleibt offen. Der größte binäre 32-Bit-Wert unter 60 beträgt
59,999996185302734375 und ergibt dieselbe vierstellige Ausgabe wie 60.
Eine vollständige, vertrauenswürdige EEPROM-Auslesung mit exakt 60
würde ebenfalls genügen. Die reine Anzeige trägt diese Aussage nicht.

Der Bericht liest den dauerhaft gespeicherten Wert. Er setzt eine
abgeschlossene, erfolgreiche Übernahme in die laufende Firmware voraus.
Bei einem Einstellungsfehler, einem späteren Laden oder einer Änderung
der Geometrie muss die Zuordnung erneut geprüft werden. Der Prüfer stellt
keine Druckerverbindung her und ändert keine Einstellungen.

## Vom EEPROM bis zum Interrupt

1. `F_ZAXIS_STEPS_PER_MM` liegt als Float an `0x0828`. Die Typprüfung
   lässt für dieses Feld den Drahttyp 3 zu. Das verknüpfte
   `LiveSettings::applyBlock` dekodiert es bei `0x3508c` und schreibt die
   vier Bytes bei `0x35098…0x350a4` nach `0x0491…0x0494`.
2. Der Block wird bei der vollständigen Übernahme am Start und nach
   einem Zurücksetzen geladen. Auch ein zugelassener Geometrieeintrag
   über `M206` veröffentlicht den ganzen geprüften Block. Für diese
   Änderung und ein erneutes Laden im Betrieb verlangen die geprüften
   Wege unter anderem Leerlauf, eine leere Bewegungswarteschlange, keine
   Direktfahrt, kein laufendes Warten auf die Z-Korrektur sowie
   ausgeschaltete Heizungen. `M502` und der Rücksetzweg im Menü benutzen
   denselben Ladeweg.
3. `finishMotion` veröffentlicht die abgeleiteten Grenzen. Die sechs
   direkten Aufrufe von `updateDerivedParameter` im X44 betreffen
   außerdem zwei Startstellen, die Beschleunigungsbefehle M201/M202,
   die Beschleunigung im Menü und den Wechsel der XY-Mikroschritte.
   Diese weiteren Aufrufe verwenden die vorhandene Z-Auflösung erneut.
   Der Mikroschrittwechsel bearbeitet XY oder E. Die Z-Hardware hat 16
   feste Mikroschritte. Daraus allein folgt keine feste EEPROM-Auflösung.
4. Bei `0x27232` wird die Auflösung in r4…r7 geladen. Der Aufruf
   `__fixunssfsi` bei `0x2727c` wandelt den ursprünglichen Wert um.
   Die vorherigen Produkte für Verfahrweg und Überfahrt gehen in andere
   Felder. Für die zulässigen positiven Werte unter 65.536 verschiebt
   der Konverter die 24-Bit-Mantisse um 23 minus den binären Exponenten
   nach rechts. Danach teilen zwei weitere Schiebepaare ganzzahlig
   durch vier. Zwischen CLI und Wiederherstellung von SREG schreiben
   `0x272a4` und `0x272a8` die Schwelle nach `0x0485` und `0x0484`.
   Diese sind im verknüpften Programm die einzigen direkten
   Schreibstellen. Es gelten weiterhin die normalen Annahmen zu
   gültigen Objekten, Zeigern, Stack und Registern.

Damit gilt für die Auflösung s die ganzzahlige Grenze
`floor(floor(s) / 4) >= 15` genau dann, wenn `s >= 60`.
Die EEPROM-Prüfung verlangt für Z unter anderem `s × 5 >= 62` und
`s × 1,3 < 65536` mit der jeweiligen binären Rundung. Bereits der
32-Bit-Wert zu 12,4 besteht mit der sonstigen Werkseinstellung. Die
allgemeine Zeitrechnung muss deshalb auch den Fall unter 15 behalten.

## Reproduktion

```sh
python3 -B -m unittest solo_auto_zlimit_test
python3 -B solo_auto_zlimit.py /pfad/2995.zip
python3 -B solo_auto_zlimit.py /pfad/2995.zip /pfad/m205.txt
```

Zusätzlich zum Python-Prüfumfeld wird ein C++11-Compiler als `c++`
benötigt. Nach Prüfung des Archiv- und ELF-Hashs prüft das Skript die
Schreibstellen, Funktionsaufrufe und die verknüpfte Umrechnung. Im
temporären Verzeichnis übersetzt es den EEPROM-Test mit den 148
Headern aus dem X44-Build. Der Test verwendet RAM als Speicher und
gibt den Geometriezugriff im simulierten Leerlauf frei. Er prüft die
echte Feldzulassung, Blockprüfung, Speicherung und den erneuten
Ladevorgang. Die gerätespezifischen Freigabebedingungen werden anhand
des Codes geprüft. Die 2.049 benachbarten Werte um 60 im Ausgabetest
sind synthetisch. Ohne Geräteprotokoll bleibt `m205SupportsZ15=false`.
`releaseProof=False`.
