import argparse
import json
import datetime
import importlib
import numpy as np

from pathlib import Path


def create_slice_json(resultfile, metainfo, slice_idxs):
    slice_lst = []

    for idx, slice_idx in enumerate(slice_idxs):
        slice_start = int(slice_idx)
        slice_end = (
            int(slice_idxs[idx + 1])
            if idx < len(slice_idxs) - 1
            else int(slice_idx + 1)
        )
        slice_lst.append(
            {"id": idx, "slice_start": slice_start, "slice_end": slice_end}
        )

    metainfo["date"] = str(datetime.datetime.now())
    metainfo["nr. of slices"] = len(slice_idxs)

    for metakey in metainfo:
        try:
            json.dumps(metainfo[metakey])
        except TypeError:
            metainfo[metakey] = str(metainfo[metakey])

    slice_json = {
        "meta": metainfo,
        "slices": slice_lst,
    }
    with open(resultfile, "w") as f:
        json.dump(slice_json, f, indent=4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace_file", help="Path to npz file", required=True)
    parser.add_argument("--trace_key", help="Key to trace in npz file", required=True)
    parser.add_argument("--slices_json", help="Path to json step file", required=True)
    parser.add_argument(
        "--slices", help="Path where slices shall be stored", required=True
    )
    parser.add_argument(
        "--processor", help="Class name of processor class", required=True
    )
    parser.add_argument(
        "--processor_config",
        help="Config string for processor class",
        default="",
        required=False,
    )
    parser.add_argument(
        "--skip_slice",
        help="Skip the slice creation and use the slices from the existing slices_json file, only run align step",
        action="store_true",
    )

    args = parser.parse_args()

    print("Loading processor ...")
    processor_module = importlib.import_module("slice_processors")
    processor_class = getattr(processor_module, args.processor)
    if args.processor_config:
        print(f"Creating processor with modified config: {args.processor_config}")
    processor = processor_class(args.processor_config)

    print(f"Loading trace from {args.trace_file} with key {args.trace_key} ...")
    data = dict(np.load(args.trace_file, allow_pickle=True))
    trace = data[args.trace_key]
    samplerate = data["samplerate"].item()

    old_slices = None
    if Path(args.slices_json).is_file():
        print(
            f"Slice file {args.slices_json} exists and will be overwritten if you continue ..."
        )
        with open(args.slices_json) as f:
            old_slices = json.load(f)

    print("Applying preprocessing ...")
    trace_for_guessing, trace_for_slicing = processor.preprocess_trace(
        trace, samplerate
    )

    if trace_for_guessing is not None:
        print(
            f"Appending preprocessed traces for guessing ({args.trace_key}_guessing) to {args.trace_file} ..."
        )
        data[args.trace_key + "_guessing"] = trace_for_guessing
    else:
        # we load the trace here since there are processors which do not create a trace
        # preprocessed for slicing/guessing, but might need one such as the PlotProcessor.
        trace_for_guessing = data[args.trace_key + "_guessing"]
    if trace_for_slicing is not None:
        print(
            f"Appending preprocessed traces for slicing ({args.trace_key}_slicing) to {args.trace_file} ..."
        )
        data[args.trace_key + "_slicing"] = trace_for_slicing
    else:
        # we load the trace here since there are processors which do not create a trace
        # preprocessed for slicing/guessing, but might need one such as the PlotProcessor.
        trace_for_slicing = data[args.trace_key + "_slicing"]
    np.savez(args.trace_file, **data)

    if args.skip_slice:
        print(
            "Skipping slice creation, use existing slices from {args.slice_json} instead ..."
        )
        slice_idxs = [s["slice_start"] for s in old_slices["slices"]]
    else:
        print("Obtaining slices ...")
        slice_idxs = processor.get_slices(trace_for_slicing, old_slices)

    print(f"Writing slices to {args.slices_json} ...")
    create_slice_json(args.slices_json, processor.config, slice_idxs)

    print(f"Aligning slices and storing them in {args.slices} ...")
    aligned_slices = []
    for slice_idx in slice_idxs:
        aligned_slices.append(
            processor.align_slice(trace_for_guessing, trace_for_slicing, slice_idx)
        )
    np.save(args.slices, aligned_slices)
