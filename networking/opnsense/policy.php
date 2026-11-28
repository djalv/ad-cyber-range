<?php
/* AD Cyber Range, plan day 9: the lab's default-deny containment policy.
 *
 * Run as root on the gateway, after bootstrap.php:
 *     php policy.php
 * It is idempotent. Each run replaces the aliases, the interface group and the rules it owns
 * (descriptions starting with "adlab: "), so changing the policy means editing this file and
 * running it again. policy.reference.md explains every rule. */
require_once('script/load_phalcon.php');
require_once('config.inc');
require_once('util.inc');   // write_config() needs shell_safe() from here

use OPNsense\Core\Config;

const OWNER = 'adlab: ';

// name => [type, entries, description]
$aliases = [
    'LAB_NETS' => ['network', ['10.29.0.0/16'], 'Every lab segment (ADR-0020)'],
    'LAB_GATEWAYS' => ['host', ['10.29.10.1', '10.29.20.1', '10.29.30.1'],
                       'The gateway address on each lab VLAN'],
    'MGMT_NETS' => ['network', ['192.168.1.0/24', '192.168.1.50/32', '192.168.1.240/32', '192.168.1.241/32'],
                    'Management: the home LAN, Proxmox, the controller and the gateway WAN'],
    'ADMIN_CONTROLLER' => ['host', ['192.168.1.240'], 'The controller (adlab-ctl)'],
    'RFC1918' => ['network', ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'], 'Private IPv4 (RFC 1918)'],
];

// Evaluated in this order on the LAB group, inbound, first match wins:
// [action, family, protocol, source, destination, port, ICMP type, log, description]
$rules = [
    ['block', 'inet6', 'any', 'any', 'any', '', '', true, 'No IPv6 in the lab'],
    ['pass', 'inet', 'ICMP', 'LAB_NETS', 'LAB_GATEWAYS', '', 'echoreq', false, 'Ping the gateway'],
    ['pass', 'inet', 'UDP', 'LAB_NETS', 'LAB_GATEWAYS', '123', '', false, 'NTP from the gateway'],
    // Before the next rule: the gateway's own lab addresses are inside LAB_NETS.
    ['block', 'inet', 'any', 'any', '(self)', '', '', true, 'Nothing else on the gateway (web UI, SSH, DNS)'],
    ['pass', 'inet', 'any', 'LAB_NETS', 'LAB_NETS', '', '', false, 'Traffic inside the run'],
    ['block', 'inet', 'any', 'any', 'MGMT_NETS', '', '', true, 'Lab to management'],
    ['block', 'inet', 'any', 'any', 'RFC1918', '', '', true, 'Lab to other private networks'],
    ['block', 'inet', 'any', 'any', 'any', '', '', true, 'Lab to the Internet'],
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
    foreach ($rules as $i => [$action, $family, $protocol, $source, $destination, $port, $icmp, $log, $descr]) {
        $filter->rules->rule->Add()->setNodes([
            'enabled' => '1', 'sequence' => (string)(100 + 10 * $i), 'action' => $action, 'quick' => '1',
            'interface' => 'LAB', 'direction' => 'in', 'ipprotocol' => $family, 'protocol' => $protocol,
            'icmptype' => $icmp, 'source_net' => $source, 'destination_net' => $destination,
            'destination_port' => $port, 'log' => $log ? '1' : '0', 'description' => OWNER . $descr,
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
