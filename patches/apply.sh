#!/usr/bin/env bash
#
# Apply the MyCloud / horizon-az patch series to a Horizon checkout.
#
#   ./apply.sh --check  /path/to/horizon    # dry run, changes nothing
#   ./apply.sh          /path/to/horizon    # apply
#   ./apply.sh --revert /path/to/horizon    # undo what this script applied
#
# Every patch this script applies is recorded, in order and together with
# its sha256, in <horizon>/.mycloud-patches.applied. The manifest is
# rewritten atomically right after each patch is applied or reverted.
# --revert only reverts the recorded patches, newest first, after checking
# that the patch file still has the recorded sha256; content that was
# already in the tree before (for example an upstream fix) is never
# removed. A partial or unknown state is reported and exits with status 1.
# See README.md for each patch's content.

set -uo pipefail

PATCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Absolute path of this script: BASH_SOURCE may be relative and the script
# changes directory to the target below, so never use BASH_SOURCE after that.
SELF="$PATCH_DIR/$(basename "${BASH_SOURCE[0]}")"
MANIFEST_NAME=".mycloud-patches.applied"
MODE="apply"
TARGET=""

# Horizon has paths over the Windows 260-char limit; git refuses to touch them
# without this. Harmless on Linux.
GIT="git -c core.longpaths=true"
PYTHON="${PYTHON:-$(command -v python3 || command -v python || echo python3)}"

RED=$'\033[31m'; GRN=$'\033[32m'; YEL=$'\033[33m'; BLD=$'\033[1m'; RST=$'\033[0m'
ok(){   printf "  ${GRN}OK${RST}    %s\n" "$*"; }
warn(){ printf "  ${YEL}SKIP${RST}  %s\n" "$*"; }
err(){  printf "  ${RED}FAIL${RST}  %s\n" "$*"; }
head_(){ printf "\n${BLD}%s${RST}\n" "$*"; }

usage(){ sed -n '3,17p' "$SELF" | sed 's/^# \{0,1\}//'; exit 1; }

for a in "$@"; do
  case "$a" in
    --check)  MODE="check"  ;;
    --revert) MODE="revert" ;;
    -h|--help) usage ;;
    -*) echo "unknown option: $a" >&2; usage ;;
    *)  TARGET="$a" ;;
  esac
done
[ -n "$TARGET" ] || usage

# sha256 of a file, with whatever tool the host has.
sha_of(){
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | cut -d' ' -f1
  else
    openssl dgst -sha256 "$1" | sed 's/^.*= *//'
  fi
}

# ---------------------------------------------------------------- sanity
head_ "Target"
[ -d "$TARGET" ] || { err "not a directory: $TARGET"; exit 1; }
cd "$TARGET" || exit 1
TARGET="$(pwd)"
MANIFEST="$TARGET/$MANIFEST_NAME"

if [ ! -f openstack_dashboard/defaults.py ] || [ ! -d horizon ]; then
  err "$TARGET does not look like a Horizon checkout"
  err "(expected openstack_dashboard/defaults.py and horizon/)"
  exit 1
fi
$GIT rev-parse --git-dir >/dev/null 2>&1 || { err "not a git repo (needed for git apply)"; exit 1; }
[ -n "$(sha_of "$SELF" 2>/dev/null)" ] || { err "no sha256sum, shasum or openssl found"; exit 1; }

VER="$(sed -n 's/^ *version *= *//p' setup.cfg 2>/dev/null | head -1)"
BR="$($GIT rev-parse --abbrev-ref HEAD 2>/dev/null)"
ok "$TARGET"
ok "horizon version=${VER:-unknown}  ref=${BR:-detached}"

if [ "$MODE" != "check" ] && ! $GIT diff --quiet HEAD 2>/dev/null; then
  warn "working tree has uncommitted changes - commit or stash first if you want a clean revert path"
fi

PATCHES=("$PATCH_DIR"/0*.patch)
[ -e "${PATCHES[0]}" ] || { err "no patches found in $PATCH_DIR"; exit 1; }

# Manifest: one "<sha256>  <patch name>" line per patch applied by this
# script, oldest first.
REC_NAMES=(); REC_SHAS=()
if [ -f "$MANIFEST" ]; then
  while read -r sha name; do
    [ -n "${sha:-}" ] || continue
    if [ -z "${name:-}" ]; then   # line without checksum
      name="$sha"; sha=""
    fi
    REC_NAMES+=("$name"); REC_SHAS+=("$sha")
  done < "$MANIFEST"
