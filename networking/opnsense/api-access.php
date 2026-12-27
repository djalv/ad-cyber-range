<?php
/* AD Cyber Range, plan day 38: the engine's API user, who can open and close the two ways into the
 * lab and nothing else (ADR-0029).
 *
 * Run as root on the gateway, after wireguard.php and policy.php. The key and the secret go to
 * standard output, one per line, and must be piped into the controller's secret store; the script
 * refuses to print them on a terminal. README.md has the whole command. Running it again replaces
 * the key: the old one stops working at once. */
require_once('script/load_phalcon.php');
require_once('config.inc');
require_once('util.inc');

use OPNsense\Core\ACL;
use OPNsense\Core\Config;

const USER = 'adlab-engine';
const PRIVILEGE = 'page-adlab-engine';
const PEER = 'student';
const ACL_FILE = '/usr/local/opnsense/mvc/app/models/Adlab/Engine/ACL/ACL.xml';

function fail($message)
{
    fwrite(STDERR, "$message\n");
    exit(1);
}

if (posix_isatty(STDOUT)) {
    fail('this prints a secret: pipe it into the secret store (README.md, "The engine\'s API user")');
}

$peer = null;
foreach ((new OPNsense\Wireguard\Client())->clients->client->iterateItems() as $uuid => $client) {
    if ((string)$client->name === PEER) {
        $peer = $uuid;
    }
}
if ($peer === null) {
    fail('no WireGuard peer named ' . PEER . ': run wireguard.php first');
}

// Exact URLs: the two tables, the student's peer and the state table; not the rules, the other
// peers, the users or the configuration.
$patterns = [
    'api/diagnostics/firewall/query_states', 'api/diagnostics/firewall/kill_states',
    "api/wireguard/client/get_client/$peer", "api/wireguard/client/set_client/$peer",
    'api/wireguard/service/reconfigure', 'api/wireguard/service/show',
];
foreach (['ADMIN_OPEN', 'RUN_ALLOWED'] as $table) {
    foreach (['list', 'add', 'flush'] as $action) {
        $patterns[] = "api/firewall/alias_util/$action/$table";
    }
}
$xml = '<acl><' . PRIVILEGE . '><name>AD Cyber Range: engine</name><patterns>'
    . '<pattern>' . implode('</pattern><pattern>', $patterns) . '</pattern>'
    . '</patterns></' . PRIVILEGE . "></acl>\n";
if (!is_dir(dirname(ACL_FILE)) && !mkdir(dirname(ACL_FILE), 0755, true)) {
    fail('cannot create ' . dirname(ACL_FILE));
}
if (file_put_contents(ACL_FILE, $xml) === false) {
    fail('cannot write ' . ACL_FILE);
}
(new ACL())->invalidateCache();

$mdl = new OPNsense\Auth\User();
$user = $mdl->getUserByName(USER);
if ($user === null) {
    $user = $mdl->user->Add();
    $user->name = USER;
}
// No password matches "*", so the key below is the only way to be this user.
$user->setNodes(['disabled' => '0', 'scope' => 'user', 'password' => '*', 'priv' => PRIVILEGE,
                 'descr' => 'AD Cyber Range engine (ADR-0029)']);
foreach ($user->apikeys->all() as $old) {
    $user->apikeys->del($old['key']);
}
$created = $user->apikeys->add();
$failed = false;
foreach ($mdl->performValidation() as $message) {
    fwrite(STDERR, "user: {$message->getField()}: {$message->getMessage()}\n");
    $failed = true;
}
if ($failed) {
    exit(1);
}
$mdl->serializeToConfig();
Config::getInstance()->save();
(new ACL())->invalidateCache();

fwrite(STDERR, 'user ' . USER . ' may use ' . count($patterns) . " URLs; add this to the controller's .env:\n");
fwrite(STDERR, "OPNSENSE_STUDENT_PEER=$peer\n");
echo $created['key'] . "\n" . $created['secret'] . "\n";
