# 2026-kusj-proj-team05

This repository is for the Korea University Sejong AI Team Project - Team 05.

## 議員相 (의원상)

이름을 적고 웹캠으로 사진을 찍으면 가장 닮은 정치인과 유사도를 보여 주고, 참여한 사람들의 결과를 유사도 순으로 랭킹에 올립니다.
얼굴 구조를 보는 얼굴 인식 임베딩과 머리 모양, 안경, 인상 같은 외모 전반을 보는 외모 임베딩을 함께 비교하고, 얼굴 임베딩 위에는 파인튜닝한 매핑 모델을 얹습니다.

### 동작 방식

| 단계 | 내용 |
| --- | --- |
| 얼굴 검출 | OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) |
| 얼굴 임베딩 | ArcFace ResNet-50 (insightface `buffalo_l` 의 `w600k_r50.onnx`), 정렬한 112×112 얼굴, 512차원 정규화 벡터 |
| 외모 임베딩 | CLIP ViT-L/14 이미지 인코더, 머리 영역, 768차원 정규화 벡터 |
| 매핑 모델 | 학습된 잔차 MLP 가 얼굴 임베딩을 정치인 임베딩 공간으로 변환 |
| 촬영 | 3초 카운트다운 동안 찍은 프레임을 미리 서버로 보내 분석해 두고, 셔터 뒤에는 마지막 사진만 분석해 합침 |
| 같은 사람 인식 | 이전 참여자와 얼굴이 같으면 이전 촬영과 합쳐 판단하고 랭킹 기록을 갱신. 기억은 `worker/data/visitors.npz` 에 저장 |
| 닮은꼴 검색 | 얼굴 유사도와 외모 유사도를 표준화해 더한 점수가 가장 높은 정치인 |
| 랭킹 | 참여자별 이름, 닮은 정치인, 유사도를 유사도 순으로 정렬 |

사진 속 얼굴이 여러 개면 가장 큰 얼굴 하나만 사용합니다. 학습된 모델이 없으면 변환 없이 기본 닮은꼴 결과를 보여 줍니다.

### 매핑 모델 학습

`train.py` 가 `dataset/` 의 라벨 데이터로 매핑 모델을 파인튜닝합니다. 라벨 데이터는 얼굴 사진과 정치인 라벨의 묶음입니다.

```
f(x) = normalize(x + W2 · relu(W1 · x + b1) + b2)
```

| 손실 | 학습 데이터 | 역할 |
| --- | --- | --- |
| 교차 엔트로피 | 라벨 사진과 증강본(뒤집기, 회전, 밝기, 흐림, JPEG 압축), 임베딩 노이즈 | 코사인 마진을 둔 분류 손실 |
| 지식 증류 | 정치인 임베딩 주변 노이즈와 여러 정치인을 섞은 가상 얼굴 | 사전학습 모델의 순위 분포를 따라가게 함 |
| 임베딩 정규화 | 지식 증류와 같은 데이터 | 변환된 벡터가 원래 위치에서 멀어지지 않게 함 |

가중치는 `worker/data/model/mapper.npz` 로 저장되고, 워커가 NumPy 로 읽어 추론합니다.

```bash
python train.py
python train.py --epochs 3000 --aug 25
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--epochs` | `1500` | 최대 학습 반복 수 |
| `--aug` | `15` | 사진 한 장당 증강 수 |
| `--background` | `30000` | 지식 증류용 가상 얼굴 수 |
| `--hidden` | `512` | 은닉층 크기 |
| `--scale` | `30` | 코사인 로짓 배율 |
| `--margin` | `0.15` | 교차 엔트로피의 코사인 마진 |
| `--exclude` | `0.4` | 라벨 데이터와 이 값 이상 비슷한 가상 얼굴은 증류 데이터에서 제외 |
| `--jitter` | `0.08` | 임베딩 노이즈 크기 |
| `--patience` | `100` | 손실이 이 에폭 동안 `--min-delta` 이상 줄지 않으면 조기 종료 |
| `--min-epochs` | `300` | 조기 종료 전에 최소로 학습할 에폭 |
| `--min-delta` | `0.0001` | 개선으로 볼 최소 손실 감소량 |
| `--seed` | `0` | 난수 시드 |

### 정치인 데이터

`build_db.py` 가 사진을 내려받아 임베딩을 만듭니다. 데이터 출처는 세 가지입니다.

