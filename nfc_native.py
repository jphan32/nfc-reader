#!/usr/bin/env python3
"""
BY-GM18CU 네이티브 프로토콜 구현 (정적 RE 기반) — 읽기 테스트.

Windows SW(nfcPro.exe, hidapi 정적링크) 의 전송 함수 fcn.1400407e0 을 디스어셈블해
복원한 패킷 포맷:

  report_id, 0x01(상수 마커), len+6, seq_lo, seq_hi, payload..., checksum, 0xFE
    - checksum = (~sum(payload)) & 0xFF   (전송 함수의 누적합 + not 연산)
    - seq      = 16bit, 명령마다 +2
    - 64B(또는 리포트 크기)로 0 패딩 후 hid_write

응답: 10바이트 Input 리포트. (SW 는 0x41=65B 를 읽지만 mac 리포트는 10B 단위)

이 스크립트는 *읽기 계열* 후보 명령만 시도한다 (쓰기 payload 없음 → 카드 손상 위험 낮음).
"""
import os, sys, time
os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
import hid

VID, PID = 0x0002, 0x0005
REPORT_ID = 0x54
VERSION_RESP = bytes.fromhex("544202024b4202024b0000")

_seq = 0


def build(payload, report_id=REPORT_ID):
    """디코딩한 포맷으로 10바이트 데이터 리포트 구성. 반환: report_id 포함 버퍼."""
    global _seq
    cksum = (~sum(payload)) & 0xFF
    data = [0x01, len(payload) + 6, _seq & 0xFF, (_seq >> 8) & 0xFF]
    data += list(payload)
    data += [cksum, 0xFE]
    data = (data + [0] * 10)[:10]          # 10바이트 데이터로 패딩/절단
    _seq += 2
    return bytes([report_id] + data)


def xfer(h, payload, wait=0.3, label="", report_id=REPORT_ID):
    pkt = build(payload, report_id)
    h.write(pkt)
    end, resps = time.time() + wait, []
    while time.time() < end:
        d = h.read(64, timeout=60)
        if d:
            resps.append(bytes(d))
    tx = pkt.hex()
    if resps:
        for r in resps:
            note = "  (버전응답)" if r == VERSION_RESP else "  <== 다른 응답!"
            print(f"  {label:14} TX {tx}  ->  RX {r.hex()}{note}")
    else:
        print(f"  {label:14} TX {tx}  ->  (무응답)")
    return resps


def main():
    info = next((d for d in hid.enumerate(VID, PID)), None)
    if not info:
        print("[!] 디바이스 없음"); sys.exit(1)
    h = hid.Device(path=info['path'])
    h.nonblocking = True
    print(f"열림: {h.product} S/N {h.serial}\n")

    candidates = [
        [], [0x68], [0x69], [0x68, 0xff, 0xff], [0x69, 0xff, 0xff],
        [0xff, 0x00, 0x69], [0x02], [0x52], [0x20], [0x26],
    ]
    for rid in (0x4B, 0x00, 0x54):
        print(f"\n=== report_id 0x{rid:02x} 로 전송 (카드 올린 상태) ===")
        for c in candidates:
            xfer(h, c, label="cmd " + (bytes(c).hex() or "empty"), report_id=rid)
            time.sleep(0.04)

    h.close()
    print("\n완료. '버전응답'이 아닌 RX 가 나온 명령이 카드 데이터 후보입니다.")


if __name__ == "__main__":
    main()
