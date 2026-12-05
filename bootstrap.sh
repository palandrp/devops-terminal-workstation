#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
profile=full; warmup=true; workspace_only=false; activate=true
while (($#)); do
  case "$1" in
    --profile) [[ $# -ge 2 ]] || exit 2; profile=$2; shift 2;;
    --no-warmup) warmup=false; shift;;
    --workspace-only) workspace_only=true; shift;;
    --no-activate) activate=false; shift;;
    -h|--help) echo 'Usage: ./bootstrap.sh [--profile full|minimal] [--no-warmup] [--workspace-only] [--no-activate]'; exit;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
[[ $profile == full || $profile == minimal ]] || { echo 'Invalid profile' >&2; exit 2; }
[[ $(uname -s) == Linux && $EUID != 0 ]] || { echo 'Run as your normal Linux user, not root.' >&2; exit 1; }
[[ $(uname -m) == x86_64 || $(uname -m) == aarch64 ]] || { echo 'Unsupported architecture' >&2; exit 1; }
venv="${XDG_DATA_HOME:-$HOME/.local/share}/dws/ansible-venv"
play_args=(); become_args=()
if [[ $workspace_only == true ]]; then
  if [[ -x $venv/bin/ansible-playbook ]]; then runner=$venv/bin/ansible-playbook
  else runner=$(command -v ansible-playbook) || { echo 'Ansible controller missing; run full bootstrap.' >&2; exit 1; }; fi
  play_args=(--tags workspace)
else
. /etc/os-release
command -v sudo >/dev/null || { echo 'sudo is required.' >&2; exit 1; }
sudo -v
# Use a private controller venv, except older distro Python which can use distro Ansible.
case "${ID}:${ID_LIKE:-}" in
  ubuntu:*|debian:*)
    sudo apt-get update
    sudo apt-get install -y python3 python3-venv git ca-certificates curl
    if ! python3 -c 'import sys; assert sys.version_info >= (3,11)' 2>/dev/null; then
      sudo apt-get install -y ansible-core
      runner=$(command -v ansible-playbook)
    else py=python3; fi;;
  ol:*|rhel:*|rocky:*|almalinux:*|centos:*|fedora:*)
    sudo dnf install -y python3 git ca-certificates curl
    if python3 -c 'import sys; assert sys.version_info >= (3,11)' 2>/dev/null; then py=python3
    else sudo dnf install -y python3.11 python3.11-pip; py=python3.11; fi;;
  *) echo "Unsupported distribution: $ID" >&2; exit 1;;
esac
if [[ -z ${runner:-} ]]; then
  [[ -x $venv/bin/python ]] || "$py" -m venv "$venv"
  "$venv/bin/python" -m pip install --disable-pip-version-check -r "$ROOT/requirements.txt"
  runner=$venv/bin/ansible-playbook
fi
password_file=${DWS_BECOME_PASSWORD_FILE:-$ROOT/become.pass}
if [[ -f $password_file ]]; then
  become_args=(--become-password-file "$password_file")
elif ! sudo -n -k true 2>/dev/null; then
  become_args=(--ask-become-pass)
fi
fi
cd "$ROOT"
ANSIBLE_CONFIG="$ROOT/ansible.cfg" "$runner" -i localhost, -c local site.yml \
  -e "dws_profile=$profile" -e "{\"dws_warmup\":$warmup,\"dws_activate_profile\":$activate}" \
  -e ansible_python_interpreter=/usr/bin/python3 "${play_args[@]}" "${become_args[@]}"
if [[ $workspace_only == true && $warmup == false ]]; then
  printf '\nWorkspace updated (%s); plugin initialization skipped.\n' "$profile"
elif [[ $profile == full && $warmup == false ]]; then
  printf '\nFull profile installed; plugin initialization pending. Run: dws sync\n'
else
  printf '\nInstalled: %s (%s)\n' "$HOME/.local/bin/dws" "$profile"
fi
printf 'Run: export PATH="$HOME/.local/bin:$PATH"; dws\n'
