import argparse

import scipy.signal as signal
import numpy as np

from .generic import GenericSliceProcessor
from .util import znorm_scale, parse_cut_range


class Rpi4OsslNistp521TraceProcessor(GenericSliceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print(
            "Setting up SliceProcessor for Raspberry Pi 4 target with OpenSSL NISTp521 curve with the following config:"
        )
        print(self.config)

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--cut_range", type=parse_cut_range, default="0:")
        parser.add_argument("--bandpass_lower_freq", type=int, default=127e6)
        parser.add_argument("--bandpass_higher_freq", type=int, default=142e6)
        parser.add_argument("--bandpass_order", type=int, default=10)
        parser.add_argument("--sliding_median_length", type=int, default=2001)
        parser.add_argument("--ladder_step_peak_threshold", type=float, default=0.1)
        parser.add_argument(
            "--ladder_step_peak_trough_duration", type=int, default=5000
        )
        parser.add_argument("--ladder_step_peak_duration", type=int, default=9500)
        parser.add_argument(
            "--ladder_step_peak_duration_jitter", type=float, default=0.1
        )
        parser.add_argument("--ladder_step_max_peaks", type=int, default=522)
        parser.add_argument("--ladder_step_min_peak_gap", type=int, default=40000)
        parser.add_argument("--swap_operation_threshold", type=float, default=0.15)
        parser.add_argument(
            "--swap_operation_duration_left_of_slice_start", type=int, default=0
        )
        parser.add_argument(
            "--swap_operation_duration_right_of_slice_start", type=int, default=3000
        )
        return parser

    def _detect_peak_starts(
        self,
        x,
        threshold: float = 0.1,
        trough_dur: int = 5000,
        peak_dur: int = 9500,
        dur_jitter: float = 0.10,
        max_peaks: int = 64,
        min_peak_gap: int = 40000,  # discard peaks closer than this to the previous kept peak
    ) -> np.ndarray:
        """
        Detect starts of peaks in 1D signal `x`:
          - Mandatory: preceding trough and peak durations within ±dur_jitter
            of (trough_dur, peak_dur). Others are ignored.
          - First anchor: first upward crossing of `threshold`; start from the earliest
            valid candidate at or after this anchor.
          - Enforce minimum inter-peak gap: discard peaks < min_peak_gap apart.
          - No use of expected inter-peak duration.
          - Returns up to `max_peaks` indices (may be fewer).
        """
        x = np.asarray(x)
        n = x.size
        if n == 0:
            return np.array([], dtype=np.int64)

        above = x > threshold
        if not np.any(above):
            return np.array([], dtype=np.int64)

        # Run-length encoding of above/below-threshold segments
        changes = np.flatnonzero(np.diff(above.astype(np.int8))) + 1
        run_starts = np.r_[0, changes]
        run_ends = np.r_[changes, n]
        run_lengths = run_ends - run_starts
        run_states = above[run_starts]  # True = above threshold, False = below

        # First upward crossing (anchor)
        true_js_all = np.flatnonzero(run_states)
        if true_js_all.size == 0:
            return np.array([], dtype=np.int64)
        first_anchor = run_starts[true_js_all[0]]

        # Duration bounds (mandatory)
        peak_min = int(np.floor(peak_dur * (1 - dur_jitter)))
        peak_max = int(np.ceil(peak_dur * (1 + dur_jitter)))
        trough_min = int(np.floor(trough_dur * (1 - dur_jitter)))
        trough_max = int(np.ceil(trough_dur * (1 + dur_jitter)))

        # Candidate peaks: above-threshold runs with valid preceding trough
        true_js = true_js_all[true_js_all > 0]
        prev_is_below = ~run_states[true_js - 1]
        true_js = true_js[prev_is_below]

        peak_len = run_lengths[true_js]
        trough_len = run_lengths[true_js - 1]

        qual_mask = (
            (peak_len >= peak_min)
            & (peak_len <= peak_max)
            & (trough_len >= trough_min)
            & (trough_len <= trough_max)
        )
        cand_js = true_js[qual_mask]
        if cand_js.size == 0:
            return np.array([], dtype=np.int64)

        cand_starts = run_starts[cand_js]

        # Start from the earliest valid candidate at or after the first anchor
        pos0 = np.searchsorted(cand_starts, first_anchor, side="left")
        if pos0 == cand_starts.size:
            return np.array([], dtype=np.int64)

        # Enforce minimum inter-peak gap (greedy: keep earliest, discard closer than min_peak_gap)
        tail = cand_starts[pos0:]
        kept = []
        last = None
        for s in tail:
            if last is None or (s - last) >= min_peak_gap:
                kept.append(int(s))
                last = s
            if len(kept) >= max_peaks:
                break

        return np.array(kept, dtype=np.int64)

    def _find_left_exceed_value(self, ts: np.ndarray, start: int, threshold: float):
        if not (0 <= start < ts.size):
            raise IndexError("start out of bounds")
        for i in range(start - 1, -1, -1):
            if ts[i] >= threshold:  # equality counts
                return i
        return None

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

        # apply sliding median filter
        trace_abs_sliding_med = signal.medfilt(
            np.abs(trace_bp), self.config["sliding_median_length"]
        )
        return trace_cut, trace_abs_sliding_med

    def get_slices(self, trace, old_slices):
        # We identify the start of each step by characteristic peaks
        step_starts = self._detect_peak_starts(
            trace,
            threshold=self.config["ladder_step_peak_threshold"],
            trough_dur=self.config["ladder_step_peak_trough_duration"],
            peak_dur=self.config["ladder_step_peak_duration"],
            dur_jitter=self.config["ladder_step_peak_duration_jitter"],
            max_peaks=self.config["ladder_step_max_peaks"],
            min_peak_gap=self.config["ladder_step_min_peak_gap"],
        )
        swap_starts = []
        # From each step start, we walk the trace to the left to identify the start of the previous swap operation
        # from a threshold value
        for step_start in step_starts:
            swap_start = self._find_left_exceed_value(
                trace, step_start, self.config["swap_operation_threshold"]
            )
            if swap_start is not None:
                swap_starts.append(swap_start)
        return swap_starts

    def align_slice(self, trace_for_guessing, trace_for_slicing, slice_idx):
        # We simply cut the slice from the trace around the slice_idx without further alignment
        return trace_for_guessing[
            slice_idx
            - self.config["swap_operation_duration_left_of_slice_start"] : slice_idx
            + self.config["swap_operation_duration_right_of_slice_start"]
        ]
