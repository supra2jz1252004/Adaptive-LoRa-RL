from .transport import TransportEvent


def packet(packet_id, rssi='-100', snr='-5.25'):
    return f'DATA,{packet_id},7,125,5,10,0,NA,NA,0,{rssi},{snr}\r\n'.encode('utf-8')


def foundation_scenario():
    return [
        TransportEvent('line', 0, packet(500)),  # live anchor before START at 5.2
        TransportEvent('line', 6, packet(504)),  # leading missing 503
        TransportEvent('mock_loss', 8, detail='SIMULATED TX attempted 505; not an observed RF packet'),
        TransportEvent('line', 10, packet(506)),
        TransportEvent('line', 11, packet(504)),  # nonadjacent duplicate
        TransportEvent('line', 12, packet(507, rssi='NaN')),
        TransportEvent('line', 13, packet(507)),
        TransportEvent('disconnected', 14, detail='SIMULATED USB removal'),
        TransportEvent('reconnected', 16, detail='SIMULATED USB reconnect'),
        TransportEvent('line', 17, packet(1)),  # unannounced ID reset, not silently discarded
        TransportEvent('boot', 18, node='tx', detail='SIMULATED ESP32 TX reboot'),
        TransportEvent('line', 20, packet(1)),
        TransportEvent('timeout', 22),
        TransportEvent('line', 24, b'CONFIG_STATUS,2,7,125,5,10\n'),  # real legacy index mismatch
        TransportEvent('line', 26, packet(3)),
        TransportEvent('line', 28, b'DATA,broken\n'),
        TransportEvent('boot', 30, node='rx', detail='SIMULATED ESP32 RX reboot'),
        TransportEvent('line', 32, packet(4)),
    ]
