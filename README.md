<p align="center"><img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/custom_components/multiparcel/brand/icon.png" alt="MultiParcel logo" width="128"></p>

# MultiParcel

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=adkulik&repository=ha-multiparcel&category=integration)
[![GitHub release](https://img.shields.io/github/v/release/adkulik/ha-multiparcel)](https://github.com/adkulik/ha-multiparcel/releases)
[![License](https://img.shields.io/github/license/adkulik/ha-multiparcel)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-adkulik-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/adkulik)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-adkulik-EA4AAA?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/adkulik)

Parcels from your inbox, tracked by 17TRACK — an integration for Home Assistant.

> **New.** The rules for Hungary have been tried on real mails. Couriers elsewhere are read by the AI you pick.

Couriers' mails know things that no tracking service does: today's delivery window, the locker, the code that opens it, and
the last day to fetch the parcel. 17TRACK knows where the parcel is right now. MultiParcel puts the two together, without
typing in a single tracking number.

## What you get

| Entity | What it is |
| --- | --- |
| `sensor.multiparcel_incoming_parcels` | Number of parcels that have not arrived; the list is in the `parcels` attribute |
| `sensor.multiparcel_arriving_today` | Parcels that should come today |
| `sensor.multiparcel_awaiting_pickup` | Parcels in lockers and shops |
| `binary_sensor.multiparcel_delivery_today` | On if a courier should come today |
| `event.multiparcel_parcel` | Every change: `registered`, `status_changed`, `delivered`, `delivery_time_changed`, `delayed`, `pickup_code_received`, `pickup_deadline_soon` |
| `calendar.multiparcel_deliveries` | Delivery windows and pickup deadlines |

A [dashboard card](#the-card) with five layouts comes with it, in English and Hungarian.

Actions: `multiparcel.add_parcel`, `multiparcel.mark_received`, `multiparcel.read_old_mails` (Microsoft mailboxes only) and
`multiparcel.test_parcel`.

## The card

Add the card **MultiParcel** to a dashboard and pick a layout in its editor. Every card has its own, so your phone and the tablet
on the wall can differ. The parcels in the pictures are invented.

### Code first (`layout: code`)

The opening code is the largest thing on the card, for when you stand in front of the locker. Tap another parcel for its number,
the tracking page and **I have it**.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-code.png" width="640" alt="Code first: a large opening code on top, the other parcels as short rows, in light and dark">

With nothing to pick up, today's courier takes that place:

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-today.png" width="640" alt="Code first with a courier on the way: the delivery window on a scale of the day">

### Calendar (`layout: calendar`)

Today's couriers on a scale of the day (the red mark is now), then day by day what comes and until when it can be picked up.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-calendar.png" width="640" alt="Calendar: the delivery window of today, then the parcels by day">

### Route (`layout: route`)

How far each parcel has come. Tap one for more.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-route.png" width="640" alt="Route: every parcel on a line from announced to yours">

### Parcel locker (`layout: locker`)

Every parcel has its door, and the open one is yours.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-locker.png" width="640" alt="Parcel locker: an open green door with the code, closed doors for the others">

### Simple list (`layout: list`)

Everything under each other, the delivered ones too.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-list.png" width="640" alt="Simple list: all parcels grouped by their state">

### Adding a parcel by hand

**Add a parcel** at the bottom of the card asks for the tracking number and a name. The carrier can stay empty: 17TRACK finds it.

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-add.png" width="640" alt="The dialog for adding a parcel, with tracking number, name and carrier, in light and dark">

### Options

| Option | In YAML | Default |
| --- | --- | --- |
| Layout | `layout`: `code`, `calendar`, `route`, `locker` or `list` | `code` for a new card, `list` if there is none in the YAML |
| Colours | `design`: `color`, or `theme` for the main colour of your theme | `color` |
| Logos of the carriers, loaded from 17TRACK | `logos`: `true` or `false` | `true` |
| Title | `title`: any text, or `""` for none | depends on the layout |
| Most rows | `max`: 1 to 50 | `10` |
| Button to add a parcel | `add`: `true` or `false` | `true` |
| Hide when there is no parcel (and the button with it) | `hide_empty`: `true` or `false` | `false` |
| Only these mailboxes, and what was added by hand | `mailboxes`: a list of addresses | all |

Colours of the theme:

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-theme-colours.png" width="640" alt="The code first layout in the main colour of the theme">

Without logos:

<img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/docs/images/card-without-logos.png" width="640" alt="The code first layout with icons in place of the logos">

If you keep your dashboard resources in YAML, add `/multiparcel/multiparcel-card.js` (type `module`) yourself.

## Whose mails it reads

- **Hungary, built-in rules:** GLS, Foxpost, MPL (Magyar Posta), DPD, Packeta, Express One, Sameday easybox, AlzaBox.
- **Everywhere, with AI:** if you pick an AI task entity in the options, it reads the courier mails that no rule knows (DHL, UPS,
  FedEx, DPD, GLS, Amazon, Cainiao and the couriers above). Whatever the AI returns is checked: a tracking number, code or time
  that does not stand in the mail is dropped. At most 40 mails a day are sent, 20 of them from senders that are no couriers.
- **From a new address:** if a mail calls itself GLS but comes from an address that MultiParcel does not know, it asks you in
  **Settings → Repairs** before it puts anything on the list: fraudsters like to pose as couriers. A shop that only mentions GLS
  is no question. What you have accepted is in the options, and can be taken out there.
- **By hand:** the button on the card, or `multiparcel.add_parcel`, for the rest.

## Setup

Needs Home Assistant 2026.11 or newer and a free [17TRACK](https://www.17track.net) account.

1. Add this repository as a custom repository, install **MultiParcel**, and restart if you are asked to. This button opens it in
   your Marketplace (or HACS) and offers to add it:

   [![Open your Home Assistant instance and open MultiParcel in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=adkulik&repository=ha-multiparcel&category=integration)
2. **Settings → Devices & services → Add integration → MultiParcel**, or use this button:

   [![Open your Home Assistant instance and start setting up MultiParcel.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=multiparcel)

   Then choose where the mails arrive:
   - **IMAP** (Gmail, iCloud, your own provider): set up the IMAP integration of Home Assistant first. A filter that puts courier
     mails into a folder of their own works best, because IMAP only passes on the latest mail of a folder.
   - **Outlook.com**, Hotmail, Live: type the code you see into Microsoft's page and allow MultiParcel to read your mails. That
     is all; you can take the permission back at any time on the [page of your account](https://account.live.com/consent/Manage).
     Microsoft calls the publisher *unverified*: that badge is only given to registered businesses. The permission is `Mail.Read`,
     so MultiParcel cannot send, change or delete anything.
   - **Microsoft 365** (work account): needs an app registration of your own in
     [Microsoft Entra](https://entra.microsoft.com/), with the redirect URI `https://my.home-assistant.io/redirect/oauth` (type
     Web), the delegated permission `Mail.Read`, and a client secret.
   - **No mailbox**: nothing of yours is read, and you add the parcels by hand. They get their status from 17TRACK, but not the
     opening code, the delivery window and the pickup deadline: only the couriers' mails have those. A mailbox can be added later:
     an IMAP one in the options, a Microsoft one with **Reconfigure**.
3. Sign in to 17TRACK, then pick your country and the options.

**You do not want to open your whole mailbox?** Make a free one only for parcels, and let a filter in your own mailbox forward the
couriers' mails there. MultiParcel then sees nothing else. If the forwarded mails come from your own address, it asks you once
whether that is you.

Try it with the action `multiparcel.test_parcel`.

## What leaves your Home Assistant

| What | Where to | When |
| --- | --- | --- |
| Tracking number and carrier | 17TRACK | For every parcel except test parcels and those 17TRACK cannot follow |
| The logos of your carriers are loaded from there | 17TRACK | By the browser that shows the card, unless you turn the logos off in it |
| Text of a mail | The AI you have picked | Only with an AI selected, only for mails that no rule reads and that look like they are about a parcel; from senders that are no couriers only if you turn that on |
| Requests for your mails (read only) | Microsoft | Only with a Microsoft mailbox |

MultiParcel never stores or logs the text of mails. (The AI integration you pick may log its requests if you turn on debug
logging for it.) Pickup codes are hidden until you turn them on, and never get into the history
database, nor does the list of parcels. The events on the event bus (`multiparcel_parcel_…`) are kept by the recorder like any other
event: they hold what the card shows (number, shop, pickup point, mailbox), but not the code.

## Notifications

```yaml
alias: Parcel news
triggers:
  - trigger: state
    entity_id: event.multiparcel_parcel
    not_from: unavailable
    not_to: unavailable
conditions:
  - condition: state
    entity_id: event.multiparcel_parcel
    attribute: event_type
    state: [status_changed, delayed, pickup_code_received, pickup_deadline_soon]
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "{{ state_attr('event.multiparcel_parcel', 'carrier') }}"
      message: >-
        {{ state_attr('event.multiparcel_parcel', 'sender') }}:
        {{ state_attr('event.multiparcel_parcel', 'status') | replace('_', ' ') }}
mode: queued
```

## Good to know

- GLS Hungary sends the three-hour window only by Viber or SMS, so its parcels show the planned day.
- Couriers change their mails whenever they like. If one is no longer read, a repair message tells you the courier and the time.
  Please open an issue with the text of the mail, **after replacing names, addresses, numbers and codes**.
- 17TRACK is used through your normal account, not through an official interface, so it can change without notice.
- Parcels that you have added to 17TRACK yourself are followed, but never archived there.
- Parcels that you send are not followed.
- Ticked off a parcel by mistake? `multiparcel.add_parcel` with its number brings it back.

## Rules for your country

A country is one file in `custom_components/multiparcel/carriers/`. Copy the shape of `hu.py`, add it to `carriers_for` in
`__init__.py`, and add one invented mail and one test for every kind of mail.

## Support

This integration is free and will stay free. If you find it useful, you can support further development:

<a href="https://buymeacoffee.com/adkulik"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
<a href="https://github.com/sponsors/adkulik"><img src="https://raw.githubusercontent.com/adkulik/ha-multiparcel/main/images/github-sponsors-button.png" alt="Sponsor on GitHub" height="50"></a>

## Credits

Inspired by [ha-csomagfigyelo](https://github.com/christophv32/ha-csomagfigyelo). The parcel list follows the
[parcel contract](https://ha-parcel-integrations.github.io/contract/) of ha-parcel-integrations, plus `carrier_logo`, `pickup_code` and
`pickup_deadline`. Not affiliated with 17TRACK or any courier.

MIT licence.
