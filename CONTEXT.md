# Paperless in Home Assistant

Macht Dokumente eines getrennt betriebenen Paperless-ngx innerhalb von Home Assistant auffindbar und lesbar, auch wenn Paperless selbst von unterwegs nicht erreichbar ist.

## Language

**Paperless-Server**:
Die Paperless-ngx-Installation, in der die Dokumente liegen. Sie läuft außerhalb von Home Assistant und muss nur für Home Assistant erreichbar sein.
_Avoid_: Backend, Archiv

**Dokument**:
Ein in Paperless abgelegtes Schriftstück samt Titel, Datum und Zuordnungen.
_Avoid_: Datei, Scan, PDF

**Posteingang**:
Die Dokumente, die in Paperless als neu markiert und noch nicht einsortiert sind.
_Avoid_: Inbox, Neueste (das sind die zuletzt hinzugefügten Dokumente)

**Verbindung**:
Die in Home Assistant hinterlegte Zuordnung zu genau einem Paperless-Server und genau einem Paperless-Benutzer. Es kann mehrere Verbindungen geben, jede mit eigenen Freigaben.
_Avoid_: Konto, Instanz

**Paperless-Benutzer**:
Der Benutzer in Paperless, dem der API-Key gehört. Seine Rechte begrenzen, welche Dokumente über eine Verbindung überhaupt sichtbar sind.
_Avoid_: Benutzer (ohne Zusatz), Account

**HA-Benutzer**:
Eine in Home Assistant angemeldete Person.
_Avoid_: Benutzer (ohne Zusatz), Account

**Freigabe**:
Die Erlaubnis für einen einzelnen HA-Benutzer, die Dokumente einer Verbindung zu sehen und, falls für die Verbindung erlaubt, welche hochzuladen. Administratoren brauchen keine Freigabe.
_Avoid_: Berechtigung, Rolle

**Paperless-Bereich**:
Die bildschirmfüllende Seite in der Seitenleiste von Home Assistant, in der Dokumente gesucht und gelesen werden.
_Avoid_: App (in Home Assistant ein eigenständig laufendes Programm, früher Add-on), Karte, Dashboard