| 출처 | 조건 | 내용 |
| --- | --- | --- |
| 국회 열린국회정보 Open API | API 키 필요 ([open.assembly.go.kr](https://open.assembly.go.kr) 에서 무료 발급) | 현직 22대 국회의원 전원, 국회 공식 사진 |
| 위키데이터 | 키 없이 사용 | 사진이 등록된 역대 국회의원 |
| CSV 파일 | `--csv` 옵션 | 직접 만든 인물 목록 |

CSV 는 `name, photo` 열이 필수이고 `id, party, district` 열은 선택입니다. `photo` 에는 URL 이나 로컬 경로를 넣습니다.

```csv
id,name,party,district,photo
p001,홍길동,무소속,서울 종로구,https://example.com/hong.jpg
p002,김철수,무소속,부산 중구,photos/kim.jpg
```

### 실행

Python 3.10 이상, Node.js 22, yarn 이 필요합니다. 학습에는 PyTorch 가 필요하고, CUDA 를 쓸 수 있으면 GPU 로 학습합니다.

```bash
cd worker
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python build_db.py
python build_db.py --api-key 발급받은키
python build_db.py --source wikidata --min-term 20
python build_db.py --source none --csv my_politicians.csv
python build_db.py --source local

uvicorn app:app --port 8001

cd ../frontend && npm ci && npm run generate
cd ../backend && yarn install && yarn start
```

화면만 고칠 때는 서버를 켠 채 `frontend` 에서 `npm run dev` 를 씁니다. `NODE_ENV=development` 로 백엔드를 켜면 `/docs` 에서 API 문서를 볼 수 있습니다.

`build_db.py` 는 위 예시 가운데 하나만 실행하면 됩니다. 모델은 처음 실행할 때 자동으로 내려받습니다.

| 주소 | 용도 |
| --- | --- |
| `http://localhost:8000/` | 닮은꼴 찾기와 랭킹 |
| `http://localhost:8000/admin` | 학습 데이터 관리와 모델 학습 |

카메라는 `localhost` 나 HTTPS 주소에서만 켜집니다.

### build_db.py 옵션

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--source` | `auto` | `auto` 는 API 키가 있으면 `assembly`, 없으면 `wikidata`. `local` 은 기존 DB 사진으로 임베딩만 다시 계산. `none` 은 CSV 만 사용 |
| `--api-key` | 환경 변수 `ASSEMBLY_API_KEY` | 국회 Open API 키 |
| `--min-term` | `0` | 위키데이터에서 이 대수 이상 국회의원만 사용 |
| `--csv` | 없음 | 인물 CSV 추가, 여러 번 사용 가능 |
| `--refresh` | 꺼짐 | 이미 받은 사진도 다시 내려받기 |

### 서버 환경 변수

| 변수 | 대상 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `ADMIN_PASSWORD` | backend | 없음 | 관리 페이지 비밀번호. 없으면 서버 컴퓨터(localhost)에서만 관리 가능 |
| `LEADERBOARD_SIZE` | backend | `20` | 랭킹에 보여 줄 기록 수 |
| `LEADERBOARD_TABLE` | backend | 없음 | 랭킹을 저장할 DynamoDB 테이블. 없으면 `worker/data/leaderboard.json` |
| `WORKER_URL` | backend | `http://127.0.0.1:8001` | AI 워커 주소 |
| `APPEARANCE_WEIGHT` | worker | `1` | 외모 유사도 반영 비율. `0` 이면 얼굴 유사도만 사용 |
| `SAME_PERSON_THRESHOLD` | worker | `0.4` | 같은 사람으로 볼 얼굴 임베딩 코사인 유사도 |
| `MATCH_SPREAD` | worker | `0.4` | 점수가 비슷할 때 이미 많이 나온 정치인을 피하는 정도. `0` 이면 끔 |

### 테스트

```bash
cd worker && python -m pytest
cd backend && yarn test
```

GitHub Actions 가 push 마다 테스트와 이미지 빌드를 확인합니다.

### 배포

```
브라우저 ── HTTPS ──> CloudFront ── HTTP :80 ──> EC2 kusj-dl-01-ec2
                                                    │  Docker: NestJS api ── HTTP ──> Python AI worker
                       DynamoDB 랭킹 <───────────────┤
                       CloudWatch Logs ─> 지표 필터 ─> 알람, 대시보드
GitHub main ── CI 통과 ──> EC2 배포 타이머가 2분마다 확인 후 nginx 뒤에서 블루/그린 교체 (학습 중이면 보류)
```

인스턴스를 켤 때는 CloudFront 원본 주소도 갱신되도록 `python infra/start.py --profile <AWS 프로필>` 을 씁니다.

소개 페이지(`site/`)는 S3 정적 웹사이트로 올립니다: `aws s3 cp site/index.html s3://kusj-dl-01-face-site/`

## 프로젝트 디렉터리 구조

```
.
├── backend/            NestJS API (랭킹, 관리, 화면 제공)
├── worker/             Python AI 워커
│   ├── app.py          내부 추론 API
│   ├── face_engine.py  얼굴 검출, 정렬, 얼굴 임베딩
│   ├── appearance.py   외모 임베딩 (CLIP)
│   ├── visitors.py     같은 사람 인식
│   ├── mapper.py       매핑 모델 추론
│   ├── train.py        매핑 모델 학습
│   ├── dataset.py      학습 데이터 폴더 관리
│   ├── build_db.py     정치인 사진 수집과 임베딩 DB 생성
│   ├── models/         얼굴 모델 (git 제외)
│   ├── dataset/        학습 데이터 (git 제외)
│   └── data/           정치인 DB, 사진, 학습된 모델 (git 제외)
├── frontend/           Nuxt 화면 (닮은꼴 찾기, 관리)
├── site/               서비스 소개 정적 페이지 (S3)
├── infra/              AWS 템플릿과 배포 스크립트
├── compose.yaml        api, worker 컨테이너 실행 설정
└── .github/workflows/  CI
```

## API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/frames` | `{session, image}` 카운트다운 중 프레임 미리 분석 |
| POST | `/api/match` | `{image, name, record?, session?}` 가장 닮은 정치인과 랭킹 순위 |
| GET | `/api/leaderboard` | 유사도 순 랭킹과 전체 참여 수 |
| GET | `/api/politicians?q=` | 정치인 검색 (최대 50명) |
| GET | `/api/admin/groups` | 학습 데이터 목록 |
| POST | `/api/admin/groups` | `{name, label, images[]}` 학습 데이터 추가 |
| POST | `/api/admin/groups/{id}/images` | `{images[]}` 사진 추가 |
| PATCH | `/api/admin/groups/{id}` | `{name?, label?}` 수정 |
| DELETE | `/api/admin/groups/{id}` | 삭제 |
| GET | `/api/admin/train` | 학습 상태, 로그, 모델 지표 |
| POST | `/api/admin/train` | 학습 시작 |
| DELETE | `/api/admin/leaderboard/{id}` | 랭킹 기록 삭제 |
| DELETE | `/api/admin/leaderboard` | 랭킹 초기화 |

관리 API 는 `ADMIN_PASSWORD` 를 설정했다면 `X-Admin-Password` 헤더가 필요합니다.

## 컨벤션

### 커밋 메시지

최신 [Angular 커밋 컨벤션](https://github.com/angular/angular/blob/main/contributing-docs/commit-message-guidelines.md)을 따르되 스코프 `()` 는 쓰지 않습니다.

```
<type>: <summary>

<body>
```

| type | 용도 |
| --- | --- |
| `feat` | 새 기능 |
| `fix` | 버그 수정 |
| `docs` | 문서만 변경 |
| `refactor` | 기능 변화 없는 코드 개선 |
| `perf` | 성능 개선 |
| `test` | 테스트 추가, 수정 |
| `build` | 빌드 시스템, 의존성 변경 |
| `ci` | CI 설정 변경 |

- summary 는 명령형 현재 시제로 쓰고, 첫 글자를 대문자로 쓰지 않으며, 끝에 마침표를 붙이지 않습니다.
- body 에는 무엇을 왜 바꿨는지 적습니다. `docs` 를 제외한 커밋에는 body 를 씁니다.
- 호환성이 깨지는 변경은 footer 에 `BREAKING CHANGE: <설명>` 을 적습니다.

### 코드

- Python 은 PEP 8 을 따르고, 함수와 변수는 `snake_case` 로 씁니다.
- JavaScript 는 ES 모듈을 쓰고, 함수와 변수는 `camelCase` 로 씁니다.
- 사용자에게 보이는 문구는 한국어로 씁니다.
