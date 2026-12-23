# -*- coding=utf-8 -*-
"""Reducing the optimal route to the waypoints a fastest-path router (e.g.
Google Maps) needs.
"""
import bisect
from dataclasses import dataclass, field
import itertools
import logging

from .osrm import BudgetExhausted, NoRoute, Route, Routers, Snap

logger = logging.getLogger(__name__)

__all__ = ["Divergence", "WaypointPlan", "plan_waypoints"]

# The most intermediate waypoints a Google Maps directions URL carries.
MAX_WAYPOINTS = 9

# How far from a waypoint every road must belong to the optimal route. Google
# snaps a bare coordinate to its own geometry, a few metres off ours.
CLEARANCE_M = 30.0

# How many segments one `/nearest` request returns.
NEARBY_SEGMENTS = 10

# How many positions the fall-back examines for a clear one before it keeps the
# furthest that snaps onto the route.
FALLBACK_CANDIDATES = 16

# A leg longer than this is split while the link has waypoint slots left.
DENSE_LEG_M = 20_000.0

# How many positions around a leg's middle are tried as the point that splits it.
SPLIT_TRIES = 4


@dataclass(frozen=True)
class Divergence:
    """A stretch no waypoint can make a fastest-path router follow."""

    from_index: int
    to_index: int
    from_location: tuple[float, float]
    to_location: tuple[float, float]


@dataclass
class WaypointPlan:
    """The waypoints to put in a link, and how faithful that link is."""

    # Positions on the optimal route, in driven order, excluding the endpoints.
    indices: list[int] = field(default_factory=list)
    locations: list[tuple[float, float]] = field(default_factory=list)
    # How many the optimal route actually needed. May exceed len(locations) when
    # the cap or the budget cut the search short.
    needed: int = 0
    # Positions that only split a long leg, in driven order. A link carries them
    # in the slots the waypoints above leave free.
    fill_indices: list[int] = field(default_factory=list)
    fill_locations: list[tuple[float, float]] = field(default_factory=list)
    # False when the link does not reproduce the optimal route in full.
    complete: bool = True
    divergences: list[Divergence] = field(default_factory=list)
    # Why the plan is incomplete, where it is: "cap", "budget", or None.
    truncated_by: str | None = None


async def _reproduces(routers: Routers, optimal: Route, a: int, b: int,
                      start: Snap, end: Snap) -> bool:
    """Does the fastest route from position `a` to position `b` follow `optimal`?"""
    try:
        leg = await routers.fast(start, end)
    except NoRoute:
        return False

    want = optimal.node_ids[a:b + 1]
    got = leg.node_ids

    if a > 0 and got and got[0] == optimal.node_ids[a - 1]:
        got = got[1:]
    if b + 1 < len(optimal) and got and got[-1] == optimal.node_ids[b + 1]:
        got = got[:-1]

    return got == want


def _snap_at(optimal: Route, index: int, snaps: dict[int, Snap],
             origin: Snap, destination: Snap) -> Snap | None:
    """The cached snap for a position, if one has been taken."""
    if index == 0:
        return origin
    if index == len(optimal) - 1:
        return destination
    return snaps.get(index)


async def _snap_position(routers: Routers, optimal: Route, index: int, snaps: dict[int, Snap],
                         nearby: dict[int, tuple[Snap, ...]], origin: Snap,
                         destination: Snap) -> Snap | None:
    """Snap a position's coordinate with no hint, caching the result.

    The segments around it come in the same request, so judging the position as
    a waypoint later costs nothing.
    """
    cached = _snap_at(optimal, index, snaps, origin, destination)
    if cached is not None:
        return cached

    try:
        around = await routers.nearby(optimal.coordinates[index], NEARBY_SEGMENTS)
    except NoRoute:
        return None
    if not around:
        return None

    nearby[index] = around
    snaps[index] = around[0]
    return around[0]


def _on_route(snap: Snap, on_route: set[int]) -> bool:
    """Does the segment belong to the optimal route?

    An end the router gives as 0 is unknown and the other end decides. Counting
    it as off the route would reject the route's own one-way segments.
    """
    known = [n for n in snap.nodes if n]
    return bool(known) and all(n in on_route for n in known)


def _clearance(around: tuple[Snap, ...], on_route: set[int]) -> float | None:
    """How far the nearest road off the optimal route is, or None where it is nearest.

    A router handed the bare coordinate may land on that road -- the opposite
    carriageway, a service road, a slip road -- and drive somewhere else. A
    junction with another road is at 0.
    """
    if not around or not _on_route(around[0], on_route):
        return None
    for snap in around:
        if not _on_route(snap, on_route):
            return snap.distance_m
    return around[-1].distance_m if len(around) == NEARBY_SEGMENTS else float("inf")


