import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app as dashboard


def session_headers(client):
    page = client.get('/', headers={'Host': 'localhost'})
    token = re.search(r'<meta name="csrf-token" content="([^"]+)"', page.get_data(as_text=True)).group(1)
    return {'Host': 'localhost', 'Origin': 'http://localhost', 'X-CSRF-Token': token}


def check_loopback_host_and_write_guards():
    client = dashboard.app.test_client()
    assert client.get('/', headers={'Host': 'attacker.example'}).status_code == 403
    assert client.post('/api/run/dry_run', headers={'Host': 'localhost'}).status_code == 403
    headers = session_headers(client)
    assert client.post('/api/run/dry_run', headers={**headers, 'Origin': 'http://evil.test'}).status_code == 403
    assert client.post('/api/run/dry_run', headers={**headers, 'X-CSRF-Token': 'bad'}).status_code == 403


def check_configuration_whitelist_masks_and_rejects_injection(tmp_path):
    dashboard.ROOT = tmp_path
    (tmp_path / '.env').write_text('ANTHROPIC_API_KEY=private-key\nUNKNOWN_SECRET=secret-value\nSENDER_NAME=Owner\n')
    client = dashboard.app.test_client()
    headers = session_headers(client)
    data = client.get('/api/config', headers={'Host': 'localhost'}).get_json()
    assert data['ANTHROPIC_API_KEY'] == '********'
    assert 'UNKNOWN_SECRET' not in data
    assert client.post('/api/config', headers=headers, json={'SENDER_NAME': 'ok\nBAD=evil'}).status_code == 400
    assert client.post('/api/config', headers=headers, json={'UNRECOGNIZED': 'evil'}).status_code == 400
    assert client.post('/api/config', headers=headers, json={'SENDER_NAME': 123}).status_code == 400
    assert client.post('/api/config', headers=headers, json={'ANTHROPIC_API_KEY': '********', 'SENDER_NAME': 'Alice'}).status_code == 200
    assert 'ANTHROPIC_API_KEY=private-key' in (tmp_path / '.env').read_text()
    assert (tmp_path / '.env').stat().st_mode & 0o077 == 0
    (tmp_path / '.env').unlink()
    assert client.post('/api/config', headers=headers, json={'SENDER_NAME': 'New'}).status_code == 200
    assert (tmp_path / '.env').read_text() == 'SENDER_NAME=New\n'
    assert (tmp_path / '.env').stat().st_mode & 0o077 == 0


def check_run_actions_require_live_switch():
    calls = []
    dashboard.run_command_in_background = lambda cmd, action: (calls.append(cmd) or True, 'ok')
    client = dashboard.app.test_client()
    headers = session_headers(client)
    for action in ['pipeline', 'followup', 'social', 'full']:
        assert client.post('/api/run/' + action, headers=headers).status_code == 200
        assert '--live' in calls[-1]
    assert client.post('/api/run/dry_run', headers=headers).status_code == 200
    assert '--dry-run' in calls[-1] and '--live' not in calls[-1]


class DashboardTests(unittest.TestCase):
    def test_local_access(self):
        check_loopback_host_and_write_guards()

    def test_config(self):
        with TemporaryDirectory() as tmp, patch.object(dashboard, "ROOT", Path(tmp)):
            check_configuration_whitelist_masks_and_rejects_injection(Path(tmp))

    def test_live_actions(self):
        with patch.object(dashboard, "run_command_in_background"):
            check_run_actions_require_live_switch()

class DashboardRenderingTests(unittest.TestCase):
    def test_untrusted_values_are_escaped_and_filtered_selection_is_correct(self):
        import shutil
        import subprocess
        node = shutil.which('node')
        if not node:
            self.skipTest('node unavailable for dashboard JavaScript test')
        template = (Path(dashboard.app.template_folder) / 'index.html').read_text()
        helpers = template[template.index('    const escapeHTML'):template.index('    // Tab State Management')]
        functions = template[template.index('    function renderLeadsTable'):template.index('    function closeModal')]
        program = '''
const assert = require('node:assert/strict');
const elements = {};
const document = {getElementById(id) { return elements[id] ||= {innerHTML:'',innerText:'',value:'',style:{}}; }};
''' + helpers + '''
let leadsData = [
  {'First Name':'Alice','Company':'first'},
  {'First Name':'Bob','Company':'<img src=x onerror=alert(1)>','Notes':'<script>alert(1)</script>','Website':'javascript:alert(1)'}
];
''' + functions + '''
document.getElementById('search-leads-box').value = 'bob';
filterLeads();
const table = document.getElementById('leads-table-body').innerHTML;
assert(!table.includes('<img src=x'));
assert(table.includes('&lt;img'));
showLeadDetails(0);
assert.equal(document.getElementById('modal-lead-name').innerText, 'Bob');
const body = document.getElementById('modal-lead-details-body').innerHTML;
assert(!body.includes('<script>'));
assert(!body.includes('href="javascript:'));
assert(body.includes('&lt;script&gt;'));
'''
        result = subprocess.run([node, '-e', program], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class ProcessStopTests(unittest.TestCase):
    @unittest.skipUnless(__import__("os").name == "posix", "POSIX process groups required")
    def test_stop_reaches_runner_and_spawned_child(self):
        import sys
        import time
        with TemporaryDirectory() as tmp, patch.object(dashboard, "ROOT", Path(tmp)):
            root = Path(tmp)
            child = root / "child.py"
            child.write_text("import signal, sys, time\nfrom pathlib import Path\np=Path(sys.argv[1])\nsignal.signal(signal.SIGTERM, lambda *args: (p.write_text('stopped'), sys.exit(0)))\nPath(sys.argv[2]).write_text('ready')\nwhile True: time.sleep(.05)\n")
            parent = root / "parent.py"
            parent.write_text("import signal, subprocess, sys, time\np=subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], sys.argv[3]])\ndef stop(*args):\n p.wait(timeout=3)\n sys.exit(0)\nsignal.signal(signal.SIGTERM, stop)\nwhile True: time.sleep(.05)\n")
            try:
                started, _ = dashboard.run_command_in_background([sys.executable, str(parent), str(child), str(root / 'stopped'), str(root / 'ready')], 'test')
                self.assertTrue(started)
                for _ in range(100):
                    if (root / 'ready').exists(): break
                    time.sleep(.02)
                self.assertTrue((root / 'ready').exists())
                client = dashboard.app.test_client()
                response = client.post('/api/run/kill', headers=session_headers(client))
                self.assertEqual(response.status_code, 200, response.get_json())
                self.assertTrue((root / 'stopped').exists(), 'child never received termination')
                self.assertIsNone(dashboard.current_process)
            finally:
                if dashboard.current_process is not None:
                    dashboard.current_process.kill()
                    dashboard.current_process.wait()
                    dashboard.current_process = None
                    dashboard.process_status = 'idle'

if __name__ == "__main__":
    unittest.main()
