#!/usr/bin/env bash
set -Eeuo pipefail

# Paths reused across experiments

SLICES_OUT="slices.npy"
RESULT_OUT="predictions.npy"

# Temp file to capture check_nonce.py output for parsing

tmp_log="$(mktemp -t check_nonce_out.XXXXXX)"
cleanup() { rm -f "$tmp_log"; }
trap cleanup EXIT

# Report the last failed command, then abort

last_cmd=""
trap 'echo "ERROR: command failed: ${last_cmd:-$BASH_COMMAND}" >&2; exit 1' ERR

# Track results per scenario

declare -A scenario_bits
declare -A scenario_count
declare -A scenario_seen
scenario_order=()

run_experiment() {
  # Args:
  # 1: scenario (for summary)
  # 2: trace_file
  # 3: trace_key
  # 4: slices_json
  # 5: processor
  # 6: processor_config (empty string if none)
  # 7: model_path
  # 8: nonce_key
  # 9: check_processor
  local scenario="$1"; shift
  local trace_file="$1"; shift
  local trace_key="$1"; shift
  local slices_json="$1"; shift
  local processor="$1"; shift
  local processor_config="$1"; shift
  local model_path="$1"; shift
  local nonce_key="$1"; shift
  local check_processor="$1"; shift || true

  if [[ -z "${scenario_seen["$scenario"]+x}" ]]; then
    scenario_seen["$scenario"]=1
    scenario_order+=("$scenario")
    scenario_count["$scenario"]=0
    scenario_bits["$scenario"]=""
  fi

  # slice.py
  local slice_cmd=(python3 slice.py
    --trace_file "$trace_file"
    --trace_key "$trace_key"
    --slices_json "$slices_json"
    --slices "$SLICES_OUT"
    --processor "$processor"
    --skip_slice
  )
  if [[ -n "$processor_config" ]]; then
    slice_cmd+=(--processor_config "$processor_config")
  fi
  last_cmd="${slice_cmd[*]}"
  "${slice_cmd[@]}"

  # guess.py
  local guess_cmd=(python3 guess.py
    --slices "$SLICES_OUT"
    --model "$model_path"
    --result "$RESULT_OUT"
  )
  last_cmd="${guess_cmd[*]}"
  "${guess_cmd[@]}"

  # check_nonce.py (preserve output and capture to file)
  local check_cmd=(python3 check_nonce.py
    --trace_file "$trace_file"
    --nonce_key "$nonce_key"
    --processor "$check_processor"
    --predictions "$RESULT_OUT"
  )
  last_cmd="${check_cmd[*]}"
  "${check_cmd[@]}" | tee -a "$tmp_log"

  # Parse recovered bits from the most recent matching line
  local bits
  bits="$(awk '/Recovered bits assuming bits for which no prediction was made can be guessed with a 50 \/ 50 chance:/ {val=$NF} END {if (val!="") print val}' "$tmp_log" || true)"
  [[ -z "$bits" ]] && bits="N/A"

  # Update summary data
  scenario_count["$scenario"]=$(( ${scenario_count["$scenario"]} + 1 ))
  if [[ -n "${scenario_bits["$scenario"]}" ]]; then
    scenario_bits["$scenario"]="${scenario_bits["$scenario"]}, $bits"
  else
    scenario_bits["$scenario"]="$bits"
  fi
}

# =========================

# Experiments

# =========================

# FP4 Android App, OpenSSL NISTp521, Trace 1

run_experiment "FP4 Android App, OpenSSL NISTp521" \
  "traces/fp4_android_osslnistp521.npz" \
  "trace1" \
  "attack_archive/fp4_android_osslnistp521_trace1.json" \
  "Fp4OsslNistp521AndroidTraceProcessor" \
  "--cut_range 1:125000002" \
  "models/fp4_android_osslnistp521.keras" \
  "nonce1" \
  "OsslProcessor"

# FP4 Android App, OpenSSL NISTp521, Trace 2

run_experiment "FP4 Android App, OpenSSL NISTp521" \
  "traces/fp4_android_osslnistp521.npz" \
  "trace2" \
  "attack_archive/fp4_android_osslnistp521_trace2.json" \
  "Fp4OsslNistp521AndroidTraceProcessor" \
  "--cut_range 20000000:50000000" \
  "models/fp4_android_osslnistp521.keras" \
  "nonce2" \
  "OsslProcessor"

# FP4 Linux, OpenSSL NISTp521, Trace 1

