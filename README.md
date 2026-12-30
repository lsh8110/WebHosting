# Taecho Village 웹 호스팅

고객이 AI 제작 또는 Grav 호스팅을 신청하고 배포 진행 상황과 발급 도메인을 확인하는 서비스입니다. 진행 상황 페이지에서 관리자에게 삭제를 요청할 수 있습니다. 이 저장소는 신청과 삭제 요청을 접수하고 기록하는 기능까지 제공합니다. 실제 사이트 생성, 배포, LXC 삭제는 별도 운영 절차에서 처리합니다.

## 구성

| 디렉터리 | 역할 | 저장소 |
| --- | --- | --- |
| [webhosting](webhosting/) | 고객 포털, 회원가입, 로그인, 호스팅 신청, 진행 상황과 요청 내역 | 고객 MariaDB |
| [taecho-internal-api](taecho-internal-api/) | 관리자 API, 신청 및 삭제 요청 접수, 고객 DB의 전달 상태 갱신 | 사내 MariaDB |

두 서비스는 Python 3.12, Django 5.2, Gunicorn, Nginx와 Docker Compose를 사용합니다. 고객 포털은 Bootstrap 5로 화면을 구성하고 관리자 API는 Django REST Framework로 요청을 검증합니다.

## 고객 포털

| 경로 | 기능 |
| --- | --- |
| `/` | 서비스 소개 |
| `/accounts/signup/`, `/accounts/login/` | 회원가입과 로그인 |
| `/hosting/request/` | 새 호스팅 신청 |
| `/hosting/history/` | 본인의 신청 목록과 상태별 필터 |
| `/hosting/status/<uuid>/` | 배포 진행률, 도메인, 신청 내용, 삭제 요청 |

프로젝트 이름과 희망 서브도메인은 공통 필수 항목입니다. 신규 서브도메인은 3~32자로 영문 소문자, 숫자, 하이픈만 허용하며 처음과 끝에는 하이픈을 쓸 수 없습니다. 웹 서버는 Nginx로 고정됩니다. Grav는 관리자 아이디를 추가로 입력합니다. AI 제작은 사이트 목적, 메인 제목, 소개글, 본문, 메인·보조·배경 색상을 추가로 입력합니다. 연락처, 디자인 스타일, 추가 요청, 이미지는 선택 항목입니다.

이미지는 4MiB 이하, 1,200만 픽셀 이하인 정지 이미지 한 장을 허용합니다. 포털은 파일명 확장자(`.jpg`, `.jpeg`, `.png`, `.webp`), 실제 이미지 형식, MIME 유형이 일치하는지 확인합니다. 확장자의 대소문자는 구분하지 않습니다.

## Grav 관리자 로그인

Grav 신청에만 `grav_admin_id`를 전송합니다. 아이디는 영문 소문자 또는 숫자로 시작하는 3~16자이며 하이픈과 밑줄도 사용할 수 있습니다. 이전 신청서에서 아이디가 생략된 경우 기본값은 `admin`입니다.

신청자가 생성 완료 후 진행 상황 페이지에서 **비밀번호 확인**을 누르면 포털 서버가 인트라넷의 `GET /api/hosting/requests/<uuid>/grav-login/`을 호출합니다. **저장했어요**를 누른 경우에만 같은 경로에 `DELETE`를 보냅니다. 두 동작 모두 포털에서 로그인, 소유권, CSRF 토큰과 완료 상태를 확인합니다. 포털은 비밀번호를 DB, 세션, 로그, 캐시나 자동 갱신 응답에 저장하지 않습니다.

**배포 순서**는 인트라넷 `sv-ops`의 새 신청 규격과 비밀번호 조회·삭제 API를 먼저 적용하고, 고객 포털을 배포하는 순서입니다. 이 저장소의 `taecho-internal-api`는 신청 접수용으로, Grav 로그인 API는 `sv-ops`가 제공합니다. 로컬 접수 API를 사용하는 경우 사내 DB에 `hosting_intake.0006_grav_admin_id`를 적용합니다.

## 신청 및 삭제 요청

