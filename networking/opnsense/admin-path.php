<?php
/* AD Cyber Range, plan day 10: open or close ADMIN_PATH, the controller's way into the lab.
 *
 *     php admin-path.php on|off|status
 * ADMIN_PATH is the pair of tunnel rules that let the controller peer reach SSH, WinRM and ping
 * on the lab. It stays off except while the engine (this script until then) configures a run.
 * policy.php creates the rules, disabled. */
require_once('script/load_phalcon.php');
require_once('config.inc');  // configd_run()

use OPNsense\Core\Config;

const PREFIX = 'adlab: ADMIN_PATH';

$modes = ['on' => '1', 'off' => '0', 'status' => null];
$wanted = $modes[$argv[1] ?? ''] ?? null;
if (!array_key_exists($argv[1] ?? '', $modes)) {
    fwrite(STDERR, "usage: php admin-path.php on|off|status\n");
    exit(2);
}
$filter = new OPNsense\Firewall\Filter();
$found = 0;
foreach ($filter->rules->rule->iterateItems() as $rule) {
    if (str_starts_with((string)$rule->description, PREFIX)) {
        $found++;
        if ($wanted !== null) {
            $rule->enabled->setValue($wanted);
        }
        printf("%s: %s\n", (string)$rule->enabled === '1' ? 'on ' : 'off', $rule->description);
    }
}
if ($found === 0) {
    fwrite(STDERR, "no ADMIN_PATH rule: run policy.php first\n");
    exit(1);
}
if ($wanted !== null) {
    $filter->serializeToConfig();
    Config::getInstance()->save();
    echo 'configctl filter reload: ' . trim(configd_run('filter reload')) . "\n";
}
if ($wanted === '0') {
    // Disabling a rule leaves its states alive: tear down the controller's open connections too.
    foreach (preg_split('/\s+/', trim((string)shell_exec('/sbin/pfctl -t VPN_ADMIN -T show 2>/dev/null'))) as $ip) {
        if ($ip !== '') {
            echo "states of $ip killed: " . trim((string)shell_exec('/sbin/pfctl -k ' . escapeshellarg($ip) . ' 2>&1')) . "\n";
        }
    }
}
