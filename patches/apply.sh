#!/usr/bin/env bash
#
# Apply the MyCloud / horizon-az patch series to a Horizon checkout.
#
#   ./apply.sh --check  /path/to/horizon    # dry run, changes nothing
#   ./apply.sh          /path/to/horizon    # apply
#   ./apply.sh --revert /path/to/horizon    # undo what this script applied
#
# Every patch this script applies is recorded, in order, in
# <horizon>/.mycloud-patches.applied. --revert only reverts the patches listed
# there, in reverse order, so content that was already in the tree before
# (for example an upstream fix) is never removed. Patches that are already
# present are skipped. A partial result (some patches applied, some not) is
# reported and exits with status 1. See README.md for each patch's content.

set -uo pipefail

PATCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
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

usage(){ sed -n '3,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 1; }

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

VER="$(sed -n 's/^ *version *= *//p' setup.cfg 2>/dev/null | head -1)"
BR="$($GIT rev-parse --abbrev-ref HEAD 2>/dev/null)"
ok "$TARGET"
ok "horizon version=${VER:-unknown}  ref=${BR:-detached}"

if [ "$MODE" != "check" ] && ! $GIT diff --quiet HEAD 2>/dev/null; then
  warn "working tree has uncommitted changes - commit or stash first if you want a clean revert path"
fi

PATCHES=("$PATCH_DIR"/0*.patch)
[ -e "${PATCHES[0]}" ] || { err "no patches found in $PATCH_DIR"; exit 1; }

# Patch names recorded as applied by this script (oldest first).
RECORDED=()
if [ -f "$MANIFEST" ]; then
  while IFS= read -r line; do
    [ -n "$line" ] && RECORDED+=("$line")
  done < "$MANIFEST"
fi
is_recorded(){ local n; for n in "${RECORDED[@]:-}"; do [ "$n" = "$1" ] && return 0; done; return 1; }
write_manifest(){
  if [ "${#RECORDED[@]}" -eq 0 ]; then
    rm -f "$MANIFEST"
  else
    printf '%s\n' "${RECORDED[@]}" > "$MANIFEST"
  fi
}

applied=0; skipped=0; failed=0
FAILED_LIST=()

# ---------------------------------------------------------------- revert
if [ "$MODE" = "revert" ]; then
  head_ "Patches (revert)"
  if [ "${#RECORDED[@]}" -eq 0 ]; then
    err "no $MANIFEST_NAME in $TARGET: nothing was recorded as applied by this script"
    err "(patches already present before apply.sh ran are never reverted)"
    exit 1
  fi
  KEEP=()
  for (( i=${#RECORDED[@]}-1; i>=0; i-- )); do
    name="${RECORDED[$i]}"
    p="$PATCH_DIR/$name"
    if [ ! -f "$p" ]; then
      err "patch file missing, cannot revert  $name"
      failed=$((failed+1)); FAILED_LIST+=("$name"); KEEP=("$name" "${KEEP[@]:-}")
      continue
    fi
    if $GIT apply --reverse --check "$p" 2>/dev/null && $GIT apply --reverse "$p"; then
      ok "reverted  $name"; applied=$((applied+1))
    else
      err "revert failed (tree changed since apply?)  $name"
      failed=$((failed+1)); FAILED_LIST+=("$name"); KEEP=("$name" "${KEEP[@]:-}")
    fi
  done
  RECORDED=()
  for name in "${KEEP[@]:-}"; do [ -n "$name" ] && RECORDED+=("$name"); done
  write_manifest
  head_ "Summary"
  printf "  reverted: %d   failed: %d\n" "$applied" "$failed"
  if [ "$failed" -gt 0 ]; then
    err "partial state: still applied: ${RECORDED[*]:-}"
    echo "  Fix the listed files (see 'git status') and run --revert again."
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

  if $GIT apply --check "$p" 2>/dev/null; then
    if [ "$MODE" = "check" ]; then
      ok "would apply cleanly  $name"; applied=$((applied+1))
    elif $GIT apply "$p"; then
      ok "applied  $name"; applied=$((applied+1))
      is_recorded "$name" || RECORDED+=("$name")
    else
      err "apply failed  $name"; failed=$((failed+1)); FAILED_LIST+=("$name")
    fi
    continue
  fi

  # Plain apply won't go. Try a 3-way merge before giving up.
  if $GIT apply --3way --check "$p" 2>/dev/null; then
    if [ "$MODE" = "check" ]; then
      warn "needs 3-way merge  $name"; applied=$((applied+1))
    elif $GIT apply --3way "$p"; then
      warn "applied via 3-way (check for <<<< markers)  $name"; applied=$((applied+1))
      is_recorded "$name" || RECORDED+=("$name")
    else
      err "3-way failed  $name"; failed=$((failed+1)); FAILED_LIST+=("$name")
    fi
    continue
  fi

  err "cannot apply  $name"
  failed=$((failed+1)); FAILED_LIST+=("$name")
  if [ "$MODE" = "apply" ]; then
    printf "        -> rejects: %s apply --reject %s\n" "git" "$p"
  fi
done

[ "$MODE" = "apply" ] && write_manifest

# ---------------------------------------------------------------- verify
if [ "$MODE" = "apply" ] && [ "$failed" -eq 0 ]; then
  head_ "Verify"
  vfail=0
  for f in openstack_dashboard/themes/mycloud/static/_styles.scss \
           openstack_dashboard/themes/mycloud/static/js/mycloud.js \
           openstack_dashboard/themes/mycloud/templates/horizon/_scripts.html; do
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
if [ "$MODE" = "apply" ] && [ "${#RECORDED[@]}" -gt 0 ]; then
  printf "  recorded in %s: %s\n" "$MANIFEST_NAME" "${RECORDED[*]}"
fi
if [ "$failed" -gt 0 ]; then
  for f in "${FAILED_LIST[@]:-}"; do [ -n "$f" ] && err "$f"; done
  if [ "$MODE" = "apply" ] && [ "${#RECORDED[@]}" -gt 0 ]; then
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
    1. Make the theme available/default in local_settings.py, e.g.
         DEFAULT_THEME = 'mycloud'
    2. Rebuild static files with the same settings the server uses:
         python manage.py collectstatic --noinput
         python manage.py compress --force    # when COMPRESS_OFFLINE = True
       (Kolla images run both at container start.)
    3. Restart Horizon - Django caches templates.
EOS
fi
exit 0
