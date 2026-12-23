# Spec Delta

## ADDED Requirements

### Requirement: Free waypoint slots split long legs

After the search, while the waypoints and split points together are fewer than the cap, the system SHALL split the longest leg longer than 20 km. A leg runs between two consecutive points of either kind, origin and destination included, and its length is the distance along the optimal route.

The split point SHALL be the first of the 4 positions nearest the leg's middle by distance that passes the emittability test of any waypoint, or else the nearest of them whose nearest segment is part of the route. Where none of the 4 has its nearest segment on the route, the leg SHALL be left alone.

The fast graph is a model of Google, not Google. Over a long leg Google has room to prefer another road.

A split point SHALL NOT need a leg request of its own, and is the one exception to verifying every emitted waypoint from its anchor. Any part of a fastest path is a fastest path, so both halves of a verified leg still reproduce the optimal route.

Split points SHALL be kept apart from the waypoints the route needed. They SHALL NOT count towards the number needed, and SHALL NOT change whether the answer is complete or why it is not. A link SHALL place the needed waypoints first and give split points only the slots left. A plan truncated by the cap SHALL NOT be split. Where the budget is reached during the split, the splits already made SHALL be kept.

#### Scenario: A long leg with free slots

- **WHEN** the search leaves a 195 km leg and six free slots
- **THEN** the leg is split until the slots run out or no leg is longer than 20 km, and the waypoints and the number needed are unchanged

#### Scenario: A short journey

- **WHEN** the whole journey is shorter than 20 km
- **THEN** no split point is added

#### Scenario: The middle lies beside another road

- **WHEN** the position nearest a leg's middle fails the emittability test
- **THEN** the next nearest position that passes splits the leg
