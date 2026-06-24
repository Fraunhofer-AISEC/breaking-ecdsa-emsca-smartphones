import argparse

import scipy.signal as signal
import numpy as np

from .generic import GenericSliceProcessor
from .util import znorm_scale, parse_cut_range


class Rpi4GcryEd25519TraceProcessor(GenericSliceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print(
            "Setting up SliceProcessor for Raspberry Pi 4 target with Libgcrypt Ed25519 curve with the following config:"
        )
        print(self.config)

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--cut_range", type=parse_cut_range, default="0:")
        parser.add_argument("--bandpass_lower_freq", type=int, default=127e6)
        parser.add_argument("--bandpass_higher_freq", type=int, default=142e6)
        parser.add_argument("--bandpass_order", type=int, default=10)
        parser.add_argument("--doubleadd_peak_threshold", type=float, default=0.025)
        parser.add_argument("--doubleadd_period_duration", type=int, default=7850)
        parser.add_argument("--doubleadd_period_jitter", type=float, default=0.1)
        parser.add_argument(
            "--doubleadd_companion_peak_left_offset", type=int, default=1930
        )
        parser.add_argument(
            "--doubleadd_companion_peak_jitter", type=float, default=0.1
        )
        parser.add_argument(
            "--doubleadd_companion_peak_threshold", type=float, default=0.01
        )
        parser.add_argument(
            "--doubleadd_companion_trough_threshold", type=float, default=0.002
        )
        parser.add_argument(
            "--doubleadd_companion_trough_duration", type=int, default=200
        )
        parser.add_argument(
            "--swap_operation_duration_left_of_slice_start", type=int, default=2000
        )
        parser.add_argument(
            "--swap_operation_duration_right_of_slice_start", type=int, default=2000
        )
        return parser

    def _detect_periodic_peaks(self, x, threshold=0.025, period=7850, jitter=0.10):
        """
        Detect main peaks in a 1D array:
        - threshold: amplitude > threshold
        - approximate periodicity 'period' within +/- 'jitter'
        Returns indices of maximal samples per peak region (center of plateau if tie),
        with too-close peaks merged by keeping the higher one.
        """
        x = np.asarray(x)
        if x.ndim != 1:
            raise ValueError("x must be 1-D")
        if x.size == 0:
            return np.array([], dtype=int)

        mask = x > threshold
        if not mask.any():
            return np.array([], dtype=int)

        padded = np.concatenate(([False], mask, [False]))
        d = np.diff(padded.astype(np.int8))
        starts = np.flatnonzero(d == 1)
        ends = np.flatnonzero(d == -1)  # segments [start, end)

        # pick maximal index per segment (center of plateau if tie)
        candidates = []
        for s, e in zip(starts, ends):
            seg = x[s:e]
            vmax = seg.max()
            max_pos = np.flatnonzero(seg == vmax)
            idx = s + max_pos[len(max_pos) // 2]
            candidates.append(idx)

        if not candidates:
            return np.array([], dtype=int)

        candidates = np.array(sorted(candidates))

        # Enforce minimum separation based on jitter
        min_sep = max(1, int(round(period * (1.0 - jitter))))
        kept = [int(candidates[0])]
        for idx in candidates[1:]:
            if idx - kept[-1] < min_sep:
                if x[idx] > x[kept[-1]]:
                    kept[-1] = int(idx)
            else:
                kept.append(int(idx))

        return np.array(kept, dtype=int)

    def _is_free_standing(self, x, idx, trough_threshold=0.002, trough_len=200):
        """
        Free-standing if there are >= trough_len consecutive samples < trough_threshold
        immediately to the left and right of idx.
        """
        n = len(x)
        # left run
        cnt = 0
        i = idx - 1
        while i >= 0 and x[i] < trough_threshold and cnt < trough_len:
            cnt += 1
            i -= 1
        if cnt < trough_len:
            return False

        # right run
        cnt = 0
        i = idx + 1
        while i < n and x[i] < trough_threshold and cnt < trough_len:
            cnt += 1
            i += 1
        return cnt >= trough_len

    def _peak_max_indices(self, x, amp_threshold):
        """
        Return (idxs, amps) of one peak per contiguous region >= amp_threshold.
        Peak index is the maximal sample (center of plateau if tie).
        """
        mask = x >= amp_threshold
        if not mask.any():
            return np.array([], dtype=int), np.array([], dtype=x.dtype)

        padded = np.concatenate(([False], mask, [False]))
        d = np.diff(padded.astype(np.int8))
        starts = np.flatnonzero(d == 1)
        ends = np.flatnonzero(d == -1)

        idxs = []
        amps = []
        for s, e in zip(starts, ends):
            seg = x[s:e]
            vmax = seg.max()
            max_pos = np.flatnonzero(seg == vmax)
            idx = s + max_pos[len(max_pos) // 2]
            idxs.append(idx)
            amps.append(vmax)
        return np.array(idxs, dtype=int), np.array(amps)

    def _find_left_companion_peaks(
        self,
        x,
        main_peaks,
        left_offset=1930,
        jitter=0.10,
        amp_threshold=0.01,
        trough_threshold=0.002,
        trough_len=200,
    ):
        """
        For each main peak, pick a left companion peak ~ left_offset samples earlier (±jitter),
        amplitude >= amp_threshold. Ranking priority:
          1) minimal timing error |(main - idx) - left_offset|
          2) free-standing (troughs >= trough_len below trough_threshold on both sides)
          3) maximal amplitude
        Returns an int array of companion indices (−1 if none within the window).
        """
        x = np.asarray(x)
        main_peaks = np.asarray(main_peaks, dtype=int)

        # Precompute candidate peaks across signal at amp_threshold
        cand_idx, cand_amp = self._peak_max_indices(x, amp_threshold)
        if cand_idx.size == 0 or main_peaks.size == 0:
            return np.full(main_peaks.shape, -1, dtype=int)

        # For fast filtering by window
        order = np.argsort(cand_idx)
        cidx_sorted = cand_idx[order]
        camp_sorted = cand_amp[order]

        def window_slice(lo, hi):
            # return slice indices [L, R) into cidx_sorted for lo <= idx <= hi
            L = np.searchsorted(cidx_sorted, lo, side="left")
            R = np.searchsorted(cidx_sorted, hi, side="right")
            return L, R

        out = np.full(main_peaks.shape, -1, dtype=int)

        left_min_offset = int(np.ceil(left_offset * (1.0 - jitter)))
        left_max_offset = int(np.floor(left_offset * (1.0 + jitter)))

        for k, p in enumerate(main_peaks):
            if p <= 0:
                continue
            lo = max(0, p - left_max_offset)
            hi = max(-1, p - left_min_offset)
            if hi < 0 or lo > hi:
                continue

            L, R = window_slice(lo, hi)
            if L >= R:
                continue

            idxs = cidx_sorted[L:R]
            amps = camp_sorted[L:R]
            # timing error (priority 1)
            timing_err = np.abs((p - idxs) - left_offset)
            min_err = timing_err.min()
            best_mask = timing_err == min_err
            idxs_best = idxs[best_mask]
            amps_best = amps[best_mask]

            # free-standing (priority 2)
            if idxs_best.size > 1:
                free_flags = np.array(
                    [
                        self._is_free_standing(x, i, trough_threshold, trough_len)
                        for i in idxs_best
                    ],
                    dtype=bool,
                )
                if free_flags.any():
                    idxs_best = idxs_best[free_flags]
                    amps_best = amps_best[free_flags]

            # amplitude (priority 3)
            if idxs_best.size == 0:
                continue
            pick = int(idxs_best[np.argmax(amps_best)])
            out[k] = pick

        return out

    def preprocess_trace(self, trace, samplerate):
        trace_cut = trace[self.config["cut_range"]]
        trace_cut_znorm = znorm_scale(trace_cut)

        # apply bandpass
        bp = signal.butter(
            self.config["bandpass_order"],
            [self.config["bandpass_lower_freq"], self.config["bandpass_higher_freq"]],
            btype="bandpass",
            output="sos",
            fs=samplerate,
        )
        trace_bp = signal.sosfilt(bp, trace_cut_znorm)

        # square
        trace_sqr = trace_bp**2
        return trace_cut_znorm, trace_sqr

    def get_slices(self, trace, old_slices):
        # We identify the periodic peaks that seem to occur once for each double-and-always-add iteration
        peaks = self._detect_periodic_peaks(
            trace,
            threshold=self.config["doubleadd_peak_threshold"],
            period=self.config["doubleadd_period_duration"],
            jitter=self.config["doubleadd_period_jitter"],
        )

        left_companions = self._find_left_companion_peaks(
            trace,
            peaks,
            left_offset=self.config["doubleadd_companion_peak_left_offset"],
            jitter=self.config["doubleadd_companion_peak_jitter"],
            amp_threshold=self.config["doubleadd_companion_peak_threshold"],
            trough_threshold=self.config["doubleadd_companion_trough_threshold"],
            trough_len=self.config["doubleadd_companion_trough_duration"],
        )

        filtered_companions = []
        for lc in left_companions:
            if lc - self.config[
                "swap_operation_duration_left_of_slice_start"
            ] > 0 and lc + self.config[
                "swap_operation_duration_right_of_slice_start"
            ] < len(
                trace
            ):
                filtered_companions.append(lc)

        return filtered_companions

    def align_slice(self, trace_for_guessing, trace_for_slicing, slice_idx):
        # We simply cut the slice from the trace around the slice_idx without further alignment
        return trace_for_guessing[
            slice_idx
            - self.config["swap_operation_duration_left_of_slice_start"] : slice_idx
            + self.config["swap_operation_duration_right_of_slice_start"]
        ]
