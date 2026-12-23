# -*- coding=utf-8 -*-
"""The split route, as the route answer carries it for the bot to drive.

Here rather than in the unit suite: `route` loads the booth artefacts at import,
and the stops are real booths. It reaches no router. The routes are built, and
the split search that would find them is replaced by its result.
"""
import asyncio
from dataclasses import replace
import urllib.parse

from .. import route, splits
from ..config import config
from ..osrm import Route, Snap
from ..tolls import account
from ..waypoints import WaypointPlan

BOOTH_IDS = sorted(route.BOOTHS.booths)[:20]


def position(node_id):
    """`(longitude, latitude)` of a booth, or of a plain node on a line."""
    booth = route.BOOTHS.at(node_id)
    if booth is not None:
        return booth.latlon[1], booth.latlon[0]
    return 2.35 + 0.01 * node_id, 48.86


def built_route(node_ids):
    segments = len(node_ids) - 1
    return Route(
        node_ids=tuple(node_ids),
        coordinates=tuple(position(n) for n in node_ids),
        segment_distance=(1000.0,) * segments,
        segment_duration=(40.0,) * segments,
        distance=1000.0 * segments,
        duration=40.0 * segments,
        weight=40.0 * segments,
    )


def plan_of(optimal, indices, fill=()):
    return WaypointPlan(indices=list(indices), locations=[optimal.coordinates[i] for i in indices],
                        fill_indices=list(fill), fill_locations=[optimal.coordinates[i] for i in fill])


def split_route(optimal, stops_after):
    """`optimal` with a stop after each node of `stops_after`, as `{node: (exit, entrance)}`."""
    node_ids = []
    for node_id in optimal.node_ids:
        node_ids.append(node_id)
        if node_id in stops_after:
            exit_id, enter_id = stops_after[node_id]
            node_ids += list(dict.fromkeys([exit_id, enter_id]))
    return built_route(node_ids)


def super_optimal(monkeypatch, optimal, plan, stops_after):
    """What `_super_optimal` answers when the split search finds this split."""
    split = split_route(optimal, stops_after)
    candidate = splits.Candidate(
        stops=tuple(splits.Stop(exit_node=e, enter_node=n) for e, n in stops_after.values()),
        extra_time=120)

    async def found(routers, start, end, optimal_):
        return route._Split(route=split, stops=[(None, None, candidate)],
                            journey=account(route.BOOTHS, split.node_ids), saving=1.0, extra_time=120)

    monkeypatch.setattr(route, "_split_journey", found)
    return split, asyncio.run(route._super_optimal(None, None, None, optimal, plan))


def latlon(lonlat):
    return f"{lonlat[1]:.6f},{lonlat[0]:.6f}"


def link_waypoints(url):
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    return query["waypoints"][0].split("|")


def test_the_plain_nodes_are_not_booths():
    assert all(route.BOOTHS.at(n) is None for n in range(1, 41))


def test_the_drive_waypoints_keep_both_stops_where_the_link_is_withheld(monkeypatch):
    optimal = built_route(range(1, 31))
    plan = plan_of(optimal, [2, 5, 8, 11, 14, 17, 22, 26])
    a, b = (BOOTH_IDS[0], BOOTH_IDS[1]), (BOOTH_IDS[2], BOOTH_IDS[3])

    _split, answer = super_optimal(monkeypatch, optimal, plan, {12: a, 20: b})

    assert len(answer["drive_waypoints"]) == 9
    assert list(position(a[0])) in answer["drive_waypoints"]
    assert list(position(b[0])) in answer["drive_waypoints"]
    assert answer["google_url"] is None


def test_the_drive_waypoints_are_the_link_where_everything_fits(monkeypatch):
    optimal = built_route(range(1, 31))
    plan = plan_of(optimal, [4, 9, 16, 24])

    _split, answer = super_optimal(monkeypatch, optimal, plan, {12: (BOOTH_IDS[0], BOOTH_IDS[1])})

    assert len(answer["drive_waypoints"]) == 5
    assert [latlon(w) for w in answer["drive_waypoints"]] == link_waypoints(answer["google_url"])


def test_the_split_link_gives_the_free_slots_to_the_points_that_split_long_legs(monkeypatch):
    optimal = built_route(range(1, 31))
    plan = plan_of(optimal, [4, 9, 16, 24], fill=[2, 6, 13, 19, 21, 27])
    stop = (BOOTH_IDS[0], BOOTH_IDS[1])

    _split, answer = super_optimal(monkeypatch, optimal, plan, {12: stop})

    sent = link_waypoints(answer["google_url"])
    assert len(sent) == 9
    assert latlon(position(stop[0])) in sent
    assert all(latlon(optimal.coordinates[i]) in sent for i in plan.indices)
    # The bot is handed the needed waypoints and the stop, and keeps its slots for corrections.
    assert len(answer["drive_waypoints"]) == 5
    assert answer["waypoints"] == [list(optimal.coordinates[i]) for i in plan.indices]


def test_the_optimal_link_carries_the_split_points_and_the_answer_only_the_needed_ones():
    optimal = built_route(range(1, 31))
    plan = plan_of(optimal, [9, 20], fill=[4, 15, 25])

    answer = route._describe(optimal, plan, account(route.BOOTHS, optimal.node_ids))

    assert link_waypoints(answer["google_url"]) == [latlon(optimal.coordinates[i]) for i in (4, 9, 15, 20, 25)]
    assert answer["waypoints"] == [list(optimal.coordinates[i]) for i in (9, 20)]


