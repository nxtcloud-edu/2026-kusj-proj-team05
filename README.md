# 2026-kusj-proj-team05

This repository is for the Korea University Sejong AI Team Project - Team 05.

## 닮은꼴 정치인 찾기

이름을 적고 웹캠으로 사진을 찍으면 가장 닮은 정치인과 유사도를 보여 주고, 참여한 사람들의 결과를 유사도 순으로 랭킹에 올립니다.
얼굴 구조를 보는 얼굴 인식 임베딩과 머리 모양, 안경, 인상 같은 외모 전반을 보는 외모 임베딩을 함께 비교하고, 얼굴 임베딩 위에는 파인튜닝한 매핑 모델을 얹습니다.

### 동작 방식

| 단계 | 내용 |
| --- | --- |
| 얼굴 검출 | OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) |
| 얼굴 임베딩 | ArcFace ResNet-50 (insightface `buffalo_l` 의 `w600k_r50.onnx`), 정렬한 112×112 얼굴, 512차원 정규화 벡터 |
| 외모 임베딩 | CLIP ViT-L/14 이미지 인코더, 얼굴 크기의 1.2배로 자른 머리 영역과 그 좌우반전의 평균, 768차원 정규화 벡터 |
| 매핑 모델 | 학습된 잔차 MLP 가 얼굴 임베딩을 정치인 임베딩 공간으로 변환 |
| 촬영 | 3초 카운트다운 동안 1초마다 찍은 프레임을 바로 서버로 보내 미리 분석해 두고, 셔터 뒤에는 마지막 사진만 분석해 합침. 외모 임베딩은 첫 프레임에서 한 번만 계산. 셔터 시점까지 분석을 시작하지 못한 프레임은 건너뛰어 느린 서버에서도 대기 시간이 늘지 않음. 각 얼굴은 회전, 크기, 좌우반전을 준 여러 시점의 임베딩을 평균 |
| 모바일 | 좁은 화면에서는 카메라를 위에 크게, 그 아래에 정치인 사진과 결과를 반씩, 맨 아래에 랭킹을 둠. 카카오톡 인앱 브라우저는 외부 브라우저로 다시 열고, 카메라 API 가 없는 다른 인앱 브라우저에서는 휴대폰 카메라 앱으로 찍어 올리게 함 |
| 같은 사람 인식 | 얼굴 임베딩이 이전 참여자와 `SAME_PERSON_THRESHOLD` 이상 비슷하면 같은 사람으로 보고 이전 촬영과 평균해 판단하고, 랭킹도 새로 추가하지 않고 그 사람의 기존 기록을 갱신. 서버 메모리에만 두고 파일로 저장하지 않음 |
| 닮은꼴 검색 | 얼굴 유사도와 외모 유사도를 각각 표준화해 더한 점수가 가장 높은 정치인. 같은 사람은 이전 결과보다 확실히 더 닮은 후보가 나올 때만 바뀜 |
| 랭킹 | 참여자별 이름, 닮은 정치인, 유사도를 `data/leaderboard.json` 에 저장하고 유사도 순으로 정렬 |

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

라벨 데이터와 유사도가 `--exclude` 이상인 가상 얼굴은 라벨과 충돌하지 않도록 증류 데이터에서 뺍니다.
마지막 층을 0으로 초기화해서 학습 전에는 항등 함수로 동작합니다.
학습이 끝나면 검증셋의 라벨 정확도, 노이즈 정확도, 사전학습 모델과의 순위 일관성을 출력하고, 가중치를 `data/model/mapper.npz` 로 저장합니다.
서버는 PyTorch 없이 NumPy 로 이 가중치를 읽어 추론하고, 파일이 바뀌면 자동으로 다시 읽습니다.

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
python build_db.py --source local

uvicorn app:app --host 0.0.0.0 --port 8000
```

`build_db.py` 는 위 예시 가운데 하나만 실행하면 됩니다. 얼굴 모델은 처음 실행할 때 `models/` 에, 외모 모델은 Hugging Face 캐시에 자동으로 내려받습니다. GPU 가 있으면 외모 임베딩을 GPU 에서 계산합니다.

| 주소 | 용도 |
| --- | --- |
| `http://localhost:8000/` | 닮은꼴 찾기와 랭킹 |
| `http://localhost:8000/admin` | 학습 데이터 관리와 모델 학습 |

브라우저는 `localhost` 나 HTTPS 주소에서만 카메라를 켤 수 있습니다. 다른 기기에서 접속하려면 HTTPS 를 설정해야 합니다.

