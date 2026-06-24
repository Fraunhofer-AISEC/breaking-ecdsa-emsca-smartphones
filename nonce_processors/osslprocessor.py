import argparse
import numpy as np

from .generic import GenericNonceProcessor


class OsslProcessor(GenericNonceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print("Setting up OpenSSL Nonce processor with the following config:")
        print(self.config)
        if self.config["curve"] == "nistp521":
            self.group_order = 0x1FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFA51868783BF2F966B7FCC0148F709A5D03BB5C9B8899C47AEBB6FB71E91386409
            self.group_cofactor = 0x1
        else:
            raise NotImplementedError("Curve {config['curve']} not supported")

    def _is_bit_set(self, bignum, bit):
        return bignum >> bit & 0x1

    def _cond_swap(self, bit, bignum1, bignum2):
        if bit == 1:
            return bignum2, bignum1
        else:
            return bignum1, bignum2

    def _get_num_bits(self, bignum):
        return len(bin(bignum)[2:])

    def _get_cardinality(self):
        cardinality = self.group_order * self.group_cofactor
        cardinality_bits = self._get_num_bits(cardinality)
        return cardinality, cardinality_bits

    def nonce_to_swaps(self, nonce):
        cardinality, cardinality_bits = self._get_cardinality()

        nonce_bits = self._get_num_bits(nonce)

        if nonce_bits > cardinality_bits or nonce < 0:
            nonce = nonce % cardinality

        lambd = nonce + cardinality

        kbit = self._is_bit_set(lambd, cardinality_bits)
        k, lambd = self._cond_swap(kbit, nonce, lambd)

        pbit = 1
        swaps = []

        i = cardinality_bits - 1
        while i >= 0:
            kbit = self._is_bit_set(k, i) ^ pbit
            swaps.append(kbit)
            pbit ^= kbit
            i -= 1
        swaps.append(pbit)

        return swaps

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--curve", choices=["nistp521"], default="nistp521")
        return parser

    def check_nonce(self, predictions, nonce):
        # OpenSSL uses a Montgomery Ladder with a constant-time conditional swap
        # operation which our classifier predicts. For the Montgomery Ladder, swap
        # conditions are merged:
        # https://github.com/openssl/openssl/blob/master/crypto/ec/ec_mult.c#L334C1-L335C1
        # So instead of two contiguous swaps, you can merge the condition
        # bits and do a single swap.
        #
        # k[i]   k[i-1]    Outcome
        # 0      0         No Swap
        # 0      1         Swap
        # 1      0         Swap
        # 1      1         No Swap
        # This is XOR. pbit tracks the previous bit of k.
        # kbit = BN_is_bit_set(k, i) ^ pbit;
        # EC_POINT_CSWAP(kbit, r, s, group_top, Z_is_one);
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
        recovered_nonce_bits = successes - 1
        recovered_nonce_bits_plus_guesses = recovered_nonce_bits + int(
            (len(swaps) - 1 - len(predictions)) * 0.5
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
