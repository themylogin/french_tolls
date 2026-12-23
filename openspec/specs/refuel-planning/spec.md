# refuel-planning Specification

## Purpose

Defines how the service finds the point on a route where the driver must refuel, which stations it considers, how it prices a stop at each one, and what `POST /api/refuel` accepts and returns.

## Requirements

### Requirement: The endpoint takes a journey, a route, a car, and the fuel or the range

`POST /api/refuel` SHALL take a JSON object with these keys: `from` and `to`, each a `[longitude, latitude]` pair; `route`, either `optimal` or `super_optimal`; `car`, an object with `fuel_type`, `tank_volume`, `consume_80`, `consume_130`, and `reserve_km`, the km of range at which the driver wants to refuel; and either `fuel`, the liters in the tank at the origin, or `range`, the km of range at the origin. A `reserve` key in `car` SHALL be ignored.

#### Scenario: A complete request

- **WHEN** the page sends `{"from": [2.35, 48.86], "to": [5.37, 43.30], "route": "optimal", "car": {"fuel_type": "diesel", "tank_volume": 50, "consume_80": 5.5, "consume_130": 7.2, "reserve_km": 50}, "fuel": 20}`
- **THEN** the service answers with the status 200 and a JSON object

#### Scenario: A complete request with the range

- **WHEN** the page sends the same request with `"range": 300` in place of `"fuel": 20`
- **THEN** the service answers with the status 200 and a JSON object

#### Scenario: A request from a page with a reserve in liters

- **WHEN** the `car` of the request also has `"reserve": 5`
- **THEN** the service answers as for the same request without it

### Requirement: The request carries the stations chosen so far

The request SHALL be allowed to carry `chosen`: the stations that the driver chose in this plan, in the order of choice. Each entry SHALL be an object with the numbers `latitude` and `longitude`. A request without `chosen` SHALL plan as with an empty list. A `chosen` that is not a list, has more than 20 entries, or has an entry without two finite numbers SHALL get the status 400 and SHALL cause no router request.

#### Scenario: A request without chosen stations

- **WHEN** the request has no `chosen` key
- **THEN** the service plans the first stop, as for `"chosen": []`

#### Scenario: Too many chosen stations

- **WHEN** the request has 21 entries in `chosen`
- **THEN** the service answers with the status 400, and sends no router request

#### Scenario: An entry without a position

- **WHEN** an entry of `chosen` is `{"latitude": 45.34}`
- **THEN** the service answers with the status 400

### Requirement: The service plans along the route that the page shows

The service SHALL route the journey again from `from` to `to`. For `optimal`, it SHALL use the optimal route of `route-service`. For `super_optimal`, it SHALL use the split route of `route-service`, through the same stops. When the journey has no split route, a `super_optimal` request SHALL get the status 404.

#### Scenario: The optimal route

- **WHEN** a request names `optimal`
- **THEN** the service plans along the route that `/api/calculate` returns as `optimal` for the same `from` and `to`

#### Scenario: The split route

- **WHEN** a request names `super_optimal`, and the journey has a split route with two stops
- **THEN** the service plans along the route through these two stops

#### Scenario: No split route

- **WHEN** a request names `super_optimal`, and `/api/calculate` returns no `super_optimal` for that journey
- **THEN** the service answers with the status 404

### Requirement: The planned route goes through the chosen stations

The service SHALL add the chosen stations to the planned route one at a time, in order. For each one, it SHALL place the station as the detour that listed it placed it, and route again. The route so far SHALL then be the detour route that was listed for that station. A station of a stop list SHALL be placed at the search point on the route so far. When the fuel lasts to the destination before such a station, the answer SHALL get the status 400. A station that the bot chose from a destination list or a cheaper list SHALL be placed at its route point, also when the fuel lasts.

#### Scenario: One chosen station

- **GIVEN** the first answer listed the station A with its detour route
- **WHEN** the request has `"chosen": [A]`
- **THEN** the planned route is that detour route through A

#### Scenario: Two chosen stations

- **WHEN** the request has `"chosen": [A, B]`, and B was listed in the answer to `"chosen": [A]`
- **THEN** the planned route goes through A and then B, and a list in the answer is for the third stop

#### Scenario: A station that the plan does not need

- **WHEN** the route through A already reaches the destination with more than its reserve fuel, and the request has `"chosen": [A, B]`
- **THEN** the service answers with the status 400

