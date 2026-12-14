"""Run-button behaviour: reuse this app or find an unused port safely."""
import errno
import io
import json
import unittest
from unittest.mock import MagicMock, patch
import main


class LauncherTests(unittest.TestCase):
    def test_running_airline_opens_browser_without_loading_or_starting_again(self):
        with patch('sys.argv',['main.py']), patch('main.airline_is_running',return_value=True), patch('main.open_website') as browser, patch('main.AirlineBookingSystem') as system:
            self.assertEqual(main.main(),0)
            browser.assert_called_once_with('http://127.0.0.1:8765/',False)
            system.assert_not_called()

    def test_first_run_starts_server_and_schedules_browser(self):
        server=MagicMock(server_port=8765)
        server.serve_forever.side_effect=KeyboardInterrupt
        with patch('sys.argv',['main.py']), patch('main.airline_is_running',return_value=False), patch('main.AirlineBookingSystem'), patch('main.create_server',return_value=server) as create, patch('main.threading.Timer') as timer:
            self.assertEqual(main.main(),0)
            self.assertEqual(create.call_args.kwargs['port'],8765)
            timer.assert_called_once_with(0.5,main.open_website,args=('http://127.0.0.1:8765/',False))
            timer.return_value.start.assert_called_once()
            server.server_close.assert_called_once()

    def test_unrelated_busy_port_uses_an_unused_port(self):
        server=MagicMock(server_port=49123)
        server.serve_forever.side_effect=KeyboardInterrupt
        with patch('sys.argv',['main.py','--no-browser']), patch('main.airline_is_running',return_value=False), patch('main.AirlineBookingSystem'), patch('main.create_server',side_effect=[OSError(errno.EADDRINUSE,'busy'),server]) as create, patch('main.threading.Timer') as timer:
            self.assertEqual(main.main(),0)
            self.assertEqual([call.kwargs['port'] for call in create.call_args_list],[8765,0])
            timer.assert_not_called()

    def test_probe_rejects_unrelated_or_malformed_server(self):
        for config in ({'airports':{'CGK':'Jakarta'}}, [], None, {'contact':[]}):
            response=MagicMock()
            response.__enter__.return_value.read.return_value=json.dumps(config).encode()
            with patch('main.build_opener') as opener:
                opener.return_value.open.return_value=response
                self.assertFalse(main.airline_is_running(8765))
        with patch('main.build_opener',side_effect=OSError('offline')):
            self.assertFalse(main.airline_is_running(8765))
        self.assertFalse(main.airline_is_running(0))

    def test_browser_failure_prints_usable_link(self):
        output=io.StringIO()
        with patch('main.webbrowser.open',return_value=False), patch('sys.stdout',output):
            main.open_website('http://127.0.0.1:8765/',False)
        self.assertIn('Open this link in your browser:',output.getvalue())

    def test_probe_reads_support_email_from_shared_configuration(self):
        config={'contact':{'email':'new-support@example.test'},'airports':{'CGK':'Jakarta'},
                'payment_banks':{'binus_finance':'BINUS Finance'}}
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps(config).encode()
        with patch.dict(main.CONTACT,{'email':'new-support@example.test'}), patch('main.build_opener') as opener:
            opener.return_value.open.return_value=response
            self.assertTrue(main.airline_is_running(8765))
