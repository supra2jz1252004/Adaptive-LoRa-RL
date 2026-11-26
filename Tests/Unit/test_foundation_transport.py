from collections import deque
import unittest
from unittest.mock import Mock
from Application.Communication.scenarios import packet
from Application.Communication.transport import LineFramer, MockSerialTransport, RealSerialTransport, TransportEvent
from Application.Utilities.errors import TransportError
from Application.Utilities.settings import Settings


class FakeSerial:
    def __init__(self, chunks=(), open_error=None):
        self.chunks = deque(chunks)
        self.open_error = open_error
        self.opened = self.closed = False
        self.port = self.dtr = self.rts = None

    def open(self):
        if self.open_error: raise self.open_error
        self.opened = True

    @property
    def in_waiting(self):
        if self.chunks and isinstance(self.chunks[0],bytes): return len(self.chunks[0])
        return 1

    def read(self, _size):
        item = self.chunks.popleft() if self.chunks else b''
        if isinstance(item,Exception): raise item
        return item

    def close(self):
        self.closed = True


class TransportTests(unittest.TestCase):
    def real(self, device, port='COM999'):
        factory = Mock(return_value=device)
        t = RealSerialTransport(port,Settings(),enable_device_io=True,serial_factory=factory,clock=lambda:10)
        self.addCleanup(t.close)
        return t,factory

    def test_construction_and_disabled_open_do_not_touch_serial(self):
        factory = Mock()
        t = RealSerialTransport('COM999',Settings(),serial_factory=factory)
        with self.assertRaises(TransportError): t.open()
        factory.assert_not_called()
        self.assertFalse(hasattr(t,'write'))

    def test_installed_pyserial_supports_a_closed_handle(self):
        import serial
        self.assertEqual(serial.VERSION,'3.5')
        device=serial.Serial(port=None)
        self.assertFalse(device.is_open)
        device.close()

    def test_open_is_explicit_receive_only_and_dtr_rts_low(self):
        device = FakeSerial([packet(1)])
        t,factory = self.real(device)
        factory.assert_not_called()
        t.open()
        self.assertIsNone(factory.call_args.kwargs['port'])
        self.assertFalse(device.dtr)
        self.assertFalse(device.rts)
        self.assertEqual(t.read_event().kind,'connected')
        self.assertEqual(t.read_event().raw,packet(1))
        t.close()
        self.assertTrue(device.closed)

    def test_fragments_survive_timeout(self):
        raw = packet(1)
        t,_ = self.real(FakeSerial([raw[:8],b'',raw[8:]]))
        t.open(); t.read_event()
        self.assertEqual(t.read_event().kind,'timeout')
        self.assertEqual(t.read_event().kind,'timeout')
        self.assertEqual(t.read_event().raw,raw)

    def test_overlong_line_rejected_once_and_next_line_recovers(self):
        f = LineFramer(128)
        result = f.feed(b'x'*300+b'\n'+packet(1),1)
        self.assertEqual([e.kind for e in result],['framing_error','line'])
        self.assertEqual(result[-1].raw,packet(1))
        self.assertLessEqual(len(result[0].raw),129)

    def test_disconnect_returns_partial_evidence_and_reconnect_discards_fragment(self):
        first,second = FakeSerial([b'DATA,part',OSError('removed')]),FakeSerial([packet(2)])
        factory = Mock(side_effect=[first,second])
        t = RealSerialTransport('COM998',Settings(),enable_device_io=True,serial_factory=factory,clock=lambda:10)
        self.addCleanup(t.close)
        t.open(); t.read_event(); t.read_event()
        event=t.read_event()
        self.assertEqual(event.kind,'disconnected')
        self.assertEqual(event.raw,b'DATA,part')
        self.assertTrue(first.closed)
        with self.assertRaises(TransportError): t.read_event()
        t.open()
        self.assertEqual(t.read_event().kind,'reconnected')
        self.assertEqual(t.read_event().raw,packet(2))

    def test_port_owner_conflict_and_release(self):
        first,_=self.real(FakeSerial(),'COM997')
        second,factory=self.real(FakeSerial(),'COM997')
        first.open()
        with self.assertRaises(TransportError): second.open()
        factory.assert_not_called()
        first.close(); second.open()

    def test_open_failure_cleans_up_owner(self):
        t,_=self.real(FakeSerial(open_error=OSError('missing')),'COM996')
        with self.assertRaises(TransportError): t.open()
        replacement,_=self.real(FakeSerial(),'COM996')
        replacement.open()

    def test_timeout_is_not_disconnect_or_loss(self):
        t,_=self.real(FakeSerial([b'']))
        t.open();t.read_event()
        self.assertEqual(t.read_event().kind,'timeout')

    def test_read_and_cleanup_failure_retains_disconnect_evidence(self):
        device=FakeSerial([OSError('removed')])
        device.close=Mock(side_effect=OSError('close failed'))
        t,_=self.real(device,'COM995')
        t.open();t.read_event()
        event=t.read_event()
        self.assertEqual(event.kind,'disconnected')
        self.assertIn('cleanup also failed',event.detail)
        self.assertFalse(t.owned)

    def test_mock_virtual_clock_notices_and_eof(self):
        script=[TransportEvent('line',1,packet(1)), TransportEvent('mock_loss',2,detail='truth'),
                TransportEvent('disconnected',3),TransportEvent('reconnected',4),TransportEvent('boot',5,node='rx')]
        with MockSerialTransport(script) as t:
            self.assertEqual([t.read_event() for _ in script],script)
            self.assertEqual(t.read_event().kind,'eof')
        with self.assertRaises(TransportError): t.read_event()

    def test_mock_rejects_impossible_order_or_delivery(self):
        for script in [[TransportEvent('line',2),TransportEvent('line',1)],
                       [TransportEvent('disconnected',1),TransportEvent('line',2)],
                       [TransportEvent('boot',1,node='other')], [TransportEvent('line',float('nan'))]]:
            with self.assertRaises(TransportError): MockSerialTransport(script)

    def test_real_url_ports_are_rejected(self):
        for port in ['loop://','socket://127.0.0.1:1','COM0',None]:
            with self.assertRaises(TransportError): RealSerialTransport(port,Settings())