#### Scenario: A chosen cheaper station

- **GIVEN** a split route with the stop A at 300 km, the search point at 450 km, and the cheaper station D with its route point at 200 km
- **WHEN** the driver chooses D in the bot
- **THEN** the planned route goes through D and then A, as the cheaper detour through D did

#### Scenario: A chosen destination station

- **GIVEN** the fuel lasts to the destination
- **WHEN** the driver chooses the station E of the destination list in the bot
- **THEN** the planned route goes through E and then to the destination, as the detour through E did, and the bot plan needs no other stop

### Requirement: A failed route gives an error status

When the service cannot route the journey, it SHALL answer with the status 502 and a JSON object whose `error` key names the cause. The causes SHALL be the causes of `route-service`: `out_of_reach`, `no_route`, and `router_unavailable`.

#### Scenario: The router does not answer

- **WHEN** the routing service does not answer while the service rebuilds the route
- **THEN** the service answers with the status 502 and `{"error": "router_unavailable"}`

### Requirement: The speed of a segment uses the corrected travel time

The speed of a route segment SHALL be its distance divided by its router duration multiplied by `TIME_MULTIPLIER`.

#### Scenario: The correction makes a segment faster

- **GIVEN** `TIME_MULTIPLIER` is `0.9`
- **WHEN** a segment is 1,000 m long and the router gives it 40 s
- **THEN** the speed of the segment is 100 km/h

### Requirement: The consumption at a speed comes from the two car consumptions

Below 80 km/h, the consumption SHALL be `consume_80`. At 80 km/h and above, it SHALL be on the curve `a + b × v²` through `(80, consume_80)` and `(130, consume_130)`, where `v` is the speed in km/h. The curve SHALL also apply above 130 km/h.

#### Scenario: A speed between the two

- **GIVEN** `consume_80` is `6` and `consume_130` is `8`
- **WHEN** the speed is 105 km/h
- **THEN** the consumption is 6.881 L/100 km, rounded to three decimals

#### Scenario: The curve meets the two car values

- **GIVEN** `consume_80` is `6` and `consume_130` is `8`
- **WHEN** the speed is 80 km/h, and then 130 km/h
- **THEN** the consumption is 6 L/100 km, and then 8 L/100 km

#### Scenario: A slow speed

- **GIVEN** `consume_80` is `6`
- **WHEN** the speed is 50 km/h
- **THEN** the consumption is 6 L/100 km

#### Scenario: A fast speed

- **GIVEN** `consume_80` is `6` and `consume_130` is `8`
- **WHEN** the speed is 150 km/h
- **THEN** the consumption is 9.067 L/100 km, rounded to three decimals

### Requirement: No stop is planned when the fuel lasts to the destination

When the fuel left at the destination is more than the reserve fuel there, the answer SHALL have `stop_needed` false and `fuel_left`, the fuel left at the destination. The reserve fuel at the destination SHALL be `reserve_km` at `consume_130`. Without chosen stations, these SHALL be its only keys. The service SHALL then read no station and send no detour request.

#### Scenario: A short route

- **GIVEN** a route of 100 km at 130 km/h, `consume_130` is `6`, and the `reserve_km` is `50`
- **WHEN** the request has the `fuel` `40`
- **THEN** the answer is `{"stop_needed": false, "fuel_left": 34.0}`, and the service sends no detour request

#### Scenario: A reserve above the fuel left

- **GIVEN** a route of 100 km at 130 km/h, `consume_130` is `6`, and the `reserve_km` is `100`
- **WHEN** the request has the `fuel` `10`
- **THEN** the answer has `stop_needed` true, because the 4 L left at the destination are less than the 6 L of the reserve

#### Scenario: The fuel lasts after a chosen station

- **WHEN** the request has one chosen station, and the route through it reaches the destination with more than its reserve fuel
- **THEN** the answer has `stop_needed` false, `fuel_left`, and `route`, and the service sends no detour request

### Requirement: A finished plan carries its route

When `chosen` is not empty and the fuel lasts to the destination, the answer SHALL also carry `route`: an object with `nodes`, the `[longitude, latitude]` points of the planned route through the chosen stations, and `google_url`, a Google Maps link that drives it.

#### Scenario: The last stop is chosen

