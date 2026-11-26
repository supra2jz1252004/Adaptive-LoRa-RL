"""Audit the actual ASCII RF serialization, not the USB/CSV field count."""
import re
from .airtime import integer

def data_packet(config,packet_id,*,latitude_text=None,longitude_text=None,satellites=0):
    """Coordinates are already serialized six-decimal strings, avoiding guessed Print rounding."""
    integer(packet_id,0,2**32-1,'legacy packet ID');integer(satellites,0,255,'satellites audit bound')
    fix=latitude_text is not None or longitude_text is not None
    if fix:
        for text,limit in ((latitude_text,90),(longitude_text,180)):
            if not isinstance(text,str) or not re.fullmatch(r'-?\d{1,3}\.\d{6}',text) or abs(float(text))>limit:raise ValueError('Expected bounded six-decimal coordinate text')
        gps=f'1,{latitude_text},{longitude_text}'
    else:gps='0,NA,NA'
    return f'PKT,{packet_id},{config.sf},{config.bandwidth_khz},{config.coding_rate_denominator},{config.tx_power_dbm},{gps},{satellites}'.encode('ascii')

def control_packet(kind,transaction_id,config=None):
    integer(transaction_id,1,2**32-1,'transaction ID')
    if kind not in {'CFG','READY','COMMIT','DONE','REJECT'}:raise ValueError('Unknown RF control message')
    if kind=='CFG':
        if config is None:raise ValueError('CFG needs target tuple')
        text=f'CFG,{transaction_id},{config.sf},{config.bandwidth_khz},{config.coding_rate_denominator},{config.tx_power_dbm}'
    else:
        if config is not None:raise ValueError('Only CFG carries a configuration')
        text=f'{kind},{transaction_id}'
    return text.encode('ascii')

def data_examples(config):
    return {
        'no_fix_id1_sat0':data_packet(config,1),
        'no_fix_id1000_sat0':data_packet(config,1000),
        'fix_id1000_local_sat8':data_packet(config,1000,latitude_text='16.493990',longitude_text='80.501099',satellites=8),
        'bounded_longest_valid_fields':data_packet(config,2**32-1,latitude_text='-90.000000',longitude_text='-180.000000',satellites=255),
    }
