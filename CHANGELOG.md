# Changelog

Every version here is a release. A new version number in `manifest.json` is released by itself once all checks have passed.

## 0.4.3

- Fixed: a parcel that was still with the courier could show as waiting for pickup, because 17TRACK files both under "Available for
  pickup". If its last event says that the courier has the parcel, it is now out for delivery.
- If only 17TRACK says that a parcel can be picked up, a newer mail of the courier can now correct it to out for delivery.

## 0.4.2

- README: new header (logo and one row of badges) and a Support section with Buy Me a Coffee and GitHub Sponsors. Nothing else has changed.

## 0.4.1

- HACS and the Marketplace now install from a zip file attached to the release, so downloads are counted. Nothing else has
  changed.

## 0.4.0

- A mail that calls itself a courier but comes from an unknown address is no longer skipped without a word: a repair asks whether
  you trust the address. Say yes, and the parcel is added; say no, and you are not asked again.
- The same question replaces typing in the address you forward mails from, and works for Microsoft mailboxes too.
- "Let the AI look at mails from unknown senders too" now works for Microsoft mailboxes. **If it is on, the text of such mails is
  sent to your AI from now on**, if they look like they are about a parcel: at most 20 a day.

## 0.3.0

- MultiParcel can be set up without a mailbox: add your parcels by hand, and 17TRACK follows them.
- The card has a button to add a parcel with its number and a name. It can be turned off in the editor.
- A parcel added without a carrier shows the name and logo of the carrier once 17TRACK has found it, and links to its page there.

## 0.2.0

- The card has five layouts to pick from: code first, calendar, route, parcel locker, and the simple list it has been so far.
  Cards you already have stay a list until you choose another one in the editor.
- Parcels you already have are folded into one line in the new layouts.

## 0.1.1

- New event `pickup_code_received`: if 17TRACK is quicker than the courier's mail, the opening code used to arrive without a word.
  Add it to the list of events in your notification automation.

## 0.1.0

First release.

- Reads courier mails from Outlook.com (sign in with a code), Microsoft 365 or any IMAP mailbox.
- Built-in rules for Hungary: GLS, Foxpost, MPL, DPD, Packeta, Express One, Sameday and AlzaBox. An AI task of your choice can
  read the mails of other couriers.
- Delivery window, pickup point, opening code and pickup deadline from the mail; live status from 17TRACK.
- Sensors, a calendar, an event entity for notifications, and a dashboard card in English and Hungarian.

Not proven yet: the events for a parcel that changes while MultiParcel is watching have been tested, but not yet seen on a real
delivery. Please open an issue if something looks wrong.
