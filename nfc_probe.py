#!/usr/bin/env python3
"""
BY-GM18CU 명령 프로브 (안전 모드) — 카드 없이 '장치 정보/버전 조회' 명령 탐색.

리포트 디스크립터로 확인된 벤더 채널:
  Report ID 0x4B / 0x54, Output 10B(명령) + Input 10B(응답)

전략: 카드를 치운 상태에서 낮은 값의 명령 바이트만 한 개씩 보내고 응답을 관찰.
      카드가 없으므로 쓰기 명령이 와도 손상 대상이 없어 안전하다.

usage: DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 nfc_probe.py [maxcmd]
"""
import os, sys, time
os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
import hid

VID, PID = 0x0002, 0x0005
REPORT_IDS = (0x4B, 0x54)
DATA_LEN = 10  # report 당 데이터 바이트 수


def drain(h, ms=250):
    """짧은 시간 동안 들어오는 모든 input 리포트 수집."""
    out = []
    end = time.time() + ms / 1000
    while time.time() < end:
        d = h.read(64, timeout=60)
        if d:
            out.append(bytes(d))
    return out


def main():
    maxcmd = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x20
    info = next((d for d in hid.enumerate(VID, PID)), None)
    if not info:
        print("[!] 디바이스 없음"); sys.exit(1)
    h = hid.Device(path=info['path'])
    h.nonblocking = True
    print(f"열림: {h.product} S/N {h.serial}")
    print(f"명령 스윕: cmd=0x00..0x{maxcmd:02x}, report-id {', '.join(hex(r) for r in REPORT_IDS)}")
    print("(카드 없이 실행 중 — 안전)\n")

    drain(h, 150)  # 잔여 비우기
    hits = []
    for rid in REPORT_IDS:
        for cmd in range(0, maxcmd + 1):
            pkt = bytes([rid, cmd] + [0] * (DATA_LEN - 1))
            try:
                h.write(pkt)
            except Exception as e:
                print(f"  write 실패 rid={hex(rid)} cmd={hex(cmd)}: {e}")
                continue
            resp = drain(h, 200)
            if resp:
                for r in resp:
                    print(f"  rid={hex(rid)} cmd=0x{cmd:02x}  <-  {r.hex()}")
                hits.append((rid, cmd, resp))
            time.sleep(0.02)

    print("\n=== 요약 ===")
    if not hits:
        print("응답 없음. (명령 포맷이 다르거나 Feature 채널을 써야 할 수 있음)")
    else:
        print(f"{len(hits)}개 명령에서 응답 수신. 위 로그에서 구조적 응답(버전/시리얼)을 확인.")
    h.close()


if __name__ == "__main__":
    main()
