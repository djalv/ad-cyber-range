<?php
/* AD Cyber Range, plan day 52: the gateway's side of `adlab gateway` (ADR-0036).
 *
 * `adlab gateway` sends this file to `php` over SSH, with REQUEST defined in front of it, and reads
 * one JSON object back. Nothing is installed on the gateway. What to change is decided on the
 * controller; this reads, writes through OPNsense's own models and loads. A step is one process,
 * because the models remember which names they accept: a rule is only valid once a process that
 * ended has saved its aliases. */
ini_set('display_errors', 'stderr');
require_once('script/load_phalcon.php');

use OPNsense\Core\Backend;
use OPNsense\Core\Config;

// kind => [model, its list, the name's field, the comment's field, the fields to read (null: all)]
const LISTS = [
    'vlan' => ['Interfaces\Vlan', 'vlan', 'vlanif', 'descr', ['if', 'tag']],
    'peer' => ['Wireguard\Client', 'clients.client', 'name', null, ['enabled', 'pubkey', 'tunneladdress']],
    'instance' => ['Wireguard\Server', 'servers.server', 'name', null,
                   ['enabled', 'port', 'tunneladdress', 'disableroutes', 'peers']],
    'alias' => ['Firewall\Alias', 'aliases.alias', 'name', 'description', ['enabled', 'type', 'content']],
    'group' => ['Firewall\Group', 'ifgroupentry', 'ifname', 'descr', ['members', 'nogroup', 'sequence']],
    'rule' => ['Firewall\Filter', 'rules.rule', null, 'description', null],
];
const SETTINGS = [
    'WireGuard' => ['Wireguard\General', 'enabled'],
    'Unbound' => ['Unbound\Unbound', 'general.enabled'],
    'dnsmasq' => ['Dnsmasq\Dnsmasq', 'enable'],
];
const OUTBOUND_NAT = 'outbound NAT';  // not in a model yet
const COMPUTED = ['sort_order', 'prio_group', 'categories', 'description'];
const UUID_LENGTH = 36;
const CONFIG_FILE = '/conf/config.xml';
const TIMER_SECONDS = 5;

function fail($message)
{
    fwrite(STDERR, "$message\n");
    exit(1);
}

function command($line)
{
    exec("$line 2>/dev/null", $output);
    return $output;
}

function configd($action, $parameters = [], $detach = false)
{
    return trim((string)(new Backend())->configdpRun($action, $parameters, $detach));
}

function open_model($class)
{
    $class = "OPNsense\\$class";
    return new $class();
}

function find_node($model, $path)
{
    foreach (explode('.', $path) as $part) {
        $model = $model->$part;
    }
    return $model;
}

function save_model($model, $what)
{
    $problems = [];
    foreach ($model->performValidation() as $message) {
        $problems[] = "$what: {$message->getField()}: {$message->getMessage()}";
    }
    if ($problems) {
        fail(implode("\n", $problems));
    }
    $model->serializeToConfig();
}

/** The name OPNsense gives the backup of the saved configuration. Its own savepoint answers with the
 * revision's time instead, which 26.1.6 rounds, and then finds no backup by that name. Both files are
 * on the disk when this returns: FreeBSD would take half a minute, and a power cut would undo them. */
function get_revision()
{
    $config = Config::getInstance();
    $config->forceReload();  // configd may have written to it since
    $newest = $config->getBackups()[0] ?? '';
    if ($newest === '' || file_get_contents($newest) !== file_get_contents(CONFIG_FILE)) {
        $config->save();
        $newest = $config->getBackups()[0];
    }
    foreach ([CONFIG_FILE, $newest] as $file) {
        $handle = fopen($file, 'r+');
        if (!$handle || !fsync($handle)) {
            fail("$file may not be on the disk");
        }
        fclose($handle);
    }
    return substr(basename($newest), strlen('config-'), -strlen('.xml'));
}

function list_peer_names()
{
    $names = [];
    foreach (open_model('Wireguard\Client')->clients->client->iterateItems() as $uuid => $peer) {
        $names[$uuid] = (string)$peer->name;
    }
    return $names;
}

