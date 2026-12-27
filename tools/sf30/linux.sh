# Only inside the pinned non-root, offline container, on fresh tmpfs.
set -eu
test "$(id -u)" = 65534
test "$(pwd)" = /tmp
test "$(stat -f -c %T .)" = tmpfs
umask 077
head -c "$4" >payload
tar xf payload
printf '%s  forge\n' "$1" | sha256sum -c - >/dev/null
mkdir control state
: >control/denied
chmod 000 control/denied
echo sample > control/sample
case "$2" in
  parent) work=/tmp/demo ;;
  independent) mkdir workspace; work=/tmp/workspace ;;
  *) exit 1 ;;
esac
trace() {
  log=$1
  shift
  env -i /usr/bin/strace -f -yy -s 256 -e trace=%file,%network,%process,%desc \
    -o "/tmp/$log" "$@" </dev/null
}
calibrate() {
  trace "$1" /bin/sh -ec '/bin/ls control; read line <control/sample; echo "$line" > control/out; if (read line <control/denied) 2>/dev/null; then exit 1; fi; ! /usr/bin/nc -w 1 127.0.0.1 1' >/dev/null || return 1
  cmp -s control/sample control/out
}
snapshot() {
  find "$1" -exec stat -c '%d %i %a %F %s %n' {} \; > entries
  find "$1" -type f -exec sha256sum {} \; >> entries
  sort entries > "$2"
}
capture() {
  snapshot demo "$1.source"
  snapshot state "$1.state"
  if [ "$work" = /tmp/demo ]; then
    test ! -e demo/.tforge
    echo absent > "$1.destination"
  else
    snapshot workspace "$1.destination"
  fi
}
uname -srvm > environment
stat -f -c %T . >> environment
sha256sum /usr/bin/strace >> environment
# The host validates the actual opening trace before releasing the subject.
printf '%s %s %s %s\n' "$3" "$2" "$work" "$1" >binding
calibrate before
capture pre
sha256sum binding before environment pre.source pre.state pre.destination >seal
wc -c <before
cat before
read -r -t 30 decision
test "$decision" = "$3"
status=0
(
  cd "$work" || exit 125
  pwd -P > /tmp/cwd
  challenge=$3
  shift 4
  if test "$#" = 0; then
    set -- discover --repo demo/app=/tmp/demo/app --repo demo/api=/tmp/demo/api --format json
  fi
  if [ "$1" = decline ] || [ "$1" = cancel ]; then
    # Keep incomplete runs inspectable even if the driver never starts strace.
    : > /tmp/candidate
    printf 'interrupted setup\n' > /tmp/restored
    env -i /tmp/terminal "$challenge" "$@" </dev/null
  elif [ "$1" = pipe-empty ] || [ "$1" = pipe-yes ]; then
    # Only a redirected preview. Never connect this pipe to a terminal.
    : > /tmp/candidate
    : > /tmp/identity
    printf 'interrupted readiness\n' > /tmp/pipe
    variant=$1
    shift
    {
      if [ "$variant" = pipe-yes ]; then printf 'yes\n' || exit 125; fi
      : > /tmp/pipe-ready
    } | (
      test -p /dev/stdin && test -f /dev/stdout || exit 125
      # Ensure input is queued before the subject can start.
      attempts=0
      while [ ! -f /tmp/pipe-ready ]; do
        attempts=$((attempts + 1))
        test "$attempts" -le 100 || exit 125
        sleep 0.01
      done
      readlink /proc/self/fd/0 > /tmp/identity || exit 125
      printf 'interrupted capture\n' > /tmp/pipe
      code=0
      env -i /usr/bin/strace -f -yy -s 256 -e trace=%file,%network,%process,%desc \
        -o /tmp/candidate /tmp/forge "$@" || code=$?
      # The controller retains the read end until the entire process exits.
      { printf '%s %s\n' "$challenge" "$variant" &&
        cat /tmp/identity && sha256sum /tmp/candidate && sha256sum; } > /tmp/pipe || exit 125
      exit "$code"
    )
  else
    trace candidate /tmp/forge "$@"
  fi
) >out 2>err || status=$?
printf '%s\n' "$status" >status
# Preserve the subject evidence even if later collection is incomplete.
sha256sum cwd candidate out err status >>seal || :
capture post || :
closing=0
calibrate after || closing=$?
printf '%s\n' "$closing" >closing
sha256sum post.source post.state post.destination after closing >>seal || :
if [ "${5:-}" = decline ] || [ "${5:-}" = cancel ]; then
  sha256sum restored >>seal || :
  set -- restored
elif [ "${5:-}" = pipe-empty ] || [ "${5:-}" = pipe-yes ]; then
  sha256sum identity pipe >>seal || :
  set -- identity pipe
else
  set --
fi
tar cf - before candidate after pre.* post.* out err status environment binding cwd seal closing "$@"
