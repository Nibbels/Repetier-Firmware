# H1 · Gemeinsame bedingte Zeit für den Rest von M400

Nach dem letzten regulären Queue-Abgang bei bereits wartendem
M400 gibt es unter den folgenden Voraussetzungen eine endliche
Grenze bis zum Ausgang des M400-Zweigs bei 0x20910. Der Ansatz
deckt auch eine erneute Sperre eines einzelnen E-Gegenschritts
vor der Richtungswahl ab. Er gilt auf dem gewählten X44-Paar.
Kein Schluss auf einen störungsfreien gesamten Druck.

## Voraussetzungen und Eingaben

* [Normaler M400-Vordergrund](reloc_drain_progress.md), keine
  fremden Besitzer, kein neuer Auftrag oder Ausfall. Timer5 läuft
  unverändert, sein Fortschrittsvergleich läuft bis zum Ausgang
  nicht ab. Diese Annahme wird durch die Rechnung nicht bewiesen.
* [Reguläre Timer1-Bedingungen](reloc_held.md), insbesondere
  Auswahlverzug + 404 kleiner als die alte Vergleichsperiode
  und die dortigen Grenzen für Interruptarbeit und Folgedienste.
  Nach dem letzten Eintrag ist der [Leerlauf](reloc_idle_z.md)
  erreicht, Restauftrag höchstens 3001. Motor bereit, Z-Korrektur
  bei Bedarf aktiv, erreichbar und fahrbar, gültige Phasenuhr.
  Keine fortgesetzt ausfallenden Gutschriften oder mechanischen
  Sperren. Kein neuer Schicht-, Mesh- oder Kalibrierzustand.
