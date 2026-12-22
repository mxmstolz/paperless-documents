# Änderungen

## 1.1.0

Dokumente lassen sich jetzt auch nach Speicherpfad filtern.

### Neu

- Filter für den **Speicherpfad**, kombinierbar mit der Suche und allen anderen Filtern

### Hinweis

- Der Paperless-Benutzer des API-Keys muss Speicherpfade ansehen dürfen. Sonst steht in der Auswahl nur „Alle“.

## 1.0.0

Dokumente aus Paperless-ngx in Home Assistant suchen, lesen und herunterladen, auch von unterwegs. Paperless selbst muss dafür nicht von außen erreichbar sein.

### Funktionen

- Eigener Bereich **Paperless** in der Seitenleiste, für Handy und Desktop
- Suche in Titel und Inhalt, Filter für Posteingang, Tags, Korrespondent, Dokumenttyp und Zeitraum
- PDFs direkt in Home Assistant lesen, mit Zoom, und herunterladen
- Mehrere Verbindungen mit je eigenem API-Key, einzeln für Benutzer freigebbar
- Deutsch und Englisch

Die Integration liest nur und ändert nichts in Paperless. Der API-Key bleibt auf dem Home-Assistant-Server.

### Voraussetzungen

- Home Assistant ab 2026.11
- Paperless-ngx ab 2.19

### Bekannte Einschränkungen

- Auf dem iPhone brauchen Downloads iOS 17 oder neuer.
- In der Android-App können Downloads sehr großer Dateien am Arbeitsspeicher scheitern.
- Mit Paperless-ngx 2 findet die Suche Wortteile nur bei einem einzelnen Wort.
- Sobald eine Verbindung freigegeben ist, steht **Paperless** bei allen Benutzern in der Seitenleiste. Ohne Freigabe sehen sie dort nur einen Hinweis.
