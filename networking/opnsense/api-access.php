<?php
/* AD Cyber Range, plan day 38: the engine's API user, who can open and close the two ways into the
 * lab and nothing else (ADR-0029).
 *
 * Run as root on the gateway, after `adlab gateway`, with StudentController.php in the same directory.
 * The key and the secret go to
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
const APP = '/usr/local/opnsense/mvc/app';

function fail($message)
{
    fwrite(STDERR, "$message\n");
    exit(1);
}

// OPNsense's PHP has no posix extension.
if (stream_isatty(STDOUT)) {
    fail('this prints a secret: pipe it into the secret store (README.md, "The engine\'s API user")');
}

function install($path, $content)
{
    if (!is_dir(dirname($path)) && !mkdir(dirname($path), 0755, true)) {
        fail('cannot create ' . dirname($path));
    }
    if (file_put_contents($path, $content) !== strlen($content)) {
        fail("cannot write $path");
    }
}

// Exact URLs: the two tables, the student's key, what was blocked from the student and the open
// connections; not the rules, the other peers, the rest of the log, the users or the configuration.
$patterns = [
    'api/adlab/student/authorize', 'api/adlab/student/revoke', 'api/adlab/student/status',
    'api/adlab/student/blocked',
    'api/diagnostics/firewall/query_states', 'api/diagnostics/firewall/kill_states',
];
foreach (['ADMIN_OPEN', 'RUN_ALLOWED'] as $table) {
    foreach (['list', 'add', 'flush'] as $action) {
        $patterns[] = "api/firewall/alias_util/$action/$table";
    }
}
$controller = file_get_contents(__DIR__ . '/StudentController.php');
if ($controller === false) {
    fail('copy StudentController.php to ' . __DIR__ . ' first');
}
install(APP . '/controllers/Lab/Adlab/Api/StudentController.php', $controller);
install(APP . '/models/Lab/Adlab/ACL/ACL.xml', '<acl><' . PRIVILEGE . '><name>AD Cyber Range: engine</name><patterns>'
    . '<pattern>' . implode('</pattern><pattern>', $patterns) . '</pattern>'
    . '</patterns></' . PRIVILEGE . "></acl>\n");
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

fwrite(STDERR, 'user ' . USER . ' may use ' . count($patterns) . " URLs, with a new key\n");
echo $created['key'] . "\n" . $created['secret'] . "\n";
