#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
config=${XDG_CONFIG_HOME:-$HOME/.config}
xdg_data=${XDG_DATA_HOME:-$HOME/.local/share}
data=$xdg_data/dws
state=$data/update
repo=${DWS_UPDATE_REPOSITORY:-https://github.com/palandrp/devops-terminal-workstation.git}
[[ $EUID != 0 ]] || { echo 'Run dws update as your normal user.' >&2; exit 1; }
[[ $# == 0 ]] || exit 2
[[ -f $config/dws/profile ]] || { echo 'DWS is not installed.' >&2; exit 1; }
active=$(<"$config/dws/profile")
case "$active" in full|minimal) ;; *) echo 'Invalid installed profile' >&2; exit 1;; esac
profile=minimal
if [[ -f $config/dws-nvim-full/init.lua ]]; then profile=full; fi
[[ -f $config/dws-nvim-$active/init.lua && -f $config/dws-nvim-minimal/init.lua ]] || { echo 'Incomplete installation; run bootstrap.' >&2; exit 1; }
command -v flock >/dev/null || { echo 'flock is required (util-linux).' >&2; exit 1; }
mkdir -p -- "$state"
exec 9>"$state/lock"
flock -n 9 || { echo 'Another DWS update is running.' >&2; exit 1; }
cache=$state/source.git
[[ -d $cache ]] || git init --bare -q "$cache"
git --git-dir="$cache" fetch --no-tags -- "$repo" refs/heads/main
next=$(git --git-dir="$cache" rev-parse --verify 'FETCH_HEAD^{commit}')
# Retain fetched objects even after the next fetch or a Git GC.
git --git-dir="$cache" update-ref refs/dws/candidate "$next"
previous=; previous_profile=
if [[ -f $state/installed ]]; then
  read -r previous previous_profile < "$state/installed"
  [[ $previous =~ ^[0-9a-f]{40}$ && $previous_profile =~ ^(full|minimal)$ ]] || { echo 'Invalid update state.' >&2; exit 1; }
  git --git-dir="$cache" merge-base --is-ancestor "$previous" "$next" || { echo 'Upstream is not a fast-forward; update refused.' >&2; exit 1; }
fi
if [[ $previous == "$next" && $previous_profile == "$profile" ]]; then
  printf 'DWS is up to date (%s).\n' "${next:0:12}"
  exit 0
fi
stage=$(mktemp -d "$state/source.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
git --git-dir="$cache" archive "$next" | tar -x -C "$stage"
[[ -f $stage/bootstrap.sh && -f $stage/VERSION && -f $stage/scripts/update.sh && -f $stage/locks/tmux-server-epoch ]] || {
  echo 'Upstream does not contain the DWS update protocol; publish the update-enabled revision first.' >&2; exit 1;
}
old_epoch=1
if [[ -f $config/dws/tmux-epoch ]]; then old_epoch=$(<"$config/dws/tmux-epoch"); fi
new_epoch=$(<"$stage/locks/tmux-server-epoch")
[[ $old_epoch =~ ^[1-9][0-9]{0,5}$ && $new_epoch =~ ^[1-9][0-9]{0,5}$ ]] || { echo 'Invalid tmux server epoch.' >&2; exit 1; }
((new_epoch >= old_epoch)) || { echo 'tmux server epoch downgrade refused.' >&2; exit 1; }
# Unknown baselines and changes to system provisioning require the full playbook.
full=false; warmup=false; deploy=false
if [[ -z $previous || $previous_profile != "$profile" ]]; then
  full=true; warmup=true; deploy=true
else
  git --git-dir="$cache" diff --name-only -z "$previous" "$next" > "$stage/.dws-changes"
  while IFS= read -r -d '' path; do
    case "$path" in
      bootstrap.sh|site.yml|ansible.cfg|requirements.txt|roles/packages/*|roles/toolchain/*|locks/tools.json|scripts/install_tools.py)
        full=true; warmup=true; deploy=true;;
      locks/lazy-lock.json|roles/workspace/files/nvim-full/*)
        warmup=true; deploy=true;;
      roles/workspace/*|scripts/update.sh|locks/tmux-server-epoch)
        deploy=true;;
      README.md|LICENSE|VERSION|.gitignore|tests/*|.github/*) ;;
      *) full=true; warmup=true; deploy=true;;
    esac
  done < "$stage/.dws-changes"
fi
if [[ ! -x $data/ansible-venv/bin/ansible-playbook ]] && ! command -v ansible-playbook >/dev/null; then
  full=true; deploy=true; warmup=true
fi
# Keep the installed plugin tree available to existing editor processes.
# A new tree is selected only after the candidate has been initialized.
new_lazy=
if [[ $deploy == true ]]; then
  args=(--profile "$profile" --no-activate)
  [[ $full == true ]] || args+=(--workspace-only)
  if [[ $profile == full && $warmup == true ]]; then
    old_lazy=$xdg_data/dws-nvim-full/lazy
    if [[ -f $config/dws/lazy-root ]]; then old_lazy=$(<"$config/dws/lazy-root"); fi
    mkdir -p -- "$data/plugin-generations"
    generation=$(mktemp -d "$data/plugin-generations/${next:0:12}.XXXXXX")
    new_lazy=$generation/lazy
    mkdir -- "$new_lazy"
    if [[ -d $old_lazy ]]; then
      cp -a -- "$old_lazy/." "$new_lazy/"
      # Resolve the lazy.nvim manager tag from the candidate configuration.
      rm -rf -- "$new_lazy/lazy.nvim"
    fi
  else
    args+=(--no-warmup)
  fi
  printf 'Updating DWS: %s -> %s (%s)\n' "${previous:0:12}" "${next:0:12}" "$profile"
  DWS_LAZY_ROOT="$new_lazy" bash "$stage/bootstrap.sh" "${args[@]}" 9>&-
  if [[ $new_epoch == "$old_epoch" ]]; then
    # Reload only the active generation. Legacy servers keep their sessions.
    for socket in dws-full dws-minimal; do
      [[ $new_epoch == 1 ]] || socket+=-$new_epoch
      if tmux -L "$socket" list-sessions >/dev/null 2>&1 9>&-; then
        tmux -L "$socket" source-file "$config/dws/tmux.conf" 9>&-
      fi
    done
  else
    printf 'tmux epoch %s -> %s; new sessions will use new sockets.\n' "$old_epoch" "$new_epoch"
  fi
  if [[ -n $new_lazy ]]; then
    pointer=$(mktemp "$config/dws/.lazy-root.XXXXXX")
    printf '%s\n' "$new_lazy" > "$pointer"
    mv -f -- "$pointer" "$config/dws/lazy-root"
  fi
  epoch_file=$(mktemp "$config/dws/.tmux-epoch.XXXXXX")
  printf '%s\n' "$new_epoch" > "$epoch_file"
  mv -f -- "$epoch_file" "$config/dws/tmux-epoch"
fi
# Commit installation state only after provisioning and live reload succeed.
git --git-dir="$cache" update-ref refs/dws/installed "$next"
record=$(mktemp "$state/.installed.XXXXXX")
printf '%s %s\n' "$next" "$profile" > "$record"
mv -f -- "$record" "$state/installed"
printf 'DWS %s (%s). Existing sessions retained.\n' "$(<"$stage/VERSION")" "${next:0:12}"
