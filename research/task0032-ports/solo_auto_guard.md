# Solo X44 · Menü für die manuelle Bewegung

Der [Prüfer](solo_auto_guard.py) schließt drei weitere Paare des
unveränderten Arduino-Bildes #2995. Es sind `0xec24 × 0x1e712`,
`0xec26 × 0x1e710` und `0xec26 × 0x1e712`. Ohne zusätzliche zeitliche
Einschränkung von COMPA entfallen damit je 30.588 Kombinationen aus
Paar und Timerphase. Das gilt bei TX bis 84 und 74, jeweils breit und
bei fortgesetzter Fahrt, auch in der gesonderten Rechnung für die
Z-Schwelle ab 15. Bei COMPA ab 1.450 oder 2.531 bleiben die Masken gleich.

## Wann die Beobachtung einer manuellen E-Fahrt aktiv sein kann

`Printer::pause` beginnt im BSS bei `0x0a6a`. Die Phasennummer steht
am Anfang, die laufende Bedienung bei `0x0a6c` und die Beobachtung bei
`0x0a9b`. Im regulär initialisierten Programm ist die Beobachtung
anfangs aus. Für eine aktive Beobachtung betrachten wir die letzte
Veröffentlichung bei `0x14eb4`. Noch vor dem nächsten Aufruf im
Vordergrund gibt es zwei Möglichkeiten.

- Der Pausenweg setzt die Phase bei `0x14f88` auf 12 oder 13. Alle
  18 direkten Schreibstellen der Phase setzen einen Wert ungleich null.
  Die Rückwärtsprüfung erfasst auch die beiden möglichen Werte in r16
  bei `0x14d34`. Die Rückkehr zur Phase null über
  `PrintPause::cancelLocked` löscht zuerst die Beobachtung bei
  `0x1ec06` und erst danach die Phase bei `0x1ec1a`.
- Die andere Fortsetzung setzt bei `0x14ec6` die laufende Bedienung
  auf eins. Der Prüfer folgt den beiden anschließenden Aufrufen
  einschließlich ihrer Unteraufrufe und möglicher erneuter Bedienung.
  Bei gesetztem Byte überspringt `0x333ae` die Bedienung und deren
  Freigabe. Bis zu einer weiteren Veröffentlichung ist damit keine
  der beiden Freigabestellen aus den Aufrufen erreichbar. Bei der
  eigenen Rückkehr prüft `0x14eec` das Beobachtungsbyte. Ist es noch
  gesetzt, löscht es `0x14f72` vor der Freigabe bei `0x14f78`.

Daraus folgt für den nächsten Aufruf der Menüprüfung bei aktiver
Beobachtung, dass mindestens eines der beiden anderen Bytes gesetzt ist.
Das gilt auch bei verschachtelten Aufrufen. Eine spätere Veröffentlichung
beginnt dieselbe Fallunterscheidung erneut.

## Zulassung und Warteweg

Vor `0x1e710` muss `canStartPanelJog` erfolgreich zurückgekehrt sein.
Der Aufruf und seine Unteraufrufe schreiben keines der drei Bytes.
Der Erfolgsweg bei `0x20aca` verlangt Phase 6 oder 7. Auf dem langen
[Warteweg](solo_tx_cmp_wait.md) hat der unterbrechende Timer1 jedoch
bei `0xe8ba` Phase null gelesen. Bis zu diesem Lesen schreibt der Vordergrund
die Phase nicht. Die [geprüften Interrupts](solo_tx_fg_state.md) können
die Phase lediglich auf eins oder zwei setzen. Der übrige Erfolgsweg verlangt bei
`0x20ae4` sowohl Phase null als auch eine freie Bedienung. Folglich
war die Beobachtung aus. Nur der Vordergrund kann sie veröffentlichen,
und bis zum erneuten Lesen bei `0x1e78a` liegt keine Veröffentlichung.

Damit springt der Test bei `0x1e790` nach `0x1e7fa`. Der Prüfer zählt
ab CLI einschließlich der Wiederherstellung von SREG und des ersten
nachfolgenden Befehls. Die ersten beiden Öffnungen liegen spätestens
nach 75 und 76 eigenen Takten statt nach 126 und 127. Beginnt die
Fortsetzung beim vorausgehenden IN, kommt eine Öffnung nach einem
Takt hinzu. Die übrigen Spalten behalten die bisherigen Werte.

Der getrennte Weg über `0xebf0` behält alle alten Vordergrundkosten
und die Grenze von 522 Takten ab `0xec26`. Für den langen Weg gelten
die vollen 625 Takte. Bei `0xec24` kommt in beiden Fällen ein NOP mit
eigener Öffnung hinzu. Jede in mindestens einer Alternative offene
Timerphase bleibt erhalten.

## Prüfung und Grenzen

`solo_auto_guard.prepare(archive, root)` vergleicht Archiv und ELF,
verfolgt den Vordergrund ab main und prüft acht veränderte Operanden
als Gegenproben. Auf die Argumentliste des bisherigen Prüflaufs wird
anschließend `proof.refine(case)` angewendet. Es gelten die bisherigen
Voraussetzungen für den regulären Warteweg, gültige Objekte, Register,
Stapel und indirekte Zugriffe. Insbesondere dürfen fremde Schreibzugriffe
die drei privaten Pausenfelder nicht verändern. Der geprüfte indirekte
Abbruch über Z gehört zum Pausenobjekt. Eine vollständige Prüfung aller
indirekten Zieladressen bleibt getrennt. `releaseProof=False`.
