#!/usr/bin/env bash
set -euo pipefail

##############################################
# Configure your files and URLs here
##############################################

# Traces (old "data" folder → now "traces")
TRACES_DIR="traces"
TRACE_FILES=(
  "fp4_android_osslnistp521.npz"
  "fp4_linux_osslnistp521.npz"
  "rpi4_gcryed25519.npz"
  "rpi4_osslnistp521.npz"
)
TRACE_URLS=(
  "https://owncloud.fraunhofer.de/index.php/s/G329infmE8WmIH3/download"
  "https://owncloud.fraunhofer.de/index.php/s/othZzW7VsZ86vmW/download"
  "https://owncloud.fraunhofer.de/index.php/s/GzOsBfklBkCXD6B/download"
  "https://owncloud.fraunhofer.de/index.php/s/dPQZQKKgOFQ5P6r/download"
)

# Models (new: goes into "models")
MODELS_DIR="models"
MODEL_FILES=(
  "fp4_android_osslnistp521.keras"
  "fp4_linux_osslnistp521.keras"
  "rpi4_gcryed25519.keras"
  "rpi4_osslnistp521.keras"
)
MODEL_URLS=(
  "https://owncloud.fraunhofer.de/index.php/s/Tsxfq2kAc94i3Pu/download"
  "https://owncloud.fraunhofer.de/index.php/s/Rq0Z3pHE6KzoZuy/download"
  "https://owncloud.fraunhofer.de/index.php/s/0oztIQWGhPSsvCW/download"
  "https://owncloud.fraunhofer.de/index.php/s/eo2byaACRzb9Rb4/download"
)

##############################################
# Download function
##############################################

download_group() {
  local target_dir="$1"; shift
  # Bash 4+ namerefs
  local -n files_ref="$1"; shift
  local -n urls_ref="$1"; shift

  mkdir -p "$target_dir"

  if [ "${#files_ref[@]}" -ne "${#urls_ref[@]}" ]; then
    echo "ERROR: FILES and URLS arrays for '$target_dir' must have the same length." >&2
    exit 1
  fi

  echo "Starting download of ${#urls_ref[@]} files into '$target_dir'..."

  for i in "${!urls_ref[@]}"; do
    local url="${urls_ref[$i]}"
    local filename="${files_ref[$i]}"
    local dest="$target_dir/$filename"
    local tmp_dest="$dest.tmp"

    echo
    echo "Downloading: $target_dir/$filename"
    if ! curl -L --fail --progress-bar -o "$tmp_dest" "$url"; then
      echo "ERROR: Failed to download $url" >&2
      rm -f "$tmp_dest"
      exit 1
    fi

    if [ ! -s "$tmp_dest" ]; then
      echo "ERROR: Downloaded file is empty or missing: $tmp_dest" >&2
      rm -f "$tmp_dest"
      exit 1
    fi

    mv "$tmp_dest" "$dest"
    echo "Saved to: $dest"
  done

  echo
  echo "Verifying files in '$target_dir'..."
  local all_ok=true
  for filename in "${files_ref[@]}"; do
    local dest="$target_dir/$filename"
    if [ ! -s "$dest" ]; then
      echo "ERROR: File missing or empty: $dest" >&2
      all_ok=false
    fi
  done

  if [ "$all_ok" = true ]; then
    echo "All files in '$target_dir' downloaded and verified successfully."
  else
    echo "ERROR: One or more files in '$target_dir' failed verification." >&2
    exit 1
  fi
}

##############################################
# Run downloads
##############################################

download_group "$TRACES_DIR" TRACE_FILES TRACE_URLS
download_group "$MODELS_DIR" MODEL_FILES MODEL_URLS