- **WHEN** the route through the chosen stations reaches the destination with 12.7 L
- **THEN** the answer has `stop_needed` false, `fuel_left` 12.7, and `route` with `nodes` and `google_url`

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

### Requirement: The candidates are the 30 nearest stations that sell the fuel of the car

A candidate SHALL be a station within 50 km of the search point, measured on the surface of the earth. It SHALL have a stored price for one of the station fuels that `car-parameters` gives for the fuel type of the car. The service SHALL take the 30 candidates nearest to the search point.

#### Scenario: A far station is not a candidate

- **WHEN** a station that sells diesel is 60 km from the search point of a diesel car
- **THEN** that station is not a candidate

#### Scenario: A station without the fuel is not a candidate

- **WHEN** a station 2 km from the search point sells only `E85 (E85)`
- **THEN** that station is not a candidate for a diesel, 95, or 98 car

#### Scenario: Many stations near the search point

- **WHEN** 40 stations within 50 km sell the fuel of the car
- **THEN** the service sends a detour request for the 30 nearest only

### Requirement: The price of a station is its lowest price for the fuel of the car

The price of a candidate SHALL be the lowest stored price among the station fuels of the car fuel type. The answer SHALL name the station fuel that has this price.

#### Scenario: A 95 car at a station with two 95 fuels

- **WHEN** a station has the prices `SP95-E10 (E10)` at `1.799` and `SP95 (E5)` at `1.859`, and the car uses `95`
- **THEN** the price of the station is `1.799`, and its fuel is `SP95-E10 (E10)`

### Requirement: The detour drives through the station on the same graph

The detour route SHALL go from the origin through the station to the destination, on the graph of the planned route. The detour SHALL also go through each split stop and each chosen station, in route order. The station SHALL come after those before the search point and before those after it.

#### Scenario: A detour on the split route

- **GIVEN** a split route with the stop A before the search point and the stop B after it
- **WHEN** the service routes the detour through a station
- **THEN** the detour goes through A, then the station, then B

#### Scenario: A detour after a chosen station

- **GIVEN** a split route with the stop B, and the chosen station C before the search point and before B
- **WHEN** the service routes the detour through a station
- **THEN** the detour goes through C, then the station, then B

### Requirement: The stop fills the tank

The liters bought SHALL be `tank_volume` minus the fuel left at the search point. After a walk by the range, the fuel left at the search point is not known, so the liters bought SHALL be `tank_volume` minus the reserve fuel at the search point, and at least 0. The answer SHALL give this value as `liters`.

#### Scenario: A stop at 5 L

- **GIVEN** the `tank_volume` is `50`
- **WHEN** the fuel left at the search point is 5 L
- **THEN** `liters` is `45`

#### Scenario: A stop after a walk by the range

- **GIVEN** the `tank_volume` is `50`, `consume_130` is `10`, the `reserve_km` is `80`, and the route after the search point runs at 130 km/h
- **WHEN** the request has a `range`, and the range reaches `reserve_km` on the route
- **THEN** `liters` is `42`

#### Scenario: A reserve longer than a full tank

- **GIVEN** the `tank_volume` is `50`, `consume_130` is `12`, the `reserve_km` is `500`, and the route after the search point runs at 130 km/h
- **WHEN** the request has a `range`, and the range reaches `reserve_km` on the route
- **THEN** `liters` is `0`

### Requirement: The cost of a stop is the fuel, the toll change, and the time

The cost of a candidate SHALL be the sum of three parts. The first is `liters` multiplied by the price. The second is the toll cost of the detour route minus the toll cost of the planned route. The third is the detour time in hours multiplied by `EUR_PER_HOUR`. The detour time SHALL be the duration of the detour route minus the duration of the planned route, both multiplied by `TIME_MULTIPLIER`.

#### Scenario: The three parts

- **GIVEN** `EUR_PER_HOUR` is `20`, and `liters` is `45`
- **WHEN** a station has the price `1.800`, the detour tolls are 2.10 € more, and the detour time is 600 s
- **THEN** the cost of that station is 86.43 €

#### Scenario: A detour that avoids a toll

- **WHEN** the detour route costs 3.00 € less in tolls than the planned route
- **THEN** the toll part of the cost is -3.00 €

### Requirement: A candidate without a detour route is left out

