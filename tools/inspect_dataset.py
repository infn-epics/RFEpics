"""Read one memcached snapshot (or a saved binary file) without running the IOC."""
import argparse
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rfs_ioc.codec import DatasetError, Reader, decode_dynamic
from rfs_ioc.quality import nonfinite_values


def inspect(data, element, byte_order):
    print(f'Payload: {len(data)} bytes; configured byte order: {byte_order}')
    r = Reader(data, byte_order)
    print(f'Element: {r.name()}')
    r.take(28)  # status, console, four masks, four boolean flags
    count = r.count()
    print(f'ADC count: {count}')
    for _ in range(count):
        name = r.name()
        offset = r.offset
        value_bytes, raw_bytes = r.take(8), r.take(8)
        value = struct.unpack(r.order + 'd', value_bytes)[0]
        raw = struct.unpack(r.order + 'd', raw_bytes)[0]
        print(f'{name}: readOut={value!r} (byte {offset}, hex={value_bytes.hex()}); '
              f'readOutRaw={raw!r} (hex={raw_bytes.hex()})')
    try:
        dataset = decode_dynamic(data, element, byte_order)
    except DatasetError as exc:
        print(f'Validation failed: {exc}')
        return 1
    print('Full dynamic dataset structure: OK')
    invalid = nonfinite_values(dataset.values())
    if invalid:
        print('Non-finite measurements (not a transport error): ' + ', '.join(sorted(invalid)))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--server', help='Memcached hostname or IP')
    source.add_argument('--file', type=Path, help='Previously saved binary payload')
    parser.add_argument('--port', type=int, default=11211)
    parser.add_argument('--element', default='RFSA1001')
    parser.add_argument('--key', help='Defaults to <element>_DYN')
    parser.add_argument('--byte-order', choices=['big', 'little'], default='big')
    parser.add_argument('--save', type=Path, help='Save payload to a NEW file for offline diagnosis')
    args = parser.parse_args()
    try:
        if args.file:
            data = args.file.read_bytes()
        else:
            from pymemcache.client.base import Client
            client = Client((args.server, args.port), connect_timeout=3, timeout=3)
            try:
                key = args.key or args.element + '_DYN'
                data = client.get(key)
                if data is None:
                    raise DatasetError(f'Missing key: {key}')
            finally:
                client.close()
        if args.save:
            with args.save.open('xb') as stream:
                stream.write(data)
            print(f'Saved snapshot: {args.save}')
        return inspect(data, args.element, args.byte_order)
    except (OSError, ValueError, ImportError) as exc:
        print(f'Inspection failed: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
