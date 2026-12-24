import unittest
from server import ReviewServer, Handler


class ListenerTests(unittest.TestCase):
    def test_running_workbench_cannot_be_replaced_by_a_second_listener(self):
        with ReviewServer(("127.0.0.1", 0), Handler) as first:
            with self.assertRaises(OSError):
                with ReviewServer(first.server_address, Handler):
                    pass
        with ReviewServer(first.server_address, Handler) as restarted:
            self.assertEqual(first.server_address, restarted.server_address)

