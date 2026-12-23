## Why

The waypoint search stops adding waypoints once the fast graph drives the optimal route. Google is not the fast graph. Over a long leg Google has room to prefer another road, and the link then drives somewhere the optimal route does not.

Marnes-la-Coquette to La Roche-Posay is the case. The optimal route is 301 km and pays no tolls. Its link carried 3 waypoints, and 195 km between Thivars and Charnizay had none. The fast graph drives that leg on the D910. Google drove it on the A11, the A28 and the A10: 379 km, with tolls. Six of the nine slots in the link were empty. A shorter leg is not safe either: Orléans to Clermont-Ferrand ended on 23 km that Google drove on the tolled A71 rather than the D2009.

## What Changes

- After the search, the free slots split the longest legs, origin and destination legs included, at the position nearest the middle by distance along the optimal route. This repeats until the slots run out or no leg is longer than 20 km.
- A split point must pass the clearance test of any waypoint. Of the 4 positions nearest the middle, the first clear one is kept, or else the nearest that snaps onto the route. Where none snaps onto the route, the leg is left as it is.
- A split point costs a snap and no leg request. Any part of a fastest path is a fastest path, so both halves of a verified leg still reproduce the route.
- Split points are kept apart from the waypoints, in `WaypointPlan.fill_indices` and `fill_locations`. `indices`, `locations`, `needed`, `complete` and `truncated_by` keep their meaning.
- A link places the waypoints, stops and stations first, as before, and gives split points only the slots left. A split point never displaces a waypoint, and never makes a link null.
- A plan cut by the cap is not split. A budget reached while splitting keeps the splits already made.

## Capabilities

### Modified Capabilities

- `waypoint-route-search`: free slots split long legs.
- `route-service`: `google_url` carries the split points; `waypoints` and `drive_waypoints` do not.
- `refuel-planning`: the link of a finished plan carries split points in the slots left.

## Impact

- `french_tolls/waypoints.py`: `plan_waypoints` calls `_split_long_legs` after the search.
- `french_tolls/route.py`: the optimal link, the split route's link and the refuel link add the split points. The answer's `waypoints` and `drive_waypoints` stay the needed waypoints, so the bot and the debug refinement keep the free slots for their Google corrections.
- On 18 test journeys, router requests grow from 1330 to 1968 in total; the most is Paris to Lille, from 6 to 42.
