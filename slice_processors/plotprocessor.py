import argparse

import numpy as np

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.backend_bases import MouseButton

from .generic import GenericSliceProcessor


class PlotProcessor(GenericSliceProcessor):

    def __init__(self, configstr):
        self.config = vars(self.parse_configstr(configstr))
        print("Setting up plot processor with the following config:")
        print(self.config)
        self.supported_keys_min_slice_duration = [
            "ladder_step_min_duration",
            "double_and_add_min_duration",
        ]
        self.supported_keys_max_slice_duration = [
            "ladder_step_max_duration",
            "double_and_add_max_duration",
        ]

    def first_value_for_any_key(self, d, keys):
        try:
            return next(d[k] for k in keys if k in d)
        except StopIteration:
            raise ValueError(
                "None of the provided keys was found in the dictionary."
            ) from None

    def get_parser(self):
        parser = argparse.ArgumentParser()
        parser.add_argument(
            "--swap_operation_duration_left_of_slice_start", type=int, default=2000
        )
        parser.add_argument(
            "--swap_operation_duration_right_of_slice_start", type=int, default=2000
        )
        return parser

    def preprocess_trace(self, trace, samplerate):
        return None, None

    def _draw_slice(self, ax, slice_start, slice_len, idx, ymin, ymax, color):
        ax.add_patch(
            Rectangle(
                (slice_start, ymin),
                slice_len,
                ymax - ymin,
                alpha=0.4,
                fill=True,
                color=color,
            )
        )
        ax.text(slice_start + 10, ymin, f"idx = {idx}\nlen = {slice_len}")
        ax.add_patch(
            Rectangle(
                (slice_start, ymin),
                50,
                ymax - ymin,
                alpha=0.6,
                fill=True,
                color="black",
            )
        )

    def _annotate_plot(
        self, ax, slice_json, ymin, ymax, slice_min_duration, slice_max_duration
    ):
        slice_lst = slice_json["slices"]
        for s in slice_lst:
            slice_len = s["slice_end"] - s["slice_start"]
            color = (
                "olivedrab"
                if slice_min_duration < slice_len <= slice_max_duration
                else "peru"
            )
            self._draw_slice(
                ax, s["slice_start"], slice_len, s["id"], ymin, ymax, color
            )

    def get_slices(self, trace, old_slices):
        slices_to_attach = []
        slices_to_remove = []

        def _plot_eventhandler(event):
            if event.button is MouseButton.RIGHT:
                print(f"Attaching slice at {round(event.xdata)}")
                slices_to_attach.append(round(event.xdata))
            elif event.button is MouseButton.MIDDLE:
                print(f"Removing slice nearest to {round(event.xdata)}")
                slices_to_remove.append(round(event.xdata))

        self.config.update(old_slices["meta"])
        slice_lst = [s["slice_start"] for s in old_slices["slices"]]

        slice_min_duration = self.first_value_for_any_key(
            old_slices["meta"], self.supported_keys_min_slice_duration
        )
        slice_max_duration = self.first_value_for_any_key(
            old_slices["meta"], self.supported_keys_max_slice_duration
        )

        print("Creating plot and attaching eventhandler ...")
        fig, ax = plt.subplots()
        ax.plot(trace)
        ax.set_xlabel("sample")
        ax.set_ylabel("sample-value")
        self._annotate_plot(
            ax,
            old_slices,
            np.min(trace),
            np.max(trace),
            slice_min_duration,
            slice_max_duration,
        )
        fig.tight_layout()
        cid = None
        cid = plt.connect("button_press_event", _plot_eventhandler)
        print(
            "This is a slice processor for manually slicing a trace, you can create a slice at coordinate x by right-clicking and remove a slice by clicking on the middle-button of your mouse"
        )
        plt.show()
        if cid is not None:
            plt.disconnect(cid)

        print("Plot was closed, will remove the slices at the following sample points:")
        print(slices_to_remove)
        # removing slices
        slices_without_removed = slice_lst
        for x in slices_to_remove:
            closest_index = min(
                range(len(slice_lst)), key=lambda i: abs(slice_lst[i] - x)
            )
            slices_without_removed.pop(closest_index)
        # attaching new slices
        print("Now add the slices at the following sample points:")
        print(slices_to_attach)
        new_slice_lst = slices_without_removed + slices_to_attach
        new_slice_lst.sort()

        return new_slice_lst

    def align_slice(self, trace_for_guessing, trace_for_slicing, slice_idx):
        # We simply cut the slice from the trace around the start of the slice without further alignment
        return trace_for_guessing[
            slice_idx
            - self.config["swap_operation_duration_left_of_slice_start"] : slice_idx
            + self.config["swap_operation_duration_right_of_slice_start"]
        ]
