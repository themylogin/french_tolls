# Proposal

## Why

A driver opened the Google Maps link of a journey from Marnes-la-Coquette to La Roche-Posay on a phone. Google put a waypoint on a different road, a few metres from the correct one, and the driver had to make a detour.

The search checks only the nearest segment of a waypoint. On the D910 south of Chartres, the waypoint `48.459906,1.570305` is on the route, and the opposite carriageway is 13.8 m away. When Google puts the waypoint on the other side, the trip gets about 6.5 km longer and has a U-turn. The waypoint `48.379592,1.448694` is on the node where the D910 meets the one-way Rue de Spoir. The phone turned it into the bar on that corner.

## What Changes

- The search reads the ten segments nearest a position, in the same `/nearest` request that snaps it. The number of requests per position does not change.
- A position is rejected when a segment within 30 m has a node that is not on the optimal route. A junction with another road is at 0 m, so it is rejected too.
- A node id of 0 is an end that the router did not resolve. The other end of the segment decides.
- The fall-back to an earlier position examines at most 16 positions for a clear one. After that it keeps the furthest examined position that snaps onto the route.
- Where the leg to a clear earlier position fails, the verified position is emitted, as before this change, if it snaps onto the route.

## Capabilities

### Modified Capabilities

- `waypoint-route-search`: "A waypoint must snap back onto the optimal route unaided" adds the 30 m clearance, the node id 0, and the bound on the fall-back.

## Impact

- Changed files: `french_tolls/osrm.py` (new `Routers.nearby`), `french_tolls/waypoints.py`, `french_tolls/tests/graph.py`, `french_tolls/tests/test_waypoints.py`, `french_tolls/tests/test_osrm_client.py`.
- Each snap of the search returns ten segments, not one.
- A fall-back can cost up to 16 snap requests and one leg for each waypoint.
- Unchanged: `Routers.snap` and its callers, the split-route stops.
