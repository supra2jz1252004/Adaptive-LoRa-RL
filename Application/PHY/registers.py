"""Expected static register fields, not fabricated hardware readbacks."""
from .airtime import required_ldro,legacy_ldro

def expected(config,*,corrected=True):
    de=required_ldro(config.sf,config.bandwidth_khz*1000) if corrected else legacy_ldro(config.sf,config.bandwidth_khz*1000)
    frf=(433000000<<19)//32000000
    return {'06':(frf>>16)&255,'07':(frf>>8)&255,'08':frf&255,'09':0x80|(config.tx_power_dbm-2),
            '0b':0x2b,'1d':(0x70 if config.bandwidth_khz==125 else 0x80)|((config.coding_rate_denominator-4)<<1),
            '1e':(config.sf<<4)|4,'20':0,'21':8,'24':0,'26':4|(8 if de else 0),'39':0x12,'4d':0x84}

def compare_readback(config,registers,*,corrected=True):
    """Caller supplies actual readings. Missing values are unknown, not inferred."""
    expected_values=expected(config,corrected=corrected);result=[]
    for address,value in expected_values.items():
        observed=registers.get(address)
        if observed is not None and (type(observed) is not int or not 0<=observed<=255):raise ValueError('Invalid register byte')
        mask=0xfc if address=='1e' else 0x0c if address=='26' else 0xff
        result.append(dict(address=address,mask=mask,expected=value,observed=observed,
                           status='UNKNOWN' if observed is None else 'MATCH' if observed&mask==value&mask else 'MISMATCH'))
    return result
