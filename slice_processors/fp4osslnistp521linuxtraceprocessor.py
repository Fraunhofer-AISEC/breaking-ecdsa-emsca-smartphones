import argparse

import stumpy
import scipy.signal as signal
import numpy as np

from .generic import GenericSliceProcessor
from .util import znorm_scale, min_max_scale, parse_cut_range, search_for_edge


class Fp4OsslNistp521LinuxTraceProcessor(GenericSliceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print(
            "Setting up SliceProcessor for Fairphone 4 with Linux OS and OpenSSL NISTp521 curve with the following config:"
        )
        print(self.config)

    def _eliminate_overlaps_with_score(self, matches_by_sample):
        overlaps_exist = True
        iteration = 0
        while overlaps_exist:
            print(f"Iteration {iteration}", end="\r")
            overlaps_exist = False
            remaining_matches = []
            skip_next = False
            for idx, (score, sample) in enumerate(matches_by_sample):
                if skip_next:
                    skip_next = False
                    continue
                if idx < matches_by_sample.shape[0] - 1:
                    next_score, next_sample = matches_by_sample[idx + 1, :]
                    if next_sample < sample + len(self.reference_pattern):
                        overlaps_exist = True
                        if next_score < score:
                            remaining_matches.append([next_score, next_sample])
                        else:
                            remaining_matches.append([score, sample])
                        skip_next = True
                    else:
                        remaining_matches.append([score, sample])
            matches_by_sample = np.array(remaining_matches)
            iteration += 1
        return matches_by_sample

    def _sort_matches_by_sample(self, matches):
        return matches[matches[:, 1].argsort()]

    def _filter_matches(self, matches):
        matches_by_sample = self._sort_matches_by_sample(matches)
        print("Filtering matches with overlaps ...")
        matches_wo_overlaps = self._eliminate_overlaps_with_score(matches_by_sample)
        print(f"\nRemaining matches after filtering: {matches_wo_overlaps.shape[0]}")
        return matches_wo_overlaps

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--cut_range", type=parse_cut_range, default="0:")
        parser.add_argument("--bandpass_lower_freq", type=int, default=20e6)
        parser.add_argument("--bandpass_higher_freq", type=int, default=40e6)
        parser.add_argument("--bandpass_order", type=int, default=10)
        parser.add_argument("--sliding_median_length", type=int, default=3001)
        parser.add_argument("--swap_max_duration", type=int, default=10000)
        parser.add_argument("--swap_min_duration", type=int, default=100)
        parser.add_argument("--ladder_step_max_duration", type=int, default=180e3)
        parser.add_argument("--ladder_step_min_duration", type=int, default=160e3)
        parser.add_argument(
            "--ladder_step_reference_pattern",
            type=str,
            default="./attack_archive/fp4_linux_step_pattern_reference.npy",
        )
        parser.add_argument(
            "--ladder_step_pattern_matching_max_matches", type=int, default=1000
        )
        parser.add_argument("--swap_operation_duration", type=int, default=6800)
        parser.add_argument(
            "--swap_operation_alignment_threshold_falling", type=float, default=0.2
        )
        parser.add_argument(
            "--swap_operation_alignment_threshold_rising", type=float, default=0.3
        )
        return parser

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

        # load reference pattern
        self.reference_pattern = np.load(self.config["ladder_step_reference_pattern"])

        # use pattern matching to identify ladder steps
        print(
            f"Invoking stumpy to match step pattern within trace, finding at most {self.config['ladder_step_pattern_matching_max_matches']} matches ..."
        )
        matches = stumpy.match(
            self.reference_pattern,
            trace,
            max_matches=self.config["ladder_step_pattern_matching_max_matches"],
        )
        print(f"Pattern matching done, found {matches.shape[0]} matches.")

        # filter ladder steps according to score values
        matches_filtered = self._filter_matches(matches, len(self.reference_pattern))

        return matches_filtered[:, 1]

    def align_slice(self, trace, trace_for_slicing, slice_idx):
        # We search for thresholds in the sliding median trace to cut the swap
        swap_cut_start = search_for_edge(
            trace_for_slicing,
            slice_idx - self.config["swap_operation_duration"] // 2,
            self.config["swap_operation_alignment_threshold_falling"],
            thresholddir="falling",
            searchdir="left",
        )
        swap_cut_end = search_for_edge(
            trace_for_slicing,
            slice_idx,
            self.config["swap_operation_alignment_threshold_rising"],
            thresholddir="rising",
            searchdir="right",
        )
        swap_cut_start = (
            slice_idx - self.config["swap_operation_duration"]
            if swap_cut_start.shape[0] == 0
            else swap_cut_start[0][0]
        )
        swap_cut_end = slice_idx if swap_cut_end.shape[0] == 0 else swap_cut_end[0][0]
        swap_len = swap_cut_end - swap_cut_start
        align_pt = swap_cut_start + swap_len // 2
        aligned_slice = trace[
            align_pt
            - self.config["swap_operation_duration"] // 2 : align_pt
            + self.config["swap_operation_duration"] // 2
        ]
        # We scale the trace and convert it to uint16
        scaled_slice = np.array(
            min_max_scale(aligned_slice) * np.iinfo("uint16").max, dtype=np.uint16
        )
        return scaled_slice
