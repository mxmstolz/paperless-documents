"""Constants for the Paperless Documents integration."""

import logging

DOMAIN = "paperless_documents"
LOGGER = logging.getLogger(__package__)

# Ids of the Home Assistant users who may read the documents of a connection.
CONF_SHARED_USERS = "shared_users"
# Off unless chosen: Paperless-ngx 2 lets every API key add documents, even one whose
# user has read permissions only.
CONF_ALLOW_UPLOAD = "allow_upload"

PANEL_URL_PATH = "paperless"
PANEL_ELEMENT = "paperless-documents-panel"
STATIC_URL = "/paperless_documents_static"
