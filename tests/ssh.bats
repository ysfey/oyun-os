#!/usr/bin/env bats
# SSH must only work with the console key and only from the local network.
# Needs root: sshd and nft check their configuration with real tools.

setup() {
    root="$BATS_TEST_DIRNAME/../live/config/includes.chroot"
    tmp="$BATS_TEST_TMPDIR"
    bin="$tmp/bin"
    mkdir -p "$bin" /run/sshd
}

# Prints the effective sshd settings, with the host key moved to a test folder.
effective() {
    ssh-keygen -q -t ed25519 -N '' -f "$tmp/host"
    sed "s|/var/lib/oyun-ssh/ssh_host_ed25519_key|$tmp/host|" \
        "$root/etc/ssh/sshd_config.d/10-oyun.conf" > "$tmp/sshd_config"
    "$(command -v sshd || echo /usr/sbin/sshd)" -T -f "$tmp/sshd_config"
}

@test "sshd accepts only the console key for the console user" {
    settings=$(effective)
    for line in "passwordauthentication no" "kbdinteractiveauthentication no" \
        "permitrootlogin no" "allowusers oyuncu" \
        "authorizedkeysfile /etc/ssh/oyun_authorized_keys"; do
        grep -qixF "$line" <<< "$settings" || { echo "missing: $line"; false; }
    done
}

@test "the console keeps its identity on the save partition" {
    grep -qx "HostKey /var/lib/oyun-ssh/ssh_host_ed25519_key" "$root/etc/ssh/sshd_config.d/10-oyun.conf"
    grep -q "^/var/lib/oyun-ssh " "$root/usr/local/share/oyun-os/persistence.conf"
}

@test "firewall rules are valid and drop everything not allowed" {
    /usr/sbin/nft -c -f "$root/etc/nftables.conf"
    grep -q "hook input priority filter; policy drop;" "$root/etc/nftables.conf"
}

@test "the firewall opens port 22 only for private addresses in the local network" {
    run grep "dport 22" "$root/etc/nftables.conf"
    [ "$status" -eq 0 ]
    [ "${#lines[@]}" -eq 1 ]
    [[ "$output" == *"ip saddr @private ip saddr @local_networks tcp dport 22 accept"* ]]
}

@test "local networks are the directly connected ones" {
    cat > "$bin/ip" <<'IP'
#!/bin/bash
[ "$*" = "-json -4 route show scope link" ] || exit 1
echo '[{"dst":"192.168.1.0/24","dev":"wlan0"},{"dst":"192.168.1.0/24","dev":"eth0"},{"dst":"default","dev":"ppp0"}]'
IP
    printf '#!/bin/bash\ncat > "%s/nft"\n' "$tmp" > "$bin/nft"
    chmod +x "$bin"/*
    PATH="$bin:$PATH" bash "$root/usr/local/sbin/oyun-ssh-net"
    [ "$(cat "$tmp/nft")" = $'flush set inet oyun local_networks\nadd element inet oyun local_networks { 192.168.1.0/24 }' ]
}

@test "without a network nobody is local" {
    printf '#!/bin/bash\necho "[]"\n' > "$bin/ip"
    printf '#!/bin/bash\ncat > "%s/nft"\n' "$tmp" > "$bin/nft"
    chmod +x "$bin"/*
    PATH="$bin:$PATH" bash "$root/usr/local/sbin/oyun-ssh-net"
    [ "$(cat "$tmp/nft")" = "flush set inet oyun local_networks" ]
}

@test "the repository contains no private key" {
    run grep -rlE --exclude-dir=.git --exclude-dir=cache --exclude-dir=out \
        -e '-----BEGIN [A-Z ]*PRIVATE KEY-----' "$BATS_TEST_DIRNAME/.."
    [ "$status" -eq 1 ]
}
