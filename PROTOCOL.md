# BY-GM18CU (JIAYZ) NFC/RFID 리더 — macOS 네이티브 리버스 엔지니어링 정리

## 장치
- 제품: `BY-GM18CU`, 제조사 `JIAYZ`
- USB: VID `0x0002`, PID `0x0005`, S/N `20210513`, USB 1.1 Full Speed
- 제조사 SW: `nfcPro.exe`(x86) / `nfcPro_x64.exe`(x64) — **Windows 전용**, mfcuk/mfoc 기반 Mifare 크래커
- 사양서 명시: **Linux/Mac 미지원, VM 지원**

## 근본 원인 (왜 그냥 안 읽히나)
이 리더는 **키보드 웨지가 아니다.** 호스트가 **HID Output 리포트로 명령을 보내야만** 카드를 읽어
**HID Input 리포트로 응답**하는 요청-응답 장치다. 그래서:
- macOS에서 수동 대기 시 키 이벤트 0개 (CGEventTap HID 레벨로도 0개)
- Beep/초록LED는 RF 안테나의 물리 감지 반응일 뿐, 데이터 전송과 무관
- 표준 입력 경로로는 UID가 안 나오는 게 정상 (Mac 미지원이 근본 원인)

## HID 리포트 디스크립터 (74 bytes, 디코딩)
```
Usage Page 0x0C (Consumer)
  Report ID 0x01: Input 1bit×8 (볼륨/재생 등 — 더미)
Usage Page 0xFF01 (Vendor)
  Report ID 0x4B (75): Output 10B(명령) / Input 10B(응답)   ← 명령 채널
  Report ID 0x54 (84): Output 10B / Input 10B               ← 상태/버전 리포트
```
- hidapi(macOS)로 열리는 인터페이스: usage_page 0x0C 1개 (위 벤더 리포트 포함)
- **macOS hidapi 로 통신 가능함이 입증됨** (아래 명령/응답 실제 동작)

## 명령 패킷 포맷 (전송 함수 fcn.1400407e0 디스어셈블로 복원)
Windows SW는 **hidapi를 정적 링크**(`hid_write`/`hid_read_timeout`)하며, 모든 명령은 단일 전송
함수에서 다음 64바이트 버퍼로 조립된다:

```
offset 0 : report_id
offset 1 : 0x01            (상수 마커)
offset 2 : payload_len + 6 (전체 길이)
offset 3 : seq_lo          ┐ 16bit 시퀀스 카운터, 명령마다 +2
offset 4 : seq_hi          ┘
offset 5 .. 5+L-1 : payload (L bytes)
offset 5+L : checksum      (전송 함수 누적합 + NOT 연산; 정확식 미확정)
offset 6+L : 0xFE          (종료 바이트)
나머지 0 패딩, hid_write(64B)
응답: SW는 0x41(65)바이트를 2000ms 타임아웃으로 read
```

## 확인된 사실 (실측)
- `report 0x54` 폴링 → 항상 `54 4202024b 4202024b 0000` (장치 버전/모델, SW 'A영역' 표시값)
- `report 0x4B` 로 write → 수락되나(에러 없음) 응답 없음 → 명령/체크섬 불일치 시 **조용히 폐기**
- 명령 함수 fcn.140040b40 등 37개: 짧은 payload(예 3바이트, 0x68 'h'/0x69 'i'/0xFF) 사용
  후 65바이트 응답을 받아 memcpy → **카드 데이터 읽기 패턴**

## 남은 한 조각 (ground truth 필요)
정적 분석으로 **프레이밍은 복원**했으나, `0x4B` 채널이 잘못된 패킷을 응답 없이 버려서
**정확한 (1) 체크섬 알고리즘 (2) 카드읽기 payload 바이트**는 실제 트래픽으로 확정해야 한다.

### 옵션 A — USB 캡처 (권장, 정확·빠름)
1. Windows VM(UTM/Parallels)에서 `nfcPro_x64.exe` 실행, 리더 USB 패스스루
2. Wireshark+USBPcap(게스트 내) 또는 VM USB 로깅으로 "카드 읽기" 클릭 시 트래픽 캡처
3. 보낸 64B Output 리포트(report id+명령+체크섬+seq)와 응답을 기록
4. 그 바이트를 `nfc_native.py` 에 그대로 넣으면 네이티브 완성

### 옵션 B — 정적 RE 계속
- fcn.1400407e0 의 체크섬 루프를 정확히 디코딩
- MFC 버튼 핸들러("读卡号/Read")에서 카드읽기 명령 함수를 역추적해 payload 확정
- 단, 디바이스가 무피드백이라 검증이 느림

## 산출물 (이 폴더)
- `nfc_readtest.py` — HID 리포트 디스크립터/Feature 덤프, 수동 입력 관찰
- `nfc_probe.py`    — (카드 없이) 명령 스윕
- `nfc_native.py`   — 복원한 프로토콜 구현 + 읽기 후보 테스트 (체크섬/명령 확정 시 완성)
- `sw_extract/`     — 제조사 Windows SW 추출본 (분석용)
```
```
