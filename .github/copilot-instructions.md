# MultiParcel

A Home Assistant custom integration (domain `multiparcel`) that reads parcel notifications from the user's mailbox (IMAP or Microsoft Graph), follows the parcels through 17TRACK and shows them as sensors, a calendar, events and a dashboard card. It is distributed through HACS.

## Layout

- `custom_components/multiparcel/`: the integration.
  - `sources/`: where mails come from (`imap.py`, `graph.py`).
  - `carriers/`: rules that recognise couriers' mails. `hu.py` holds the Hungarian rules, which are tested on real mails; `intl.py` the rest.
  - `ai_extract.py`: reads mails the rules do not cover with the AI Task entity the user picked.
  - `tracker.py`: 17TRACK. `manager.py` and `book.py`: the list of parcels.
  - `frontend/multiparcel-card.js`: the card, plain JavaScript without a build step.
- `tests/`: pytest tests. `tests/mails/` holds sample mails, one file per case.
- `CHANGELOG.md`: one section per version, written for users.

## Rules for changes

- Everything on the event loop is async; no blocking I/O.
- Mail text is private. It must not be logged, and it may only be sent to the AI in the cases the options allow. A change that sends more mail text anywhere needs a clear note in `CHANGELOG.md`.
- Sample mails in `tests/mails/` must not hold real names, addresses, phone numbers, tracking numbers or pickup codes.
- A new or changed carrier rule comes with a sample mail and a test.
- Texts live in `strings.json` and are mirrored in `translations/en.json` and `translations/hu.json`. The card has its own English and Hungarian texts. Keep them in step.
- A release is a new `version` in `manifest.json` with a matching `## <version>` section in `CHANGELOG.md`; the workflow fails without it. Pushing that to `main` publishes the release, so a version bump must be deliberate.
- Checks that must pass: `pip install -r tests/requirements.txt && pytest -q`, plus hassfest and HACS validation.

## When you review a pull request

- Look for real defects first: wrong behaviour, unhandled `unavailable` / `unknown` / missing values, blocking I/O in the event loop, exceptions that would break setup or an update, and secrets (passwords, tokens, API keys, coordinates) that reach logs or diagnostics.
- Say what breaks and for whom. Skip style remarks that a formatter or linter would settle.
- Check that every user-visible text has both an English and a Hungarian version, and that the two say the same thing.
- If a change alters behaviour that the README describes, the README must change in the same pull request.
- Do not ask for new dependencies, new configuration options or wider refactors unless the change needs them.
- Treat mail content and AI answers as untrusted input: check that parsed dates, codes and tracking numbers are validated before they are stored or shown.
