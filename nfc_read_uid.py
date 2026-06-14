#!/usr/bin/env python3
"""
BY-GM18CU 카드 읽기 테스트 — 알려진 비파괴 명령(0x01)을 폴링하며 응답 변화를 관찰.

rid 0x54, cmd 0x01 은 카드 없이도 응답하는 비파괴 명령으로 확인됨.
카드를 올렸을 때 응답이 달라지면 그 명령(또는 인접 명령)이 카드 데이터를 포함한다.

usage: DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 nfc_read_uid.py [seconds]
"""
import os, sys, time
os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
import hid

VID, PID = 0x0002, 0x0005
DATA_LEN = 10

# 폴링할 (report_id, cmd) 후보 — 0x54/0x01 은 확인됨, 인접 명령도 가볍게 같이 관찰
PROBES = [(0x54, 0x01), (0x54, 0x02), (0x4B, 0x01), (0x4B, 0x02)]


def read_once(h, rid, cmd, wait=0.18):
    h.write(bytes([rid, cmd] + [0] * (DATA_LEN - 1)))
    end = time.time() + wait
    last = None
    while time.time() < end:
        d = h.read(64, timeout=50)
        if d:
            last = bytes(d)
    return last


def main():
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    info = next((d for d in hid.enumerate(VID, PID)), None)
    if not info:
        print("[!] 디바이스 없음"); sys.exit(1)
    h = hid.Device(path=info['path'])
    h.nonblocking = True
    print(f"열림: {h.product} S/N {h.serial}")
    print(f"{seconds}초 폴링. 처음엔 카드 없이, 잠시 후 13.56MHz UID 카드를 올려주세요.\n")

    prev = {}
    end = time.time() + seconds
    while time.time() < end:
        for rid, cmd in PROBES:
            resp = read_once(h, rid, cmd)
            if resp is None:
                continue
            key = (rid, cmd)
            if prev.get(key) != resp:
                t = seconds - (end - time.time())
                print(f"  +{t:>4.1f}s  rid={hex(rid)} cmd=0x{cmd:02x}  <-  {resp.hex()}")
                prev[key] = resp
        time.sleep(0.15)

    h.close()
    print("\n완료. 카드 올린 전후로 응답이 달라진 (rid,cmd) 가 카드 읽기 명령입니다.")


if __name__ == "__main__":
    main()
