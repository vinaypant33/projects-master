# Architecture

```
app/  (Android, Kotlin, Compose)          NOT BUILT LOCALLY
  ui/         JobListScreen, JobDetailScreen, RouteMapScreen + ViewModels
  data/       Room: JobEntity, OutboxEntity, FixEntity, DAOs; JobRepository
  sync/       SyncWorker (WorkManager), HttpSyncApi
  location/   LocationTrackingService (foreground, fused location), CurrentLocation
        |
        |  depends on (Gradle composite build)
        v
core/ (plain Kotlin/JVM, no Android imports)   BUILT AND TESTED
  model/      Job, JobStatus, LatLng, ProofOfDelivery
  workflow/   StatusWorkflow: allowed transitions, geofenced arrival, proof, failure reasons
  route/      RoutePlanner: nearest neighbour + 2-opt with time-window penalties, ETAs
  geo/        Geo (haversine, bearing, offset), Track (outlier filter, Douglas-Peucker, stops)
  sync/       Change, ConflictResolver, SyncEngine (outbox), InMemoryServer (reference backend)
  sim/        DaySimulation: a fleet's day through all of the above
```

Everything that decides something lives in `core`, so it can be tested on any
JDK without an emulator. The app is a thin shell: Room holds the state,
`JobRepository` loads it into core's `LocalStore`, runs the `SyncEngine`
operation, and writes the result back in one transaction.

## Status workflow

```
ASSIGNED ──> EN_ROUTE ──> ARRIVED ──> IN_PROGRESS ──> COMPLETED
   │          │   │          │             │
   │          │   └─> ASSIGNED (turned back)
   │          ├──────────────┴─────────────┴──> FAILED
   └──────────┴──> CANCELLED
```

- ARRIVED needs a GPS fix within 150 m of the site. Outside it, the driver can
  override; the event is marked as a manual override for the office.
- COMPLETED needs proof of delivery (who received it, optional photos).
- FAILED needs a reason; OTHER needs a description.
- COMPLETED, FAILED and CANCELLED are final.

## Offline-first sync

1. Every edit is applied to the local copy immediately and appended to the
   outbox with a unique op id and the server version it expects to land on.
2. `SyncWorker` runs when there is a network (periodically and right after an
   edit). It uploads the outbox in order, in batches.
3. The server merges each change (rules below), bumps the version, and
   remembers the op id. A retried upload (reply lost in a dead zone) is
   recognised and not applied twice.
4. The phone then pulls jobs whose server version is newer than its own and
   replays any still-queued edits on top, so the screen keeps the driver's work.

### Conflict rules (`ConflictResolver`)

A change conflicts when the server version moved since the phone's base
version (someone else edited the job). Two edits from the same phone in a row
do not conflict: each queued change expects the version the previous one
produces.

| Field | Rule |
|---|---|
| status | an office final status wins over a stale phone update, except that a completion with proof beats a cancellation (the delivery happened before the phone heard about it); otherwise the status further along the workflow wins; ties go to the later timestamp |
| notes | append-only; both sides kept, no duplicates |
| proof | the first proof recorded stays |

Every conflict is recorded (`STATUS_SUPERSEDED`, `COMPLETED_AFTER_CANCEL`,
`STATUS_MERGED`, `PROOF_KEPT`) so the office can review it.

## Route planning

Travel time is straight-line distance x 1.3 (road detour) at 25 km/h, so
planning works offline. Cost = km + 0.5 x minutes late. Nearest neighbour
gives a first route; 2-opt reverses stretches while the cost drops. With
customer time windows, the cheapest route is often longer than the greedy one
because it is not late.

## GPS trail

The tracking service stores a fix every 15 s. Before drawing or uploading,
`Track.clean` drops fixes with accuracy worse than 50 m or that imply more than
150 km/h, and `Track.simplify` (Douglas-Peucker, 8 m) thins the line.
