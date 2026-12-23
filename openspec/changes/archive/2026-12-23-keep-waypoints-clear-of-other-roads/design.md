# Design

## Decisions

### D1. One request gives the snap and the nearby segments

`Routers.nearby(location, number)` asks `/nearest` with `number`. The router finds the segments in order of distance and stops after `number`, so the first one is the answer of `Routers.snap`. The search keeps that first segment as the snap of the position and the others for the check. A second request for each candidate would double the snap requests.

`Routers.snap` does not change. The route ends and the refuel planning use it.

### D2. A radius of 30 m

Measured on the public OSRM server, 150 nodes of the fast route on the A10 from Paris to Tours:

| Radius | Nodes rejected |
|---|---|
| 10 m | 12 |
| 15 m | 114 |
| 20 m | 139 |
| 30 m | 143 |

The two carriageways are mostly 10 to 15 m apart in the graph. The reported waypoint was 13.8 m from the opposite one. A radius below 15 m does not reject it. Google's geometry is a few metres off the graph's, so the radius must be larger than the gap. 30 m covers the gap and that offset.

Along the D910, the fall-back found a clear position 4 nodes (79.7 m clearance) and 3 nodes (45.4 m) before the two waypoints of the report.

### D3. The fall-back is bounded

At 30 m nearly every motorway node is rejected. Without a bound, the walk snaps every node back to the previous junction, or to the anchor. After 16 positions, the walk keeps the furthest examined position whose nearest segment is on the route. This keeps the waypoint: a link without it does not drive the optimal route at all.

The furthest, not the clearest: a position a few metres clearer further back is no safer to a router, and costs reach. In a city centre no position is clear. From Orléans, keeping the clearest moved a waypoint back 200 m, and the search then needed a second one 16 m further on.

Where the walk finds a clear position but the leg to it fails, the verified position is emitted if its nearest segment is on the route, as before this change.

Where no examined position has its nearest segment on the route, the walk continues as before this change. So the search emits fewer waypoints than before only if the request budget runs out during the fall-back.

Alternative: a radius of 10 m. It accepts most motorway nodes and does not reject the reported waypoint. Rejected.

Alternative: emit nothing when no clear position is found. The link then follows the fastest route and its tolls. Rejected.

### D4. Node id 0

The router gives 0 for one end of some one-way segments, for example `[0, 170991905]` on the opposite carriageway of the D910. The other end decides. When 0 counts as off the route, the route's own one-way segments are rejected too.

A one-way side road of one segment that ends on the route node appears as `[0, <route node>]` and is not seen. Its other segments, and a road that leaves the route at that node, are seen.

## Risks / Trade-offs

- [On a long dual carriageway, the waypoint can stay 12 to 20 m from the opposite carriageway.] → Where none of 16 positions is clear, the fall-back keeps the furthest one, as before this change. The risk is unchanged there.
- [Up to 17 more requests for each waypoint.] → Nine waypoints add at most 153 requests. The dearest measured journey used 325 of the budget of 1000.
- [A phone can turn a waypoint into an address or a place.] → A waypoint away from junctions has fewer addresses near it. The change does not control this.
- [The split-route stops put a toll booth coordinate into the link with no check.] → Not changed. The OSRM via uses the same coordinate, and the driver must pass that booth. A different coordinate needs a new verification of the split route.
