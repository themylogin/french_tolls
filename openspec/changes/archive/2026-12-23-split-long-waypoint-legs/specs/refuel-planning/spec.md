# Spec Delta

## MODIFIED Requirements

### Requirement: The link of a finished plan keeps every chosen station

The link SHALL go through each chosen station and each split stop. It SHALL also go through the waypoints of the route's own Google Maps link that lie on the planned route. All waypoints SHALL be in route order, at most 9. When they are more than 9, the service SHALL drop route waypoints, each time the one nearest along the route to another waypoint, until 9 remain. When the chosen stations and the split stops alone are more than 9, `google_url` SHALL be null. The points that split the route's long legs SHALL NOT count among the route waypoints here: they take only the slots left, each to the one furthest along the route from the waypoints already placed.

#### Scenario: The waypoints fit

- **WHEN** the optimal route's link has 5 waypoints, and the plan has 2 chosen stations
- **THEN** the link has 7 waypoints, in route order

#### Scenario: Too many waypoints

- **WHEN** the optimal route's link has 8 waypoints, and the plan has 2 chosen stations
- **THEN** the link has 9 waypoints, both stations are among them, and the dropped waypoint is the route waypoint nearest along the route to another waypoint

#### Scenario: Too many stations

- **WHEN** the plan has 10 chosen stations
- **THEN** `google_url` is null