async def plan_waypoints(routers: Routers, optimal: Route, origin: Snap,
                         destination: Snap, *, max_waypoints: int = MAX_WAYPOINTS) -> WaypointPlan:
    """Find the fewest waypoints that make the fast graph drive the optimal route.

    Greedy from the origin. From the current anchor, find the furthest position
    whose leg from that anchor reproduces the optimal route, emit it, and take it
    as the next anchor.

    The furthest position is found by growing the offset -- one node, two, four,
    doubling -- until a leg fails, then bisecting the last bracket. Growing
    before bisecting costs a number of requests proportional to the logarithm of
    the step actually taken rather than of the whole route's length.

    This relies on a prefix of a fastest path being a fastest path, so that a
    leg reproducing the route implies every shorter leg from the same anchor
    does. Where the router breaks a tie in favour of an equally fast alternative,
    the growth stops early; that costs one extra waypoint and never costs
    correctness, because every emitted waypoint is one whose own leg came back
    equal.

    The slots the search leaves free then go to splitting long legs.
    """
    plan = WaypointPlan()
    last = len(optimal) - 1
    if last <= 0:
        return plan

    on_route = set(optimal.node_ids)
    snaps: dict[int, Snap] = {}
    nearby: dict[int, tuple[Snap, ...]] = {}
    anchor = 0
    anchor_snap = origin

    async def snap_for_leg(index):
        return await _snap_position(routers, optimal, index, snaps, nearby, origin, destination)

    async def reaches(index):
        """Does the leg from the anchor to `index` reproduce the optimal route?"""
        snap = await snap_for_leg(index)
        if snap is None:
            return None
        if not await _reproduces(routers, optimal, anchor, index, anchor_snap, snap):
            return None
        return snap

    try:
        while anchor < last:
            reach = await _furthest_reach(reaches, anchor, last)

            if reach is None:
                # Nothing from here to the destination reproduces the optimal route.
                plan.divergences.append(Divergence(
                    from_index=anchor,
                    to_index=anchor + 1,
                    from_location=optimal.coordinates[anchor],
                    to_location=optimal.coordinates[anchor + 1],
                ))
                plan.complete = False
                anchor += 1
                anchor_snap = await snap_for_leg(anchor)
                if anchor_snap is None:
                    # Nothing to route the next leg from. Keep what is verified.
                    plan.complete = False
                    break
                continue

            index, snap = reach
            if index == last:
                break

            # The leg is verified. Now the position has to be one a router can
            # be handed: no other road near the bare coordinate. Where one is,
            # fall back towards the anchor.
            emit = await _emittable_at_or_before(snap_for_leg, nearby, index, anchor, on_route)

            if emit is None:
                # No position between the anchor and the furthest reach can be
                # handed to a router.
                plan.complete = False
                anchor, anchor_snap = index, snap
                continue

            emit_index, emit_snap = emit
            if emit_index != index:
                # A different position from the one whose leg was verified, so
                # its own leg is verified too. A prefix of a fastest path is a
                # fastest path, so this is expected to pass; it is asked because
                # "every emitted waypoint's leg was checked" is the one property
                # that makes the answer correct rather than plausible.
                if not await _reproduces(
                    routers, optimal, anchor, emit_index, anchor_snap, emit_snap
                ):
                    if _clearance(nearby.get(index, ()), on_route) is None:
                        plan.complete = False
                        anchor, anchor_snap = index, snap
                        continue
                    # The verified position, though not clear, still snaps onto the route.
                    emit_index, emit_snap = index, snap

            anchor, anchor_snap = emit_index, emit_snap

            plan.needed += 1
            if len(plan.indices) < max_waypoints:
                plan.indices.append(emit_index)
                plan.locations.append(optimal.coordinates[emit_index])
            else:
                # Past the cap the search keeps going, purely to report how many
                # the route really needed. The link itself cannot carry them.
                plan.complete = False
                plan.truncated_by = "cap"

    except BudgetExhausted:
        # Return what has been verified. A partial list of verified waypoints is
        # worth more to a driver than an error, and every one of them was
        # checked on the leg the driver drives.
        plan.complete = False
        plan.truncated_by = plan.truncated_by or "budget"

    if plan.truncated_by != "cap":
        try:
            await _split_long_legs(snap_for_leg, nearby, optimal, plan, max_waypoints, on_route)
        except BudgetExhausted:
            # Every split already made stands on its own.
            pass

    return plan


