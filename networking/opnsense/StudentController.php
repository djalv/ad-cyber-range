<?php
/* AD Cyber Range, plan day 38: api/adlab/student, the student's WireGuard peer for the engine
 * (ADR-0029). api-access.php installs this file.
 *
 * OPNsense's own API would let the engine's key change the peer's tunnel address too, and with it
 * what the gateway routes into the tunnel. This changes whose key it is and whether it works. */

namespace Lab\Adlab\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;
use OPNsense\Core\Config;
use OPNsense\Wireguard\Client;

class StudentController extends ApiControllerBase
{
    private const PEER = 'student';
    private const ADDRESS = '10.220.0.10/32';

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
