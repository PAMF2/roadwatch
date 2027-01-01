"""`evaluate.link`: which logged incidents count as near an alarm in place and time."""
import numpy as np

from roadwatch import evaluate


def _inc(lat, lon, t):
    return {"lat": lat, "lon": lon, "_t": t}


def test_link_keeps_window_edges_and_radius_whatever_the_order_of_the_log():
    # about 111 m per 0.001 degree of latitude; the log is not in time order
    incidents = [_inc(34.000, -118.0, 160.0),     # 0: 60 min after, at the place        -> edge of `after`, kept
                 _inc(34.001, -118.0, 70.0),      # 1: 30 min before, 111 m away         -> edge of `before`, kept
                 _inc(34.000, -118.0, 160.5),     # 2: half a minute past the window     -> out
                 _inc(34.100, -118.0, 100.0),     # 3: same minute, 11 km away           -> out
                 _inc(34.000, -118.0, 69.0)]      # 4: a minute too early                -> out
    lat = np.array([34.0, 34.0, np.nan, 34.0])
    lon = np.array([-118.0, -118.0, -118.0, -118.0])
    t = np.array([100.0, 5000.0, 100.0, np.nan])
    got = evaluate.link(lat, lon, t, incidents, 30, 60, radius=3000)
    assert [list(js) for js in got] == [[0, 1], [], [], []]


def test_link_with_no_incidents_or_no_points():
    assert [list(js) for js in evaluate.link([34.0], [-118.0], [0.0], [], 30, 60)] == [[]]
    assert evaluate.link([], [], [], [_inc(34.0, -118.0, 0.0)], 30, 60) == []