포털은 고객 DB에 신청을 저장한 뒤 관리자 API를 호출합니다. 두 DB는 동일한 요청 UUID로 연결됩니다. 진행 상황과 요청 내역은 화면이 활성화된 동안 5초마다 갱신됩니다.

진행률은 전달 대기 0%, 전달 완료 25%, 승인 완료 및 LXC 생성 중 50%, 배포 완료 75%, 도메인 발급 완료 100%입니다. 관리자 처리 코드에서 승인 직후 `sync_customer_status(request_id, "approved")`를 호출하면 고객 DB에 승인 상태와 `approved_at`이 기록됩니다. 기존 `submitted`에서 `creating`으로 바로 이동하는 연동도 지원합니다.

| 관리자 API | Idempotency-Key | 처리 |
| --- | --- | --- |
| `POST /api/hosting/requests/` | `<uuid>` | 신규 신청을 `pending_approval`로 저장 |
| `POST /api/hosting/requests/<uuid>/deletion/` | `delete:<uuid>` | 기존 신청에 삭제 요청 접수 시각 기록 |

두 API 모두 `Authorization: Bearer <INTERNAL_API_TOKEN>` 헤더를 사용합니다. 신규 접수는 HTTP 201, 동일한 요청의 재전송은 HTTP 200을 반환합니다. 신청은 JSON으로 전송하며 이미지가 있으면 `multipart/form-data`의 `payload`에 JSON 문자열을, `image_file`에 파일을 담습니다. 삭제 요청에는 본문이 필요 없습니다.

신청자는 진행 상황 페이지에서 **삭제 요청**을 펼쳐 대상 사이트를 확인한 뒤 **삭제 요청 보내기**를 누릅니다. 포털은 로그인, 소유권, CSRF 토큰을 확인합니다. 관리자 API는 최초 접수 시각을 보존하고 포털은 응답에서 확인한 시각을 고객 DB에 기록합니다. 접수 확인에 실패하면 같은 화면에서 다시 시도할 수 있습니다.

삭제 요청은 배포 상태와 별도로 관리합니다. 관리자는 사내 DB의 `hosting_intake_hostingrequest`에서 `deletion_requested_at`이 기록된 신청을 조회할 수 있습니다. 접수 후에도 관리자가 처리하기 전까지 사이트가 운영될 수 있습니다.

삭제 요청 API는 접수 시각을 기록합니다. 실제 삭제를 수행하는 관리자 코드에서 `sync_customer_status(request_id, "deleting")`을 호출한 뒤 처리 결과에 따라 `deleted` 또는 `delete_failed`를 전달합니다. 포털은 고객 DB에서 삭제 상태와 완료 시각 또는 실패 사유를 조회합니다.

## 실행 준비

Docker Engine 또는 Docker Desktop과 Docker Compose v2가 필요합니다. 아래 명령은 Linux 셸에서 실행합니다. 각 서비스의 `.env.example`을 참고해 별도의 `.env`를 준비하고 실제 비밀값은 Git에 올리지 않습니다.

| 설정 | 입력값 |
| --- | --- |
| `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | 각 서비스가 사용할 MariaDB 연결 정보. 포털의 기본 Compose는 자체 DB 컨테이너와 `DB_ROOT_PASSWORD`를 사용합니다. |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | 서비스별 비밀 키와 허용 호스트 목록. 호스트는 쉼표로 구분하며 포트와 스킴은 제외합니다. |
| `INTERNAL_API_TOKEN` | 포털과 관리자 API에 같은 토큰을 설정합니다. |
| `INTERNAL_API_URL` | 포털에서 접근 가능한 관리자 API의 전체 신청 URL. 예시 `http://10.0.0.10:8000/api/hosting/requests/` |
| `HOSTING_BASE_DOMAIN` | 포털에서 사용할 기본 도메인. 예시 `taecho.kro.kr` |
| `API_BIND_IP`, `API_PORT` | 관리자 서버의 내부 인터페이스 주소와 포트. 기본 포트는 8000입니다. |
| `CUSTOMER_DB_HOST`, `CUSTOMER_DB_PORT`, `CUSTOMER_DB_NAME`, `CUSTOMER_DB_USER`, `CUSTOMER_DB_PASSWORD` | 관리자 API에서 고객 DB의 전달 상태를 갱신할 때 사용합니다. EC2 구성에서는 필수입니다. |

