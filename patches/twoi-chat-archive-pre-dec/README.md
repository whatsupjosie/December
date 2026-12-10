# 2i Chat Archive export workspace

Source `whatsupjosie/pre-dec`, `claude/studio-line-missing-fixes-2026-11-24`, commit `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`. The exact donor files below are a recovery snapshot outside all live asset and Python import roots.

| Source path | Blob | Behavior |
|---|---|---|
| `static/twoi_chat_archive.js` | `bfa15d02514bff3a0024e1e8937e0c9d7dad40c4` | Select account-scoped collections, save locally, download or explicitly hand a prepared file to the device share menu. |
| `static/twoi_chat_archive.html` | `25c33c03910049cbc4d09b9dd10704d5445ee497` | Archive page shell and accessible controls. |
| `tests/conversation_ownership/test_twoi_chat_exports.py` | `d1196766e60e84b83f2aa6906ebcb37b0fe3de12` | Source contract for account, room and direct-message permissions and the browser workflow. |
| `modules/conversation_routes.py` | `c596935740ea7f03b65868696cf03cee9fe7a761` | Owner-scoped export handlers and attachment collection for the aggregate bundle. |
| `modules/writers_room.py` | `114b9615475464608da8412eec64bfeedb7d15e9` | Owner-scoped Writer's Room chat reader used by the donor export handlers. |

The donor `main.py` (`de9fd993626e4ff691540041f82518738ca16675`) serves `/2i/chat/archive` and supplies the live hub and PubPartner spine to the conversation router. The donor Foresight Counter and program registry expose it through Me → Chat Archive and the `twoi_chat_archive` tray. Their exact source paths are `static/foresight_counter.html` (`dbd208445662954af76e1b8bbeb959b487c31afd`) and `static/foresight_programs.js` (`39cbdd080267033cd8a49bdd5484c18dc77a4330`).

December already mounts `modules/conversation_routes.py` for General Chat bundles and includes a private-character transcript member in the aggregate ZIP. Its PubPartner spine has an owner-scoped chat reader. The current PubPartner page links to `/2i/chat/archive`, but the running host returned 404 for both that page and the donor Writer's Room collection endpoint. An authenticated aggregate ZIP request passed and included the existing private-character collection. An anonymous ZIP request was refused. Sixteen current conversation and package checks passed. The archived donor suite was read and preserved.

Before activation, reconcile per-collection identity, current room membership, direct-message grant revocation and the missing Writer's Room reader against the installed stores. Use current export APIs rather than copying whole routers or launching a second archive. First run the donor account/room/DM fixture against two accounts on the current host and add a revoked-grant check. Verify archive contents, the current 2i offline path and an explicit share gesture in Chromium before restoring the Counter entry or PubPartner link.

## December 9 verification

The separate Chat Archive from `536efc522d33b3d9f9fca1268cf36a4ca0a037d0` and `261908d69d095889d802f10ffd5793242b892bf4` has one existing Parts package. All five core source blobs match it exactly. Signed-in Reach returned the existing aggregate ZIP with exact transcript bytes and denied anonymous access. `/2i/chat/archive` and `/api/conversations/exports/private/writers-room` returned 404. Room membership, DM grant revocation and per-owner collection access still need reconciliation before activating the existing archive launcher links.

The hosted Chat page and Foresight World Chat launcher now work through [Hosted 2i Chat](https://github.com/whatsupjosie/December/commit/acdfdf419a0f1746b734e76c7ec4bca8f9dc869b). Its World room download calls the existing room export and is separate from this multi-collection workspace. `536efc5` and `261908d` introduced the original archive under `codex/studio-integration`, including links in `static/general_chat.html`, `static/world_chat.html`, `static/foresight.html`, `static/foresight_counter.html`, `static/foresight_programs.js`, `static/human_contacts.html`, `static/pub_partner_chat.html` and `static/pubpartner.html`. Use those pins to recover launch wiring after the current host's archive permission checks pass. The five archived source blobs above cover the earlier pins without an additional copy.
