# Breaking ECDSA with Electromagnetic Side-Channel Attacks: Challenges and Practicality on Modern Smartphones

Scripts and traces for the paper "Breaking ECDSA with Electromagnetic Side-Channel Attacks: Challenges and Practicality on Modern Smartphones".

The models and traces must be downloaded from owncloud (see below).

## Get models and traces

```bash
./get_models_and_traces.sh
```

## Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
Dependencies require python>=3.9 and <3.13

## Run all experiments

```bash
./run_all.sh
# Should produce the following final output
========== EXPERIMENT SUMMARY ==========

Scenario:  FP4 Android App, OpenSSL NISTp521
Ran 2 experiments
Recovered bits: 416, 387

Scenario:  FP4 Linux, OpenSSL NISTp521
Ran 2 experiments
Recovered bits: 517, 505

Scenario:  rPi4, OpenSSL NISTp521
Ran 4 experiments
Recovered bits: 508, 509, 496, 517

Scenario:  rPi4, Libgcrypt Ed25519
Ran 4 experiments
Recovered bits: 235, 210, 226, 207
```

## Troubleshooting

Conflicts between CUDA, numba, stumpy, tensorflow could lead to segfaults. In this case try:

```bash
export  NUMBA_DISABLE_CUDA=1
```

## Structure and contents

* Documentation on the used hardware setups can be found in [setup.md](./doc/setup.md).
* For a detailed description of what the analysis scripts do see [attack.md](./doc/attack.md)

Due to their size, traces used to train classifiers are not part of this repository.
Instead, pre-trained classifiers for the attack can be found in [models](./models).
Regarding tips and tricks for an efficient and reliable acquisition and labeling of training traces, consult the paper.
The pre-processing methods we used are identical to the pre-processing methods used for the actual attack included in this repository.
