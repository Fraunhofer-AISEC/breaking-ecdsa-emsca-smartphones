import argparse

import numpy as np

from tensorflow.keras.models import load_model


def guess(slices, model):
    input_layer_shape = model.input_shape[1]
    slices_shape = slices[0].shape[0]
    if input_layer_shape != slices_shape:
        print(
            f"ERROR model requires an input shape {input_layer_shape}, but traces are of form {slices_shape}"
        )

    print("Predicting slices ...")
    slices_reshaped = slices.reshape((slices.shape[0], slices.shape[1], 1))
    predictions = model.predict(slices_reshaped)
    return predictions


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--slices", help="Path to file with aligned slices", required=True
    )
    parser.add_argument("--model", help="Path to keras model", required=True)
    parser.add_argument("--result", help="Path to result file", required=True)

    args = parser.parse_args()

    print(f"Loading aligned swap traces: {args.slices}")
    slices = np.load(args.slices)

    print(f"Loading model: {args.model}")
    model = load_model(args.model)

    predictions = guess(slices, model)

    print(f"Saving predictions in {args.result} ...")
    np.save(args.result, predictions)
