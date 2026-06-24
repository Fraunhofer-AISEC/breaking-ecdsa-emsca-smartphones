import argparse
import importlib

import numpy as np


def check_windowed_with_offset(predictions, solution, window_size=20, max_offset=5):

    print(
        f"Checking predictions against solution in windows of size {window_size} and offsets {-max_offset} to {max_offset} ..."
    )
    for check_idx in range(0, len(predictions) - window_size):
        successes_per_offset = np.zeros(int(max_offset * 2) + 1)
        for offset in range(-max_offset, max_offset + 1):
            successes = 0
            for window_idx in range(0, window_size):
                try:
                    guessed = np.argmax(predictions[check_idx + offset + window_idx])
                    correct = solution[check_idx + window_idx]
                    if guessed == correct:
                        successes += 1
                except IndexError:
                    break
            successes_per_offset[offset + max_offset] = successes / window_size
        print(
            f"Checking predictions against solutions in window {check_idx} : {check_idx + window_size}, best success rate {np.max(successes_per_offset):.2f} for offset {np.argmax(successes_per_offset) - max_offset}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--predictions", help="Path to file with predictions", required=True
    )
    parser.add_argument("--trace_file", help="Path to npz file", required=True)
    parser.add_argument("--nonce_key", help="Key to trace in npz file", required=True)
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
        "--offset_check",
        help="If enabled, the predictions will be checked against the actual solution with various offsets to indicate any failures during slicing (e.g., a missing slice)",
        action="store_true",
    )

    args = parser.parse_args()

    print("Loading processor ...")
    processor_module = importlib.import_module("nonce_processors")
    processor_class = getattr(processor_module, args.processor)
    if args.processor_config:
        print(f"Creating processor with modified config: {args.processor_config}")
    processor = processor_class(args.processor_config)

    print(f"Loading predictions from {args.predictions} ...")
    predictions = np.load(args.predictions)

    print(f"Loading nonce from {args.trace_file} with key {args.nonce_key} ...")
    data = dict(np.load(args.trace_file, allow_pickle=True))
    nonce = data[args.nonce_key].item()

    print("Checking predictions against nonce ...")
    solution = processor.check_nonce(predictions, nonce)

    if args.offset_check:
        check_windowed_with_offset(predictions, solution)