When the router finds no detour route through a candidate, the service SHALL leave out that candidate and SHALL continue with the others.

#### Scenario: A station that the router cannot reach

- **WHEN** the router reports no route through one candidate
- **THEN** the answer does not list that candidate, and lists the others

### Requirement: The answer lists the 10 cheapest stops

When the route has a search point, the answer SHALL be `{"stop_needed": true, "liters": <liters>, "stations": [...]}`. `stations` SHALL hold the 10 candidates with the lowest cost, from the lowest cost. Each entry SHALL carry `name`, `address`, `latitude`, `longitude`, `google_url`, `fuel`, `price`, `detour_duration` in seconds, `toll_difference`, `fuel_cost`, and `cost`. `google_url` SHALL open the position of the station in Google Maps.

#### Scenario: The cost decides the order, not the price

- **GIVEN** `EUR_PER_HOUR` is `20`, `liters` is `45`, and no detour changes the tolls
- **WHEN** station A has the price `1.800` and the detour time 600 s, and station B has the price `1.750` and the detour time 1,800 s
- **THEN** A comes before B, because A costs 84.33 € and B costs 88.75 €

#### Scenario: More than 10 candidates

- **WHEN** 30 candidates have a detour route
- **THEN** `stations` holds 10 entries

#### Scenario: The station position link

- **WHEN** a listed station is at latitude `48.209` and longitude `-3.818`
- **THEN** its `google_url` is `https://www.google.com/maps/search/?api=1&query=48.209000%2C-3.818000`

### Requirement: Each listed station carries its road distance from the origin

Each entry of `stations` SHALL also carry `distance`: the distance in metres that the detour route drives from the origin to the station. This distance SHALL include the split stops and the chosen stations before the station.

#### Scenario: The distance on the optimal route

- **WHEN** the detour route drives 52 km from the origin to the station and 48 km from the station to the destination
- **THEN** the `distance` of the station is `52000`

#### Scenario: The distance on the split route

- **GIVEN** the detour route drives 30 km to the split stop A, 25 km from A to the station, and then on through the stop B
- **WHEN** the station is listed
- **THEN** its `distance` is `55000`

#### Scenario: The distance after a chosen station

- **GIVEN** the detour route drives 220 km to the chosen station C, and 310 km from C to the station
- **WHEN** the station is listed
- **THEN** its `distance` is `530000`

### Requirement: Each listed station carries its road distance from the previous stop

Each entry of `stations` SHALL also carry `distance_from_previous`: the distance in metres that the detour route drives from the last chosen station to the station, through the split stops between them. Without chosen stations, it SHALL be equal to `distance`.

#### Scenario: The distance from the last chosen station

- **GIVEN** the detour route drives 220 km to the chosen station C, and 310 km from C to the station
- **WHEN** the station is listed
- **THEN** its `distance_from_previous` is `310000`

#### Scenario: A split stop between

- **GIVEN** the detour route drives 150 km from the chosen station C to the split stop B, and 180 km from B to the station
- **WHEN** the station is listed
- **THEN** its `distance_from_previous` is `330000`

#### Scenario: No chosen station

- **WHEN** a station is listed in the answer to a request without chosen stations
- **THEN** its `distance_from_previous` is its `distance`

### Requirement: Each listed station carries one badge or none

Each entry of `stations` SHALL also carry `badge`. It SHALL be `"24"` when the services of the station contain `Automate CB 24/24`. Else, it SHALL be `"Autoroute"` when an address line contains `autoroute` in any letter case. Else, it SHALL be `"Aire"` when an address line contains `aire`, not after a letter, then white space, then `de`, `des`, `du`, `d'`, or `d’`, in any letter case. Else, it SHALL be `null`.

#### Scenario: A station that sells at any hour

- **WHEN** the services of a station are `["Automate CB 24/24", "Lavage automatique"]`
- **THEN** its `badge` is `"24"`

#### Scenario: The 24 badge comes first

- **WHEN** a station has the service `Automate CB 24/24` and the address line `Autoroute A7`
- **THEN** its `badge` is `"24"`

#### Scenario: A motorway address in any letter case

- **WHEN** a station without `Automate CB 24/24` has the address line `Autoroute A7`, or the address line `aire de l'autoroute`
- **THEN** its `badge` is `"Autoroute"`

#### Scenario: A service area

