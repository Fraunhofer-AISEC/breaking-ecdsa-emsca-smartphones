import argparse

import scipy.signal as signal
import numpy as np

from .generic import GenericSliceProcessor
from .util import znorm_scale, parse_cut_range, pulse_detection


class Fp4OsslNistp521AndroidTraceProcessor(GenericSliceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print(
            "Setting up SliceProcessor for Fairphone 4 Android App target with OpenSSL NISTp521 curve with the following config:"
        )
        print(self.config)

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--cut_range", type=parse_cut_range, default="0:")
        parser.add_argument("--bandpass_lower_freq", type=int, default=700e6)
        parser.add_argument("--bandpass_higher_freq", type=int, default=850e6)
        parser.add_argument("--bandpass_order", type=int, default=10)
        parser.add_argument("--sliding_median_length", type=int, default=301)
        parser.add_argument("--ladder_step_peak_threshold", type=float, default=0.9)
        parser.add_argument("--ladder_step_peak_max_duration", type=int, default=200)
        parser.add_argument("--ladder_step_peak_min_duration", type=int, default=10)
        parser.add_argument("--ladder_step_max_duration", type=int, default=45e3)
        parser.add_argument("--ladder_step_min_duration", type=int, default=38e3)
        parser.add_argument(
            "--swap_operation_duration_left_of_slice_start", type=int, default=2000
        )
        parser.add_argument(
            "--swap_operation_duration_right_of_slice_start", type=int, default=2000
        )
        return parser

    def _filter_ladder_step_peaks_by_backward_and_forward_distance(
        self, peaks, step_len_max, step_len_min
    ):
        is_backward_consistent = []
        is_forward_consistent = []
        for idx, peak in enumerate(peaks):
            if idx == 0:
                is_backward_consistent.append(idx)
            else:
                previous_steppeak_end = peaks[idx - 1][1]
                previous_step_len = peak[0] - previous_steppeak_end
                if (
                    previous_step_len > step_len_min
                    and previous_step_len < step_len_max
                ):
                    is_backward_consistent.append(idx)
            if idx == len(peaks) - 1:
                is_forward_consistent.append(idx)
            else:
                next_steppeak_start = peaks[idx + 1][0]
                next_step_len = next_steppeak_start - peak[1]
                if next_step_len > step_len_min and next_step_len < step_len_max:
                    is_forward_consistent.append(idx)
        consistent_idxs = list(
            set(is_backward_consistent).intersection(is_forward_consistent)
        )
        return [peaks[i][0] for i in consistent_idxs]

    def preprocess_trace(self, trace, samplerate):
        trace_cut_znorm = znorm_scale(trace[self.config["cut_range"]])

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
        return trace_cut_znorm, trace_abs_sliding_med

    def get_slices(self, trace, old_slices):
        # We use the characteristic peaks that seem to occur once at the start of each step in the bandpass-filtered, absolute, sliding-median trace. First we try to identify all peaks that fit the characteristic duration and threshold.
        ladder_step_peaks = pulse_detection(
            trace,
            self.config["ladder_step_peak_threshold"],
            self.config["ladder_step_peak_max_duration"],
            self.config["ladder_step_peak_min_duration"],
        )

        # Now we filter all peaks wrt. their backward and forward distance to the previous/next step
        filtered_ladder_step_peaks = (
            self._filter_ladder_step_peaks_by_backward_and_forward_distance(
                ladder_step_peaks,
                self.config["ladder_step_max_duration"],
                self.config["ladder_step_min_duration"],
            )
        )

        return filtered_ladder_step_peaks

    def align_slice(self, trace_for_guessing, trace_for_slicing, slice_idx):
        # We simply cut the slice from the trace around the slice_idx without further alignment
        return trace_for_guessing[
            slice_idx
            - self.config["swap_operation_duration_left_of_slice_start"] : slice_idx
            + self.config["swap_operation_duration_right_of_slice_start"]
        ]
