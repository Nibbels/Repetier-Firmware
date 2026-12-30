# X44 · Wann ein naher TX-Vorgänger ausgeschlossen ist

**Ohne COMPB kann ein TX mit gleichzeitigem RX-Byteende bei `0xe802`
keinen TX in den letzten 89 offenen Befehlen vor sich haben.** Für
`0xe8f6` sind es 88. Ein älterer TX, ein erster TX und eine Folge mit
COMPB sind damit weiterhin möglich. Der Schluss gilt unabhängig vom
Vordergrundaufrufer und der Frist bis zum nächsten Timer1.

## Bedingungen und gemessene Kosten

Auf Arduino #2995 gilt der [lange innere X-Schritt](wait_activepath.md)
mit den [Betriebsbedingungen für wiederholtes TX](later.md#betriebsbedingungen)
und intakten Objekten, Registern, Uhren und Stapel. T ist die Auswahl
am Ende des betrachteten Fensters. Ein RX-Byte endet während dieses TX
bis T + 84. Keine früheren ungelesenen Bytes bei einem TX oder einer
freien Öffnung. Vor der ersten Öffnung werden vorsorglich bis zu drei
alte Bytes zugelassen. In beiden Richtungen liegen mindestens 640 Takte
zwischen aufeinanderfolgenden Byteenden bzw. Schiebestarts.

* RXCIE0 und UDRIE0 bleiben aktiv, die CPU wach. UDRE0 ist bei der
  Übernahme ins Schieberegister sichtbar und bleibt es bis zum Schreiben.
  Ein Gleichstand mit der Öffnung darf auch zugunsten der Öffnung
  ausfallen. Kein weiterer Schreiber. Jeder frühere TX schreibt UDR0,
  da der leere Zweig den TX-Interrupt bis zur nächsten Freigabe sperrt.
* Im Fenster vor T kein COMPB und kein Timer3-Dienst. Ein Timer0-Überlauf
  könnte vor TX nur zusammen mit COMPB gewinnen. Dessen Flag folgt
  nach 64 Takten, der Überlaufdienst dauert schon vor RETI mindestens
  67 Takte. Das setzt ein durchlaufendes PWM-Raster mit beiden Freigaben
  und ohne verlorene Überläufe voraus.
* Die autonome E-Uhr mit I = 36 behält ihre Mindestfrist von 2.470
  Takten zwischen COMPA-Auswahlen. Für A, TX und RX gelten bis zu 233,
  84 und 82 Takte. Kein anderer Dienst tritt hinzu.

Der [Prüfer](wait_activequiet.py) verfolgt aus allen drei X-Kontexten
die tatsächlich offenen Vorgänger. Im Vergleich zum
[früheren Nachweis](wait_activegap.md) sind jetzt **95 Befehle mit
höchstens 179 eigenen Takten** vor der CLI und 94 mit 177 Takten vor
dem Sprung belegt. Pro Befehl kann höchstens ein Dienst gewinnen.
Der erste Schiebestart nach Schreiben liegt frühestens beim UDR0-Zugriff
42 Takte nach Auswahl.

## Rückwärtsrechnung über das ganze Fenster

Für L Takte bis T gelten folgende obere Anzahlen. Die TX-Spalte zählt
die früheren Schreibdienste. Ihre Bytes müssen bis T vom Schieberegister
übernommen worden sein. Das Zielbyte selbst gehört zu keiner der Zahlen.

* A höchstens 1 + ⌊L / 2.470⌋.
* TX höchstens 1 + ⌊(L − 42) / 640⌋, vor 42 kein TX.
* RX höchstens 3 + ⌊(L + 83) / 640⌋. Das erste zusätzliche Byte endet
  frühestens bei 1, das Zielbyte spätestens bei L + 84.

Ab 179 + 95 × 233 = 22.314 Takten ergibt das Einsetzen der Anzahlen
mit ihren Dienstkosten und 179 eigenen Takten nacheinander 8.483,
3.599, 1.805, 1.074 und 908 Takte. Damit bleiben höchstens ein A,
zwei frühere TX und vier RX, davon höchstens ein neu angekommenes Byte.

1. Ab dem ersten früheren TX ist der Empfänger frei. Zwei frühere TX
   erfordern mindestens 42 + 640 = 682 Takte bis T. Verfügbar wären
   höchstens 179 + 233 + 2 × 84 + 82 = **662**. Es bleibt höchstens
   ein Vorgänger P im Fenster.
2. Unter den sechs Öffnungen unmittelbar vor P muss mindestens eine
   frei sein, falls diese sechs zum Fenster gehören. Nur ein A und
   vier RX könnten sie belegen. An einer solchen freien Öffnung F
   wäre ein verfügbarer TX gewählt worden. Die alte Übernahme ins
   Schieberegister liegt daher frühestens bei F. Für die Übernahme
   des bei P geschriebenen Bytes vor T sind ab F mindestens 640
   Takte erforderlich. Bei F war auch RX frei. Von F bis T sind es
   höchstens 179 + 233 + 84 + 82 = **578** Takte. Das schließt P aus.

Daher genügt es, die COMPB-Freiheit und die übrigen Voraussetzungen ab
sechs Öffnungen vor dem betrachteten P bis T zu belegen, wenn dieser
Abschnitt in die 95 bzw. 94 passt. Bei höchstens zwei alten Bytes
genügen fünf Öffnungen. Der Schluss ersetzt weder den Beleg dieser
Bedingungen im vollständigen Ablauf noch die weitere Empfangsrechnung.

## Nachprüfung

Mit aktiven Assertions und den [Eingaben der Abschaltrechnung](wait_activecut.md#nachprüfung).

```sh
python3 -B -m unittest joint.wait_activequiet_test
python3 -B joint/wait_activequiet.py "$SOURCE" "$W/2995.zip" > "$W/quiet.log"
tail -1 "$W/quiet.log" | sha256sum
```

SHA-256 der letzten Zeile mit LF
`e9538ddce2086e073f3161a67b88c3c1753b18eca1afe82511f1d6be40a72aa1`.
Die Gegenrechnung prüft alle Dienstanzahlen unabhängig von der Iteration
sowie die kürzeren Abschnitte. Keine bedingungslose Kürzung der
Paarlisten, keine Hardwarefreigabe.
