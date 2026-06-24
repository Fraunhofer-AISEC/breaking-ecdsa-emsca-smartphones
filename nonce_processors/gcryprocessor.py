import argparse
import numpy as np

from .generic import GenericNonceProcessor


class GcryProcessor(GenericNonceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print("Setting up Libgcrypt Nonce processor with the following config:")
        print(self.config)
        if self.config["curve"] != "ed25519":
            raise NotImplementedError("Curve {config['curve']} not supported")

    def nonce_to_swaps(self, nonce):
        return [int(b, base=2) for b in bin(nonce)[2:]]

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--curve", choices=["ed25519"], default="ed25519")
        return parser

    def check_nonce(self, predictions, nonce):
        # Libgcrypt  uses a double-and-always-add routine where the nonce is used
        # from MSB to LSB. Bit == 1 corresponds to a swap, bit == 0 to no swap.
        swaps = self.nonce_to_swaps(nonce)

        if len(swaps) != predictions.shape[0]:
            print(
                f"WARNING - You need to guess {len(swaps)} swap operations, but you only have {predictions.shape[0]} predictions"
            )

        successes = 0
        for bit_idx, swap_correct in enumerate(swaps):
            try:
                # prediction is a two-item numpy array with:
                # prediction[0] = probability[bit == 0]
                # prediction[1] = probability[bit == 1]
                prediction = predictions[bit_idx]
                bit_guessed = np.argmax(prediction)
            except IndexError:
                print(f"Warning: no prediction for bit with index = {bit_idx}")
                bit_guessed = -1
                probability = -1

            if int(bit_guessed) == int(swap_correct):
                successes += 1

        success_rate = successes / len(swaps)
        # -1 because we have one additional swap operation due to the merging of swap conditions
        recovered_nonce_bits = successes
        recovered_nonce_bits_plus_guesses = recovered_nonce_bits + int(
            (len(swaps) - len(predictions)) * 0.5
        )
        print(f"Success rate for complete nonce: {success_rate*100:2.2f}%")
        print(
            f"Success rate considering only bits for which a prediction was made: {successes*100 / len(predictions):2.2f}%"
        )
        print(
            f"Recovered bits considering only bits for which a prediction was made: {recovered_nonce_bits}"
        )
        print(
            f"Recovered bits assuming bits for which no prediction was made can be guessed with a 50 / 50 chance: {recovered_nonce_bits_plus_guesses}"
        )
        return swaps
