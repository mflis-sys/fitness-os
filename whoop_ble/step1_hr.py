"""Step 1: read-only live heart rate and R-R intervals from a WHOOP strap over standard Bluetooth LE.

Before running: in the official WHOOP app turn on  More > Device Settings > Heart Rate Broadcast
(WHOOP's own toggle). This script only LISTENS to the standard Heart Rate service. It never writes
anything to the strap, so it cannot change firmware or settings.

Run:  python step1_hr.py          (Ctrl+C to stop)
"""
import asyncio
import time

from bleak import BleakClient, BleakScanner

HR_SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"
HR_MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"

latest = {"bpm": None, "rr": [], "t": 0.0}


def parse_hr(data: bytearray):
    """Parse a Bluetooth Heart Rate Measurement packet. Returns (bpm, [rr_ms])."""
    flags = data[0]
    i = 1
    if flags & 0x01:  # 16-bit heart rate
        bpm = int.from_bytes(data[i:i + 2], "little"); i += 2
    else:
        bpm = data[i]; i += 1
    if flags & 0x08:  # energy expended present, skip it
        i += 2
    rr = []
    if flags & 0x10:  # R-R intervals present, units of 1/1024 s
        while i + 1 < len(data):
            rr.append(round(int.from_bytes(data[i:i + 2], "little") * 1000 / 1024, 1)); i += 2
    return bpm, rr


def on_hr(_, data: bytearray):
    bpm, rr = parse_hr(data)
    latest.update(bpm=bpm, rr=rr or latest["rr"], t=time.time())


async def find_strap():
    print("Scanning 12 seconds for a WHOOP strap (heart rate broadcast must be ON)...")
    found = await BleakScanner.discover(timeout=12, return_adv=True)
    for dev, adv in found.values():
        name = (dev.name or adv.local_name or "")
        if "whoop" in name.lower() or HR_SERVICE in [u.lower() for u in adv.service_uuids]:
            print(f"Found: {name or 'unnamed'}  {dev.address}")
            return dev
    return None


async def main():
    dev = await find_strap()
    if not dev:
        print("No WHOOP found. Check: Bluetooth is on, Heart Rate Broadcast is ON in the WHOOP app,"
              " and the strap is worn. Close the WHOOP app on your phone if it is connected.")
        return
    async with BleakClient(dev) as client:
        await client.start_notify(HR_MEASUREMENT, on_hr)
        print("Connected. Live data (Ctrl+C to stop):")
        while client.is_connected:
            await asyncio.sleep(1)
            if latest["bpm"] is not None:
                print(f"{time.strftime('%H:%M:%S')}  HR {latest['bpm']:3d} bpm   R-R {latest['rr']} ms")
        print("Connection dropped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
