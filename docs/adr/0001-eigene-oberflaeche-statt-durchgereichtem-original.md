# Eigene Oberfläche statt durchgereichter Paperless-Weboberfläche

Der Paperless-Bereich soll sich anfühlen wie der direkte Zugriff auf Paperless. Naheliegend wäre, die Original-Weboberfläche über Home Assistant durchzureichen, etwa mit `hass_ingress`. Wir bauen stattdessen eine eigene Oberfläche, die ihre Daten über den Home-Assistant-Server per API-Key von Paperless holt.

Gebraucht werden zunächst nur Suchen, Lesen und Herunterladen, vor allem auf dem Handy in der Home-Assistant-App. Das Durchreichen hätte alle Funktionen sofort geliefert, verlangt aber eine Paperless-Anmeldung statt des API-Keys und die Umstellung von Paperless auf einen Unterpfad.

## Consequences

- Jede Paperless-Funktion, die im Bereich verfügbar sein soll, müssen wir selbst bauen. Version 1 ist rein lesend.
- Der API-Key bleibt auf dem Home-Assistant-Server und gelangt nie in den Browser. Auch Vorschaubilder und PDFs laufen deshalb über Home Assistant.
- Wird später der volle Funktionsumfang gewünscht, ist diese Entscheidung neu zu prüfen, statt Paperless Stück für Stück nachzubauen.
