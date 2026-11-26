"""Strict diagnostic RX and legacy DATA parsing; never infer a TX ledger."""
from dataclasses import dataclass
import math
import re
from Application.Environment.actions import action

PROTOCOL = 'phase3-probe-0.1.1'
LEGACY_PROTOCOL = 'legacy-data-12'
PARSER_VERSION = '8B.1'


class TelemetryError(ValueError): pass
class UnsupportedTelemetry(TelemetryError): pass


def integer(token, low, high):
    if not re.fullmatch(r'-?[0-9]+', token):
        raise TelemetryError('Missing or invalid integer')
    value = int(token)
    if not low <= value <= high:
        raise TelemetryError('Integer outside supported range')
    return value


def hex_value(token, length):
    if not re.fullmatch(r'[0-9a-f]{'+str(length)+'}', token):
        raise TelemetryError('Missing or invalid lowercase hexadecimal field')
    return token


class ReceiverTelemetryParser:
    def parse(self, raw):
        if type(raw) is not bytes or not raw or len(raw)>2048:
            raise TelemetryError('Nonempty bounded line bytes required')
        try:
            line = raw.decode('ascii', 'strict')
        except UnicodeDecodeError as error:
            raise TelemetryError('Unexpected encoding: firmware protocol is ASCII') from error
        if any(ord(c)<32 or ord(c)>126 for c in line):
            raise TelemetryError('Control character in telemetry')
        parts = line.split(',')
        kind = parts[0]
        record = dict(kind=kind, protocol=PROTOCOL, raw=line, boot_id=None, device_id=None,
                      config_id=None, packet_id=None, receiver_uptime_us=None, payload_bytes=None,
                      payload_hex=None, rssi_dbm=None, snr_db=None, role=None, revision=None)
        if kind == 'RX':
            if len(parts)!=8: raise TelemetryError('RX requires exactly eight fields')
            record['boot_id']=hex_value(parts[1],32)
            record['config_id']=integer(parts[2],1,72)
            record['receiver_uptime_us']=integer(parts[3],0,2**63-1)
            count=integer(parts[4],1,255)
            record['payload_bytes']=count
            record['rssi_dbm']=integer(parts[5],-164,91)
            if not re.fullmatch(r'-?[0-9]+\.[0-9]{2}',parts[6]):
                raise TelemetryError('SNR requires finite firmware decimal with two places')
            snr=float(parts[6])
            if not math.isfinite(snr) or not -32<=snr<=31.75 or snr*4 != int(snr*4):
                raise TelemetryError('SNR outside signed quarter-dB receiver range')
            record['snr_db']=snr
            if not parts[7].startswith('HEX='): raise TelemetryError('Missing HEX payload')
            record['payload_hex']=hex_value(parts[7][4:],count*2)
        elif kind == 'DATA':
            # Keep incomplete/unknown legacy shapes unsupported, as in Stage A.
            if len(parts)!=12: raise UnsupportedTelemetry('Legacy DATA requires exactly twelve fields')
            packet_id=integer(parts[1],0,2**32-1)
            sf=integer(parts[2],7,12)
            bw=integer(parts[3],125,250)
            cr=integer(parts[4],5,7)
            power=integer(parts[5],10,17)
            if bw not in (125,250) or cr not in (5,7) or power not in (10,14,17):
                raise TelemetryError('DATA tuple outside the 72 safe legacy configurations')
            fix=integer(parts[6],0,1)
            latitude=longitude=None
            if fix==0:
                if parts[7:9]!=['NA','NA']: raise TelemetryError('GPS no-fix requires NA,NA')
            else:
                coordinates=[]
                for token,bound in zip(parts[7:9],(90,180)):
                    if not re.fullmatch(r'-?[0-9]+\.[0-9]{6}',token):
                        raise TelemetryError('GPS fix requires coordinates with six decimal places')
                    value=float(token)
                    if not math.isfinite(value) or not -bound<=value<=bound:
                        raise TelemetryError('GPS coordinate outside geographic range')
                    coordinates.append(value)
                latitude,longitude=coordinates
            # Firmware emits an ESP32 int, independent of location-fix validity.
            satellites=integer(parts[9],0,2**31-1)
            rssi=integer(parts[10],-164,91)
            if not re.fullmatch(r'-?[0-9]+\.[0-9]{2}',parts[11]):
                raise TelemetryError('SNR requires finite firmware decimal with two places')
            snr=float(parts[11])
            if not math.isfinite(snr) or not -32<=snr<=31.75 or snr*4!=int(snr*4):
                raise TelemetryError('SNR outside signed quarter-dB receiver range')
            record.update(protocol=LEGACY_PROTOCOL,packet_id=packet_id,rssi_dbm=rssi,snr_db=snr,
                payload_reported_tx=dict(sf=sf,bandwidth_khz=bw,coding_rate_denominator=cr,tx_power_dbm=power),
                transmitter_parameters_independently_verified=False,receiver_phy_verified=False,
                gps=dict(fix=bool(fix),latitude=latitude,longitude=longitude,satellites=satellites))
        elif kind == 'BOOT':
            if len(parts)!=7 or parts[1]!=PROTOCOL or parts[4:]!=['RAM_ONLY','IDLE','NOT_A_DURABLE_LEDGER']:
                raise UnsupportedTelemetry('Unsupported boot version/contract')
            record['device_id']=hex_value(parts[2],12)
            record['boot_id']=hex_value(parts[3],32)
        elif kind == 'STATE':
            if len(parts)!=10: raise TelemetryError('STATE requires exactly ten fields')
            record['device_id']=hex_value(parts[1],12)
            record['boot_id']=hex_value(parts[2],32)
            cid=integer(parts[3],1,72)
            record['config_id']=cid
            record['revision']=integer(parts[4],0,2**32-1)
            c=action(cid)
            values=[integer(t,0,500000) for t in parts[5:9]]
            if values != [c['sf'],c['bandwidth_khz'],c['coding_rate_denominator'],c['tx_power_dbm']]:
                raise TelemetryError('STATE tuple disagrees with canonical configuration')
            if not parts[9].startswith('ROLE='): raise TelemetryError('Missing ROLE')
            record['role']=integer(parts[9][5:],0,2)
        elif kind == 'REG':
            if len(parts)!=3: raise TelemetryError('REG requires address and value')
            record['register']=hex_value(parts[1],2)
            record['value']=hex_value(parts[2],2)
        elif kind == 'POST_BEGIN_DEFAULTS':
            keys=['PRE_MSB','PRE_LSB','HOP','IQ','IQ2']
            if len(parts)!=6: raise TelemetryError('Incomplete POST_BEGIN_DEFAULTS')
            for item,key in zip(parts[1:],keys):
                if not item.startswith(key+'='): raise TelemetryError('Incorrect register label')
                hex_value(item[len(key)+1:],2)
        elif kind in {'STOPPED','ERROR'}:
            if len(parts)!=2 or not re.fullmatch(r'[A-Z][A-Z0-9_]{0,80}',parts[1]):
                raise TelemetryError('Missing diagnostic reason')
            record['reason']=parts[1]
        else:
            raise UnsupportedTelemetry('Unsupported receiver telemetry: '+kind[:40])
        return record


