import numpy as np


def znorm_scale(trace):
    return (trace - np.mean(trace)) / np.std(trace)


def min_max_scale(trace):
    min_val = np.min(trace)
    max_val = np.max(trace)
    return (trace - min_val) / (max_val - min_val)


def parse_cut_range(range_str):
    # If no colon is found, treat it like a single value (index)
    if ":" not in range_str:
        idx = int(range_str)
        return slice(idx, idx + 1)
    start_str, stop_str = range_str.split(":", 1)
    start = int(start_str) if start_str else None
    stop = int(stop_str) if stop_str else None
    return slice(start, stop)


def filter_by_pulse_duration(rising_edges, falling_edges, max_duration, min_duration):
    edges = []
    for rising_edge in rising_edges:
        next_falling_edge = np.where(falling_edges > rising_edge)[0]
        if len(next_falling_edge) == 0:
            break
        next_falling_edge = falling_edges[next_falling_edge[0]]
        duration = next_falling_edge - rising_edge
        if duration > max_duration or duration < min_duration:
            continue
        edges.append((rising_edge, next_falling_edge))
    return edges


def pulse_detection(trace, threshold, max_duration, min_duration):
    conv = np.convolve(trace >= threshold, [1, -1])
    rising_edges = np.where(conv == 1)[0]
    falling_edges = np.where(conv == -1)[0]
    edges = filter_by_pulse_duration(
        rising_edges, falling_edges, max_duration, min_duration
    )
    return edges


def search_for_edge(
    trace,
    startpoint,
    threshold,
    thresholddir="falling",
    searchdir="left",
    search_tolerance=10_000,
):
    if searchdir == "left":
        searchtrace = trace[startpoint - search_tolerance : startpoint][::-1]
    elif searchdir == "right":
        searchtrace = trace[startpoint : startpoint + search_tolerance]
    else:
        print(f"Invalid searchdir: {searchdir}")

    if thresholddir == "falling":
        edge = np.argwhere(searchtrace > threshold)
        edge = startpoint - edge
    elif thresholddir == "rising":
        edge = np.argwhere(searchtrace > threshold)
        edge = startpoint + edge
    else:
        print(f"Invalid thresholddir: {thresholddir}")

    return edge
