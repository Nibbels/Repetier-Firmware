# X44 · Abschließende Freigabe der EEPROM-Einstellungen

Im Arduino-Bild #2995 sind bei der Rückkehr zu `0x1331c` und `0x1331e`
neun bisher offene Paare abgedeckt. Bei TX bis 84 betrifft das 71.604
Paar-Phasen, bei TX bis 74 sind es 71.524. Die Werte gelten jeweils
für die breite und die fortgesetzte Fahrt ab dem
[geprüften Nachlauf](verification.md). Die Varianten überlappen sich.
Der Fehlerpfad `failSettings` hat weitere Aufrufer und bleibt separat.

## Warum der autonome E-Dienst ausbleibt

1. [Der Aufrufernachweis](restore_idle.py) trennt den Startaufruf vor
   der Freigabe von Timer1 vom späteren Zurücksetzen. Im zweiten Fall
   verlangt `idle()` eine leere Queue und eine inaktive Direktfahrt.
   Beide Lesezugriffe sind einzeln unterbrechbar. Zwischen ihnen
   kann nur ein Interrupt laufen. Der [Schreibstellennachweis](heatwait.py)
   lässt dort keine Erhöhung der Anzahl zu. Beide negativen Tests
   erzwingen die Rückgabe von null.
   Wie in der Bewegungsprüfung gelten gültiger Queue-Zustand einschließlich
   leerem aktuellen Platz bei Zähler null, Objektgrenzen für indirekte
   Zugriffe, AVR-Aufrufkonvention und unbeschädigter Stack.
2. [Die Interruptprüfung](fgwait.py) hält diesen Zustand für alle acht
   Vektoren aufrecht. Im Vordergrund ist bis zum Verlassen der Laderoutine
   keine Publikation erreichbar. Beim Abbruch einer bereits inaktiven
   Direktfahrt wird der Zustandswert nicht geschrieben.
3. Ein gesetzter Fehlerstatus bleibt auf diesen Wegen ungleich null.
   Timer1 erreicht dann keinen der sieben betrachteten Rückkehrorte.
   Auch die mechanische Ausnahme benötigt eine aktive Direktfahrt.
   Bei einer betrachteten Unterbrechung müssen daher die drei vorherigen
   Motorprüfungen erfolgreich gewesen sein.
4. Die Abschaltung setzt Sperrbit 2 bei `0x1ec90` und löscht OCIE0A bei
   `0x1ec6e`. Bis einschließlich der sieben benötigten Öffnungen kann
   die Sperre weder im Vordergrund noch durch Timer1 aufgehoben werden.
   Das gilt auch beim Anpassen des E-Intervalls bei `0xa998`. Ein
   altes Vergleichsflag allein kann keinen COMPA-Aufruf auslösen.

Die Zustandsrechnung und die unabhängigen 210 Reihenfolgen behalten die
Kosten von Timer1, COMPB, Überlauf und RX vollständig bei. Nur die Zahl
der möglichen COMPA-Auswahlen sinkt auf null. Die Rechnung endet an der
ersten Lücke im RX-Dienst. Sie gilt unter den bisherigen Voraussetzungen
für die 10.196 gemeinsamen Phasen und ist keine Freigabe des Druckbetriebs.

```sh
python3 -B joint/restore_idle.py "$W/source" "$W/2995.zip"
```
