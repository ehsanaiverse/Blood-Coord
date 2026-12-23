# Design System

## World

Blood Response Desk — a restrained transit-wayfinding operating surface for authenticated donor tasks.

## Color

- Work surface: `#f2f0e9`
- Primary panel surface: `#fbf9f6`
- Navigation and live panels: `#171c22`
- Response yellow: `#f0c81a`
- Urgent action red: `#a32a2a` / `#8c1f1f`
- Success: emerald semantic colors
- Neutral text: existing ink scale

Yellow is reserved for readiness, wayfinding, active navigation, and the primary donor action. Red is reserved for urgency and primary blood-donation actions. Dark panels are used for live updates and persistent navigation.

## Typography

Use the existing Geist sans-stack for headings, labels, body copy, and tabular values. Headings use tight negative tracking. UI labels use compact uppercase tracking only when they function as operational data labels.

## Layout

- Desktop dashboard content is organized in a wide main grid with a 17rem live-update column and flexible history column.
- Dense route information uses hairline borders instead of nested cards.
- The first viewport contains the donor name, readiness strip, primary response action, route actions, live updates, and donation history.
- Mobile collapses route actions vertically and allows tables to scroll horizontally.

## Components

- Operational route actions use one consistent icon, label, detail, and trailing arrow.
- Readiness uses a full-width yellow band with a dark primary action.
- Live updates use a dark panel with yellow unread markers.
- Donation history uses a bordered table with semantic status pills.
- Cards use 12-14px radii, not oversized rounded containers.

## States

- Loading: compact skeleton blocks, not decorative spinners.
- Empty: direct text state with no invented metrics.
- Hover: tint or translate one action by a small distance.
- Focus: yellow three-pixel ring with clear offset.
- Mobile: navigation and route actions remain within the first touch target.

## Motion

Use short state transitions only. Navigation dropdowns use motion for reveal; route arrows move 1px on hover. Avoid page-load choreography.
