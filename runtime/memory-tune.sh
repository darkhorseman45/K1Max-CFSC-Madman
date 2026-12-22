#!/bin/sh
# Alliance Electronics: small, reversible, no-daemon watermark fix.
set -eu
BOOST=/proc/sys/vm/watermark_boost_factor
MIN=/proc/sys/vm/min_free_kbytes
PATCH=/usr/data/patch.sh
BEGIN='# BEGIN ALLIANCE_LOW_MEMORY_WATERMARK_V1'
END='# END ALLIANCE_LOW_MEMORY_WATERMARK_V1'
fail() { echo "STOP: $*" >&2; exit 1; }
apply() {
    [ -w "$BOOST" ] && [ -w "$MIN" ] || fail "Kernel watermark controls unavailable"
    base=$(cat "$MIN")
    case "$base" in ''|*[!0-9]*) fail "Invalid base reserve";; esac
    [ "$base" -gt 0 ] || fail "Invalid base reserve"
    # Exact test used on the owner's printer; keep the native minimum unchanged.
    printf '0\n' > "$BOOST"
    printf '%s\n' "$base" > "$MIN"
    [ "$(cat "$BOOST")" = 0 ] || fail "Watermark readback failed"
    echo "PASS: watermark boost=0; base reserve=$base KiB"
}
[ "$(id -u)" = 0 ] || fail "Run as root"
case "${1:-status}" in
 apply) apply;;
 status)
   echo "watermark_boost_factor: $(cat "$BOOST" 2>/dev/null || echo unavailable)"
   echo "min_free_kbytes: $(cat "$MIN" 2>/dev/null || echo unavailable)"
   if [ -f "$PATCH" ] && grep -Fxq "$BEGIN" "$PATCH"; then echo 'Legacy persistent hook: installed'; else echo 'Legacy hook: absent (fresh RC5 has built-in startup handling)'; fi
   ;;
 install|restore)
   [ -f "$PATCH" ] && [ ! -L "$PATCH" ] || fail "Existing regular /usr/data/patch.sh required for legacy permanent-root install"
   sh -n "$PATCH" || fail "Existing hook has syntax errors"
   case "$1" in
     install)
       if grep -Fxq "$BEGIN" "$PATCH"; then
         grep -Fxq "$END" "$PATCH" || fail "Incomplete memory hook"
         apply; exit 0
       fi
       ! grep -Fxq "$END" "$PATCH" || fail "Incomplete memory hook"
       head -n 1 "$PATCH" | grep -q '^#!' || fail "Missing hook shebang"
       ;;
     restore) grep -Fxq "$BEGIN" "$PATCH" && grep -Fxq "$END" "$PATCH" || fail "No matching legacy memory hook";;
   esac
   tmp=$(mktemp /usr/data/.alliance-memory.XXXXXX)
   trap 'rm -f "$tmp"' EXIT HUP INT TERM
   cp -p "$PATCH" "$tmp"
   if [ "$1" = install ]; then
     {
       head -n 1 "$PATCH"
       echo "$BEGIN"
       cat <<'EOF'
if [ -w /proc/sys/vm/watermark_boost_factor ] && [ -w /proc/sys/vm/min_free_kbytes ]; then
    alliance_base=$(cat /proc/sys/vm/min_free_kbytes)
    case "$alliance_base" in
        ''|*[!0-9]*) ;;
        *) if [ "$alliance_base" -gt 0 ]; then
               printf '0\n' > /proc/sys/vm/watermark_boost_factor &&
               printf '%s\n' "$alliance_base" > /proc/sys/vm/min_free_kbytes || :
           fi ;;
    esac
    unset alliance_base
fi
EOF
       echo "$END"
       tail -n +2 "$PATCH"
     } > "$tmp"
   else
     awk -v b="$BEGIN" -v e="$END" '$0==b {inside=1; next} $0==e {inside=0; next} !inside {print}' "$PATCH" > "$tmp"
   fi
   sh -n "$tmp" || fail "New boot hook failed syntax check"
   backup="$PATCH.before-alliance-memory-$(date +%s)-$$"
   cp -p "$PATCH" "$backup"
   if [ "$1" = install ]; then apply; fi
   mv "$tmp" "$PATCH"
   echo "PASS: persistent memory hook $1 complete. Backup: $backup"
   if [ "$1" = restore ]; then echo 'Reboot while idle to restore kernel defaults.'; fi
   ;;
 *) fail "Usage: memory-tune.sh apply|install|status|restore";;
esac