- **WHEN** a station without `Automate CB 24/24` and without `autoroute` has one of the address lines `Aire de Beaune`, `aire des Volcans`, `aire du Poitou`, `aire d'Orange`, or `aire d’Orange`
- **THEN** its `badge` is `"Aire"`

#### Scenario: A service area glued to its motorway number

- **WHEN** a station without the two other badges has the address line `A71aire de ste thorette`
- **THEN** its `badge` is `"Aire"`

#### Scenario: A word that ends in aire

- **WHEN** a station without the two other badges has the address line `38460 Saint hilaire de brens` or `Zi portuaire des mielles`
- **THEN** its `badge` is `null`

#### Scenario: No rule matches

- **WHEN** a station has no services and the address lines `Rue de quimper` and `29520 Chateauneuf du faou`
- **THEN** its `badge` is `null`

### Requirement: An empty list says that no station is near

When the search point has no candidate, or no candidate has a detour route, the answer SHALL be `{"stop_needed": true, "liters": <liters>, "stations": []}`.

#### Scenario: No station near the search point

- **WHEN** no station within 50 km of the search point sells the fuel of the car
- **THEN** the answer has `stop_needed` true and an empty `stations` list

### Requirement: With a range, the search point is where the range first reaches the range reserve

With `range`, the service SHALL follow the route from the origin and subtract the distance of each segment, in km, from the range. It SHALL use no consumption. The search point SHALL be the first route point where the range left is `reserve_km` or less. When `range` is `reserve_km` or less, the search point SHALL be the origin.

#### Scenario: The range reaches the range reserve on the route

- **GIVEN** a route of 10 segments of 10 km, and the `reserve_km` is `50`
- **WHEN** the request has the `range` `80`
- **THEN** the search point is the end of the third segment

#### Scenario: A range at or below the range reserve

- **GIVEN** the `reserve_km` is `50`
- **WHEN** the request has the `range` `50` or `40`
- **THEN** the search point is the origin

### Requirement: After a chosen station, a range plan walks by the fuel

With `range` and chosen stations, the walk by the range SHALL apply only up to the first chosen station. From each chosen station on, the walk SHALL be the walk by the fuel, with `tank_volume` liters.

#### Scenario: The walk after a chosen station

- **GIVEN** the `tank_volume` is `50`, the `reserve_km` is `50`, and the planned route uses 1 L per 10 km segment at 130 km/h after the chosen station C, with `consume_130` `10`
- **WHEN** the request has a `range` and `"chosen": [C]`
- **THEN** the search point is 45 segments after C, whatever the range was at the origin

### Requirement: A range plan refuses a station that it does not need

With `range`, when the range left at the destination is more than `reserve_km` and `chosen` is not empty, the answer SHALL get the status 400.

#### Scenario: A station after a lasting range

- **GIVEN** a route of 100 km, and the `reserve_km` is `50`
- **WHEN** the request has the `range` `300` and one chosen station
- **THEN** the service answers with the status 400

### Requirement: No stop is planned when the range lasts to the destination

With `range` and no chosen station, when the range left at the destination is more than `reserve_km`, the answer SHALL be `{"stop_needed": false, "range_left": <km>}`, with the km rounded to two decimals. The service SHALL then read no station and send no detour request.

#### Scenario: A short route

- **GIVEN** a route of 100 km, and the `reserve_km` is `50`
- **WHEN** the request has the `range` `183.4`
- **THEN** the answer is `{"stop_needed": false, "range_left": 83.4}`, and the service sends no detour request

#### Scenario: A range reserve above the range left

- **GIVEN** a route of 100 km, and the `reserve_km` is `90`
- **WHEN** the request has the `range` `183.4`
- **THEN** the answer has `stop_needed` true

### Requirement: The endpoint refuses a car outside its limits

The service SHALL refuse a `car` with a missing key or a value outside the limits of `car-parameters`: a whole `tank_volume` of 30 or more, a `fuel_type` of `diesel`, `95`, or `98`, each consumption more than 0 and less than 30, with `consume_130` not less than `consume_80`, and a `reserve_km` from 0 to 500. A refused request SHALL get the status 400 and SHALL cause no router request.

#### Scenario: A tank below the limit

- **WHEN** the request has the `tank_volume` `29`
- **THEN** the service answers with the status 400, and sends no router request

