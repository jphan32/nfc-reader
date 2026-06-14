#!/usr/bin/env python3
"""
BY-GM18CU 카드 읽기 탐색 (저위험) — 조회 계열 opcode 0x01 의 서브커맨드를 스윕.

0x54/0x01/[00..] = 장치 버전(비파괴, 확인됨). 같은 0x01 클래스 안에서 두 번째 바이트를
바꿔 카드 UID 를 반환하는 서브커맨드를 찾는다. 쓰기(파괴) opcode 와 분리되어 위험이 낮다.

usage: DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 nfc_read_card.py
카드를 올린 상태로 실행할 것.
"""
import os, sys, time
os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
import hid

VID, PID = 0x0002, 0x0005
DATA_LEN = 10
VERSION_RESP = bytes.fromhex("544202024b4202024b0000")  # 알려진 버전 응답


def xfer(h, payload, wait=0.2):
    """payload(report_id 포함) 전송 후 들어오는 input 리포트들 수집."""
    h.write(bytes(payload))
    out, end = [], time.time() + wait
    while time.time() < end:
        d = h.read(64, timeout=50)
        if d:
            out.append(bytes(d))
    return out


def main():
    info = next((d for d in hid.enumerate(VID, PID)), None)
    if not info:
        print("[!] 디바이스 없음"); sys.exit(1)
    h = hid.Device(path=info['path'])
    h.nonblocking = True
    print(f"열림: {h.product} S/N {h.serial}")
    print("카드를 올린 상태에서 0x01 서브커맨드 스윕 (저위험)\n")

    interesting = []
    for rid in (0x54, 0x4B):
        for sub in range(0x00, 0x21):
            payload = [rid, 0x01, sub] + [0] * (DATA_LEN - 2)
            resps = xfer(h, payload)
            for r in resps:
                tag = ""
                if r != VERSION_RESP:
                    tag = "  <== 버전과 다름!"
                    interesting.append((rid, sub, r))
                print(f"  rid={hex(rid)} 0x01/sub=0x{sub:02x}  <-  {r.hex()}{tag}")
            time.sleep(0.02)

    print("\n=== 요약 ===")
    if interesting:
        print("버전 응답과 다른 응답(카드 데이터 후보):")
        for rid, sub, r in interesting:
            print(f"  rid={hex(rid)} sub=0x{sub:02x}: {r.hex()}")
    else:
        print("모두 버전 응답이거나 무응답. 다음 단계(전체 opcode 카드 스윕 또는 USB 캡처) 필요.")
    h.close()


if __name__ == "__main__":
    main()
