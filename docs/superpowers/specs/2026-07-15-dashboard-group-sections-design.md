# Dashboard: Display Cards by Service Group

## Problem

The dashboard currently renders all visible service cards in one flat grid (`app/static/dashboard.js`, `renderGrid()`). Each service already carries a `group_name`, shown only as a small tag on the card. As the number of services grows, a flat grid makes it hard to scan services by team/system ownership. We want cards grouped visually by their `ServiceGroup`.

## Scope

Frontend-only change to `app/static/dashboard.js` and `app/static/dashboard.css` (or equivalent stylesheet). No backend, model, or API changes: `/api/services` already returns `group_id` and `group_name` per service, and `/api/dashboard/layout` already returns a flat `order`/`visible_service_ids` structure that this design reuses unchanged.

## Design

### Grouping and group order

- `renderGrid()` partitions the currently visible/ordered service list into groups keyed by `group_id`.
- Group section order follows the order groups first appear in the `services` array returned by `/api/services`, which the backend returns ordered by `group.id` ascending (creation order). No new "group order" concept or admin setting is introduced — every `Service.group_id` is mandatory (non-nullable in the schema), so there is no ungrouped case to handle.

### Rendering

- For each group, render a section: a heading (`<h3>` or similar) showing `group_name`, followed by a card grid (reusing the existing `.service-card` / `#card-grid`-style CSS) containing that group's cards in existing visual style.
- Within a group's section, card order is taken from the existing global `layout.order` array (unchanged persistence format), filtered down to that group's services — so a single flat `order` array continues to encode "order within whichever group each card belongs to."
- The group tag on individual cards (`.group-tag`) can be removed since the heading now conveys the group, but this is a minor cleanup — not required.

### Edit Layout / drag-and-drop

- Existing show/hide checkbox behavior (`isVisible`, `visible_service_ids`) is unchanged and applies per-card as today.
- Drag-and-drop reordering (`dragstart`/`dragover`/`drop`) stays scoped to within a single group's section: a drop handler only reacts to drags where the dragged card and the drop-target card share the same `group_id`. Dropping a card from one group's section onto a different group's section is a no-op (drag events on foreign-group cards are ignored). This keeps `layout.order` semantics unchanged — no cross-group move logic is introduced.

### Summary bar

- `renderSummary()` (the global Total/Up/Down counts at the top of the page) is unchanged — one summary bar reflecting all visible services across all groups, exactly as today. No per-group summary counts are added.

### WebSocket / polling updates

- `connectWebSocket()`'s `onmessage` handler and the 30s polling fallback already mutate the `services` array in place and call `renderGrid()` — this continues to work unchanged since grouping is computed fresh inside `renderGrid()` on every call.

## Out of scope

- Collapsible/expandable group sections.
- Reordering groups themselves (group section order is fixed by group creation order).
- Per-group summary counts.
- Any backend/API/model changes.