fi
is_recorded(){ local n; for n in "${REC_NAMES[@]:-}"; do [ "$n" = "$1" ] && return 0; done; return 1; }

# Rewrite the manifest atomically (temp file + rename in the same directory).
write_manifest(){
  local tmp="$MANIFEST.tmp.$$" i
  if [ "${#REC_NAMES[@]}" -eq 0 ]; then
    rm -f "$MANIFEST" || return 1
    return 0
  fi
  {
    for (( i=0; i<${#REC_NAMES[@]}; i++ )); do
      printf '%s  %s\n' "${REC_SHAS[$i]}" "${REC_NAMES[$i]}"
    done
  } > "$tmp" || { rm -f "$tmp"; return 1; }
  mv -f "$tmp" "$MANIFEST" || { rm -f "$tmp"; return 1; }
}
manifest_failed(){
  err "cannot write $MANIFEST"
  err "state is UNKNOWN: $1 - check 'git status' before running again"
  exit 1
}

applied=0; skipped=0; failed=0
FAILED_LIST=()

# ---------------------------------------------------------------- revert
if [ "$MODE" = "revert" ]; then
  head_ "Patches (revert)"
  if [ "${#REC_NAMES[@]}" -eq 0 ]; then
    err "no $MANIFEST_NAME in $TARGET: nothing was recorded as applied by this script"
    err "(patches already present before apply.sh ran are never reverted)"
    exit 1
  fi
  # Newest first; stop at the first problem so an older patch is never
  # removed from under a newer one that is still applied.
  while [ "${#REC_NAMES[@]}" -gt 0 ]; do
    last=$(( ${#REC_NAMES[@]} - 1 ))
    name="${REC_NAMES[$last]}"; sha="${REC_SHAS[$last]}"
    p="$PATCH_DIR/$name"
    if [ ! -f "$p" ]; then
      err "patch file missing, cannot revert  $name"; failed=1; break
    fi
    cur="$(sha_of "$p")"
    if [ -z "$sha" ] || [ "$cur" != "$sha" ]; then
      err "sha256 of $name differs from the one recorded at apply time"
      err "(the patch was regenerated; revert with the patch file that was applied)"
      failed=1; break
    fi
    if $GIT apply --reverse --check "$p" 2>/dev/null && $GIT apply --reverse "$p"; then
      unset 'REC_NAMES[$last]' 'REC_SHAS[$last]'
      write_manifest || manifest_failed "$name was reverted but is still listed"
      ok "reverted  $name"; applied=$((applied+1))
    else
      err "revert failed (tree changed since apply?)  $name"; failed=1; break
    fi
  done
  head_ "Summary"
  printf "  reverted: %d   failed: %d\n" "$applied" "$failed"
  if [ "$failed" -gt 0 ]; then
    err "partial state: still applied (per manifest): ${REC_NAMES[*]:-}"
    echo "  Fix the cause above and run --revert again."
    exit 1
  fi
  exit 0
fi

# ---------------------------------------------------------------- apply / check
head_ "Patches ($MODE)"
for p in "${PATCHES[@]}"; do
  name="$(basename "$p")"

  # Already present? A clean reverse-apply proves the content is in the tree.
  if $GIT apply --reverse --check "$p" 2>/dev/null; then
    if is_recorded "$name"; then
      warn "already applied by apply.sh  $name"
    else
      warn "already present in the tree (not recorded, --revert leaves it)  $name"
    fi
    skipped=$((skipped+1)); continue
  fi

  how=""
  if $GIT apply --check "$p" 2>/dev/null; then
    how="plain"
  elif $GIT apply --3way --check "$p" 2>/dev/null; then
    how="3way"
  fi

  if [ -z "$how" ]; then
    err "cannot apply  $name"
    failed=$((failed+1)); FAILED_LIST+=("$name")
    [ "$MODE" = "apply" ] && printf "        -> rejects: %s apply --reject %s\n" "git" "$p"
    continue
  fi

  if [ "$MODE" = "check" ]; then
    if [ "$how" = "plain" ]; then ok "would apply cleanly  $name"; else warn "needs 3-way merge  $name"; fi
    applied=$((applied+1)); continue
  fi

  sha="$(sha_of "$p")"
  if [ "$how" = "plain" ]; then
    $GIT apply "$p"
  else
    $GIT apply --3way "$p"
  fi
  if [ $? -ne 0 ]; then
    err "apply failed  $name"; failed=$((failed+1)); FAILED_LIST+=("$name"); continue
  fi
  if ! is_recorded "$name"; then
    REC_NAMES+=("$name"); REC_SHAS+=("$sha")
    write_manifest || manifest_failed "$name was applied but is not recorded"
  fi
  if [ "$how" = "plain" ]; then
    ok "applied  $name"
  else
    warn "applied via 3-way (check for <<<< markers)  $name"
  fi
  applied=$((applied+1))
done

# ---------------------------------------------------------------- verify
if [ "$MODE" = "apply" ] && [ "$failed" -eq 0 ]; then
  head_ "Verify"
  vfail=0
  for f in openstack_dashboard/themes/mycloud/static/_styles.scss \
           openstack_dashboard/static/dashboard/js/mycloud-theme.js \
           openstack_dashboard/enabled/_9030_mycloud_theme.py; do
    [ -f "$f" ] && ok "present  $f" || { err "missing  $f"; vfail=1; }
  done

  grep -q "'mycloud'" openstack_dashboard/defaults.py \
    && ok "mycloud registered in AVAILABLE_THEMES" \
    || { err "mycloud NOT registered in defaults.py"; vfail=1; }

  for f in openstack_dashboard/usage/az.py \
           openstack_dashboard/templatetags/mycloud_filters.py \
           openstack_dashboard/dashboards/project/overview/views.py \
           openstack_dashboard/defaults.py; do
    if [ ! -f "$f" ]; then
      err "missing  $f"; vfail=1
    elif "$PYTHON" -m py_compile "$f" 2>/dev/null; then
      ok "compiles  $f"
    else
      err "SYNTAX ERROR (or no $PYTHON)  $f"; vfail=1
    fi
  done

  # Conflict markers from a 3-way merge would silently poison the tree.
  if $GIT grep -qIl '^<<<<<<< ' -- . 2>/dev/null; then
    err "conflict markers left in tree:"
    $GIT grep -Il '^<<<<<<< ' -- . | sed 's/^/          /'
    vfail=1
  else
    ok "no conflict markers"
  fi
  [ "$vfail" -eq 0 ] || failed=$((failed+1))
fi

# ---------------------------------------------------------------- summary
head_ "Summary"
printf "  applied/ok: %d   skipped: %d   failed: %d\n" "$applied" "$skipped" "$failed"
if [ "$MODE" = "apply" ] && [ "${#REC_NAMES[@]}" -gt 0 ]; then
  printf "  recorded in %s: %s\n" "$MANIFEST_NAME" "${REC_NAMES[*]}"
fi
if [ "$failed" -gt 0 ]; then
  for f in "${FAILED_LIST[@]:-}"; do [ -n "$f" ] && err "$f"; done
  if [ "$MODE" = "apply" ] && [ "${#REC_NAMES[@]}" -gt 0 ]; then
    echo
    echo "  Partial state: the patches recorded above are applied, the failed ones"
    echo "  are not. Fix the conflict and run apply.sh again, or undo with --revert."
  fi
  echo
  echo "  Inspect a conflict with:"
  echo "    cd $TARGET && git apply --reject $PATCH_DIR/<patch>   # then look at *.rej"
  exit 1
fi

if [ "$MODE" = "apply" ]; then
  cat <<'EOS'

  Next steps (the theme does NOT show up on its own):
    1. Before any pip install / kolla-build / sdist of this tree, stage the
       files the patches added (pbr packages only files git knows about):
         git add -A -- . ':!.mycloud-patches.applied'
       (or commit them on a branch). Otherwise the build succeeds but the
       image has no openstack_dashboard/themes/mycloud/.
    2. Make the theme available/default in local_settings.py, e.g.
         DEFAULT_THEME = 'mycloud'
    3. Rebuild static files with the same settings the server uses:
         python manage.py collectstatic --noinput
         python manage.py compress --force    # when COMPRESS_OFFLINE = True
       (Kolla images run both at container start.)
    4. Restart Horizon - Django caches templates.
EOS
fi
exit 0
