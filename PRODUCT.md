# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React, TypeScript, Vite, Tailwind CSS, and FastAPI

## Users

Registered blood donors who use the platform to check their status, find blood requests, review donation history, receive notifications, communicate with requesters, and update their availability or profile.

## Product Purpose

BloodCoord helps donors respond to nearby blood needs while keeping phone numbers and personal contact information private.

## Positioning

The platform connects verified donors with requesters through a role-based dashboard and in-platform communication flow.

## Operating Context

Donors use the dashboard on desktop and mobile devices, often to scan eligibility, availability, active requests, recent notifications, and donation history quickly.

## Capabilities and Constraints

- Existing routes include dashboard overview, blood requests, donation history, messages, profile, and search.
- Existing backend functionality and API contracts must remain unchanged.
- Donor identity and verification are role-based.
- The redesign applies to the complete frontend visual experience, with dashboard redesign as the first priority.

## Brand Commitments

- Product name: BloodCoord.
- Blood donation identity and privacy-oriented communication remain central.
- The current warm red, bone, and near-black palette is reference evidence, not visual authority for the redesign.

## Evidence on Hand

- Donor dashboard overview: `frontend/src/pages/donor-dashboard-page.tsx`
- Donor navigation: `frontend/components/ui/donor-navbar.tsx`
- Existing routes and frontend components under `frontend/src` and `frontend/components`

## Product Principles

- Keep urgent donor actions immediately visible.
- Preserve recognizable dashboard behavior and route structure.
- Optimize for fast scanning and frequent mobile use.
- Do not invent service claims or alter functionality.

## Accessibility & Inclusion

- Maintain keyboard usability and visible focus states.
- Preserve readable text contrast and responsive layouts.
