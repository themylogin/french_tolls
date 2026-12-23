# Spec Delta

## MODIFIED Requirements

### Requirement: A waypoint must snap back onto the optimal route unaided

Before a position is emitted as a waypoint, the segments nearest its coordinate SHALL be read from the untouched graph **without a hint**, ten of them in one `/nearest` request. The nearest segment SHALL be part of the optimal route, and no segment within 30 m SHALL have a node that is not on the optimal route. Where this fails, the position SHALL be rejected and the search SHALL fall back to the nearest earlier position that passes.

A node id of 0 is an end that the router did not resolve. It SHALL NOT decide whether a segment is part of the optimal route; the other end decides. A segment with no resolved end SHALL count as off the route.

The fall-back SHALL examine at most 16 positions for one that passes. After that it SHALL emit the furthest examined position whose nearest segment is part of the route. A position hardly clearer further back buys nothing a router can tell apart, and costs reach: in a city centre no position is clear. Where no examined position has its nearest segment on the route, the fall-back SHALL continue to the first position that has it.

Whether a position is emittable SHALL NOT take part in finding the furthest reach. They are two different questions, and letting the first end the search makes it emit a waypoint a few metres into a journey whose two routes are the same road. A snap taken to route a leg from SHALL NOT be handed out as an emittable waypoint without being checked; caching the snap for both purposes is what makes that possible.

Where a position is emitted that is not the furthest reach, its own leg from the anchor SHALL be verified before it is emitted. Where that leg fails, the furthest reach SHALL be emitted instead if its nearest segment is part of the route.

A waypoint is handed to a router that has only the coordinate. That router snaps it to its own geometry, which lies a few metres off the graph's, and a phone can turn it into the nearest address first. Where another road passes near the coordinate — the opposite carriageway of a dual carriageway, a parallel service road, a slip road, a road at a junction — the router can put the waypoint on that road, and it then drives somewhere else entirely. Pinning the leg with a hint hides that, because the hint names the carriageway the coordinate alone does not.

The two carriageways of a dual carriageway are mostly 10 to 15 m apart in the graph. On a motorway nearly every node is within 30 m of the opposite carriageway, so there the bound of 16 positions applies and the waypoint keeps a part of the risk.

Waypoint coordinates SHALL be reported to six decimal places, the precision the geometry carries.

#### Scenario: A waypoint on the opposite carriageway is rejected

- **WHEN** the chosen position's coordinate snaps, unaided, to a segment that is not part of the optimal route
- **THEN** that position is not emitted, and an earlier position is used instead

#### Scenario: A waypoint beside the opposite carriageway is rejected

- **WHEN** the chosen position's coordinate snaps onto the optimal route, and the opposite carriageway is 13.8 m away
- **THEN** that position is not emitted, and an earlier position is used instead

#### Scenario: A waypoint on a junction is rejected

- **WHEN** the chosen position is a node that the optimal route shares with another road
- **THEN** that position is not emitted, and an earlier position is used instead

#### Scenario: A road beyond 30 m does not reject a waypoint

- **WHEN** the nearest road off the optimal route is 45 m from the chosen position
- **THEN** that position is emitted

#### Scenario: A long dual carriageway

- **WHEN** each of the 16 positions before the furthest reach is within 30 m of the opposite carriageway
- **THEN** the search stops the fall-back there, and emits the furthest of the 16

#### Scenario: A waypoint is reported at full precision

- **WHEN** a waypoint is emitted
- **THEN** its latitude and longitude carry six decimal places