#### Scenario: A lower consumption at 130 km/h

- **WHEN** the request has the `consume_80` `7.2` and the `consume_130` `5.5`
- **THEN** the service answers with the status 400

#### Scenario: A reserve above the limit

- **WHEN** the request has the `reserve_km` `501`
- **THEN** the service answers with the status 400, and sends no router request

#### Scenario: A reserve of 0 is valid

- **WHEN** the request has the `reserve_km` `0` and valid other values
- **THEN** the service accepts the request

#### Scenario: A car without a reserve

- **WHEN** the `car` of the request has no `reserve_km` key, even with a `reserve` key
- **THEN** the service answers with the status 400

### Requirement: The endpoint refuses a fuel or a range outside its limits

The request SHALL have exactly one of `fuel` and `range`. `fuel` SHALL be a number from 0 to `tank_volume`. `range` SHALL be a number from 0 to 3000. Any other request SHALL get the status 400 and SHALL cause no router request.

#### Scenario: More fuel than the tank holds

- **WHEN** the request has the `tank_volume` `50` and the `fuel` `51`
- **THEN** the service answers with the status 400

#### Scenario: An empty tank is valid

- **WHEN** the request has the `fuel` `0` and valid other values
- **THEN** the service accepts the request

#### Scenario: A range above the limit

- **WHEN** the request has the `range` `3001` and no `fuel`
- **THEN** the service answers with the status 400

#### Scenario: Both the fuel and the range

- **WHEN** the request has the `fuel` `20` and the `range` `300`
- **THEN** the service answers with the status 400

#### Scenario: Neither the fuel nor the range

- **WHEN** the request has neither `fuel` nor `range`
- **THEN** the service answers with the status 400

### Requirement: The endpoint refuses an unknown route

The `route` of the request SHALL be `optimal` or `super_optimal`. Any other value SHALL get the status 400 and SHALL cause no router request.

#### Scenario: An unknown route

- **WHEN** the request has the `route` `fast`
- **THEN** the service answers with the status 400

### Requirement: A walk by the fuel subtracts what each segment uses

A walk by the fuel SHALL follow the route from its start and subtract the fuel that each segment uses. The fuel that a segment uses SHALL be its distance in km multiplied by its consumption, divided by 100. The walk SHALL start at the origin with `fuel` liters, or at the last chosen station with `tank_volume` liters.

#### Scenario: One segment

- **GIVEN** a segment of 10 km at 130 km/h, and `consume_130` is `10`
- **WHEN** the walk passes it with 10 L
- **THEN** 9 L are left after it

### Requirement: The search point is where the fuel left lasts only the reserve km

The reserve fuel at a route point SHALL be the fuel that the next `reserve_km` of the route use from that point, by the consumption of each segment. A segment that these km cover only in part SHALL count for that part. Each km past the destination SHALL use `consume_130`. The search point of a walk by the fuel SHALL be its first route point where the fuel left is the reserve fuel there or less.

#### Scenario: The tank reaches the reserve on the route

- **GIVEN** a route of 10 segments, each 10 km long at 130 km/h, `consume_130` is `10`, and the `reserve_km` is `50`
- **WHEN** the request has the `fuel` `10`
- **THEN** the search point is the end of the fifth segment, where 5 L are left

#### Scenario: A larger reserve

- **GIVEN** the same route and car, with the `reserve_km` `80`
- **WHEN** the request has the `fuel` `10`
- **THEN** the search point is the end of the second segment

#### Scenario: A slow road ahead

- **GIVEN** `consume_80` is `6`, `consume_130` is `10`, the `reserve_km` is `50`, and the route runs 60 km at 50 km/h after the point P
- **WHEN** the walk reaches P with 3 L
- **THEN** the reserve fuel at P is 3 L, and P is the search point

#### Scenario: The reserve runs past the destination

- **GIVEN** `consume_130` is `10`, the `reserve_km` is `50`, and the destination is 20 km at 130 km/h after the point P
- **WHEN** the walk reaches P
- **THEN** the reserve fuel at P is 5 L: 2 L for the 20 km of the route and 3 L for the 30 km past the destination

#### Scenario: The reserve or less at the origin

- **GIVEN** the reserve fuel at the origin is 5 L
- **WHEN** the request has the `fuel` `4` or `5`
- **THEN** the search point is the origin

