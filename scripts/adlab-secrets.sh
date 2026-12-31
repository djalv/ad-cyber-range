#!/usr/bin/env bash
# The controller's secret store: one age-encrypted file of NAME=value lines (plan day 7).
# Installed on the controller as /usr/local/bin/adlab-secrets, which `adlab install` runs too.
#   adlab-secrets set NAME     read the value from stdin, never from the command line
#   adlab-secrets list         names only
#   adlab-secrets backup NAME  encrypt stdin as backups/NAME.age; print the SHA-256 it decrypts to
#   adlab-secrets seal [instructor]    encrypt stdin to stdout, for the files a run leaves on the disk
#   adlab-secrets unseal [instructor]  decrypt what seal made, from stdin to stdout
#     `instructor` is a key of its own, for the answer keys; the first seal makes it
#   adlab-secrets env          print `export NAME='value'` lines: eval "$(adlab-secrets env)"
set -euo pipefail
dir=/root/.config/adlab
identity=$dir/age-identity.txt
store=$dir/secrets.env.age
recipient=$(age-keygen -y "$identity")
decrypt() { if [[ -f $store ]]; then age -d -i "$identity" "$store"; fi; }
key_of() {
  case "$1" in
    '') echo "$identity" ;;
    instructor) echo "$dir/instructor-identity.txt" ;;
    *) echo "unknown key: $1" >&2; exit 2 ;;
  esac
}
case "${1:-}" in
  set)
    name=${2:?usage: adlab-secrets set NAME}
    [[ $name =~ ^[A-Z_][A-Z0-9_]*$ ]] || { echo "invalid name: $name" >&2; exit 2; }
    IFS= read -r value
    [[ -n $value ]] || { echo "empty value for $name" >&2; exit 2; }
    tmp=$(mktemp "$dir/.secrets.XXXXXX")
    { decrypt | grep -v "^$name=" || true; printf '%s=%s\n' "$name" "$value"; } | age -r "$recipient" -o "$tmp"
    chmod 600 "$tmp" && mv "$tmp" "$store"
    echo "stored $name" >&2 ;;
  backup)
    name=${2:?usage: adlab-secrets backup NAME}
    [[ $name =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "invalid name: $name" >&2; exit 2; }
    copy=$dir/backups/$name.age
    [[ ! -e $copy ]] || { echo "$copy exists already" >&2; exit 1; }
    umask 077 && mkdir -p "$dir/backups"
    age -r "$recipient" -o "$copy"
    age -d -i "$identity" "$copy" | sha256sum | cut -d' ' -f1 ;;
  seal)
    key=$(key_of "${2:-}")
    [[ -f $key ]] || (umask 077 && age-keygen -o "$key" 2>/dev/null)
    age -r "$(age-keygen -y "$key")" ;;
  unseal)
    key=$(key_of "${2:-}")
    age -d -i "$key" ;;
  list) decrypt | cut -d= -f1 ;;
  env)  decrypt | while IFS='=' read -r name value; do printf "export %s='%s'\n" "$name" "${value//\'/\'\\\'\'}"; done ;;
  *) echo "usage: adlab-secrets set NAME | list | backup NAME | seal [instructor] | unseal [instructor] | env" >&2; exit 2 ;;
esac
