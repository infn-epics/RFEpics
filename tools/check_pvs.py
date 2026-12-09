"""Read-only CA probe. Run in WSL first, then on Windows to isolate routing."""
import argparse
import os
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address', default='127.0.0.1', help='IOC IP; optional IP:port')
    parser.add_argument('--prefix', default='TEST:RFS:RFSA1001')
    parser.add_argument('--timeout', type=float, default=3)
    args = parser.parse_args()
    os.environ['EPICS_CA_ADDR_LIST'] = args.address
    os.environ['EPICS_CA_AUTO_ADDR_LIST'] = 'NO'
    try:
        from caproto.sync.client import read
    except ImportError:
        print('Missing caproto. Install with: python -m pip install caproto', file=sys.stderr)
        return 2
    failures = 0
    prefix = args.prefix.rstrip(':')
    print(f'CA destination: {args.address}; prefix: {prefix}', flush=True)
    for suffix in ('Connected', 'Simulation', 'CommandsEnabled', 'CYCLE_COUNT',
                   'LastReadTime', 'LastError', 'DataQuality', 'InvalidCount',
                   'BeamPhs', 'PhsFdbk', 'RFFrw', 'RFLevel', 'RFRvrsm'):
        name = f'{prefix}:{suffix}'
        try:
            result = read(name, timeout=args.timeout)
            print(f'{name} = {result.data}', flush=True)
        except Exception as exc:
            failures += 1
            print(f'{name}: {type(exc).__name__}: {exc}', flush=True)
    if failures:
        print('CA read failed: check startup log, exact prefix, interface and routing.')
    else:
        print('All PVs are reachable over CA. Connected=0 means driver/data failure, not CA failure.')
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
