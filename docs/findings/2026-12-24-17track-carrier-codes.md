# 17TRACK findings

## Does a carrier code fix GLS Hungary? Yes

Tested live on 2026-11-28 on a real Home Assistant with the change of home-assistant/core PR #190420:
a GLS Hungary number that 17TRACK had left at "Not Found" got real tracking data once it was added with
`first_carrier: 100280`. The test was not repeated for this project.

## Carrier codes

From https://res.17track.net/asset/carrier/info/apicarrier.all.json (2026-12-24):

GLS (HU) 100280 · Foxpost 100380 · Magyar Posta 8051 · Express One 100265 · Packeta 100132 · DPD (HU) 100584 ·
Sameday (HU) 100416 · UPS 100002 · FedEx 100003 · GLS 100005 · Cainiao 190271.
DHL and DPD outside Hungary cover several 17TRACK carriers, so they are left to its own detection.

## Not verified

- How many parcels a free 17TRACK account may hold.
- Whether two integrations polling one account disturb each other. Multiparcel uses its own session for that reason.

## Mails

- GLS Hungary's "Dinamikus csomagkövetés" mail has neither a parcel number nor a time window. GLS sends the
  three-hour window by Viber or SMS only, so Multiparcel can show the planned day for GLS, not the hours.
- Sameday mails name an order number; for some shops it is also the waybill number, for others 17TRACK will not know it.
