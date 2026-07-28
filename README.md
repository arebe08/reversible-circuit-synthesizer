# 3비트 가역 논리회로 최소 게이트 합성기

NOT, CNOT, Toffoli 게이트를 사용해 입력한 3비트 가역변환의 최소 게이트 회로를 너비 우선 탐색(BFS)으로 찾고, 회로 구조를 자동으로 그리는 Streamlit 앱입니다.

## 주요 기능

- 8개 입출력 상태를 이용한 가역성 검사
- 8×8 순열행렬 표시
- 40,320개의 3비트 가역변환에 대한 BFS 최소 거리 계산
- 최소 게이트 수와 최소 회로 수 출력
- Toffoli 수가 적은 최소 회로 우선 선택
- 8개 입력의 정확성 검증
- 역순 게이트 적용을 통한 복원 검증
- 최소 회로도 PNG·SVG 생성 및 저장

## 제어 SWAP 입력값

입력 순서가 `000, 001, 010, 011, 100, 101, 110, 111`일 때 출력값을 아래와 같이 설정합니다.

```text
000, 001, 010, 011, 100, 110, 101, 111
```

예상 결과:

```text
목표 순열: (0, 1, 2, 3, 4, 6, 5, 7)
최소 게이트 수: 3
최소 회로 수: 4
선택 회로:
1. CNOT(B→C)
2. Toffoli(A,C→B)
3. CNOT(B→C)
논리 회로 깊이: 3
CNOT 수: 2
Toffoli 수: 1
```

## 로컬 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

## GitHub와 Streamlit Community Cloud 배포

1. GitHub에서 새 저장소를 만듭니다.
2. `app.py`, `requirements.txt`, `README.md`를 저장소 루트에 업로드합니다.
3. Streamlit Community Cloud에 GitHub 계정으로 로그인합니다.
4. 새 앱 생성 화면에서 저장소와 `main` 브랜치를 선택합니다.
5. Main file path를 `app.py`로 설정하고 배포합니다.

## 탐구상 주의점

이 프로그램은 NOT, CNOT, Toffoli를 각각 논리 게이트 1개로 계산합니다. 실제 양자 하드웨어에서는 Toffoli가 여러 기본 게이트로 분해될 수 있으므로, 이 프로그램의 최소 논리 게이트 수는 실제 하드웨어 비용과 동일하지 않을 수 있습니다.
