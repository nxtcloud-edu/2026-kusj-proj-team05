# 2026-kusj-proj-team05

This repository is for the Korea University Sejong AI Team Project - Team 05.

## 닮은꼴 정치인 찾기

웹캠으로 사진을 찍으면 얼굴이 가장 닮은 국회의원을 유사도와 함께 보여 줍니다.
사전학습 얼굴 임베딩 위에 파인튜닝한 매핑 모델을 얹어 정치인 임베딩 공간에서 가장 가까운 정치인을 찾습니다.

### 동작 방식

| 단계 | 내용 |
| --- | --- |
| 얼굴 검출 | OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) |
| 얼굴 임베딩 | OpenCV SFace (`face_recognition_sface_2021dec.onnx`), 128차원 정규화 벡터 |
| 매핑 모델 | 학습된 잔차 MLP 가 얼굴 임베딩을 정치인 임베딩 공간으로 변환 |
| 닮은꼴 검색 | 변환된 벡터와 정치인 임베딩의 코사인 유사도로 상위 `TOP_K` 명 |

사진 속 얼굴이 여러 개면 가장 큰 얼굴 하나만 사용합니다. 학습된 모델이 없으면 변환 없이 기본 닮은꼴 결과를 보여 줍니다.

### 매핑 모델 학습

`train.py` 가 `dataset/` 의 라벨 데이터로 매핑 모델을 파인튜닝합니다. 라벨 데이터는 얼굴 사진과 정치인 라벨의 묶음입니다.

```
f(x) = normalize(x + W2 · relu(W1 · x + b1) + b2)
```

| 손실 | 학습 데이터 | 역할 |
| --- | --- | --- |
| 교차 엔트로피 | 라벨 사진과 증강본(뒤집기, 회전, 밝기, 흐림, JPEG 압축) | 코사인 마진을 둔 분류 손실 |
| 지식 증류 | 정치인 임베딩 주변 노이즈와 여러 정치인을 섞은 가상 얼굴 | 사전학습 모델의 순위 분포를 따라가게 함 |
| 임베딩 정규화 | 지식 증류와 같은 데이터 | 변환된 벡터가 원래 위치에서 멀어지지 않게 함 |

라벨 데이터와 유사도가 `--exclude` 이상인 가상 얼굴은 라벨과 충돌하지 않도록 증류 데이터에서 뺍니다.
마지막 층을 0으로 초기화해서 학습 전에는 항등 함수로 동작합니다.
학습이 끝나면 검증셋의 라벨 정확도, 사전학습 모델과의 순위 일관성을 출력하고, 가중치를 `data/model/mapper.npz` 로 저장합니다.
서버는 PyTorch 없이 NumPy 로 이 가중치를 읽어 추론하고, 파일이 바뀌면 자동으로 다시 읽습니다.

```bash
python train.py
python train.py --epochs 3000 --aug 25
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--epochs` | `1500` | 학습 반복 수 |
| `--aug` | `15` | 사진 한 장당 증강 수 |
| `--background` | `30000` | 지식 증류용 가상 얼굴 수 |
| `--hidden` | `512` | 은닉층 크기 |
| `--scale` | `30` | 코사인 로짓 배율 |
| `--margin` | `0.15` | 교차 엔트로피의 코사인 마진 |
| `--exclude` | `0.4` | 라벨 데이터와 이 값 이상 비슷한 가상 얼굴은 증류 데이터에서 제외 |
| `--seed` | `0` | 난수 시드 |

### 정치인 데이터

`build_db.py` 가 사진을 내려받아 임베딩을 만듭니다. 데이터 출처는 세 가지입니다.

| 출처 | 조건 | 내용 |
| --- | --- | --- |
| 국회 열린국회정보 Open API | API 키 필요 ([open.assembly.go.kr](https://open.assembly.go.kr) 에서 무료 발급) | 현직 22대 국회의원 전원, 국회 공식 사진 |
| 위키데이터 | 키 없이 사용 | 사진이 등록된 역대 국회의원 |
| CSV 파일 | `--csv` 옵션 | 직접 만든 인물 목록 |

키 없이 Open API 를 호출하면 맨 앞 5건만 받을 수 있어서, 키가 없으면 위키데이터를 씁니다.
[teampopong/data-assembly](https://github.com/teampopong/data-assembly) 의 사진 주소(`assembly.go.kr/photo/...`)는 현재 접속되지 않습니다.

CSV 는 `name, photo` 열이 필수이고 `id, party, district` 열은 선택입니다. `photo` 에는 URL 이나 로컬 경로를 넣습니다.

```csv
id,name,party,district,photo
p001,홍길동,무소속,서울 종로구,https://example.com/hong.jpg
p002,김철수,무소속,부산 중구,photos/kim.jpg
```

### 실행

Python 3.10 이상이 필요합니다. 학습에는 PyTorch 가 필요하고, CUDA 를 쓸 수 있으면 GPU 로 학습합니다.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python build_db.py
python build_db.py --api-key 발급받은키
python build_db.py --source wikidata --min-term 20
python build_db.py --source none --csv my_politicians.csv

uvicorn app:app --host 0.0.0.0 --port 8000
```

`build_db.py` 는 위 예시 가운데 하나만 실행하면 됩니다. 얼굴 모델은 처음 실행할 때 `models/` 에 자동으로 내려받습니다.

| 주소 | 용도 |
| --- | --- |
| `http://localhost:8000/` | 닮은꼴 찾기 |
| `http://localhost:8000/admin` | 학습 데이터 관리와 모델 학습 |

브라우저는 `localhost` 나 HTTPS 주소에서만 카메라를 켤 수 있습니다. 다른 기기에서 접속하려면 HTTPS 를 설정해야 합니다.

### build_db.py 옵션

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--source` | `auto` | `auto` 는 API 키가 있으면 `assembly`, 없으면 `wikidata`. `none` 은 CSV 만 사용 |
| `--api-key` | 환경 변수 `ASSEMBLY_API_KEY` | 국회 Open API 키 |
| `--min-term` | `0` | 위키데이터에서 이 대수 이상 국회의원만 사용 |
| `--csv` | 없음 | 인물 CSV 추가, 여러 번 사용 가능 |
| `--refresh` | 꺼짐 | 이미 받은 사진도 다시 내려받기 |

### 서버 환경 변수

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `ADMIN_PASSWORD` | 없음 | 관리 페이지 비밀번호. 없으면 서버 컴퓨터(localhost)에서만 관리 가능 |
| `TOP_K` | `3` | 보여 줄 결과 수 |
