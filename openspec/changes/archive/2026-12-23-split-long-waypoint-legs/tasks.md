## 1. Split long legs

- [x] 1.1 Add `fill_indices` and `fill_locations` to `WaypointPlan`
- [x] 1.2 Add `_split_long_legs` to `french_tolls/waypoints.py` and call it from `plan_waypoints` unless the cap truncated the plan
- [x] 1.3 Pick the split point among the `SPLIT_TRIES` positions nearest the middle, with `_clearance`
- [x] 1.4 Catch `BudgetExhausted` during the split and keep the plan

## 2. Links

- [x] 2.1 Add the split points to the optimal link in `_describe`, and leave `waypoints` as it was
- [x] 2.2 Give split points the slots left in `_split_google_url` and `link_through`; leave `drive_waypoints` as it was

## 3. Tests

- [x] 3.1 Give `Graph` in `french_tolls/tests/graph.py` a segment length
- [x] 3.2 Test that a long leg is split, that a short route is not, that the cap holds, that a middle beside another road falls back to a neighbour, and that the budget keeps a valid plan
- [x] 3.3 Test in `french_tolls/integration` that split points fill the split route's link and the refuel link without displacing a waypoint, and stay out of `waypoints` and `drive_waypoints`
