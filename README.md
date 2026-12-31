# Video lernen

Claude schaut YouTube-Videos und Podcasts für dich an und macht daraus einen Skill, den du immer wieder nutzen kannst.

## Einrichten (30 Sekunden)

1. Öffne die **Claude Desktop-App** und wechsle oben auf **Code**.
2. Kopiere diese Zeile und schick sie ab:

```
https://github.com/lukasdellweg-cloud/video-lernen Installier mir diesen Skill.
```

3. Starte danach eine neue Sitzung.

Im normalen Claude-Chat im Browser oder auf dem Handy funktioniert es nicht, weil Claude dort keine Videos laden darf.

## Benutzen

Schick Claude einen oder mehrere Links und schreib:

> Schau dir das an und mach daraus einen Skill, den ich immer wieder nutzen kann.

Danach zum Beispiel:

> Schreib meine Outreach-Nachrichten mit dem gelernten Wissen.

> Bau mir mit dem gelernten Wissen mein erstes Angebot.

## Gut zu wissen

- Kostenlos, ohne zusätzlichen Zugangsschlüssel. Du brauchst nur Claude mit Claude Code und Python.
- Claude arbeitet mit dem **gesprochenen Text** (Untertitel) des Videos. Was nur im Bild zu sehen ist, wird nicht erfasst.
- Ohne Untertitel, z. B. bei vielen Podcasts, wandelt der Skill den Ton auf deinem Computer in Text um.
- Bis zu 100 Links auf einmal. Je mehr und je länger die Videos, desto mehr von deinem Claude-Kontingent wird verbraucht.
- Private Videos und Videos nur für Mitglieder gehen nicht.

## Für Claude: Installation

Kopiere den Ordner `skills/video-lernen` vollständig (mit `scripts`) nach `~/.claude/skills/video-lernen`. Gibt es dort schon einen Ordner mit diesem Namen, frag vor dem Ersetzen. Sag dem Nutzer danach, dass er eine neue Sitzung starten soll.
