# Paperless Documents

Dokumente aus [Paperless-ngx](https://docs.paperless-ngx.com/) in Home Assistant suchen und lesen, auch von unterwegs und ohne Paperless selbst nach außen freizugeben.

> **Dies ist ein Prototyp.** Er klärt nur eine Frage: Zeigen die Home-Assistant-Apps auf Android und iPhone ein PDF an, das Home Assistant von Paperless durchreicht, und laden sie es herunter? Suche, Filter, mehrere Verbindungen und Freigaben folgen erst in Version 1.

## Voraussetzungen

- Home Assistant ab 2026.11
- Paperless-ngx ab 2.19, von Home Assistant aus erreichbar (HTTP genügt)
- Ein API-Key, am besten von einem Paperless-Benutzer, der nur lesen darf

## Installation

1. In Home Assistant **Einstellungen → Marketplace → Über Link hinzufügen** öffnen und die Adresse dieses Repositorys eintragen.
2. **Paperless Documents** installieren und Home Assistant neu starten, falls es dazu auffordert.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach „Paperless Documents“ suchen und Adresse und API-Key eingeben.

Danach steht für Administratoren **Paperless** in der Seitenleiste.

## Prototyp testen

Bitte in der Home-Assistant-App auf Android und auf dem iPhone:

1. Ein Dokument öffnen: Ist das PDF lesbar, lässt es sich blättern und mit + und − zoomen?
2. **Download A** und **Download B** antippen: Kommt die Datei an, stimmt der Name, lässt sie sich öffnen?
3. **Anzeige ohne PDF.js** antippen: Ist das PDF zu sehen?

Unten im Bereich läuft ein Protokoll mit, in dem auch Fehler stehen.

## Entwicklung

Die Oberfläche liegt in `frontend/src` und wird mit `npm install && npm run build` in die Integration gebaut. Begriffe stehen in [CONTEXT.md](CONTEXT.md), Entscheidungen in [docs/adr](docs/adr).

## Lizenz

[MIT](LICENSE). Enthält [PDF.js](https://mozilla.github.io/pdf.js/) unter Apache-2.0.
