import argparse
import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def _draw_slice(ax, slice_start, slice_len, idx, ymin, ymax):
    ax.add_patch(
        Rectangle(
            (slice_start, ymin),
            slice_len,
            ymax - ymin,
            alpha=0.4,
            fill=True,
            color="lightgray",
        )
    )
    ax.text(slice_start + 10, ymin, f"idx = {idx}\nlen = {slice_len}")
    ax.add_patch(
        Rectangle(
            (slice_start, ymin), 50, ymax - ymin, alpha=0.6, fill=True, color="black"
        )
    )


def _annotate_plot(ax, slice_file, ymin, ymax):
    print(f"Trying to load {slice_file} ...")
    slice_json = None
    with open(slice_file) as f:
        f_content = f.read()
        slice_json = json.loads(f_content)

    slice_lst = slice_json["slices"]

    for s in slice_lst:
        _draw_slice(
            ax, s["slice_start"], s["slice_end"] - s["slice_start"], s["id"], ymin, ymax
        )


def create_timeplot(trace, slices_json):
    fig, ax = plt.subplots()
    ax.plot(trace)
    ax.set_xlabel("sample")
    ax.set_ylabel("sample-value")
    if slices_json:
        _annotate_plot(ax, slices_json, np.min(trace), np.max(trace))
    fig.tight_layout()
    plt.show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace_file", help="Path to npz file", required=True)
    parser.add_argument("--trace_key", help="Key to trace in npz file", required=True)
    parser.add_argument("--slices_json", help="Path to json step file", required=False)

    args = parser.parse_args()

    print(f"Loading trace from {args.trace_file} with key {args.trace_key} ...")
    data = dict(np.load(args.trace_file, allow_pickle=True))
    trace = data[args.trace_key]
    samplerate = data["samplerate"].item()

    create_timeplot(trace, args.slices_json)
