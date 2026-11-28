<?php
/* AD Cyber Range, plan day 8: finish the containment gateway's base configuration.
 *
 * Run once from the console after the interfaces are assigned and addressed:
 *     mount_cd9660 /dev/cd0 /mnt && php /mnt/bootstrap.php && /usr/local/etc/rc.reload_all
 * Replace the two placeholder lines with the root SSH public keys first. */
require_once('config.inc');
require_once('util.inc');   // write_config() needs shell_safe() from here
global $config;

$keys = <<<'KEYS'
ssh-ed25519 AAAA-REPLACE-WITH-THE-MAINTAINER-KEY maintainer@workstation
ssh-ed25519 AAAA-REPLACE-WITH-THE-AGENT-KEY agent@controller
KEYS;

$config['system']['hostname'] = 'opnsense';
$config['system']['domain'] = 'neto-lab.lan';
foreach (['wan' => 'WAN', 'lan' => 'LAB_CLIENT', 'opt1' => 'LAB_SERVER', 'opt2' => 'LAB_IDENTITY'] as $if => $descr) {
    $config['interfaces'][$if]['descr'] = $descr;
}
// The WAN is the home LAN, an RFC 1918 network: blocking private and bogon sources there would
// cut management off.
unset($config['interfaces']['wan']['blockpriv'], $config['interfaces']['wan']['blockbogons']);
// Management listens on the WAN only, and no anti-lockout rule opens the web UI to a lab VLAN.
$config['system']['webgui']['interfaces'] = 'wan';
$config['system']['webgui']['noantilockout'] = '1';
// SSH with keys only (no passwordauth); root is the only administrator of the gateway.
$config['system']['ssh'] = ['group' => 'admins', 'enabled' => 'enabled', 'permitrootlogin' => '1',
                            'interfaces' => 'wan'];
foreach ($config['system']['user'] as $i => $user) {
    if ($user['name'] === 'root') {
        $config['system']['user'][$i]['authorizedkeys'] = base64_encode(trim($keys) . "\n");
    }
}
foreach (['443' => 'web UI', '22' => 'SSH'] as $port => $what) {
    $config['filter']['rule'][] = [
        'type' => 'pass', 'ipprotocol' => 'inet', 'protocol' => 'tcp', 'interface' => 'wan',
        'descr' => "Management: $what from the home LAN (plan day 8)",
        'source' => ['network' => 'wan'],
        'destination' => ['network' => '(self)', 'port' => $port],
        // Clients share the WAN subnet: reply-to would route replies through the home router.
        'disablereplyto' => '1',
    ];
}
write_config('AD Cyber Range plan day 8: management on the WAN, keys-only SSH');
echo "AD Cyber Range bootstrap: configuration written\n";
