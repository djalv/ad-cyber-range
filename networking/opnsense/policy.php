<?php
/* AD Cyber Range, plan days 9 and 10: the lab's default-deny containment policy, with the
 * WireGuard tunnel's rules.
 *
 * Run as root on the gateway, after bootstrap.php and wireguard.php:
 *     php policy.php
 * It is idempotent. Each run replaces the aliases, the interface group and the rules it owns
 * (descriptions starting with "adlab: "), so changing the policy means editing this file and
 * running it again; both ways into the lab come back closed. policy.reference.md explains every
 * rule. */
require_once('script/load_phalcon.php');
require_once('config.inc');
require_once('util.inc');   // write_config() needs shell_safe() from here

use OPNsense\Core\Config;

const OWNER = 'adlab: ';

// name => [type, entries, description]
$aliases = [
    // Only the segments with an interface here: the rest of 10.29.0.0/16 has no route but the
    // default one, so a rule that passes it sends the lab's packets to the home router.
    'LAB_NETS' => ['network', ['10.29.10.0/24', '10.29.20.0/24', '10.29.30.0/24'],
                   'The lab segments this gateway serves (ADR-0020)'],
    'LAB_GATEWAYS' => ['host', ['10.29.10.1', '10.29.20.1', '10.29.30.1'],
                       'The gateway address on each lab VLAN'],
    'MGMT_NETS' => ['network', ['192.168.1.0/24', '192.168.1.50/32', '192.168.1.240/32', '192.168.1.241/32'],
                    'Management: the home LAN, Proxmox, the controller and the gateway WAN'],
    'ADMIN_CONTROLLER' => ['host', ['192.168.1.240'], 'The controller (adlab-ctl)'],
    'RFC1918' => ['network', ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'], 'Private IPv4 (RFC 1918)'],
    'VPN_NET' => ['network', ['10.220.0.0/24'], 'The WireGuard tunnel (ADR-0020)'],
    'VPN_ADMIN' => ['host', ['10.220.0.2'], 'The controller peer, admin-controller'],
    'VPN_STUDENTS' => ['host', ['10.220.0.10'], 'The student peers'],
    // External: pf tables that only the engine fills, through the API. They are never saved, so a
    // gateway that restarts comes back closed.
    'ADMIN_OPEN' => ['external', [], 'ADMIN_PATH: the controller, while it configures a run'],
    'RUN_ALLOWED' => ['external', [], 'What the students may reach: the segments of a run that passed its gates'],
    'ADMIN_PORTS' => ['port', ['22', '5985', '5986'], 'SSH and WinRM (HTTP, HTTPS)'],
];

// [interface, action, description, fields]; every rule is inbound and quick, so on each interface
// the first match wins, in this order.
$rules = [
    ['LAB', 'block', 'No IPv6 in the lab', ['ipprotocol' => 'inet6', 'log' => '1']],
    ['LAB', 'pass', 'Ping the gateway',
     ['protocol' => 'ICMP', 'icmptype' => 'echoreq', 'source_net' => 'LAB_NETS', 'destination_net' => 'LAB_GATEWAYS']],
    ['LAB', 'pass', 'NTP from the gateway',
     ['protocol' => 'UDP', 'source_net' => 'LAB_NETS', 'destination_net' => 'LAB_GATEWAYS', 'destination_port' => '123']],
    // Before the next rule: the gateway's own lab addresses are inside LAB_NETS.
    ['LAB', 'block', 'Nothing else on the gateway (web UI, SSH, DNS)', ['destination_net' => '(self)', 'log' => '1']],
    ['LAB', 'pass', 'Traffic inside the run', ['source_net' => 'LAB_NETS', 'destination_net' => 'LAB_NETS']],
    ['LAB', 'block', 'Lab to management', ['destination_net' => 'MGMT_NETS', 'log' => '1']],
    ['LAB', 'block', 'Lab to other private networks', ['destination_net' => 'RFC1918', 'log' => '1']],
    ['LAB', 'block', 'Lab to the Internet', ['log' => '1']],

    ['wireguard', 'block', 'No IPv6 in the tunnel', ['ipprotocol' => 'inet6', 'log' => '1']],
    ['wireguard', 'block', 'Nothing on the gateway from the tunnel', ['destination_net' => '(self)', 'log' => '1']],
    // ADMIN_PATH: closed while ADMIN_OPEN is empty; the engine fills it for a deployment.
    ['wireguard', 'pass', 'ADMIN_PATH: SSH and WinRM from the controller',
     ['protocol' => 'TCP', 'source_net' => 'ADMIN_OPEN', 'destination_net' => 'LAB_NETS',
      'destination_port' => 'ADMIN_PORTS']],
    ['wireguard', 'pass', 'ADMIN_PATH: ping from the controller',
     ['protocol' => 'ICMP', 'icmptype' => 'echoreq', 'source_net' => 'ADMIN_OPEN', 'destination_net' => 'LAB_NETS']],
    // Before the next rule: whatever the engine, or a thief of its key, puts in RUN_ALLOWED.
    ['wireguard', 'block', 'Student: never outside the lab',
     ['source_net' => 'VPN_STUDENTS', 'destination_net' => 'LAB_NETS', 'destination_not' => '1', 'log' => '1']],
    ['wireguard', 'pass', 'Student: the run that is open',
     ['source_net' => 'VPN_STUDENTS', 'destination_net' => 'RUN_ALLOWED']],
    ['wireguard', 'block', 'Tunnel peer to peer', ['destination_net' => 'VPN_NET', 'log' => '1']],
    ['wireguard', 'block', 'Tunnel to management', ['destination_net' => 'MGMT_NETS', 'log' => '1']],
    ['wireguard', 'block', 'Tunnel to anything else', ['log' => '1']],

    // The peers are on the home LAN, as is the WAN: reply-to would send the answers to the router.
    ['wan', 'pass', 'WireGuard from the home LAN',
     ['protocol' => 'UDP', 'source_net' => 'wan', 'destination_net' => 'wanip', 'destination_port' => '51820',
      'disablereplyto' => '1']],
];

function save_model($model, $what)
{
    $failed = false;
    foreach ($model->performValidation() as $message) {
        fwrite(STDERR, "$what: {$message->getField()}: {$message->getMessage()}\n");
        $failed = true;
    }
    if ($failed) {
        exit(1);
    }
    $model->serializeToConfig();
}

function find_item($items, $field, $value)
{
    foreach ($items->iterateItems() as $item) {
        if ((string)$item->$field === $value) {
            return $item;
        }
    }
    return $items->Add();
}

if (($argv[1] ?? '') === '--rules') {
    // A separate process: the rule fields cache the aliases and interfaces they accept on first
    // use, so they must load after the aliases and the group are saved.
    $filter = new OPNsense\Firewall\Filter();
    $owned = [];
    foreach ($filter->rules->rule->iterateItems() as $uuid => $rule) {
        if (str_starts_with((string)$rule->description, OWNER)) {
            $owned[] = $uuid;
        }
    }
    foreach ($owned as $uuid) {
        $filter->rules->rule->del($uuid);
    }
    foreach ($rules as $i => [$interface, $action, $descr, $fields]) {
        $filter->rules->rule->Add()->setNodes($fields + [
            'enabled' => '1', 'sequence' => (string)(100 + 10 * $i), 'action' => $action, 'quick' => '1',
            'interface' => $interface, 'direction' => 'in', 'ipprotocol' => 'inet', 'protocol' => 'any',
            'icmptype' => '', 'source_net' => 'any', 'destination_net' => 'any', 'destination_port' => '',
            'destination_not' => '0', 'log' => '0', 'disablereplyto' => '0', 'description' => OWNER . $descr,
        ]);
    }
    save_model($filter, 'rules');
    Config::getInstance()->save();
    printf("rules: %d replaced by %d\n", count($owned), count($rules));
    exit(0);
}

// The installer's "allow LAN to any" rules (IPv4 and IPv6) are legacy rules on LAB_CLIENT.
global $config;
$defaults = ['Default allow LAN to any rule', 'Default allow LAN IPv6 to any rule'];
$kept = [];
foreach ($config['filter']['rule'] ?? [] as $rule) {
    if (in_array($rule['descr'] ?? '', $defaults, true)) {
        echo "removed legacy rule: {$rule['descr']}\n";
    } else {
        $kept[] = $rule;
    }
}
$config['filter']['rule'] = $kept;
// Manual outbound NAT and no rule for the lab: nothing is translated even if a filter rule fails.
$config['nat']['outbound']['mode'] = 'advanced';
foreach ($config['nat']['outbound']['rule'] ?? [] as $rule) {
    if (preg_match('/^(10\.29\.|lan$|opt[12]$|LAB)/', $rule['source']['network'] ?? '')) {
        fwrite(STDERR, "outbound NAT rule for the lab: {$rule['descr']}; remove it first\n");
        exit(1);
    }
}
write_config('AD Cyber Range plan day 9: no default LAN rules, manual outbound NAT');

$mdl = new OPNsense\Firewall\Alias();
foreach ($aliases as $name => [$type, $entries, $descr]) {
    find_item($mdl->aliases->alias, 'name', $name)->setNodes([
        'enabled' => '1', 'name' => $name, 'type' => $type, 'content' => implode("\n", $entries),
        'description' => $descr,
    ]);
}
save_model($mdl, 'aliases');

$mdl = new OPNsense\Firewall\Group();
find_item($mdl->ifgroupentry, 'ifname', 'LAB')->setNodes([
    'ifname' => 'LAB', 'members' => 'lan,opt1,opt2', 'nogroup' => '0', 'sequence' => '0',
    'descr' => 'The lab VLANs: every rule of the containment policy applies to them',
]);
save_model($mdl, 'group');

// Nothing on the gateway answers DNS: the lab uses its domain controllers, and the gateway itself
// resolves through the home router (System > Settings > General).
$mdl = new OPNsense\Unbound\Unbound();
$mdl->general->enabled->setValue('0');
save_model($mdl, 'unbound');
// No DHCP or DNS from dnsmasq either: lab addresses are static.
$mdl = new OPNsense\Dnsmasq\Dnsmasq();
$mdl->enable->setValue('0');
save_model($mdl, 'dnsmasq');
Config::getInstance()->save();
echo "aliases, group LAB, Unbound and dnsmasq saved\n";
// Registering the group as an interface is what makes it a valid interface for rules.
configd_run('interface invoke registration');

passthru(escapeshellarg(PHP_BINARY) . ' ' . escapeshellarg(__FILE__) . ' --rules', $rc);
if ($rc !== 0) {
    exit($rc);
}
foreach (['unbound stop', 'dnsmasq stop', 'dns reload', 'filter reload'] as $action) {
    echo "configctl $action: " . trim(configd_run($action)) . "\n";
}
// Whoever was let in under the old policy asks again under this one.
foreach (['ADMIN_OPEN' => 'VPN_ADMIN', 'RUN_ALLOWED' => 'VPN_STUDENTS'] as $table => $peers) {
    shell_exec('/sbin/pfctl -t ' . escapeshellarg($table) . ' -T flush 2>&1');
    foreach ($aliases[$peers][1] as $address) {
        shell_exec('/sbin/pfctl -k ' . escapeshellarg($address) . ' 2>&1');
    }
}
echo "ADMIN_PATH and the students' access are closed\n";
