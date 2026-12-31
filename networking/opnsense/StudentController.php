<?php
/* AD Cyber Range, plan days 38 and 62: api/adlab/student, the student's WireGuard peer for the engine
 * (ADR-0029) and what the firewall blocked from it (ADR-0046). api-access.php installs this file.
 *
 * OPNsense's own API would let the engine's key change the peer's tunnel address too, and with it
 * what the gateway routes into the tunnel. This changes whose key it is and whether it works.
 * OPNsense's own log call would show everything the firewall sees, the home network included. */

namespace Lab\Adlab\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;
use OPNsense\Core\Config;
use OPNsense\Wireguard\Client;

class StudentController extends ApiControllerBase
{
    private const PEER = 'student';
    private const ADDRESS = '10.220.0.10/32';
    private const LOGS = '/var/log/filter/filter_*.log';  // one or more a day, with syslog's own times

    /** POST public_key: from now on it is the student's, and the previous one is nobody's. */
    public function authorizeAction()
    {
        return $this->change(['enabled' => '1', 'pubkey' => (string)$this->request->getPost('public_key')]);
    }

    /** POST: nobody may use the student's address. */
    public function revokeAction()
    {
        return $this->change(['enabled' => '0']);
    }

    /** GET: the keys WireGuard is using, not the ones that were saved. */
    public function statusAction()
    {
        $show = json_decode((new Backend())->configdRun('wireguard show'), true);
        $keys = ['interface' => '', 'peer' => ''];
        foreach ($show['records'] ?? [] as $record) {
            if ($record['type'] === 'interface' || $record['allowed-ips'] === self::ADDRESS) {
                $keys[$record['type']] = $record['public-key'];
            }
        }
        if ($keys['interface'] === '') {
            return ['result' => 'failed'];  // it could not be read: not the same as "no student"
        }
        return ['gateway_key' => $keys['interface'], 'student_key' => $keys['peer']];
    }

    /** POST since, until (seconds since 1970): the packets blocked from the student's address, by
     * destination and protocol, and whether the log goes back that far. */
    public function blockedAction()
    {
        $since = (int)$this->request->getPost('since');
        $until = (int)$this->request->getPost('until');
        $student = strtok(self::ADDRESS, '/');
        $complete = false;
        $found = [];
        foreach (glob(self::LOGS) as $path) {
            $log = @fopen($path, 'r');
            if ($log === false) {
                return ['result' => 'failed'];
            }
            $first = $this->readTime((string)fgets($log));
            $complete = $complete || ($first !== false && $first <= $since);
            rewind($log);
            while (filemtime($path) >= $since && ($line = fgets($log)) !== false) {
                if (strpos($line, ",$student,") === false) {
                    continue;
                }
                // The fields are those of opnsense/ports, opnsense/filterlog/files/description.txt.
                $fields = explode(',', trim(substr($line, strrpos(trim($line), ' '))));
                $time = $this->readTime($line);
                if (count($fields) < 20 || $fields[6] !== 'block' || $fields[8] !== '4' || $fields[18] !== $student) {
                    continue;
                }
                if ($time === false || $time < $since || $time > $until) {
                    continue;
                }
                $key = "$fields[19] $fields[16]";
                $found[$key] = $found[$key] ?? ['packets' => 0, 'ports' => []];
                $found[$key]['packets']++;
                if ($fields[16] === 'tcp' || $fields[16] === 'udp') {
                    $found[$key]['ports'][$fields[21] ?? ''] = true;
                }
            }
            fclose($log);
        }
        $blocked = [];
        foreach ($found as $key => $traffic) {
            [$address, $protocol] = explode(' ', $key);
            $blocked[] = ['address' => $address, 'protocol' => $protocol,
                          'ports' => count($traffic['ports']), 'packets' => $traffic['packets']];
        }
        return ['is_complete' => $complete, 'blocked' => $blocked];
    }

    /** The time of a line as syslog writes it: <134>1 2026-12-31T10:00:00+00:00 host filterlog ... */
    private function readTime($line)
    {
        return strtotime(explode(' ', $line)[1] ?? '');
    }

    private function change($fields)
    {
        if (!$this->request->isPost()) {
            return ['result' => 'failed'];
        }
        Config::getInstance()->lock();
        $clients = new Client();
        foreach ($clients->clients->client->iterateItems() as $peer) {
            if ((string)$peer->name !== self::PEER) {
                continue;
            }
            $peer->setNodes($fields + ['tunneladdress' => self::ADDRESS]);
            if (count($clients->performValidation()) > 0) {
                return ['result' => 'failed'];  // not a key, or another peer's
            }
            $clients->serializeToConfig();
            Config::getInstance()->save();
            $backend = new Backend();
            $backend->configdRun('template reload OPNsense/Wireguard');
            $backend->configdRun('wireguard configure');
            return ['result' => 'ok'];
        }
        return ['result' => 'failed'];
    }
}
