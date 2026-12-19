# Field Service & Delivery Tracking App (Android)

An Android app for drivers and field technicians: today's stops in a planned
order with ETAs, a delivery status workflow (en route, arrived, in progress,
completed or failed) with GPS-checked arrival and proof of delivery, a live
route on Google Maps, and offline-first storage that syncs with the office
when there is signal.

**My role:** Android Developer

## What is built and what is not

| Part | Status |
|---|---|
| `core/`: status workflow, route planning, GPS track processing, offline sync and conflict rules, fleet simulation (plain Kotlin/JVM) | **built and tested** with Kotlin 2.0.21 and Gradle 8.11.1 (`--offline`), 33 JUnit tests passing |
| `app/`: Android app in Kotlin with Jetpack Compose, Room, WorkManager, fused location and Maps Compose | **not built locally**: it needs AndroidX, Room, WorkManager and Play services artifacts that were not available offline on the machine this was written on. It is written against those libraries' published APIs but has never been compiled, run on a device, or tested |

The app is deliberately thin: every rule it applies comes from `core`, which
is the tested part. A first CI job tries `:app:assembleDebug` on GitHub
Actions and is marked as allowed to fail.

## How it works

- **Status workflow** (`core/workflow`): ASSIGNED, EN_ROUTE, ARRIVED,
  IN_PROGRESS, then COMPLETED or FAILED (CANCELLED by the office). Arrival
  must be within 150 m of the site by GPS, or the driver confirms an override
  that is flagged for the office. Completion needs proof of delivery; failure
  needs a reason.
- **Route planning** (`core/route`): nearest neighbour then 2-opt, with travel
  time from straight-line distance x 1.3 at 25 km/h, so it works without a
  routing service. Lateness against customer time windows is penalised.
- **GPS trail** (`core/geo`): drops inaccurate fixes and impossible jumps,
  thins the line with Douglas-Peucker, and counts distance, moving time and stops.
- **Offline-first sync** (`core/sync`): edits apply locally at once and go into
  an outbox (Room table in the app). Uploads are ordered and idempotent (op
  ids), and conflicts with office edits are merged field by field: notes are
  append-only, the status further along the workflow wins, an office
  cancellation beats a stale update, but a completion with proof beats a
  cancellation the driver never saw.
- **App** (`app/`): Room tables for jobs, outbox and GPS fixes; a repository
  that runs core's `SyncEngine` over them; `SyncWorker` (WorkManager, network
  constraint, exponential backoff); a foreground `LocationTrackingService`;
  Compose screens for the stop list, job detail with workflow buttons, and the
  map with job markers, planned route and driven trail.

Details and diagrams: [`docs/architecture.md`](docs/architecture.md).

## Run it

Needs a JDK 17+ (the Gradle wrapper fetches Gradle 8.11.1 if it isn't cached).

```bash
./gradlew -p core test        # 33 tests: geo, track, workflow, routing, conflicts, sync
./gradlew -p core run         # simulate a fleet's day (seed 21); --args=7 for another seed
```

To build the app (not done here): open the project in Android Studio, add
`MAPS_API_KEY=...` and `SYNC_BASE_URL=...` to `local.properties`, and run
`./gradlew :app:assembleDebug`. There is no backend in this repository;
`InMemoryServer` in `core` is the reference for how one should merge changes.

## Layout

```
core/src/main/kotlin/.../core/
  model/Job.kt               Job, JobStatus, LatLng, ProofOfDelivery
  geo/Geo.kt, Track.kt       distances, bearings, GPS cleaning and simplification
  workflow/StatusWorkflow.kt transitions and their checks
  route/RoutePlanner.kt      ordering and ETAs
  sync/                      Change, ConflictResolver, SyncEngine, InMemoryServer
  sim/DaySimulation.kt       seeded fleet day
core/src/test/kotlin/        JUnit 4 tests
app/src/main/                Android app (not built): data/, sync/, location/, ui/
docs/architecture.md
```

## Results from the simulation

`./gradlew -p core run`: 4 drivers, 60 synthetic jobs around Bengaluru with
3-hour customer windows, noisy GPS with occasional outliers, two dead zones of
20-50 minutes per driver, about 7% failed deliveries, and one office
cancellation per driver mid-day.

| | Result |
|---|---|
| Nearest-neighbour route | 151.5 km, 38 of 60 stops late |
| Planned route (2-opt with window penalty) | 225.1 km, 0 stops late |
| Arrivals that needed a GPS override | 6 of 56 (bad fixes beyond 150 m) |
| Sync attempts / failed (dead zones) | 151 / 17 |
| Largest outbox while offline | 9 changes |
| Phone and server identical at end of day | yes, all 4 drivers |

The planned routes are longer because the planner trades distance for
punctuality; on distance alone, nearest neighbour wins here. In this seed no
dead zone overlapped an office edit, so the conflict rules are exercised by
the unit tests rather than by the simulation.

Running the simulation also found a real bug in the first version of the
conflict rules: an office cancellation that reached the server while the
driver was offline overwrote a delivery the driver had already completed with
proof. Completion with proof now wins and the conflict is recorded
(`COMPLETED_AFTER_CANCEL`).

## Next steps

- Build and run the app on a device; add Room migration and UI tests
- Road distances from a routing API when online, falling back to the current estimate
- Photo capture for proof of delivery, uploaded separately from the job record
- A small backend implementing the sync endpoints with the `InMemoryServer` rules