async def _split_long_legs(snap_for_leg, nearby: dict[int, tuple[Snap, ...]], optimal: Route,
                           plan: WaypointPlan, max_waypoints: int, on_route: set[int]):
    """Spend the free slots on splitting the longest legs, into `plan.fill_*`.

    The fast graph is only a model of Google, and the shorter a leg, the less
    room Google has to prefer another road. A point inside a verified leg needs
    no leg request: any part of a fastest path is a fastest path.
    """
    along = [0.0, *itertools.accumulate(optimal.segment_distance)]
    last = len(optimal) - 1
    unsplittable = set()

    while len(plan.indices) + len(plan.fill_indices) < max_waypoints:
        ends = [0, *sorted(plan.indices + plan.fill_indices), last]
        legs = [(along[b] - along[a], a, b) for a, b in zip(ends, ends[1:])
                if along[b] - along[a] > DENSE_LEG_M and (a, b) not in unsplittable]
        if not legs:
            return

        _length, a, b = max(legs)
        index = await _emittable_near_middle(snap_for_leg, nearby, a, b, along, on_route)
        if index is None:
            unsplittable.add((a, b))
            continue

        at = bisect.bisect(plan.fill_indices, index)
        plan.fill_indices.insert(at, index)
        plan.fill_locations.insert(at, optimal.coordinates[index])


async def _emittable_near_middle(snap_for_leg, nearby: dict[int, tuple[Snap, ...]], a: int, b: int,
                                 along: list[float], on_route: set[int]) -> int | None:
    """The position strictly between `a` and `b`, nearest the leg's middle, usable as a waypoint.

    The first of `SPLIT_TRIES` that is clear, or else the nearest that snaps onto the route.
    """
    half = (along[a] + along[b]) / 2
    candidates = sorted(range(a + 1, b), key=lambda i: (abs(along[i] - half), i))
    best = None
    for candidate in candidates[:SPLIT_TRIES]:
        if await snap_for_leg(candidate) is None:
            continue
        clearance = _clearance(nearby.get(candidate, ()), on_route)
        if clearance is None:
            continue
        if clearance >= CLEARANCE_M:
            return candidate
        if best is None:
            best = candidate

    return best


async def _emittable_at_or_before(snap_for_leg, nearby: dict[int, tuple[Snap, ...]], index: int,
                                  anchor: int, on_route: set[int]):
    """The furthest position at or before `index`, above `anchor`, usable as a waypoint.

    The first clear one within `FALLBACK_CANDIDATES` positions, or else the
    furthest that snaps onto the route: a slightly clearer position further back
    costs reach and buys little. Where none seen yet snaps onto the route, the
    walk goes on to the first that does.
    """
    first = None
    for examined, candidate in enumerate(range(index, anchor, -1)):
        if examined >= FALLBACK_CANDIDATES and first is not None:
            break

        snap = await snap_for_leg(candidate)
        if snap is None:
            continue
        clearance = _clearance(nearby.get(candidate, ()), on_route)
        if clearance is None:
            continue
        if clearance >= CLEARANCE_M:
            return candidate, snap
        if first is None:
            first = (candidate, snap)

    return first


async def _furthest_reach(works, anchor: int, last: int):
    """The furthest position from `anchor` whose leg reproduces the optimal route.

    Returns `(index, snap)`, or None when nothing between the anchor and the destination
    reproduces the route.
    """
    # Where the whole remainder reproduces the optimal route, no waypoint is
    # needed at all and one request settles it.
    snap = await works(last)
    if snap is not None:
        return last, snap

    # Grow: 1, 2, 4, 8, ...
    best = None
    step = 1
    lo_fail = None
    while True:
        index = min(anchor + step, last)
        if index == last:
            # Already probed above, and it failed.
            break

        snap = await works(index)
        if snap is not None:
            best = (index, snap)
        elif best is not None:
            lo_fail = index
            break

        step *= 2

    if best is None:
        # Nothing from here to the destination reproduces the optimal route.
        return None

    # Bisect between the furthest success and the first failure.
    lo = best[0]
    hi = lo_fail if lo_fail is not None else last
    while hi - lo > 1:
        mid = (lo + hi) // 2
        snap = await works(mid)
        if snap is None:
            hi = mid
        else:
            lo = mid
            best = (mid, snap)

    return best