run_experiment "FP4 Linux, OpenSSL NISTp521" \
  "./traces/fp4_linux_osslnistp521.npz" \
  "trace1" \
  "attack_archive/fp4_linux_osslnistp521_trace1.json" \
  "Fp4OsslNistp521LinuxTraceProcessor" \
  "" \
  "models/fp4_linux_osslnistp521.keras" \
  "nonce1" \
  "OsslProcessor"

# FP4 Linux, OpenSSL NISTp521, Trace 2

run_experiment "FP4 Linux, OpenSSL NISTp521" \
  "./traces/fp4_linux_osslnistp521.npz" \
  "trace2" \
  "attack_archive/fp4_linux_osslnistp521_trace2.json" \
  "Fp4OsslNistp521LinuxTraceProcessor" \
  "" \
  "models/fp4_linux_osslnistp521.keras" \
  "nonce2" \
  "OsslProcessor"

# rPi4, OpenSSL NISTp521, Trace 1

run_experiment "rPi4, OpenSSL NISTp521" \
  "./traces/rpi4_osslnistp521.npz" \
  "trace1" \
  "attack_archive/rpi4_osslnistp521_trace1.json" \
  "Rpi4OsslNistp521TraceProcessor" \
  "" \
  "models/rpi4_osslnistp521.keras" \
  "nonce1" \
  "OsslProcessor"

# rPi4, OpenSSL NISTp521, Trace 2

run_experiment "rPi4, OpenSSL NISTp521" \
  "./traces/rpi4_osslnistp521.npz" \
  "trace2" \
  "attack_archive/rpi4_osslnistp521_trace2.json" \
  "Rpi4OsslNistp521TraceProcessor" \
  "" \
  "models/rpi4_osslnistp521.keras" \
  "nonce2" \
  "OsslProcessor"

# rPi4, OpenSSL NISTp521, Trace 3

run_experiment "rPi4, OpenSSL NISTp521" \
  "./traces/rpi4_osslnistp521.npz" \
  "trace3" \
  "attack_archive/rpi4_osslnistp521_trace3.json" \
  "Rpi4OsslNistp521TraceProcessor" \
  "" \
  "models/rpi4_osslnistp521.keras" \
  "nonce3" \
  "OsslProcessor"

# rPi4, OpenSSL NISTp521, Trace 4

run_experiment "rPi4, OpenSSL NISTp521" \
  "./traces/rpi4_osslnistp521.npz" \
  "trace4" \
  "attack_archive/rpi4_osslnistp521_trace4.json" \
  "Rpi4OsslNistp521TraceProcessor" \
  "" \
  "models/rpi4_osslnistp521.keras" \
  "nonce4" \
  "OsslProcessor"

# rPi4, Libgcrypt Ed25519, Trace 1

run_experiment "rPi4, Libgcrypt Ed25519" \
  "./traces/rpi4_gcryed25519.npz" \
  "trace1" \
  "attack_archive/rpi4_gcryed25519_trace1.json" \
  "Rpi4GcryEd25519TraceProcessor" \
  "" \
  "models/rpi4_gcryed25519.keras" \
  "nonce1" \
  "GcryProcessor"

# rPi4, Libgcrypt Ed25519, Trace 2

run_experiment "rPi4, Libgcrypt Ed25519" \
  "./traces/rpi4_gcryed25519.npz" \
  "trace2" \
  "attack_archive/rpi4_gcryed25519_trace2.json" \
  "Rpi4GcryEd25519TraceProcessor" \
  "" \
  "models/rpi4_gcryed25519.keras" \
  "nonce2" \
  "GcryProcessor"

# rPi4, Libgcrypt Ed25519, Trace 3

run_experiment "rPi4, Libgcrypt Ed25519" \
  "./traces/rpi4_gcryed25519.npz" \
  "trace3" \
  "attack_archive/rpi4_gcryed25519_trace3.json" \
  "Rpi4GcryEd25519TraceProcessor" \
  "" \
  "models/rpi4_gcryed25519.keras" \
  "nonce3" \
  "GcryProcessor"

# rPi4, Libgcrypt Ed25519, Trace 4

run_experiment "rPi4, Libgcrypt Ed25519" \
  "./traces/rpi4_gcryed25519.npz" \
  "trace4" \
  "attack_archive/rpi4_gcryed25519_trace4.json" \
  "Rpi4GcryEd25519TraceProcessor" \
  "" \
  "models/rpi4_gcryed25519.keras" \
  "nonce4" \
  "GcryProcessor"

# =========================

# Summary

# =========================

echo
echo "========== EXPERIMENT SUMMARY =========="
for scenario in "${scenario_order[@]}"; do
  echo
  echo "Scenario:  $scenario"
  echo "Ran ${scenario_count[$scenario]} experiments"
  echo "Recovered bits: ${scenario_bits[$scenario]}"
done
