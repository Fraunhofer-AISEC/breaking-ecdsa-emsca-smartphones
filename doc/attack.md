# Attack in Detail

The attack results from the main paper can be reproduced with `./run_all.sh`.
Below, the workflow is discussed in detail.

## Attack workflow

### Slice the trace

First, the operations of interest (e.g. conditional swap operation) must be identified.
This is done with the [slice.py](../slice.py) script.

```bash
usage: slice.py [-h] --trace_file TRACE_FILE --trace_key TRACE_KEY --slices_json SLICES_JSON --slices SLICES --processor PROCESSOR [--processor_config PROCESSOR_CONFIG] [--skip_slice]

options:
  -h, --help            show this help message and exit
  --trace_file TRACE_FILE
                        Path to npz file
  --trace_key TRACE_KEY
                        Key to trace in npz file
  --slices_json SLICES_JSON
                        Path to json step file
  --slices SLICES       Path where slices shall be stored
  --processor PROCESSOR
                        Class name of processor class
  --processor_config PROCESSOR_CONFIG
                        Config string for processor class
  --skip_slice          Skip the slice creation and use the slices from the existing slices_json file, only run align step
```

Since the methodology to identify the operations of interest depends on both the target software and target hardware, a `SliceProcessor` can be passed.
The [slice_processors](../slice_processors/) folder contains processors for all attacks from the paper.
A `SliceProcessor` must implement the [GenericSliceProcessor](../slice_processors/generic.py) class.
This includes a preprocessing method, a method to obtain the slices from the trace and a method to align each slice.
The attack on the Android app on the Fairphone 4 attempts to slice the trace by identifying a peak in a bandpass, absolute, sliding-median filtered trace.
Further, consistency checks are used to narrow down the number of peaks.

### Manually fix slices

The [slice.py](../slice.py) script produces a `json` file which contains the slices (stored under `--slices_json`) as well as a numpy array with the slices (stored under `--slices`).
Most of the time manual correction of the slices is required (e.g. due to interference signals preventing detection of slices).

For this purpose, the [PlotProcessor](../slice_processors/plotprocessor.py) can be used.
It plots the trace with highlighted slices.
The matplotlib GUI can be used to add/remove slices.
After the plot window is closed, the updated slices are stored in `--slices_json` and `--slices`.
If a more advanced alignment method than just cutting a few samples left and right of the slice start (configurable for the [PlotProcessor](../slice_processors/plotprocessor.py)) is required, you can run the `SliceProcessor` again with the `--skip_slice` flag.
In this case, the slice step is skipped and the slices from the file passed with `--slices_json` are used directly to align slices and store them under `--slices`.
This is also what the [run_all.sh](../run_all.sh) script does, since the slice files for the attacks are included in [attack_archive](../attack_archive/).

### Predict

For each aligned slice, a prediction can be made with the [guess.py](../guess.py) script:

```bash
usage: guess.py [-h] --slices SLICES --model MODEL --result RESULT

options:
  -h, --help       show this help message and exit
  --slices SLICES  Path to file with aligned slices
  --model MODEL    Path to keras model
  --result RESULT  Path to result file
```

For all attacks from the paper, a pretrained model is included in [models](../models/), which must be passed with `--model`.
Pass the previously generated slices with `--slices`.
The predictions are stored as numpy array under `--result`.

### Check result

The predictions can be checked against the correct ECDSA nonce with the [check_nonce](../check_nonce.py) script:

```bash
usage: check_nonce.py [-h] --predictions PREDICTIONS --trace_file TRACE_FILE --nonce_key NONCE_KEY --processor PROCESSOR [--processor_config PROCESSOR_CONFIG] [--offset_check]

options:
  -h, --help            show this help message and exit
  --predictions PREDICTIONS
                        Path to file with predictions
  --trace_file TRACE_FILE
                        Path to npz file
  --nonce_key NONCE_KEY
                        Key to trace in npz file
  --processor PROCESSOR
                        Class name of processor class
  --processor_config PROCESSOR_CONFIG
                        Config string for processor class
  --offset_check        If enabled, the predictions will be checked against the actual solution with various offsets to indicate any failures during slicing (e.g., a missing slice)
```

Since the relationship between the nonce and the actual swap operations depends on the cryptographic library (e.g. OpenSSL uses a Montgomery ladder which merges swap conditions, whereas Libgcrypt uses a double-and-always-add routine where one nonce bit corresponds to one swap condition) a `NonceProcessor` can be passed.
The [nonce_processors](../nonce_processors/) folder contains processors for OpenSSL and Libgcrypt.
A `NonceProcessor` must implement the [GenericNonceProcessor](../nonce_processors/generic.py) class.

If `--offset_check` is set, the prediction is compared to the nonce in smaller windows with various offsets to indicate potential misalignments.

## Remarks on slice processors

* For the paper, we evaluated multiple approaches for swap classification to identify a custom CNN architecture as most suitable classifier. During the comparison of classifiers (which we only did for the Raspberry Pi 4 and OpenSSL NISTp521 / secp521r1 curve), we used 1000 sample points selected according to a T-test. For the attacks here, we used more samples to account for more jitter, less ideal alignment and lower clock frequencies on the Fairphone 4.
* For the Fairphone 4 + Linux investigation, we tried pattern matching with [stumpy](https://stumpy.readthedocs.io/en/latest/index.html) for the slice creation. This requires a golden sample ([fp4_linux_step_pattern_reference.npy](../attack_archive/fp4_linux_step_pattern_reference.npy)) and is very compute intensive. It requires slightly less manual correction but does not work significantly better than the feature detection used for all other attacks.
* We obtained the best results for classification when using raw traces, i.e., using bandpass-filtered traces only for alignment and to slice the trace. For the various attacks we used different approaches for normalization of traces and datatypes but did not observe a significant impact.
* Since different traces are used for slicing a trace and predicting swap operations, the preprocess method of a `SliceProcessor` can return a trace used for classification (`trace_for_guessing`) and a trace used for aligment/slicing (`trace_for_slicing`), which are also added to the `npz` trace file under the key `trace<Nr>_guessing/slicing`.
* The `PlotProcessor` can highlight slices in different colors depending on whether they fit the expected length of a slice or not. This value can be passed to some of the slice processors or manually edited in the generated `json` file.