* [Reguläre E-Bedienung](reloc_timer.md#compa-für-laufende-e-bedienung),
  gültiger Altzustand und festes I von 36 bis 40. Keine
  Inhibits oder weiteren Buchungen außer der einmaligen
  Vorhaltfreigabe. Bereits gewählte Dienste dürfen abschließen.
* Zähle maximal s = 4 Abschnitte mit konstantem Z-Ziel aus der
  [korrigierten Zielreihe](reloc_drain_variation.md#korrektur-für-eine-noch-laufende-mesh-berechnung).
  Bei Wegfall von Übergängen darf s verkleinert werden, mindestens
  eins. NZ ist die dortige Grenze für die Pulszahl, einschließlich
  der möglichen älteren XYZ-Probe S. Der Beweis setzt keine
  Wartepflicht für einen erst nach M400 übernommenen Lower voraus.

## E-Saldo und mögliche erneute Freigabe

Seien p0 und h0 der signierte Saldo und der Vorhalt bei
Queue-Ende. Bei regulärem Stillstand über den abschließenden
Zweig von finishQueuedSegment mit freigegebenem Advance setzt
updateAdvanceSteps(move,0) bereits vor finishMove den Vorhalt
auf null. Die Rechnung lässt allgemeiner einen gültigen Rest
zu. Bis zur Freigabe kann p0 nur Richtung null abgebaut werden.
Beim Abbuchen von h0 liegt der neue Saldo zwischen p0−h0 und
−h0. Nach der ersten wirksamen Entleerungsfreigabe ist der
Vorhalt null. Alle folgenden E-Pulse laufen Richtung Saldo null.
Daher genügt für deren gemeinsame Zahl über alle Abschnitte

    NE = max(abs(p0-h0), h0) <= 32767.

Das ist die Grenze für die ab Freigabe zusätzlich zu berechnende
Arbeit. Die gesamte Zahl der physischen E-Pulse einschließlich
des früheren Anteils bleibt durch abs(p0)+h0 begrenzt.

Bei noch ausstehender Bewegung kann cancelDrain die Richtungswahl
für einen Gegenschritt wieder verhindern. Sobald das neue Z-Ziel
erreicht ist, setzt der nächste erfolgreiche Wartebesuch bei
offenem Saldo draining_ erneut. Ein bereits scharfes OCIE0A
wird durch wiederholtes drain nicht verschoben. Bei abgeschaltetem
OCIE0A erlaubt draining_ auch den einzelnen Richtungswechsel.
Die Frist für die erste Flanke wird nach jedem Abbruch erneut
voll angesetzt. Die 323 Takte aus der Analyse des geschlossenen
Aufrufs enthalten setLeadSteps und startTimer. Die erneute
Auswertung liefert 3960 Takte bis zur Auswahl ohne EEPROM-Zuschlag
und 3963 mit Zuschlag. Für die Rechnung gelten die höheren Kosten.

## Zusammensetzung in CPU-Takten

Bei festem Ziel nach einer Änderung oder dem letzten Queue-Abgang
kosten die Ausrichtung bis zum nächsten sauberen Timer1-RETI
höchstens 42661 + 42500 und die unbekannte Anfangsgutschrift
weitere 108196. Bei bereits laufendem Timer1 genügt der Rest
dieses Aufrufs. Pro erfolgreichem Z-Schritt genügen 136178.
Schneidet eine Änderung einen begonnenen, noch erfolglosen
Abschnitt ab, berechnen wir zusätzlich die gesamte Frist für
den nächsten Schritt. Das ist höchstens s−1 Mal nötig.

Nach dem letzten nötigen Z-Schritt des Abschnitts genügen
G = 6400512 bis zum nächsten Besuch mit drain oder Ausgang.
Bei fortbestehendem Ziel und offenem Saldo gelten 18530 für
die erste Flanke und 6922 für jede weitere. Bei einer Änderung
nach m Flanken kann schon das Warten auf die nächste begonnen
haben. 18530 + m × 6922 deckt auch diesen Fall ab. Für eine
abschließende Prüfung, Endpunktberechnung und Ausgang bzw.
erneuten Zielwechsel wird noch einmal G angesetzt. Erfolgt
der Schnitt früher, werden unbenutzte Posten trotzdem mitgezählt.
E-Arbeit während des Z-Wartens oder während eines Vordergrundbesuchs
kann den Ansatz nur verkleinern. Die Summe ist damit höchstens

    s × (85161 + 108196 + 2 × G + 18530)
      + (NZ + s - 1) × 136178 + NE × 6922
    = s × 13012911 + (NZ + s - 1) × 136178 + NE × 6922.

Das ist eine grobe Fortschrittsgrenze, kein erwarteter Druckwert.
Beispielsweise genügen bei einer unveränderten Zielhöhe ohne
Z-Rest und mit einem E-Restpuls 13019833 Takte. In den zehn
[beobachteten Enden](reloc_idle_z.md) vergehen bis zum
nachfolgenden M114 insgesamt nur 13058 bis 38320 Takte. Sie
enthalten keinen Z-Restpuls und ersetzen keine Prüfung eines
erneuten Widerrufs auf realen AVR-Zeitachsen.

## Prüfung und offener Anteil

Der [Prüfer](reloc_drain_bound.py) führt die Timer5- und
Leerlaufprüfungen einschließlich der zehn Enden erneut aus.
Er liest aus dem CI-Bericht beide Vordergrundvarianten und die
geschlossenen Aufrufe, ruft die vorhandene COMPA-Rechnung auf
und prüft zusätzlich 1380479 Saldenpräfixe, 55340 kurze Z-Pfade
und 4680 Aufteilungen der E-Pulse. Die endlichen Mengen sind
Gegenproben zu den obigen Ungleichungen. Keine künstliche
Zusammensetzung als tatsächlich gefahrene Bewegung ausgeben.

```sh
python3 -B parallel/a/reloc_drain_bound.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$PILOT_RAW" "$NATIVE_RAW" "$V2_CLOCK"
```

SHA-256 der Ausgabe mit LF
`2fd235bb19f27efe16b83c827a5eafb331d10bdcb1cc1142226be29d57da7321`.
Bei fehlendem M400 fehlt dessen Freigabe. Eine beliebig lange
Hostpause ohne weitere ausführbare E-Anforderung hat hier keine
entsprechende Frist. Für H1/H2 sind die tatsächlichen
Übergänge bis zum betrachteten Schnitt und die Voraussetzungen
zu Timer1, Sender, Ablauf der Schutzfristen und Unterbrechungen
in der jeweiligen gemeinsamen Vorgeschichte nachzuweisen.
