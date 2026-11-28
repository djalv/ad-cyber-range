<?php
/* AD Cyber Range, plan day 10: the WireGuard instance and its two peers.
 *
 * Run as root on the gateway, before policy.php (its tunnel rules need the WireGuard group):
 *     php wireguard.php ADMIN_PUBLIC_KEY STUDENT_PUBLIC_KEY
 * Each peer generates its own key pair and hands over only the public key; the gateway's private
 * key is generated here, once, and never leaves it. Idempotent: the instance and the peers are
 * found by name and updated. Prints the gateway's public key for the peers' configurations. */
require_once('script/load_phalcon.php');
require_once('config.inc');
require_once('util.inc');

use OPNsense\Core\Config;

const INSTANCE = 'adlab';
const PEERS = ['admin-controller' => '10.220.0.2/32', 'student' => '10.220.0.10/32'];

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

function find_item($items, $value)
{
    foreach ($items->iterateItems() as $uuid => $item) {
        if ((string)$item->name === $value) {
            return [$uuid, $item];
        }
    }
    $item = $items->Add();
    return [$item->getAttributes()['uuid'], $item];
}

if (($argv[1] ?? '') === '--instance') {
    // A separate process: the instance's peer list only accepts peers already saved.
    $uuids = [];
    foreach ((new OPNsense\Wireguard\Client())->clients->client->iterateItems() as $uuid => $peer) {
        if (array_key_exists((string)$peer->name, PEERS)) {
            $uuids[] = $uuid;
        }
    }
    $mdl = new OPNsense\Wireguard\Server();
    [, $server] = find_item($mdl->servers->server, INSTANCE);
    if (empty((string)$server->privkey)) {
        $keys = json_decode(configd_run('wireguard gen_keypair'), true);
        $server->privkey = $keys['privkey'];
        $server->pubkey = $keys['pubkey'];
    }
    $server->setNodes([
        'enabled' => '1', 'name' => INSTANCE, 'port' => '51820', 'tunneladdress' => '10.220.0.1/24',
        'disableroutes' => '0', 'peers' => implode(',', $uuids),
    ]);
    save_model($mdl, 'instance');
    Config::getInstance()->save();
    echo "instance " . INSTANCE . " ({$server->interface}): " . count($uuids) . " peers\n";
    echo "gateway public key: {$server->pubkey}\n";
    exit(0);
}

if (count($argv) !== 3) {
    fwrite(STDERR, "usage: php wireguard.php ADMIN_PUBLIC_KEY STUDENT_PUBLIC_KEY\n");
    exit(2);
}
$keys = array_combine(array_keys(PEERS), array_slice($argv, 1));

$mdl = new OPNsense\Wireguard\General();
$mdl->enabled->setValue('1');
save_model($mdl, 'general');
$mdl = new OPNsense\Wireguard\Client();
foreach (PEERS as $name => $address) {
    [, $peer] = find_item($mdl->clients->client, $name);
    // No endpoint: the peers connect to the gateway, never the other way round.
    $peer->setNodes(['enabled' => '1', 'name' => $name, 'pubkey' => $keys[$name], 'tunneladdress' => $address]);
}
save_model($mdl, 'peers');
Config::getInstance()->save();

passthru(escapeshellarg(PHP_BINARY) . ' ' . escapeshellarg(__FILE__) . ' --instance', $rc);
if ($rc !== 0) {
    exit($rc);
}
// The same steps as Apply in the web UI; the registration creates the WireGuard group.
foreach (['interface invoke registration', 'template reload OPNsense/Wireguard', 'wireguard configure'] as $action) {
    echo "configctl $action: " . trim(configd_run($action)) . "\n";
}
