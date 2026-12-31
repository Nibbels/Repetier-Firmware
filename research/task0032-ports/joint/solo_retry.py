"""Model the observed five-command resend after the unnumbered resync reply."""
from solo_endpoint_binary import Print


def response(cpu,a,v,number):
    """Return None for normal handling, [] for a control line or the replay times."""
    if a!=0xc6 or v!=10 or not cpu.sent:
        return None
    line=cpu.output.split(b'\n')[-1].strip(b'\r')
    notice=b'Resend:%d'%number
    if line not in (b'Error:Wrong checksum',notice,b'ok'):
        return None
    # Retain the UART model but bypass Stream's default fail-on-error observer.
    if line==b'ok':
        i=number-15
        assert cpu.limit==5 and len(cpu.acked)==i and len(cpu.sent)==i+5
        assert cpu.output.endswith(notice+b'\r\nok\r')
    Print.write(cpu,a,v)
    if line!=b'ok':
        return []
    start=max(cpu.ready_next,cpu.tx_end+17*16000)
    data=bytes(64)+b''.join(cpu.packets[i:i+5])
    cpu.host.extend((start+j*640,b) for j,b in enumerate(data,1))
    cpu.ready_next=start+len(data)*640
    return [cpu.tx_end,start,cpu.ready_next]
