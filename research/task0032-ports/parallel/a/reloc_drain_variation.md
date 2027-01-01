# H1 · Endliche Restarbeit nach dem letzten Queue-Eintrag

Stand: 01.01.2027, RF2000-X44 Solo, ausgewähltes Firmwarebild
64cd6eefc3847c3d96bcda732c37d0db136f45ec. Die Prüfung bindet die
identischen beiden ELF-Paare (#3006/#1442 und #3007/#1443) und prüft
20 Quellen im Arduino-Archiv gegen den unveränderten Checkout.
Keine Firmwareänderung, kein Hardwaretest, kein H1-Abschluss.

## Voraussetzungen

Letzter aktiver Queue-Eintrag regulär zurückgegeben, kein neu
veröffentlichter Eintrag, keine Direktfahrt, kein Homing, Scan,
Einstellungswechsel, Pause oder Terminalübergang. Keine Inhibits,
keine Speicherverletzung, stabiler nominaler Endpunkt, Mesh und
bestätigte Schichten; keine externen Änderungen des Z-Ziels.
Wir rechnen tatsächliche Arbeit, noch keine obere Vordergrundzeit.

## E-Restarbeit

MoveQueue::retireFront löscht active_ vor dem Dekrement der Anzahl.
queuedMotionMoving verlangt einen aktiven Eintrag, Queued-Owner
und Rate. Keine neue Basisschrittbuchung und kein neues
Advance-Lead nach dem letzten Segment; verbliebenes Lead h>=0
wird durch onIdleTick/drain auf null gebracht. Wiederholte
Freigaben buchen deshalb nur einmal wirksam -h. Davor oder danach
verkleinert jeder Timer-Compare-Schritt den Betrag des offenen
signed pending p. Sei k die Zahl bereits abgearbeiteter Schritte
vor der Freigabe und d das ursprüngliche Vorzeichen. Dann

    p_neu = p0 - k*d - h0
    N_phys = k + abs(p_neu) <= abs(p0) + h0 <= 49150
    N_signed = k*d + p_neu = p0 - h0

(die allgemeinen Grenzen sind 32767 und 16383; keine typische
Drucklast). Das gilt bei regulärer Ausführung und garantiert
keine Zeit bei gesperrter E-Freigabe. Die 12.007 arithmetischen
Fälle prüfen auch Vorzeichenwechsel und Randwerte. Ein
entgegengesetzter Puls vor Lead-Freigabe ist nicht zwingend
ein Maßfehler: p=h=1 ergibt zwei physische Pulse, netto null.

## Z-Restarbeit und ausstehender Lower

SenseOffsetMinimum::resetPending_ wird nur durch einen neuen
Lower aktiviert. Der Vordergrund übernimmt ihn mit takeResetLocked
und löscht den SenseOffset; auch eine bereits vorbereitete positive
Lernentscheidung braucht beim finalen Commit queuedMotionMoving().
Nach Retirement deshalb kein weiteres Lernen, höchstens ein noch
ausstehender Lower. Für feste Geometrie und Offset ist die
Neuermittlung des Zielwerts deterministisch.

Die möglichen aufeinanderfolgenden Zielwerte sind T0 (zuletzt
veröffentlicht), T1 (Endpunkt, alter Offset), T2 (Endpunkt nach
Lower-Reset). Gleiche/übersprungene Ziele zählen nicht zusätzlich.
Für anfängliche angewandte Korrektur A0 gilt durch die Richtung
von stepCorrection und Dreiecksungleichung

    N_Z <= abs(A0-T0) + abs(T1-T0) + abs(T2-T1).

Ohne ausstehenden Lower entfällt der letzte Term. Höchstens zwei
Zielwertänderungen; höchstens drei Stabilisierungsetappen der
äußeren finishMotion-Schleife. Z-Zieländerungen können die
E-Freigabe vor einem Puls erneut zurückhalten. Damit ist die
bloße Zahl solcher neuen Z-Änderungen endlich, aber nicht ihre
Latenz. Die schon vorhandenen stabilen Z- und E-Zeitfenster aus
reloc_idle_z/reloc_timer dürfen nicht ohne Nachweis der
Vordergrundversorgung und Freigabe zu einer durchgängigen
M400-Zeitgrenze addiert werden.

## Gegenproben und Geltung

Die Host-Wiederholung nutzt die Originalfragmente aus
tests/m400-compensation.py, insbesondere finishMotion,
waitForMotion, Mesh-Geometrie, ZOffset und ZMotion. Nur das
periodische Pumpen modelliert die Übernahme eines einzelnen
Lower zu unterschiedlichen Zeiten; E ist hier der vorhandene
Host-Stub. 288 Fälle (alte/neue Position, 6 Offsetwerte, 6
Pumptermine, sofortige/verzögerte Zielpublikation), höchstens
392 Korrekturpulse. 96 modellierte Resets wurden übernommen,
192 nicht vor Rückkehr. Das sind keine 192 Fehler/Laufzeit-
Häufigkeiten. Ein nicht übernommener Reset ist für die
Zielsynchronisation unsichtbar; M400 wartet nicht ausdrücklich
auf resetPending_. Diese Modellfälle beweisen nicht, dass die
jeweilige Ereignisreihenfolge aus dem realen AVR-Programm mit
seinem periodischen Vordergrund erreichbar ist. Keine neue
M400-Semantik postulieren. Der Nachweis der endgültigen
Stabilisierung nach Übernahme ist hiervon zu trennen.

Zwei negative Host-Kontrollen (veraltetes Ziel, falsche
Korrekturrichtung) verwerfen die jeweilige Mutation per Assert.

Aufruf mit den Forschungsmodulen von A und C im PYTHONPATH:

    python3 -B parallel/a/reloc_drain_variation.py <64cd-Checkout> \
        <3006.zip> <1442.zip> <3007.zip> <1443.zip>

Ausgabe:
```
source 64cd6eefc3847c3d96bcda732c37d0db136f45ec 20 0d2bcf9036146286cc39937ee25f3453d05047dcf2bc5c95eadfb988c91fa5e0
debt arithmetic 12007 max checked pulses 49150 bound 49150
endpoint/reset host cases 288 consumed 96 still-pending 192 max-pulses 392
negative controls 2 rejected
releaseProof=False
```

SHA256 der Ausgabe:
704d2d000235df6814dd31bdae5c6f4b396f72365b1c6344d51bb842cb56b8f3.

Offen: gemeinsamer Nachweis der Vordergrundtermine/Freigaben
für diese endliche Restarbeit; reale Erreichbarkeit eines bei
M400-Rückkehr noch nicht übernommenen Lower.

## Ergänzung: tatsächlicher Vordergrund-Owner

[reloc_drain_owner.py](reloc_drain_owner.py) nutzt die
Originalfragmente des task0043-fresh-runtime-Hosttests
(Commands::serviceStrainGauge, PressureFeatures,
StrainGauge, ZMotion, Mesh und ZOffset). Das Fixture
liefert die Retirement-Wirkung active=null/rate=0; es
simuliert nicht den AVR-IRQ-Zeitpunkt. Auswahl mit
vier Ständen des frischen Beobachtungsfensters (0, 1, 5,
9 bereits akzeptierte Werte nach der ersten Buchung).
Jeweils 2.500 weitere Service-Ticks mit gültiger Temperatur
und ohne neue Basisbewegung:

* Vier Fälle ohne Lower: bestehende 13 µm SenseOffset
  unverändert, keine neuen angenommenen Beobachtungen.
* Vier Fälle mit zuvor aktivierter tieferer Schicht:
  echte Vordergrund-Übernahme des Lower bei bereits
  leerer Queue, SenseOffset null, danach unverändert.
* Ein Fall mit bereits vorbereiteter positiver Entscheidung
  und Retirement am letzten Commit-Lock. Beim Commit
  unveränderte numerische Autorität, aber kein aktiver
  Queue-Eintrag mehr. Die positive Buchung wird verhindert.
  Dieselbe Lage mit ausschließlich entferntem finalen
  queuedMotionMoving-Guard schlägt genau am Assert
  "retired queue allowed prepared increment" fehl.

Aufruf mit A zuerst im PYTHONPATH, gleiche fünf Argumente
wie oben, Python3 und UBSan-C++-Hostbuild.

```
source 64cd6eefc3847c3d96bcda732c37d0db136f45ec 20 0d2bcf9036146286cc39937ee25f3453d05047dcf2bc5c95eadfb988c91fa5e0
retired foreground cases 9 incl final commit cut; PASS
negative control rejected
releaseProof=False
```

SHA256 der Ausgabe:
d1b548571e476f88caea64c6c0db0c7d9cd81d60ef0a15f36e0e29e74d44442a.
Damit ist die im ersten Hostnachweis modellierte einzelne
Lower-Übernahme auch am tatsächlichen Owner geprüft. Kein
Nachweis, dass sie vor Rückkehr von M400 in jedem AVR-Ablauf
geplant wird.
