<?php
/* AD Cyber Range, plan days 10 and 38: open or close ADMIN_PATH, the controller's way into the lab,
 * by hand.
 *
 *     php admin-path.php on|off|status
 * The engine does the same through the API around every deployment (ADR-0029); this script is for
 * working on a lab without it. ADMIN_PATH is open while the controller's tunnel address is in the
 * pf table ADMIN_OPEN, which `adlab gateway` creates and a restart empties. */
const TABLE = 'ADMIN_OPEN';
const CONTROLLER = '10.220.0.2';

function pfctl($arguments)
{
    exec("/sbin/pfctl $arguments 2>&1", $lines, $rc);
    if ($rc !== 0) {
        fwrite(STDERR, implode("\n", $lines) . "\nis the policy applied? run `adlab gateway` first\n");
        exit(1);
    }
    return $lines;
}

$command = $argv[1] ?? '';
if (!in_array($command, ['on', 'off', 'status'], true)) {
    fwrite(STDERR, "usage: php admin-path.php on|off|status\n");
    exit(2);
}
if ($command === 'on') {
    pfctl('-t ' . TABLE . ' -T add ' . CONTROLLER);
} elseif ($command === 'off') {
    pfctl('-t ' . TABLE . ' -T flush');
    pfctl('-k ' . CONTROLLER);  // pf keeps an open connection alive after its rule stops matching
}
$open = array_map('trim', preg_grep('/^\s+\d/', pfctl('-t ' . TABLE . ' -T show')));
echo 'ADMIN_PATH: ' . ($open === [] ? 'off' : 'on for ' . implode(', ', $open)) . "\n";