#### Scenario: The walk restarts at the last chosen station

- **GIVEN** the `tank_volume` is `50`, the `reserve_km` is `50`, and the planned route uses 1 L per 10 km segment at 130 km/h after the chosen station C, with `consume_130` `10`
- **WHEN** the request has `"chosen": [C]`
- **THEN** the search point is 45 segments after C, whatever the tank held before C

### Requirement: The bot plan lists the stations at the destination

For the bot, when no stop is needed and no station is chosen, the plan SHALL take the destination as the search point. It SHALL find the candidates, route their detours, and list up to 10 stations, as for a stop. The answer of `POST /api/refuel` SHALL NOT change.

#### Scenario: The candidates are near the destination

- **GIVEN** the fuel lasts to the destination
- **WHEN** station A is 2 km from the destination and station B is 2 km from the origin, and both sell the fuel
- **THEN** the bot plan lists A and does not list B

#### Scenario: The cost decides the order

- **GIVEN** `EUR_PER_HOUR` is `20`, the stop at the destination buys 45 L, and no detour changes the tolls
- **WHEN** station A sells at `1.800` with the detour time 600 s, and station B sells at `1.750` with the detour time 1,800 s
- **THEN** A comes before B

#### Scenario: No station near the destination

- **WHEN** the fuel lasts, and no station within 50 km of the destination sells the fuel
- **THEN** the bot plan lists no station, and routes no detour

#### Scenario: The endpoint does not change

- **GIVEN** a route of 100 km at 130 km/h, `consume_130` is `6`, and the `reserve_km` is `50`
- **WHEN** the page sends the `fuel` `40`
- **THEN** the answer is `{"stop_needed": false, "fuel_left": 34.0}`, and the service routes no detour

### Requirement: The stop at the destination fills the tank

The stop at the destination SHALL buy `tank_volume` minus the fuel left at the destination. After a walk by the range, it SHALL buy `tank_volume` minus the reserve fuel at the destination, and at least 0.

#### Scenario: A stop after a walk by the fuel

- **GIVEN** the `tank_volume` is `50`
- **WHEN** 17 L are left at the destination
- **THEN** the cost of each station at the destination uses a stop of 33 L

#### Scenario: A stop after a walk by the range

- **GIVEN** the `tank_volume` is `50`, `consume_130` is `10`, and the `reserve_km` is `50`
- **WHEN** the range lasts to the destination
- **THEN** the cost of each station at the destination uses a stop of 45 L

### Requirement: The reference price is the lowest price of the list

For the bot, the reference price of a stop list or a destination list SHALL be the lowest price among its stations. A list without stations SHALL have no reference price and a share of 0.

#### Scenario: The cheapest station is not first

- **WHEN** the stop list has station A at `1.800` with a short detour, then station B at `1.750`
- **THEN** the reference price is `1.750`

#### Scenario: A destination list

- **WHEN** the fuel lasts, and the destination list has station A at `1.820`, then station B at `1.790`
- **THEN** the reference price is `1.790`

#### Scenario: An empty stop list

- **WHEN** no station within 50 km of the search point sells the fuel
- **THEN** the share is 0

### Requirement: The share counts the stored stations below the reference price

The share SHALL be the percentage of the stored stations with a price for the fuel of the car that are below the reference price. It SHALL be rounded up to a whole number. The price of a stored station SHALL be its lowest price among the station fuels of the car. The route SHALL have no effect on the share.

#### Scenario: A whole share

- **WHEN** 1,800 of 12,000 stored stations with the fuel are below the reference price
- **THEN** the share is 15

#### Scenario: A share rounded up

- **WHEN** 3 of 200 stored stations with the fuel are below the reference price
- **THEN** the share is 2

#### Scenario: A cheaper station far from the route

- **WHEN** a station 300 km from the route sells the fuel below the reference price
- **THEN** it counts in the share

#### Scenario: A station without the fuel

- **GIVEN** a diesel car
- **WHEN** a stored station sells only `SP95-E10 (E10)`
- **THEN** it counts in neither number of the share

### Requirement: The cheaper search waits for a request

The plan SHALL route no detour through a cheaper station. A separate cheaper search SHALL use the planned route, the start of the walk, the search point, the reference price, and the liters of a list. It SHALL route no planned route again.

#### Scenario: The stop list

