# Änderungen

## 1.2.0

Im Paperless-Bereich lassen sich jetzt auch Dokumente hochladen, zum Beispiel ein PDF vom Handy.

### Neu

- Knopf zum **Hochladen** oben rechts im Paperless-Bereich, mit Rückmeldung, ob es geklappt hat
- Schalter **Hochladen erlauben** pro Verbindung, unter **Einstellungen → Geräte & Dienste → Paperless Documents → Konfigurieren**. Er ist anfangs aus und gilt für alle, die Zugriff auf die Verbindung haben.

### Hinweise

- Der Paperless-Benutzer des API-Keys muss Dokumente hinzufügen dürfen. Paperless-ngx 2 prüft das nicht, dort verhindert nur der Schalter das Hochladen über Home Assistant.
- Darf er auch Aufgaben ansehen, meldet der Paperless-Bereich, wann das Dokument verarbeitet ist, und aktualisiert die Liste.
- Ein hochgeladenes Dokument gehört dem Paperless-Benutzer des API-Keys. Ob andere es sehen, bestimmen die Rechte in Paperless.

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