### build_db.py 옵션

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--source` | `auto` | `auto` 는 API 키가 있으면 `assembly`, 없으면 `wikidata`. `local` 은 기존 DB 사진으로 임베딩만 다시 계산. `none` 은 CSV 만 사용 |
| `--api-key` | 환경 변수 `ASSEMBLY_API_KEY` | 국회 Open API 키 |
| `--min-term` | `0` | 위키데이터에서 이 대수 이상 국회의원만 사용 |
| `--csv` | 없음 | 인물 CSV 추가, 여러 번 사용 가능 |
| `--refresh` | 꺼짐 | 이미 받은 사진도 다시 내려받기 |

### 서버 환경 변수

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `ADMIN_PASSWORD` | 없음 | 관리 페이지 비밀번호. 없으면 서버 컴퓨터(localhost)에서만 관리 가능 |
| `LEADERBOARD_SIZE` | `20` | 랭킹에 보여 줄 기록 수 |
| `LEADERBOARD_TABLE` | 없음 | 랭킹을 저장할 DynamoDB 테이블. 없으면 `data/leaderboard.json` |
| `APPEARANCE_WEIGHT` | `1` | 외모 유사도 반영 비율. `0` 이면 얼굴 유사도만 사용 |
| `SAME_PERSON_THRESHOLD` | `0.4` | 같은 사람으로 볼 얼굴 임베딩 코사인 유사도 |

### 테스트

```bash
python -m pytest
```

GitHub Actions 가 push 와 pull request 마다 컴파일 검사와 테스트를 실행하고, 통과하면 컨테이너 이미지가 빌드되는지 확인합니다.

### 배포

AWS us-east-1 에 배포합니다. 모든 AWS 리소스 이름은 `kusj-dl-01-` 로 시작합니다. 앱은 EC2 한 대에서 Docker 컨테이너로 돌고, 그 앞에 CloudFront 를 두어 HTTPS 주소를 만듭니다. 카메라는 HTTPS 에서만 동작합니다.

```
브라우저 ── HTTPS ──> CloudFront ── HTTP :80 ──> EC2 kusj-dl-01-ec2 (Docker: uvicorn :8000)
                                                    │
                       DynamoDB 랭킹 <───────────────┤
                       CloudWatch Logs ─> 지표 필터 ─> 알람, 대시보드
GitHub main ── CI 통과 ──> EC2 배포 타이머가 2분마다 확인 후 재배포
```

| 구성 | 내용 |
| --- | --- |
| 컨테이너 | `Dockerfile` (CPU 전용 PyTorch), `compose.yaml` 로 실행. uid 1000 으로 돌고 `data/`, `models/`, `dataset/` 와 모델 캐시는 볼륨 |
| HTTPS | `infra/edge.yaml` 스택 `kusj-dl-01-face-edge`. CloudFront, 정적 파일과 API 모두 캐시하지 않고 원본으로 전달 |
| 랭킹 | `infra/ops.yaml` 스택 `kusj-dl-01-face-ops` 의 DynamoDB 테이블 `kusj-dl-01-face-leaderboard`. 인스턴스 역할로 접근 |
| 로그와 지표 | 컨테이너 로그를 로그 그룹 `kusj-dl-01-face-app` 으로 보내고, 매칭마다 남기는 JSON 로그에서 지표 필터로 처리 시간, 매칭 수, 서버 오류 지표를 만듦 |
| 알람 | 느린 매칭(p90 8초 초과), 서버 오류, CloudFront 5xx, EC2 상태 검사. 상태가 바뀌면 SNS 주제 `kusj-dl-01-face-alarms` 로 알림 |
| 대시보드 | CloudWatch 대시보드 `kusj-dl-01-face`. 매칭 수, 처리 시간 p50/p90, 오류, CloudFront 요청, EC2 CPU, 최근 매칭 로그 |
| 자동 배포 | GitHub Actions 가 테스트와 이미지 빌드를 확인하고, 서버의 `kusj-dl-01-face-deploy.timer` 가 2분마다 `main` 을 확인해 모든 검사가 통과한 새 커밋만 받아 다시 빌드 |
| 비밀 값 | 서버의 `.env` 에 `ADMIN_PASSWORD` |

계정 정책상 새로 만든 리소스에는 소유자 태그가 1분쯤 뒤에 붙고, 그 전에는 추가 설정을 바꾸거나 읽을 수 없습니다. 그래서 알림용 SNS 주제는 CLI 로 먼저 만들고, 운영 스택은 두 단계로 만듭니다.

```bash
aws sns create-topic --name kusj-dl-01-face-alarms
aws cloudformation deploy --stack-name kusj-dl-01-face-ops --template-file infra/ops.yaml \
  --parameter-overrides InstanceId=<인스턴스 ID> DistributionId=<배포 ID> AlarmTopicArn=<주제 ARN> Stage=base