- **WHEN** a station within 5 km of the route is below the reference price
- **THEN** the plan routes the planned route and the detours of its candidates, and no detour through that station

#### Scenario: The cheaper search

- **WHEN** the cheaper search keeps 3 stations
- **THEN** it sends 3 router requests, one detour through each station

### Requirement: The route stations lie near the route before the search point

A route station SHALL sell the fuel of the car and be 5 km or less, by great-circle distance, from a route point of the walk, up to the search point included. The points of the walk SHALL start at the origin, or after the point of the last chosen station. The route point of a route station SHALL be the nearest of these points.

#### Scenario: A station near the road

- **WHEN** a station that sells the fuel is 4 km from a route point before the search point
- **THEN** it is a route station

#### Scenario: A station far from the road

- **WHEN** a station that sells the fuel is 6 km from every route point
- **THEN** it is not a route station

#### Scenario: A station after the search point

- **WHEN** a station is 1 km from a route point after the search point, and more than 5 km from every point before it
- **THEN** it is not a route station

#### Scenario: A station on the route of a destination list

- **GIVEN** the fuel lasts to the destination
- **WHEN** a station that sells the fuel is 1 km from a route point halfway to the destination
- **THEN** it is a route station

#### Scenario: A station before the last chosen station

- **GIVEN** the chosen station C at 400 km from the origin
- **WHEN** a station is 1 km from the route point at 350 km, and more than 5 km from every point after C
- **THEN** it is not a route station

#### Scenario: A station at the last chosen station

- **GIVEN** the chosen station C
- **WHEN** a station is 1 km from the route point of C, and more than 5 km from every later point
- **THEN** it is not a route station

#### Scenario: A station without the fuel

- **GIVEN** a diesel car
- **WHEN** a station 1 km from the route sells only `SP95-E10 (E10)`
- **THEN** it is not a route station

### Requirement: The cheaper stations are the latest route stations below the reference price

The cheaper stations SHALL be the route stations with a price below the reference price. The search SHALL keep the 10 with the latest route point, then the lower price, then the lower station id. It SHALL list the kept stations that the router reaches by cost, with the liters of the list, and then by station id.

#### Scenario: The cost decides the order

- **GIVEN** `EUR_PER_HOUR` is `20`, the stop list buys 45 L, the reference price is `1.800`, and no detour changes the tolls
- **WHEN** station A sells at `1.700` with the detour time 60 s, and station B sells at `1.690` with the detour time 1,800 s
- **THEN** A comes before B, because A costs 76.83 € and B costs 86.05 €

#### Scenario: An equal price is not cheaper

- **GIVEN** the reference price is `1.800`
- **WHEN** a route station sells at `1.800`
- **THEN** it is not a cheaper station

#### Scenario: More than 10 cheaper stations

- **WHEN** 12 route stations are below the reference price
- **THEN** the search keeps the 10 with the latest route point

#### Scenario: An unreachable cheaper station

- **WHEN** the search keeps 3 stations, and the router finds no route through one of them
- **THEN** the search lists 2 stations, and no other station replaces it

### Requirement: A cheaper detour goes through the station at its route point

The cheaper detour SHALL go from the origin through the station to the destination, on the graph of the planned route. It SHALL also go through each split stop and chosen station, in route order. The station SHALL come after those before its route point and before those after it. No more than four detour requests SHALL be open at once.

#### Scenario: A split stop between the station and the search point

- **GIVEN** a split route with the stop A at 300 km and the stop B at 500 km, and the search point at 450 km
- **WHEN** the search routes the detour through a cheaper station with its route point at 200 km
- **THEN** the detour goes through the station, then A, then B

#### Scenario: Ten cheaper stations

- **WHEN** the search keeps 10 stations
- **THEN** it routes one detour through each, with no more than four requests open at once

### Requirement: Each cheaper station carries the keys of a listed station

Each cheaper station SHALL carry the keys of an entry of `stations`, from its own detour. Its `distance` and `distance_from_previous` SHALL run to the station through the split stops and chosen stations before it. Its cost SHALL use the liters of the list.

#### Scenario: The distance from the last chosen station

- **GIVEN** the chosen station C
- **WHEN** the cheaper detour drives 220 km to C, and then 80 km from C to the station
- **THEN** the `distance` of the station is `300000`, and its `distance_from_previous` is `80000`
