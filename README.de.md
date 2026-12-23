# Paperless Documents

[English](README.md) | **Deutsch**

Dokumente aus [Paperless-ngx](https://docs.paperless-ngx.com/) in Home Assistant suchen, lesen, herunterladen und hochladen. Auch von unterwegs, ohne Paperless selbst nach außen freizugeben: Nur Home Assistant muss den Paperless-Server erreichen.

[![Paperless Documents im Marketplace deines Home Assistant öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mxmstolz&repository=paperless-documents&category=integration)

| Neueste Dokumente | Filter | Dokument |
|---|---|---|
| ![Suchfeld und die neuesten Dokumente auf dem Handy](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/list-de.png) | ![Filter für Korrespondent, Dokumenttyp, Tags und Zeitraum](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/filter-de.png) | ![Ein Dokument mit seinen Angaben und dem PDF](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/document-de.png) |

![Der Paperless-Bereich auf dem Desktop](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/desktop-de.png)

## Funktionen

- Eigener Bereich **Paperless** in der Seitenleiste, für Handy und Desktop
- Suche in Titel und Inhalt, dazu Filter für Posteingang, Tags, Korrespondent, Dokumenttyp, Speicherpfad und Zeitraum
- PDFs direkt in Home Assistant lesen, mit Zoom
- Herunterladen, auch in den Home-Assistant-Apps
- Dokumente hochladen, zum Beispiel ein PDF vom Handy. Anfangs aus, pro Verbindung einschaltbar
- Mehrere Verbindungen, zum Beispiel eine pro Person, die sich einzeln freigeben lassen
- Deutsch und Englisch

Abgesehen vom Hochladen liest die Integration nur. Sie ändert und löscht nichts in Paperless. Sensoren zum Zustand von Paperless liefert die [offizielle Integration](https://www.home-assistant.io/integrations/paperless_ngx); beide lassen sich zusammen verwenden.

## Voraussetzungen

- Home Assistant ab 2026.11
- Paperless-ngx ab 2.19

## Installation

1. Die Integration im Marketplace deines Home Assistant öffnen:

   [![Paperless Documents im Marketplace deines Home Assistant öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mxmstolz&repository=paperless-documents&category=integration)

   Findet der Marketplace sie nicht, öffne **Einstellungen → Marketplace → Über Link hinzufügen** und trage `mxmstolz/paperless-documents` ein.
2. Auf **Installieren** klicken und Home Assistant neu starten, falls es dazu auffordert.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach „Paperless Documents“ suchen.

| Feld | Bedeutung |
|---|---|
| Name | So heißt die Verbindung im Paperless-Bereich |
| Adresse | Adresse, unter der Home Assistant Paperless erreicht, zum Beispiel `http://192.168.1.20:8000` |
| API-Key | In Paperless unter **Mein Profil** |
| SSL-Zertifikat prüfen | Nur bei einem selbst signierten Zertifikat ausschalten |

## Wer sieht was?

- Eine Verbindung zeigt genau die Dokumente, die der Paperless-Benutzer ihres API-Keys sehen darf. Am besten gehört der Key einem Benutzer, der nur Leserechte hat. Zum Hochladen kommt das Recht dazu, Dokumente hinzuzufügen.
- Zuerst haben nur Administratoren von Home Assistant Zugriff, und zwar auf alle Verbindungen. Weitere Personen gibst du unter **Einstellungen → Geräte & Dienste → Paperless Documents → Konfigurieren** frei.
- An derselben Stelle kannst du das **Hochladen erlauben**. Das gilt dann für alle, die Zugriff auf die Verbindung haben. Ein hochgeladenes Dokument gehört dem Paperless-Benutzer des API-Keys; ob andere es sehen, bestimmen die Rechte in Paperless.
- In Paperless-ngx 2 darf jeder API-Key Dokumente hinzufügen, auch einer mit reinen Leserechten. Dort verhindert nur dieser Schalter das Hochladen über Home Assistant.
- Darf der Paperless-Benutzer auch Aufgaben ansehen, meldet der Paperless-Bereich, wann ein hochgeladenes Dokument verarbeitet ist, und aktualisiert die Liste.
- Sobald eine Verbindung freigegeben ist, steht **Paperless** bei allen Benutzern in der Seitenleiste. Wer keine Freigabe hat, sieht dort nur einen Hinweis.
- Der API-Key bleibt auf dem Home-Assistant-Server. Home Assistant leitet Dokumente nur durch und speichert sie nicht.
- Bei einer Adresse mit `http://` laufen API-Key und Dokumente unverschlüsselt durch das Netz zwischen Home Assistant und Paperless.

## Bekannte Einschränkungen

- Auf dem iPhone brauchen Downloads iOS 17 oder neuer.
- In der Android-App wird die ganze Datei vor dem Speichern in den Arbeitsspeicher geladen. Sehr große Dateien können daran scheitern.
- Mit Paperless-ngx 2 findet die Suche Wortteile nur, wenn du ein einzelnes Wort eingibst.

## Entfernen

Die Verbindungen unter **Einstellungen → Geräte & Dienste → Paperless Documents** löschen, danach die Integration im Marketplace deinstallieren.

## Entwicklung

Begriffe stehen in [CONTEXT.md](CONTEXT.md), Entscheidungen in [docs/adr](docs/adr). Die Oberfläche liegt in `frontend/src`; der gebaute Stand gehört mit in den Commit:

```bash
cd frontend && npm ci && npm test && npm run build
```

Wie die Python-Tests laufen, steht in [.github/workflows/test.yml](.github/workflows/test.yml). Commits folgen den [Conventional Commits](https://www.conventionalcommits.org/).

## Lizenz

[MIT](LICENSE). Enthält [PDF.js](https://mozilla.github.io/pdf.js/) (Apache-2.0), [Lit](https://lit.dev/) (BSD-3-Clause) und [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache-2.0).
