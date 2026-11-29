"""Send one source file to the service's public board serial WebSocket.

Uses the binary serial protocol observed in the official Commander client.
Only connect to the board selected by the caller; never power-cycle it here.
"""
import argparse
import asyncio
import time
from pathlib import Path
from websockets.asyncio.client import connect

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('board')
    parser.add_argument('source', type=Path)
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.board.startswith('fpga-') or not args.board[5:].isdigit():
        parser.error('Expected a service FPGA board name such as fpga-4')
    uri = f'wss://tinytapeout.fpgas.online/ws/board/{args.board}/serial'
    source = args.source.read_bytes()
    output = bytearray()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(b"")
    async with connect(uri, origin='https://tinytapeout.fpgas.online', max_size=2**22) as ws:
        # Interrupt only this board's interpreter, then enter raw REPL.
        await ws.send(b'\x03\x03\x02\x01')
        await asyncio.sleep(0.3)
        while True:
            try:
                chunk = await asyncio.wait_for(ws.recv(), 0.15)
                if isinstance(chunk, bytes):
                    output.extend(chunk)
                    args.output.write_bytes(output)
            except asyncio.TimeoutError:
                break
        # Modest chunks avoid overrunning the RP2350 USB serial receive buffers.
        for i in range(0, len(source), 256):
            await ws.send(source[i:i+256])
            await asyncio.sleep(0.01)
        await ws.send(b'\x04')
        deadline = time.monotonic() + args.timeout
        execution = bytearray()
        while time.monotonic() < deadline:
            try:
                chunk = await asyncio.wait_for(ws.recv(), min(1, deadline-time.monotonic()))
            except asyncio.TimeoutError:
                continue
            if isinstance(chunk, bytes):
                execution.extend(chunk)
                args.output.write_bytes(output + execution)
                if execution.endswith(b'\x04>'):
                    break
        else:
            raise TimeoutError('Remote execution did not finish; source may still be running')
        output.extend(execution)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output)
    print(execution.decode(errors='replace'))
    if not execution.startswith(b'OK') or b'Traceback' in execution:
        raise RuntimeError('Remote interpreter reported an error; inspect the saved transcript')

if __name__ == '__main__':
    asyncio.run(main())