@dataclass(frozen=True)
class Frame:
    data: bytes
    error: str | None = None
    start_byte: int = 0
    end_byte: int = 0
    line_number: int = 1


class LineFramer:
    """Bounded CR/LF/CRLF assembly with absolute byte ranges; no suffix salvage."""
    def __init__(self, limit=2048):
        if type(limit) is not int or not 1<=limit<=2048: raise ValueError('Invalid line bound')
        self.limit=limit
        self.pending=bytearray()
        self.discarding=False
        self.offset=0;self.start=0;self.line_number=1;self.after_cr=False

    def feed(self,data):
        if type(data) is not bytes: raise TypeError('Bytes required')
        result=[]
        for byte in data:
            position=self.offset;self.offset+=1
            if self.after_cr and byte==10:
                self.after_cr=False;self.start=self.offset;continue
            self.after_cr=False
            if byte in (10,13):
                if not self.discarding:
                    result.append(Frame(bytes(self.pending),None,self.start,position,self.line_number))
                self.pending.clear();self.discarding=False
                self.start=self.offset;self.line_number+=1;self.after_cr=byte==13
            elif not self.discarding:
                self.pending.append(byte)
                if len(self.pending)>self.limit:
                    result.append(Frame(bytes(self.pending),'Oversized line discarded through newline',
                                        self.start,self.offset,self.line_number))
                    self.pending.clear();self.discarding=True
        return result

    def flush(self):
        result=[Frame(bytes(self.pending),'Incomplete line at stream boundary',self.start,self.offset,self.line_number)] if self.pending else []
        self.pending.clear();self.discarding=False;self.after_cr=False;self.start=self.offset
        return result