function read_items()
{
    $items = [];
    $peers = list_peer_names();
    foreach (LISTS as $kind => [$class, $path, $name, $comment, $fields]) {
        foreach (find_node(open_model($class), $path)->iterateItems() as $uuid => $node) {
            if (strlen($uuid) !== UUID_LENGTH) {
                continue;  // OPNsense's own, such as bogons: they go by their name
            }
            $values = [];
            foreach ($node->iterateItems() as $field => $value) {
                if ($fields === null ? !in_array($field, COMPUTED) : in_array($field, $fields)) {
                    $values[$field] = (string)$value;
                }
            }
            if ($kind === 'instance') {
                $used = array_filter(explode(',', $values['peers']));
                $values['peers'] = implode(',', array_map(fn($uuid) => $peers[$uuid] ?? $uuid, $used));
            }
            $items[] = ['kind' => $kind, 'ref' => $uuid, 'name' => $name ? (string)$node->$name : '',
                        'comment' => $comment ? (string)$node->$comment : '', 'values' => $values];
        }
    }
    $settings = [OUTBOUND_NAT => (string)Config::getInstance()->object()->nat->outbound->mode];
    foreach (SETTINGS as $name => [$class, $path]) {
        $settings[$name] = (string)find_node(open_model($class), $path);
    }
    foreach ($settings as $name => $value) {
        $items[] = ['kind' => 'setting', 'ref' => $name, 'name' => $name, 'comment' => '',
                    'values' => ['value' => $value]];
    }
    foreach (Config::getInstance()->object()->interfaces->children() as $name => $interface) {
        $values = [];
        foreach (['enable', 'if', 'descr', 'ipaddr', 'subnet', 'ipaddrv6'] as $field) {
            $values[$field] = (string)$interface->$field;
        }
        $items[] = ['kind' => 'interface', 'ref' => $name, 'name' => $name, 'comment' => '', 'values' => $values];
    }
    return $items;
}

function read_state()
{
    $items = read_items();
    $tables = [];
    foreach ($items as $item) {
        if ($item['kind'] === 'alias' && $item['values']['type'] !== 'port') {
            $entries = command('/sbin/pfctl -t ' . escapeshellarg($item['name']) . ' -T show');
            $tables[$item['name']] = array_map('trim', $entries);
        }
    }
    return [
        'version' => trim(implode('', command('/usr/local/sbin/opnsense-version -v'))),
        'items' => $items,
        'is_filtering' => (bool)preg_grep('/^Status: Enabled/', command('/sbin/pfctl -si')),
        'rules' => command('/sbin/pfctl -P -sr'),  // -P: ports as numbers
        'nat' => command('/sbin/pfctl -sn'),
        'tables' => (object)$tables,
        'devices' => command('/sbin/ifconfig'),
        'listeners' => command('/usr/bin/sockstat -46l'),
    ];
}

function make_keys()
{
    $keys = json_decode(configd('wireguard gen_keypair'), true);
    return $keys ?: fail('WireGuard gave no key pair');
}

function write_setting($name, $value)
{
    if ($name === OUTBOUND_NAT) {
        Config::getInstance()->object()->nat->outbound->mode = $value;
        return;
    }
    [$class, $path] = SETTINGS[$name];
    $model = open_model($class);
    find_node($model, $path)->setValue($value);
    save_model($model, $name);
}

/** Each change is {kind, ref, fields, comment}: without a ref it is made, without fields it goes. */
function write($changes)
{
    if (!$changes) {
        return;
    }
    Config::getInstance()->lock();
    $models = [];
    foreach ($changes as $change) {
        ['kind' => $kind, 'ref' => $ref, 'fields' => $fields] = $change;
        if ($kind === 'setting') {
            write_setting($ref, $fields['value']);
            continue;
        }
        [$class, $path, , $comment] = LISTS[$kind];
        $models[$kind] ??= open_model($class);
        $list = find_node($models[$kind], $path);
        if ($fields === null) {
            $list->del($ref);
            continue;
        }
        if ($comment !== null && $change['comment'] !== null) {
            $fields[$comment] = $change['comment'];
        }
        if ($kind === 'instance' && isset($fields['peers'])) {
            $uuids = array_flip(list_peer_names());
            $fields['peers'] = implode(',', array_map(fn($name) => $uuids[$name], explode(',', $fields['peers'])));
        }
        if ($ref !== '') {
            $node = $list->$ref ?? fail("$kind $ref is gone: somebody else changed it");
        } else {
            $node = $list->Add();
            if ($kind === 'instance') {
                $fields += array_intersect_key(make_keys(), ['privkey' => 0, 'pubkey' => 0]);
            } elseif ($kind === 'peer') {
                // A peer that comes without a key is the student's: closed, and nobody has its other half.
                $fields += isset($fields['pubkey']) ? [] : ['enabled' => '0', 'pubkey' => make_keys()['pubkey']];
            }
        }
        $node->setNodes($fields);
        foreach ($kind === 'rule' ? array_keys($fields, '', true) : [] as $field) {
            $node->$field->applyDefault();  // not in the policy: as if nobody had touched it
        }
    }
    foreach ($models as $kind => $model) {
        save_model($model, $kind);
    }
    Config::getInstance()->save();
    if (isset($models['group']) || isset($models['instance'])) {
        // Registering a group as an interface is what makes it a valid one for rules.
        configd('template reload OPNsense/Wireguard');
        configd('wireguard configure');
        configd('interface invoke registration');
    }
}

