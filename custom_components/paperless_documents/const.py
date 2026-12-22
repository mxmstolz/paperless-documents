"""Constants for the Paperless Documents integration."""

import logging

DOMAIN = "paperless_documents"
LOGGER = logging.getLogger(__package__)

# Ids of the Home Assistant users who may read the documents of a connection.
CONF_SHARED_USERS = "shared_users"

PANEL_URL_PATH = "paperless"
PANEL_ELEMENT = "paperless-documents-panel"
STATIC_URL = "/paperless_documents_static"
