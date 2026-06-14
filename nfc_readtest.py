#!/usr/bin/env python3
"""
BY-GM18CU (JIAYZ) NFC/RFID 리더 — macOS 네이티브 읽기 테스트 도구

이 리더는 키보드 웨지가 아니라 HID Feature Report 기반의 요청-응답 장치다.
제조사 SW(nfcPro.exe)는 Windows의 HidD_GetFeature/HidD_SetFeature 로 통신한다.

이 스크립트는 *안전한 읽기/구조 분석*만 수행한다 (카드 손상 위험이 있는 무작정 쓰기 없음):
  1) HID 리포트 디스크립터 덤프 (완전 수동, 안전)
  2) 모든 report-id 에 대한 Feature Report GET 스냅샷
  3) 입력 리포트 수동 수신 (카드 올린 상태에서 변화 관찰)

usage: DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 nfc_readtest.py
"""
import os, sys, time
os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
import hid

VID, PID = 0x0002, 0x0005


def open_device():
    info = next((d for d in hid.enumerate(VID, PID)), None)
    if not info:
        print("[!] 디바이스를 찾을 수 없습니다. USB 연결 확인.")
        sys.exit(1)
    print("=== 디바이스 ===")
    print(f"  path        : {info['path']}")
    print(f"  usage_page  : {hex(info['usage_page'])}  usage: {hex(info['usage'])}")
    h = hid.Device(path=info['path'])
    print(f"  제조사/제품 : {h.manufacturer} / {h.product}")
    print(f"  시리얼      : {h.serial}")
    return h


def decode_report_descriptor(h):
    """리포트 디스크립터를 가져와 report-id 별 input/output/feature 비트 크기를 요약."""
    print("\n=== HID 리포트 디스크립터 ===")
    try:
        desc = h.get_report_descriptor()
    except Exception as e:
        print(f"  (가져오기 미지원/실패: {e})")
        return
    raw = bytes(desc)
    print(f"  길이 {len(raw)} bytes")
    print("  hex:", raw.hex())
    # 아주 가벼운 파서: main item(Input/Output/Feature) 과 report-id/size/count 추적
    i = 0
    rid = 0
    rsize = rcount = 0
    usage_page = 0
    names = {0x80: "Input", 0x90: "Output", 0xB0: "Feature"}
    print("  --- main item 요약 ---")
    while i < len(raw):
        b = raw[i]
        tag = b & 0xFC
        size = b & 0x03
        size = 4 if size == 3 else size
        data = raw[i + 1:i + 1 + size]
        val = int.from_bytes(data, "little") if data else 0
        if tag == 0x84:  # Report ID
            rid = val
        elif tag == 0x74:  # Report Size
            rsize = val
        elif tag == 0x94:  # Report Count
            rcount = val
        elif tag == 0x04:  # Usage Page
            usage_page = val
        elif tag in names:
            total_bits = rsize * rcount
            print(f"    {names[tag]:7} report_id={rid} size={rsize}b x count={rcount} "
                  f"= {total_bits}b ({total_bits//8}B)  usage_page={hex(usage_page)} flags={hex(val)}")
        i += 1 + size


def snapshot_features(h):
    print("\n=== Feature Report 스냅샷 (GET) ===")
    for rid in range(0, 9):
        for length in (64, 32, 16, 8, 2):
            try:
                data = h.get_feature_report(rid, length)
            except Exception:
                data = None
            if data:
                print(f"  rid={rid:>2}  len_req={length:>2}  ->  {bytes(data).hex()}")
                break


def passive_input(h, seconds=6):
    print(f"\n=== 입력 리포트 수동 수신 ({seconds}초) — 카드를 올린 채 두세요 ===")
    h.nonblocking = True
    end = time.time() + seconds
    seen = False
    while time.time() < end:
        data = h.read(64, timeout=200)
        if data:
            seen = True
            print(f"  +{seconds-(end-time.time()):>4.1f}s  IN: {bytes(data).hex()}")
    if not seen:
        print("  (입력 리포트 없음 — 예상된 결과: 이 장치는 명령을 보내야 응답함)")


def main():
    h = open_device()
    decode_report_descriptor(h)
    snapshot_features(h)
    passive_input(h, 6)
    h.close()
    print("\n완료. 위 '리포트 디스크립터 요약'으로 데이터 채널(어느 report-id에 몇 바이트)을 확인합니다.")


if __name__ == "__main__":
    main()