/** Call off the rollback that an interrupted change left waiting: it would undo this one, and only
 * one can wait at a time. */
function cancel_rollback()
{
    foreach (glob('/tmp/filter_[0-9]*.lock') as $lock) {
        configd('filter cancel_rollback', [substr(basename($lock, '.lock'), strlen('filter_'))]);
    }
    command('/usr/local/bin/flock -w ' . TIMER_SECONDS . ' /tmp/filter_rollback_timer.lock /usr/bin/true');
}

/** Empty the tables that let somebody in, and cut whoever is. */
function close_ways($ways)
{
    foreach ($ways as $table => $address) {
        command('/sbin/pfctl -t ' . escapeshellarg($table) . ' -T flush');
        command('/sbin/pfctl -k ' . escapeshellarg($address));
    }
}

function load($ways, $savepoint)
{
    foreach (['interface invoke registration', 'template reload OPNsense/Wireguard', 'wireguard configure',
              'unbound stop', 'dnsmasq stop', 'dns reload'] as $action) {
        configd($action);
    }
    if ($savepoint !== '') {
        configd('filter rollback_timer', [$savepoint], true);
        for ($i = 0; !file_exists("/tmp/filter_$savepoint.lock"); $i++) {
            if ($i === TIMER_SECONDS) {
                fail('the rollback timer did not start');
            }
            sleep(1);
        }
    }
    configd('filter reload');
    // The reload leaves the aliases' tables to a process in the background, which gives up without a
    // word if another one is at it. Do it here and wait, so that what is read back is final.
    command('/usr/local/bin/flock -o /tmp/filter_update_tables.lock ' .
            '/usr/local/opnsense/scripts/filter/update_tables.py');
    close_ways($ways);  // a rule that is new may have let through what an old table still held
}

$request = json_decode(base64_decode(REQUEST), true);
$savepoint = preg_replace('/[^0-9._]/', '', $request['savepoint'] ?? '');
$answer = [];
switch ($request['step']) {
    case 'read':
        $answer = read_state();
        break;
    case 'revision':
        break;
    case 'write':
        write($request['changes']);
        break;
    case 'apply':
        close_ways($request['ways']);
        if ($savepoint === '') {
            cancel_rollback();
        }
        write($request['changes']);
        load($request['ways'], $savepoint);
        break;
    case 'confirm':
        if (!file_exists("/tmp/filter_$savepoint.lock")) {
            fail('too late: the gateway already went back to the rules it had');
        }
        configd('filter cancel_rollback', [$savepoint]);
        break;
    case 'restore':
        $file = "/conf/backup/config-$savepoint.xml";
        if ($savepoint === '' || !is_file($file)) {
            fail("the gateway does not keep the configuration $savepoint any more");
        }
        close_ways($request['ways']);
        cancel_rollback();
        if (!Config::getInstance()->restoreBackup($file)) {
            fail("the configuration $savepoint is not valid");
        }
        Config::getInstance()->save();
        load($request['ways'], '');
        break;
    default:
        fail('unknown step');
}
if ($request['step'] !== 'read') {
    $answer['revision'] = get_revision();
}
echo json_encode($answer, JSON_THROW_ON_ERROR) . "\n";