## Docker Compose 실행

**관리자 API**는 별도 MariaDB에 연결합니다. 사내 DB와 계정을 먼저 준비한 뒤 저장소의 `taecho-internal-api/`에서 실행합니다.

```bash
docker compose build web
docker compose run --rm --no-deps web python manage.py migrate
docker compose up -d
```

**고객 포털**의 기본 구성은 MariaDB 11.4를 포함합니다. `webhosting/`에서 실행합니다. DB 데이터는 `mariadb_data` 볼륨에 저장됩니다.

```bash
docker compose up -d --wait db
docker compose build web
docker compose run --rm --no-deps web python manage.py migrate
docker compose up -d
```

포털은 호스트의 80번 포트에서 열립니다. 기본 구성에서는 관리자 API가 고객 DB에 직접 연결하지 않아도 포털이 정상 응답을 받으면 전달 상태를 갱신합니다.

## EC2 배포와 삭제 요청 마이그레이션

각 고객 EC2의 `/root/webhosting/certs/sv-ca.crt`에 인트라넷 HTTPS 인증서를 발급한 CA의 PEM 파일을 준비합니다. EC2 Compose는 이 파일을 `web` 컨테이너의 `/certs/sv-ca.crt`에 읽기 전용으로 연결하고 `REQUESTS_CA_BUNDLE`로 지정합니다. 배포 스크립트는 컨테이너를 교체하기 전에 파일이 존재하는지 확인하고 포털 실행 계정으로 인증서를 읽어 봅니다.

운영에서는 관리자 API를 먼저 갱신합니다. 관리자 서버의 `taecho-internal-api/`에서 최신 코드를 받은 뒤 위 관리자 API 실행 명령을 적용합니다. 이때 `hosting_intake.0005_deletion_requested_at`이 사내 DB에 적용됩니다.

이후 고객 EC2의 저장소 루트에서 아래 명령을 실행합니다. `ENV_FILE`과 `PROJECT`는 기존 배포에 사용한 절대 경로와 Compose 프로젝트 이름으로 지정합니다. 고객 DB마다 `hosting.0009_grav_admin_id`까지 적용하고, 같은 DB를 사용하는 각 인스턴스에 포털을 배포합니다.

```bash
git pull --ff-only origin main
cd webhosting
export ENV_FILE=/root/webhosting/.env
export PROJECT=webhosting
docker compose --env-file "$ENV_FILE" -p "$PROJECT" -f compose.ec2.yml build web
docker compose --env-file "$ENV_FILE" -p "$PROJECT" -f compose.ec2.yml run --rm --no-deps web python manage.py migrate
sh deploy-ec2.sh "$ENV_FILE" "$PROJECT"
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8081/
```

[`deploy-ec2.sh`](webhosting/deploy-ec2.sh)는 마이그레이션 적용 여부를 검사하므로 먼저 `migrate`를 실행해야 합니다. EC2 구성은 외부 고객 DB를 사용하며 포털을 8081번 포트에 게시합니다. 이 포트는 신뢰하는 ALB에서만 접근하도록 제한합니다.

## 접수 확인

관리자 서버의 `taecho-internal-api/`에서 실행합니다. `요청_UUID`는 포털의 진행 상황 주소에 있는 UUID로 바꿉니다.

```bash
docker compose exec web python manage.py shell -c '
from hosting_intake.models import HostingRequest
print(list(HostingRequest.objects.filter(request_id="요청_UUID").values_list(
    "request_id", "status", "deletion_requested_at"
)))
'
```

결과가 `[]`이면 관리자 DB에 신청 기록이 없습니다. 신청 기록의 마지막 값이 `None`이면 삭제 요청 접수 기록이 없고, 시각이 표시되면 삭제 요청이 접수된 상태입니다.