aws cloudformation deploy --stack-name kusj-dl-01-face-ops --template-file infra/ops.yaml \
  --parameter-overrides InstanceId=<인스턴스 ID> DistributionId=<배포 ID> AlarmTopicArn=<주제 ARN> Stage=full
```

알림을 메일로 받으려면 주제를 구독하고 받은 메일에서 확인을 누릅니다.

```bash
aws sns subscribe --topic-arn <주제 ARN> --protocol email --notification-endpoint <메일 주소>
```

서버를 처음 준비할 때:

```bash
git clone https://github.com/nxtcloud-edu/2026-kusj-proj-team05.git /opt/face
cd /opt/face && docker compose up -d --build
sudo cp infra/kusj-dl-01-face-deploy.* /etc/systemd/system/
sudo systemctl enable --now kusj-dl-01-face-deploy.timer
```

CloudFront 스택은 EC2 의 공인 DNS 이름을 원본으로 받습니다. 계정에서 탄력적 IP 를 쓸 수 없고 인스턴스 역할은 CloudFront 를 바꿀 수 없어서, 인스턴스를 켤 때는 아래 스크립트를 씁니다. 꺼져 있으면 켜고, 공인 주소가 바뀌었으면 CloudFront 원본을 새 주소로 갱신합니다. 앱이 도는 동안에는 자동 종료되지 않아 주소가 바뀌지 않습니다.

```bash
python infra/start.py --profile <AWS 프로필>
```

## 프로젝트 디렉터리 구조

```
.
├── app.py              FastAPI 서버, 매칭/관리/학습 API
├── face_engine.py      얼굴 검출, 정렬, 얼굴 임베딩, 모델 자동 다운로드
├── appearance.py       외모 임베딩 (CLIP)
├── visitors.py         같은 사람 인식과 결과 유지
├── mapper.py           학습된 매핑 모델 NumPy 추론
├── storage.py          랭킹 저장소 (JSON 파일, DynamoDB)
├── train.py            매핑 모델 학습 (PyTorch)
├── dataset.py          학습 데이터 폴더 관리
├── build_db.py         정치인 사진 수집과 임베딩 DB 생성
├── requirements.txt
├── Dockerfile          서버 컨테이너 이미지
├── compose.yaml        컨테이너 실행 설정
├── infra/
│   ├── edge.yaml       CloudFront CloudFormation 템플릿
│   ├── ops.yaml        DynamoDB, 로그, 지표, 알람, 대시보드 템플릿
│   ├── deploy.sh       서버의 자동 배포 스크립트
│   ├── start.py        인스턴스 시작과 CloudFront 원본 갱신
│   └── kusj-dl-01-face-deploy.*  자동 배포 systemd 서비스와 타이머
├── static/
│   ├── index.html      닮은꼴 찾기와 랭킹 화면
│   ├── admin.html      학습 데이터 관리와 학습 화면
│   ├── camera.js       카메라 촬영, 파일 읽기
│   ├── api.js          API 호출, HTML 이스케이프
│   └── style.css
├── tests/              단위 테스트
├── .github/workflows/  CI
├── models/             얼굴 모델 (자동 다운로드, git 제외)
├── dataset/            학습 데이터 (git 제외)
│   └── <id>/
│       ├── meta.json   이름, 라벨
│       └── *.jpg       얼굴 사진
└── data/               생성 데이터 (git 제외)
    ├── photos/         정치인 사진
    ├── politicians.json
    ├── embeddings.npy  얼굴 임베딩
    ├── appearance.npy  외모 임베딩
    ├── leaderboard.json 랭킹 기록
    └── model/
        ├── mapper.npz  학습된 매핑 모델 가중치
        ├── info.json   학습 지표
        └── train.log   학습 로그
```

## API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/frames` | `{session, image}` 카운트다운 중 프레임을 받아 백그라운드에서 미리 분석. 한 세션에 최대 4장, 2분 뒤 만료 |
| POST | `/api/match` | `{image, name, record?, session?}` 얼굴 위치, 가장 닮은 정치인, 랭킹 기록과 순위, 기존 기록 갱신 여부(`updated`) 반환. `session` 을 주면 미리 분석한 프레임을 함께 사용. 기록할 때는 `name` 필수, `record: false` 면 기록하지 않음 |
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
| DELETE | `/api/admin/leaderboard` | 랭킹 초기화, 같은 사람 기억도 함께 삭제 |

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

```
feat: add webcam lookalike matching

Detect the largest face with YuNet and compare SFace embeddings
against the politician database to return the top matches.
```

### 코드

- Python 은 PEP 8 을 따르고, 함수와 변수는 `snake_case` 로 씁니다.
- JavaScript 는 ES 모듈을 쓰고, 함수와 변수는 `camelCase` 로 씁니다.
- 사용자에게 보이는 문구는 한국어로 씁니다.
