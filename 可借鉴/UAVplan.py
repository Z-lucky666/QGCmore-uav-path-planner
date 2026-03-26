"""UAV mission planning helpers for PX4 + QGroundControl.

This script focuses on a pragmatic workflow:
1) Generate a feasible waypoint sequence (from target points or polygon coverage).
2) Export to QGC WPL 110 format (a `.waypoints` file).
3) Import into QGroundControl and upload to PX4.

No external dependencies.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple


# WGS84-ish Earth radius (meters). Good enough for local planning ranges.
EARTH_RADIUS_M = 6371000.0


@dataclass(frozen=True)
class LatLon:
	lat: float
	lon: float


@dataclass(frozen=True)
class MissionItem:
	lat: float
	lon: float
	alt_m: float
	command: int = 16  # MAV_CMD_NAV_WAYPOINT

	# Common params for QGC WPL 110
	hold_s: float = 0.0
	acceptance_radius_m: float = 2.0
	pass_through: float = 0.0
	yaw_deg: float = 0.0


def _deg2rad(deg: float) -> float:
	return deg * math.pi / 180.0


def _rad2deg(rad: float) -> float:
	return rad * 180.0 / math.pi


def _euclid_m(a: Tuple[float, float], b: Tuple[float, float]) -> float:
	return math.hypot(a[0] - b[0], a[1] - b[1])


def haversine_m(a: LatLon, b: LatLon) -> float:
	"""Great-circle distance in meters."""
	lat1 = _deg2rad(a.lat)
	lon1 = _deg2rad(a.lon)
	lat2 = _deg2rad(b.lat)
	lon2 = _deg2rad(b.lon)

	dlat = lat2 - lat1
	dlon = lon2 - lon1
	sin_dlat = math.sin(dlat / 2.0)
	sin_dlon = math.sin(dlon / 2.0)

	h = sin_dlat * sin_dlat + math.cos(lat1) * math.cos(lat2) * sin_dlon * sin_dlon
	return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def geodetic_to_local_xy_m(p: LatLon, ref: LatLon) -> Tuple[float, float]:
	"""Equirectangular approximation (local tangent plane-ish).

	Returns (x_east_m, y_north_m).
	"""
	lat0 = _deg2rad(ref.lat)
	x = _deg2rad(p.lon - ref.lon) * math.cos(lat0) * EARTH_RADIUS_M
	y = _deg2rad(p.lat - ref.lat) * EARTH_RADIUS_M
	return x, y


def local_xy_to_geodetic(x_east_m: float, y_north_m: float, ref: LatLon) -> LatLon:
	lat0 = _deg2rad(ref.lat)
	lat = ref.lat + _rad2deg(y_north_m / EARTH_RADIUS_M)
	lon = ref.lon + _rad2deg(x_east_m / (EARTH_RADIUS_M * math.cos(lat0)))
	return LatLon(lat=lat, lon=lon)


def rotate_xy(x: float, y: float, angle_deg: float) -> Tuple[float, float]:
	theta = _deg2rad(angle_deg)
	c = math.cos(theta)
	s = math.sin(theta)
	return (c * x - s * y, s * x + c * y)


def polygon_centroid_latlon(points: Sequence[LatLon]) -> LatLon:
	# For small areas, average is fine as a local reference.
	lat = sum(p.lat for p in points) / len(points)
	lon = sum(p.lon for p in points) / len(points)
	return LatLon(lat=lat, lon=lon)


def _close_polygon(points: Sequence[LatLon]) -> List[LatLon]:
	if len(points) < 3:
		raise ValueError("多边形至少需要 3 个点")
	closed = list(points)
	if closed[0] != closed[-1]:
		closed.append(closed[0])
	return closed


def _parse_latlon(obj) -> LatLon:
	if isinstance(obj, dict):
		return LatLon(lat=float(obj["lat"]), lon=float(obj["lon"]))
	if isinstance(obj, (list, tuple)) and len(obj) >= 2:
		return LatLon(lat=float(obj[0]), lon=float(obj[1]))
	raise ValueError("无法解析坐标点，期望 {'lat','lon'} 或 [lat,lon]")


def load_points_json(path: str) -> List[MissionItem]:
	"""Load point list for mission.

	Supported formats (JSON array):
	- [{"lat":..,"lon":..,"alt":..}, ...]
	- [[lat, lon, alt], ...]
	- [[lat, lon], ...]  (alt must be provided via CLI)
	"""
	with open(path, "r", encoding="utf-8") as f:
		data = json.load(f)

	if not isinstance(data, list) or not data:
		raise ValueError("points.json 需要是非空数组")

	items: List[MissionItem] = []
	for i, obj in enumerate(data):
		if isinstance(obj, dict):
			lat = float(obj["lat"])
			lon = float(obj["lon"])
			alt = float(obj.get("alt", float("nan")))
		elif isinstance(obj, (list, tuple)):
			if len(obj) < 2:
				raise ValueError(f"第 {i} 个点格式错误")
			lat = float(obj[0])
			lon = float(obj[1])
			alt = float(obj[2]) if len(obj) >= 3 else float("nan")
		else:
			raise ValueError(f"第 {i} 个点格式错误")

		items.append(MissionItem(lat=lat, lon=lon, alt_m=alt))
	return items


def load_polygon_json(path: str) -> List[LatLon]:
	"""Load polygon vertices.

	Supported JSON array formats:
	- [{"lat":..,"lon":..}, ...]
	- [[lat, lon], ...]
	"""
	with open(path, "r", encoding="utf-8") as f:
		data = json.load(f)
	if not isinstance(data, list) or len(data) < 3:
		raise ValueError("polygon.json 需要至少 3 个点")
	return [_parse_latlon(obj) for obj in data]


def load_nofly_zones_json(path: str) -> List[List[LatLon]]:
	"""Load no-fly zones.

	Expected JSON formats:
	- [ [ [lat, lon], [lat, lon], ... ],  ... ]
	- [ [ {"lat":..,"lon":..}, ... ], ... ]

	Each zone is a polygon with >=3 vertices.
	"""
	with open(path, "r", encoding="utf-8") as f:
		data = json.load(f)
	if not isinstance(data, list) or not data:
		raise ValueError("nofly.json 需要是非空数组（多边形列表）")

	zones: List[List[LatLon]] = []
	for zi, poly in enumerate(data):
		if not isinstance(poly, list) or len(poly) < 3:
			raise ValueError(f"禁飞区第 {zi} 个多边形点数不足")
		zones.append([_parse_latlon(p) for p in poly])
	return zones


def _orient(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
	return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Tuple[float, float], b: Tuple[float, float], p: Tuple[float, float]) -> bool:
	return (
		min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9
		and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9
	)


def segments_intersect(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float], d: Tuple[float, float]) -> bool:
	"""Proper + touching intersection."""
	o1 = _orient(a, b, c)
	o2 = _orient(a, b, d)
	o3 = _orient(c, d, a)
	o4 = _orient(c, d, b)

	# General case
	if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
		return True

	# Collinear / touching
	if math.isclose(o1, 0.0, abs_tol=1e-12) and _on_segment(a, b, c):
		return True
	if math.isclose(o2, 0.0, abs_tol=1e-12) and _on_segment(a, b, d):
		return True
	if math.isclose(o3, 0.0, abs_tol=1e-12) and _on_segment(c, d, a):
		return True
	if math.isclose(o4, 0.0, abs_tol=1e-12) and _on_segment(c, d, b):
		return True

	return False


def point_in_polygon(p: Tuple[float, float], poly: Sequence[Tuple[float, float]]) -> bool:
	"""Ray casting. Returns True if strictly inside or on boundary."""
	x, y = p
	inside = False
	n = len(poly)
	for i in range(n):
		x1, y1 = poly[i]
		x2, y2 = poly[(i + 1) % n]

		# Boundary check
		if math.isclose(_orient((x1, y1), (x2, y2), (x, y)), 0.0, abs_tol=1e-12) and _on_segment((x1, y1), (x2, y2), (x, y)):
			return True

		# Ray intersect
		intersects = ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-30) + x1)
		if intersects:
			inside = not inside
	return inside


def segment_crosses_polygon(a: Tuple[float, float], b: Tuple[float, float], poly: Sequence[Tuple[float, float]]) -> bool:
	if point_in_polygon(a, poly) or point_in_polygon(b, poly):
		return True
	n = len(poly)
	for i in range(n):
		c = poly[i]
		d = poly[(i + 1) % n]
		if segments_intersect(a, b, c, d):
			return True
	return False


def _poly_bbox(poly: Sequence[Tuple[float, float]]) -> Tuple[float, float, float, float]:
	xs = [p[0] for p in poly]
	ys = [p[1] for p in poly]
	return (min(xs), min(ys), max(xs), max(ys))


def _segment_bbox(a: Tuple[float, float], b: Tuple[float, float], margin_m: float = 0.0) -> Tuple[float, float, float, float]:
	min_x = min(a[0], b[0]) - margin_m
	min_y = min(a[1], b[1]) - margin_m
	max_x = max(a[0], b[0]) + margin_m
	max_y = max(a[1], b[1]) + margin_m
	return (min_x, min_y, max_x, max_y)


def _bbox_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
	return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def _point_to_segment_distance_m(
	p: Tuple[float, float],
	a: Tuple[float, float],
	b: Tuple[float, float],
) -> float:
	abx = b[0] - a[0]
	aby = b[1] - a[1]
	ab2 = abx * abx + aby * aby
	if ab2 < 1e-12:
		return _euclid_m(p, a)
	t = ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / ab2
	t = min(1.0, max(0.0, t))
	qx = a[0] + t * abx
	qy = a[1] + t * aby
	return math.hypot(p[0] - qx, p[1] - qy)


def is_segment_clear(
	a: Tuple[float, float],
	b: Tuple[float, float],
	polygons_xy: Sequence[Sequence[Tuple[float, float]]],
	polygon_bboxes: Optional[Sequence[Tuple[float, float, float, float]]] = None,
) -> bool:
	seg_bb = _segment_bbox(a, b)
	for i, poly in enumerate(polygons_xy):
		if polygon_bboxes is not None and i < len(polygon_bboxes):
			if not _bbox_overlap(seg_bb, polygon_bboxes[i]):
				continue
		if segment_crosses_polygon(a, b, poly):
			return False
	return True


def buffer_polygon_vertices_xy(
	poly_xy: Sequence[Tuple[float, float]],
	buffer_m: float,
) -> List[Tuple[float, float]]:
	"""Create buffered 'safe' vertices by pushing each vertex away from centroid."""
	if buffer_m <= 0:
		return list(poly_xy)

	cx = sum(p[0] for p in poly_xy) / len(poly_xy)
	cy = sum(p[1] for p in poly_xy) / len(poly_xy)
	out: List[Tuple[float, float]] = []
	for (x, y) in poly_xy:
		vx = x - cx
		vy = y - cy
		norm = math.hypot(vx, vy)
		if norm < 1e-9:
			out.append((x, y))
		else:
			out.append((x + buffer_m * vx / norm, y + buffer_m * vy / norm))
	return out


def dijkstra_shortest_path(
	start: int,
	goal: int,
	adj: Dict[int, List[Tuple[int, float]]],
) -> List[int]:
	import heapq

	dist: Dict[int, float] = {start: 0.0}
	prev: Dict[int, int] = {}
	pq: List[Tuple[float, int]] = [(0.0, start)]

	while pq:
		d, u = heapq.heappop(pq)
		if u == goal:
			break
		if d != dist.get(u, float("inf")):
			continue
		for v, w in adj.get(u, []):
			nd = d + w
			if nd < dist.get(v, float("inf")):
				dist[v] = nd
				prev[v] = u
				heapq.heappush(pq, (nd, v))

	if goal not in dist:
		return []

	path = [goal]
	cur = goal
	while cur != start:
		cur = prev[cur]
		path.append(cur)
	path.reverse()
	return path


def astar_shortest_path(
	start: int,
	goal: int,
	nodes_xy: Sequence[Tuple[float, float]],
	adj: Dict[int, List[Tuple[int, float]]],
) -> List[int]:
	"""A* shortest path on a weighted graph.

	Heuristic uses Euclidean distance in local XY meters, which is admissible here.
	"""
	import heapq

	def h(i: int) -> float:
		return _euclid_m(nodes_xy[i], nodes_xy[goal])

	g_cost: Dict[int, float] = {start: 0.0}
	prev: Dict[int, int] = {}
	open_set: List[Tuple[float, int]] = [(h(start), start)]

	while open_set:
		f_cur, u = heapq.heappop(open_set)
		# Skip stale queue entries.
		if f_cur > g_cost.get(u, float("inf")) + h(u) + 1e-12:
			continue
		if u == goal:
			break

		for v, w in adj.get(u, []):
			tentative_g = g_cost[u] + w
			if tentative_g < g_cost.get(v, float("inf")):
				g_cost[v] = tentative_g
				prev[v] = u
				heapq.heappush(open_set, (tentative_g + h(v), v))

	if goal not in g_cost:
		return []

	path = [goal]
	cur = goal
	while cur != start:
		cur = prev[cur]
		path.append(cur)
	path.reverse()
	return path


def plan_avoid_nofly(
	points: Sequence[LatLon],
	nofly_polygons: Sequence[Sequence[LatLon]],
	buffer_m: float = 5.0,
) -> List[LatLon]:
	"""Plan a polyline that avoids no-fly polygons (2D).

	For each consecutive (pi -> pi+1), build a visibility graph consisting of:
	- start and goal
	- buffered vertices of all no-fly polygons
	Edges connect nodes with clear line-of-sight (segment not crossing any polygon).
	Then run Dijkstra.

	This is a simple global planner (static obstacles only).
	"""
	if len(points) < 2:
		return list(points)

	# Use a single reference for consistent XY conversion.
	ref = polygon_centroid_latlon(points)

	polygons_xy: List[List[Tuple[float, float]]] = []
	polygon_bboxes: List[Tuple[float, float, float, float]] = []
	buffered_vertices_by_poly: List[List[Tuple[float, float]]] = []
	buffered_vertices_flat: List[Tuple[float, float]] = []
	for poly_ll in nofly_polygons:
		poly_closed = _close_polygon(list(poly_ll))
		poly_xy = [geodetic_to_local_xy_m(p, ref) for p in poly_closed[:-1]]
		polygons_xy.append(poly_xy)
		polygon_bboxes.append(_poly_bbox(poly_xy))
		buffered_poly = buffer_polygon_vertices_xy(poly_xy, buffer_m=buffer_m)
		buffered_vertices_by_poly.append(buffered_poly)
		buffered_vertices_flat.extend(buffered_poly)

	def to_xy(p: LatLon) -> Tuple[float, float]:
		return geodetic_to_local_xy_m(p, ref)

	out: List[LatLon] = [points[0]]
	for seg_i in range(len(points) - 1):
		start_ll = out[-1]
		goal_ll = points[seg_i + 1]
		start_xy = to_xy(start_ll)
		goal_xy = to_xy(goal_ll)

		# If direct is clear, keep it.
		if is_segment_clear(start_xy, goal_xy, polygons_xy, polygon_bboxes=polygon_bboxes):
			out.append(goal_ll)
			continue

		# Build segment-specific candidate vertices to reduce visibility graph size.
		seg_margin = max(30.0, float(buffer_m) * 6.0)
		seg_bb = _segment_bbox(start_xy, goal_xy, margin_m=seg_margin)
		candidate_vertices: List[Tuple[float, float]] = []
		for pi, poly_bbox in enumerate(polygon_bboxes):
			if _bbox_overlap(seg_bb, poly_bbox):
				candidate_vertices.extend(buffered_vertices_by_poly[pi])

		# If corridor filter is too strict, add globally-nearest vertices as fallback.
		if len(candidate_vertices) < 8 and buffered_vertices_flat:
			scored = sorted(
				buffered_vertices_flat,
				key=lambda p: _point_to_segment_distance_m(p, start_xy, goal_xy),
			)
			candidate_vertices.extend(scored[: min(40, len(scored))])

		# Deduplicate close points to keep graph compact.
		seen = set()
		compact_vertices: List[Tuple[float, float]] = []
		for vx, vy in candidate_vertices:
			key = (round(vx, 3), round(vy, 3))
			if key in seen:
				continue
			seen.add(key)
			compact_vertices.append((vx, vy))

		nodes_xy: List[Tuple[float, float]] = [start_xy, goal_xy] + compact_vertices

		# Reject if start/goal is inside any no-fly polygon.
		for poly in polygons_xy:
			if point_in_polygon(start_xy, poly):
				raise ValueError("起点落在禁飞区内/边界上，无法规划")
			if point_in_polygon(goal_xy, poly):
				raise ValueError("终点落在禁飞区内/边界上，无法规划")

		adj: Dict[int, List[Tuple[int, float]]] = {}
		# Naive visibility graph.
		for i in range(len(nodes_xy)):
			for j in range(i + 1, len(nodes_xy)):
				a = nodes_xy[i]
				b = nodes_xy[j]
				if is_segment_clear(a, b, polygons_xy, polygon_bboxes=polygon_bboxes):
					w = _euclid_m(a, b)
					adj.setdefault(i, []).append((j, w))
					adj.setdefault(j, []).append((i, w))

		path_idx = astar_shortest_path(0, 1, nodes_xy, adj)
		if not path_idx:
			raise ValueError("无法找到绕开禁飞区的可行路径（尝试增大 buffer 或检查禁飞区数据）")

		# Convert intermediate nodes (skip first: already in out).
		for k in path_idx[1:]:
			x, y = nodes_xy[k]
			ll = local_xy_to_geodetic(x, y, ref)
			out.append(ll)

	return out


def validate_waypoints_basic(items: Sequence[MissionItem]) -> None:
	if not items:
		raise ValueError("航点列表为空")
	for i, wp in enumerate(items):
		if not (-90.0 <= wp.lat <= 90.0):
			raise ValueError(f"第 {i} 个航点纬度超界: {wp.lat}")
		if not (-180.0 <= wp.lon <= 180.0):
			raise ValueError(f"第 {i} 个航点经度超界: {wp.lon}")
		if not math.isfinite(wp.alt_m):
			raise ValueError(f"第 {i} 个航点高度缺失（请用 --alt 指定或在文件里提供 alt）")
		if wp.alt_m < 0:
			raise ValueError(f"第 {i} 个航点高度为负: {wp.alt_m}")


def validate_spacing(items: Sequence[MissionItem], min_leg_m: float) -> None:
	if min_leg_m <= 0:
		return
	for i in range(1, len(items)):
		a = LatLon(items[i - 1].lat, items[i - 1].lon)
		b = LatLon(items[i].lat, items[i].lon)
		d = haversine_m(a, b)
		if d < min_leg_m:
			raise ValueError(
				f"航点间距过小：第 {i-1}->{i} 段仅 {d:.2f}m，小于 {min_leg_m}m"
			)


def generate_lawnmower_coverage(
	polygon: Sequence[LatLon],
	spacing_m: float,
	angle_deg: float = 0.0,
) -> List[LatLon]:
	"""Generate a simple back-and-forth coverage path inside a polygon.

	Approach:
	- Convert to local XY meters (relative to centroid).
	- Rotate polygon by angle.
	- Sweep horizontal lines (y = const) with given spacing.
	- Intersect each line with polygon edges to get segments.
	- Use alternating direction to create a continuous path.

	Notes:
	- This is a geometric coverage path, not accounting for vehicle turn radius.
	- Assumes a simple polygon.
	"""

	if spacing_m <= 0:
		raise ValueError("spacing_m 必须 > 0")

	poly = _close_polygon(polygon)
	ref = polygon_centroid_latlon(poly[:-1])
	xy = [geodetic_to_local_xy_m(p, ref) for p in poly]
	xy_r = [rotate_xy(x, y, angle_deg) for (x, y) in xy]

	ys = [p[1] for p in xy_r]
	min_y = min(ys)
	max_y = max(ys)
	if math.isclose(min_y, max_y):
		raise ValueError("多边形在局部坐标下高度过小，无法生成覆盖线")

	def intersections_for_y(y0: float) -> List[float]:
		xs: List[float] = []
		for i in range(len(xy_r) - 1):
			x1, y1 = xy_r[i]
			x2, y2 = xy_r[i + 1]

			# Skip horizontal edges to avoid degeneracy.
			if math.isclose(y1, y2):
				continue

			# Check if the segment crosses the scanline, using half-open rule.
			if (y1 <= y0 < y2) or (y2 <= y0 < y1):
				t = (y0 - y1) / (y2 - y1)
				x = x1 + t * (x2 - x1)
				xs.append(x)
		xs.sort()
		return xs

	path_xy_r: List[Tuple[float, float]] = []
	row = 0
	# Make sure we include the top boundary by stepping slightly beyond max_y.
	y = min_y
	eps = 1e-6
	while y <= max_y + eps:
		xs = intersections_for_y(y)
		if len(xs) >= 2:
			# Pair up intersection points into inside segments.
			segments = list(zip(xs[0::2], xs[1::2]))
			# Choose longest segment only (simplest). For complex polygons, multiple segments
			# could exist; handling all would require connecting them.
			longest = max(segments, key=lambda seg: seg[1] - seg[0])
			x_start, x_end = longest

			if row % 2 == 0:
				path_xy_r.append((x_start, y))
				path_xy_r.append((x_end, y))
			else:
				path_xy_r.append((x_end, y))
				path_xy_r.append((x_start, y))
			row += 1

		y += spacing_m

	if len(path_xy_r) < 2:
		raise ValueError("未能在多边形内生成足够的覆盖航点（检查 polygon / spacing）")

	# Rotate back and convert to lat/lon.
	path_latlon: List[LatLon] = []
	for (xr, yr) in path_xy_r:
		x, y = rotate_xy(xr, yr, -angle_deg)
		ll = local_xy_to_geodetic(x, y, ref)
		path_latlon.append(ll)
	return path_latlon


def write_qgc_wpl110(
	items: Sequence[MissionItem],
	out_path: str,
	include_home: bool = True,
	home_alt_m: float = 0.0,
	takeoff: bool = True,
	land: bool = False,
	rtl: bool = True,
) -> None:
	"""Write mission to QGC WPL 110 format.

	Uses GLOBAL_RELATIVE_ALT frame (3) by default.
	"""
	validate_waypoints_basic(items)

	mission: List[Tuple[int, int, int, int, float, float, float, float, float, float, float, int]] = []

	FRAME_GLOBAL = 0
	FRAME_GLOBAL_REL_ALT = 3
	MAV_CMD_NAV_WAYPOINT = 16
	MAV_CMD_NAV_TAKEOFF = 22
	MAV_CMD_NAV_LAND = 21
	MAV_CMD_NAV_RETURN_TO_LAUNCH = 20

	idx = 0
	first = items[0]

	# QGC 常见导出格式：第 0 条是 Home/起点航点，current=1，frame=0，cmd=16
	if include_home:
		mission.append(
			(
				idx,
				1,
				FRAME_GLOBAL,
				MAV_CMD_NAV_WAYPOINT,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(home_alt_m),
				1,
			)
		)
		idx += 1

	if takeoff:
		# param1: pitch (deg) for takeoff, keep 0
		# param2-4: unused / yaw
		mission.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_TAKEOFF,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(first.alt_m),
				1,
			)
		)
		idx += 1

	# Waypoints
	for i, wp in enumerate(items):
		mission.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				wp.command if wp.command else MAV_CMD_NAV_WAYPOINT,
				float(wp.hold_s),
				float(wp.acceptance_radius_m),
				float(wp.pass_through),
				float(wp.yaw_deg),
				float(wp.lat),
				float(wp.lon),
				float(wp.alt_m),
				1,
			)
		)
		idx += 1

	if land:
		last = items[-1]
		mission.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_LAND,
				0.0,
				0.0,
				0.0,
				0.0,
				float(last.lat),
				float(last.lon),
				0.0,
				1,
			)
		)
		idx += 1
	elif rtl:
		# QGC 常见会填充坐标/高度（即使 RTL 实际不需要）。这里填 home 的经纬度与高度。
		mission.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_RETURN_TO_LAUNCH,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(items[0].alt_m),
				1,
			)
		)

	text = render_qgc_wpl110_text_from_rows(mission)
	os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
	with open(out_path, "w", encoding="utf-8", newline="\n") as f:
		f.write(text)


def render_qgc_wpl110_text_from_rows(
	rows: Sequence[Tuple[int, int, int, int, float, float, float, float, float, float, float, int]],
) -> str:
	"""Render QGC WPL 110 content from already-built mission rows."""
	lines = ["QGC WPL 110"]
	for row in rows:
		lines.append(
			"{idx}\t{cur}\t{frame}\t{cmd}\t{p1}\t{p2}\t{p3}\t{p4}\t{x}\t{y}\t{z}\t{ac}".format(
				idx=row[0],
				cur=row[1],
				frame=row[2],
				cmd=row[3],
				p1=_fmt_float(row[4]),
				p2=_fmt_float(row[5]),
				p3=_fmt_float(row[6]),
				p4=_fmt_float(row[7]),
				x=_fmt_float(row[8]),
				y=_fmt_float(row[9]),
				z=_fmt_float(row[10]),
				ac=row[11],
			)
		)
	return "\n".join(lines) + "\n"


def export_qgc_wpl110_text(
	items: Sequence[MissionItem],
	include_home: bool = True,
	home_alt_m: float = 0.0,
	takeoff: bool = True,
	land: bool = False,
	rtl: bool = True,
) -> str:
	"""High-level helper: build a mission and return WPL110 text."""
	# Reuse the existing writer's logic by building rows in-memory.
	validate_waypoints_basic(items)

	FRAME_GLOBAL = 0
	FRAME_GLOBAL_REL_ALT = 3
	MAV_CMD_NAV_WAYPOINT = 16
	MAV_CMD_NAV_TAKEOFF = 22
	MAV_CMD_NAV_LAND = 21
	MAV_CMD_NAV_RETURN_TO_LAUNCH = 20

	rows: List[Tuple[int, int, int, int, float, float, float, float, float, float, float, int]] = []
	idx = 0
	first = items[0]
	if include_home:
		rows.append(
			(
				idx,
				1,
				FRAME_GLOBAL,
				MAV_CMD_NAV_WAYPOINT,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(home_alt_m),
				1,
			)
		)
		idx += 1

	if takeoff:
		rows.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_TAKEOFF,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(first.alt_m),
				1,
			)
		)
		idx += 1

	for wp in items:
		rows.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				wp.command if wp.command else MAV_CMD_NAV_WAYPOINT,
				float(wp.hold_s),
				float(wp.acceptance_radius_m),
				float(wp.pass_through),
				float(wp.yaw_deg),
				float(wp.lat),
				float(wp.lon),
				float(wp.alt_m),
				1,
			)
		)
		idx += 1

	if land:
		last = items[-1]
		rows.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_LAND,
				0.0,
				0.0,
				0.0,
				0.0,
				float(last.lat),
				float(last.lon),
				0.0,
				1,
			)
		)
	elif rtl:
		rows.append(
			(
				idx,
				0,
				FRAME_GLOBAL_REL_ALT,
				MAV_CMD_NAV_RETURN_TO_LAUNCH,
				0.0,
				0.0,
				0.0,
				0.0,
				float(first.lat),
				float(first.lon),
				float(items[0].alt_m),
				1,
			)
		)

	return render_qgc_wpl110_text_from_rows(rows)


def _fmt_float(v: float) -> str:
	# QGC tolerates typical float formatting; keep it compact and stable.
	if not math.isfinite(v):
		return "0"
	# Avoid scientific notation for typical values.
	s = f"{v:.10f}".rstrip("0").rstrip(".")
	return s if s else "0"


def _apply_default_alt(items: List[MissionItem], alt_m: float) -> List[MissionItem]:
	out: List[MissionItem] = []
	for wp in items:
		a = wp.alt_m
		if not math.isfinite(a):
			a = alt_m
		out.append(MissionItem(lat=wp.lat, lon=wp.lon, alt_m=a))
	return out


def build_mission_from_polygon(
	polygon: Sequence[LatLon],
	spacing_m: float,
	angle_deg: float,
	alt_m: float,
) -> List[MissionItem]:
	path = generate_lawnmower_coverage(polygon, spacing_m=spacing_m, angle_deg=angle_deg)
	return [MissionItem(lat=p.lat, lon=p.lon, alt_m=alt_m) for p in path]


def main(argv: Optional[Sequence[str]] = None) -> int:
	parser = argparse.ArgumentParser(
		prog="UAVplan",
		description="PX4 + QGC 航点任务生成器（导出 QGC WPL 110 .waypoints）",
	)
	sub = parser.add_subparsers(dest="cmd", required=True)

	p_points = sub.add_parser("points", help="从目标点列表生成任务")
	p_points.add_argument("--in", dest="in_path", required=True, help="输入 points.json")
	p_points.add_argument("--out", dest="out_path", required=True, help="输出 .waypoints")
	p_points.add_argument("--alt", type=float, default=float("nan"), help="默认相对高度(m)，用于填补缺失 alt")
	p_points.add_argument("--min-leg", type=float, default=1.0, help="相邻航点最小间距(m)，用于基本校验")
	p_points.add_argument("--no-takeoff", action="store_true", help="不自动插入起飞指令")
	p_points.add_argument("--land", action="store_true", help="任务末尾插入 LAND（否则默认 RTL）")
	p_points.add_argument("--no-rtl", action="store_true", help="不插入 RTL（通常不建议）")

	p_poly = sub.add_parser("polygon", help="从多边形区域生成割草式覆盖任务")
	p_poly.add_argument("--in", dest="in_path", required=True, help="输入 polygon.json")
	p_poly.add_argument("--out", dest="out_path", required=True, help="输出 .waypoints")
	p_poly.add_argument("--alt", type=float, required=True, help="相对高度(m)")
	p_poly.add_argument("--spacing", type=float, required=True, help="覆盖线间距(m)")
	p_poly.add_argument("--angle", type=float, default=0.0, help="扫掠角度(度)，0 表示东西向扫掠")
	p_poly.add_argument("--min-leg", type=float, default=1.0, help="相邻航点最小间距(m)，用于基本校验")
	p_poly.add_argument("--no-takeoff", action="store_true", help="不自动插入起飞指令")
	p_poly.add_argument("--land", action="store_true", help="任务末尾插入 LAND（否则默认 RTL）")
	p_poly.add_argument("--no-rtl", action="store_true", help="不插入 RTL（通常不建议）")

	p_avoid = sub.add_parser("avoid", help="读取目标点 + 禁飞区，规划并导出任务")
	p_avoid.add_argument("--points", required=True, help="输入 points.json（目标点列表）")
	p_avoid.add_argument("--nofly", required=True, help="输入 nofly.json（禁飞多边形列表）")
	p_avoid.add_argument("--out", dest="out_path", required=True, help="输出 .waypoints")
	p_avoid.add_argument("--alt", type=float, default=float("nan"), help="默认相对高度(m)，用于填补缺失 alt")
	p_avoid.add_argument("--buffer", type=float, default=5.0, help="绕开禁飞区的安全外扩(m)")
	p_avoid.add_argument("--min-leg", type=float, default=1.0, help="相邻航点最小间距(m)，用于基本校验")
	p_avoid.add_argument("--no-takeoff", action="store_true", help="不自动插入起飞指令")
	p_avoid.add_argument("--land", action="store_true", help="任务末尾插入 LAND（否则默认 RTL）")
	p_avoid.add_argument("--no-rtl", action="store_true", help="不插入 RTL（通常不建议）")

	args = parser.parse_args(argv)

	if args.cmd == "points":
		items = load_points_json(args.in_path)
		if math.isfinite(args.alt):
			items = _apply_default_alt(items, args.alt)
		validate_waypoints_basic(items)
		validate_spacing(items, args.min_leg)

		write_qgc_wpl110(
			items,
			out_path=args.out_path,
			takeoff=not args.no_takeoff,
			land=bool(args.land),
			rtl=not args.no_rtl and not args.land,
		)
		return 0

	if args.cmd == "polygon":
		poly = load_polygon_json(args.in_path)
		items = build_mission_from_polygon(
			poly, spacing_m=args.spacing, angle_deg=args.angle, alt_m=args.alt
		)
		validate_waypoints_basic(items)
		validate_spacing(items, args.min_leg)

		write_qgc_wpl110(
			items,
			out_path=args.out_path,
			takeoff=not args.no_takeoff,
			land=bool(args.land),
			rtl=not args.no_rtl and not args.land,
		)
		return 0

	if args.cmd == "avoid":
		items = load_points_json(args.points)
		zones = load_nofly_zones_json(args.nofly)
		if math.isfinite(args.alt):
			items = _apply_default_alt(items, args.alt)
		validate_waypoints_basic(items)
		# Plan in 2D using only lat/lon.
		planned_latlon = plan_avoid_nofly(
			[LatLon(wp.lat, wp.lon) for wp in items],
			zones,
			buffer_m=float(args.buffer),
		)
		# Re-attach altitude (use each segment's goal altitude; simplest: keep first alt).
		alt_default = items[0].alt_m
		planned_items: List[MissionItem] = [
			MissionItem(lat=p.lat, lon=p.lon, alt_m=alt_default) for p in planned_latlon
		]
		validate_spacing(planned_items, args.min_leg)
		write_qgc_wpl110(
			planned_items,
			out_path=args.out_path,
			takeoff=not args.no_takeoff,
			land=bool(args.land),
			rtl=not args.no_rtl and not args.land,
		)
		return 0

	raise AssertionError("unreachable")


if __name__ == "__main__":
	raise SystemExit(main())