def test_stops_that_do_not_fit_give_no_drive_waypoints(monkeypatch):
    optimal = built_route(range(1, 31))
    stops_after = {2 * i + 2: (BOOTH_IDS[i], BOOTH_IDS[i]) for i in range(10)}

    _split, answer = super_optimal(monkeypatch, optimal, plan_of(optimal, [5]), stops_after)

    assert answer["drive_waypoints"] is None


def test_a_stop_names_its_booths_and_where_the_route_reaches_it(monkeypatch):
    optimal = built_route(range(1, 31))
    exit_id, enter_id = BOOTH_IDS[0], BOOTH_IDS[1]

    split, answer = super_optimal(monkeypatch, optimal, plan_of(optimal, [5]), {12: (exit_id, enter_id)})

    [stop] = answer["stops"]
    assert stop["booths"] == [exit_id, enter_id]
    assert set(stop["booths"]) <= set(answer["booths"])
    assert split.node_ids[stop["index"]] == exit_id
    assert answer["nodes"][stop["index"]] == list(position(exit_id))


class FakeRouters:
    """Routes along `optimal`, and through a stop when asked for its exit booth."""

    def __init__(self, optimal, detours):
        self.optimal_route = optimal
        # The exit booth's position -> the `(exit, entrance)` the route crosses there.
        self.detours = detours
        self.vias = []

    async def snap(self, location, *, reach_m=None):
        return Snap(location=tuple(location), hint="h", nodes=(1, 2), distance_m=0.0)

    async def fast(self, start, end):
        return self.optimal_route

    async def optimal(self, start, end):
        return self.optimal_route

    async def route_via(self, base, start, vias, end):
        self.vias.append(list(vias))
        return split_route(self.optimal_route, {12: self.detours[vias[0]]})


def stretch(monkeypatch, routers, stops):
    async def plan(routers_, optimal, start, end, *, max_waypoints):
        return plan_of(optimal, [5, 20])

    monkeypatch.setattr(route, "Routers", lambda: routers)
    monkeypatch.setattr(route, "plan_waypoints", plan)
    return asyncio.run(route.stretch_through([2.36, 48.86], [2.65, 48.86], stops))


def test_a_stretch_is_routed_through_its_stop(monkeypatch):
    optimal = built_route(range(1, 31))
    exit_id, enter_id = BOOTH_IDS[0], BOOTH_IDS[1]
    routers = FakeRouters(optimal, {position(exit_id): (exit_id, enter_id)})

    answer = stretch(monkeypatch, routers, [(position(exit_id), frozenset({exit_id, enter_id}))])

    assert routers.vias == [[position(exit_id)]]
    assert list(position(exit_id)) in answer["super_optimal"]["drive_waypoints"]
    assert answer["super_optimal"]["stops"][0]["booths"] == [exit_id, enter_id]


def test_a_stretch_that_misses_the_entrance_booth_is_not_offered(monkeypatch):
    optimal = built_route(range(1, 31))
    exit_id, enter_id = BOOTH_IDS[0], BOOTH_IDS[1]
    routers = FakeRouters(optimal, {position(exit_id): (exit_id, exit_id)})

    answer = stretch(monkeypatch, routers, [(position(exit_id), frozenset({exit_id, enter_id}))])

    assert answer is None


class StationRouters:
    """Routes along `optimal` on both graphs, with legs that start at `leg_start` when asked for vias."""

    def __init__(self, optimal, leg_start):
        self.optimal_route = optimal
        self.leg_start = leg_start
        self.asked = []

    async def snap(self, location, *, reach_m=None):
        return Snap(location=tuple(location), hint="h", nodes=(1, 2), distance_m=0.0)

    async def fast(self, start, end):
        self.asked.append(("fast", ()))
        return self.optimal_route

    async def optimal(self, start, end):
        return self.optimal_route

    async def route_via(self, base, start, vias, end):
        self.asked.append((base, tuple(tuple(via) for via in vias)))
        return replace(self.optimal_route, leg_start=self.leg_start)


def test_a_station_stop_has_no_booths_and_is_reached_where_its_leg_starts(monkeypatch):
    optimal = built_route(range(1, 31))
    station = position(8)
    routers = StationRouters(optimal, leg_start=(0, 8))

    answer = stretch(monkeypatch, routers, [(station, frozenset())])

    [stop] = answer["super_optimal"]["stops"]
    assert stop["booths"] == []
    assert stop["index"] == 8
    assert stop["latlon"] == [station[1], station[0]]


def test_the_fast_route_of_a_stretch_goes_through_its_stations(monkeypatch):
    optimal = built_route(range(1, 31))
    station = position(8)
    routers = StationRouters(optimal, leg_start=(0, 8))

    stretch(monkeypatch, routers, [(station, frozenset())])

    assert (config.osrm_toll_url, (station,)) in routers.asked
    assert ("fast", ()) not in routers.asked


def test_a_stretch_with_a_station_and_no_booth_stop_is_offered(monkeypatch):
    optimal = built_route(range(1, 31))
    station = position(8)
    routers = StationRouters(optimal, leg_start=(0, 8))

    answer = stretch(monkeypatch, routers, [(station, frozenset())])

    assert answer is not None
    assert list(station) in answer["super_optimal"]["drive_waypoints"]
