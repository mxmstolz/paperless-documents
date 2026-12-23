# Paperless Documents

**English** | [Deutsch](README.de.md)

Search, read, download and upload documents from [Paperless-ngx](https://docs.paperless-ngx.com/) in Home Assistant. This also works on the go, without exposing Paperless itself to the internet: only Home Assistant has to reach the Paperless server.

[![Open Paperless Documents in the Marketplace of your Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mxmstolz&repository=paperless-documents&category=integration)

| Newest documents | Filters | Document |
|---|---|---|
| ![Search field and the newest documents on a phone](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/list-en.png) | ![Filters for correspondent, document type, tags and date](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/filter-en.png) | ![A document with its details and the PDF](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/document-en.png) |

![The Paperless panel on a desktop](https://raw.githubusercontent.com/mxmstolz/paperless-documents/main/docs/images/desktop-en.png)

## Features

- A **Paperless** panel of its own in the sidebar, for phones and desktops
- Search in title and content, with filters for inbox, tags, correspondent, document type, storage path and date
- Read PDFs right in Home Assistant, with zoom
- Download documents, also in the Home Assistant apps
- Upload documents, for example a PDF from your phone. Off at first, and switched on per connection
- Several connections, for example one per person, each of which can be shared separately
- English and German

Apart from uploads, the integration only reads. It does not change or delete anything in Paperless. For sensors that monitor Paperless, use the [official integration](https://www.home-assistant.io/integrations/paperless_ngx); both can be used side by side.

## Requirements

- Home Assistant 2026.11 or newer
- Paperless-ngx 2.19 or newer

## Installation

1. Open the integration in the Marketplace of your Home Assistant:

   [![Open Paperless Documents in the Marketplace of your Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mxmstolz&repository=paperless-documents&category=integration)

   If the Marketplace does not find it, go to **Settings → Marketplace → Add from link** and enter `mxmstolz/paperless-documents`.
2. Select **Install**, and restart Home Assistant if it asks you to.
3. Go to **Settings → Devices & services → Add integration** and search for "Paperless Documents".

| Field | Meaning |
|---|---|
| Name | How the connection is called in the Paperless panel |
| Address | Address at which Home Assistant reaches Paperless, for example `http://192.168.1.20:8000` |
| API key | In Paperless under **My Profile** |
| Verify SSL certificate | Turn off only for a self-signed certificate |

## Who can see what?

- A connection shows exactly the documents that the Paperless user of its API key may see. Ideally, the key belongs to a user with read permissions only, plus the permission to add documents if you allow uploads.
- At first, only Home Assistant administrators have access, and they have access to all connections. To share a connection with other people, go to **Settings → Devices & services → Paperless Documents → Configure**.
- In the same place you can **allow uploads**. This then applies to everyone with access to the connection. An uploaded document belongs to the Paperless user of the API key; whether others see it is up to the permissions in Paperless.
- Paperless-ngx 2 lets every API key add documents, even one with read permissions only. There, only this switch prevents uploads through Home Assistant.
- If the Paperless user may also view tasks, the panel tells you when Paperless has processed an upload, and refreshes the list.
- Once a connection is shared, **Paperless** appears in the sidebar of all users. Those without access only see a notice there.
- The API key stays on the Home Assistant server. Home Assistant passes documents through and does not store them.
- With an `http://` address, the API key and the documents travel unencrypted through the network between Home Assistant and Paperless.

## Known limitations

- On the iPhone, downloads need iOS 17 or newer.
- The Android app loads the whole file into memory before saving it. Very large files can fail because of that.
- With Paperless-ngx 2, the search only finds parts of words if you enter a single word.

## Removal

Delete the connections under **Settings → Devices & services → Paperless Documents**, then uninstall the integration in the Marketplace.

## Development

The glossary ([CONTEXT.md](CONTEXT.md)) and the decision records ([docs/adr](docs/adr)) are in German. The source of the panel is in `frontend/src`; its build output has to be part of the commit:

```bash
cd frontend && npm ci && npm test && npm run build
```

See [.github/workflows/test.yml](.github/workflows/test.yml) for how to run the Python tests. Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/).

## License

[MIT](LICENSE). Contains [PDF.js](https://mozilla.github.io/pdf.js/) (Apache-2.0), [Lit](https://lit.dev/) (BSD-3-Clause) and [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache-2.0).
