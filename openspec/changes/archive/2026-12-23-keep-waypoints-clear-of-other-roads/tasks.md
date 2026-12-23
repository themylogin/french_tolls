# Tasks

The test command is `python -m pytest -q french_tolls/tests`.

## 1. Router client

- [x] 1.1 Add `Routers.nearby(location, number)` to `french_tolls/osrm.py`. It returns the segments of `/nearest`, nearest first. Verify with a test in `test_osrm_client.py`.

## 2. Waypoint search

- [x] 2.1 Snap the positions of the search with `nearby`, and keep the segments. Replace `_is_emittable` with `_clearance`. Ignore the node id 0.
- [x] 2.2 Reject a position with another road within `CLEARANCE_M`. Bound the fall-back with `FALLBACK_CANDIDATES`, and keep the furthest position that snaps onto the route. Where the leg to a clear earlier position fails, emit the verified position.
- [x] 2.3 Add `beside` to the test `Graph`. Add tests for the opposite carriageway, a road beyond the radius, a junction, a long dual carriageway, a clear position whose leg fails, the budget in the fall-back, and the node id 0. Verify with the test command.

## 3. Spec

- [x] 3.1 Update "A waypoint must snap back onto the optimal route unaided" in `openspec/specs/waypoint-route-search/spec.md`.
